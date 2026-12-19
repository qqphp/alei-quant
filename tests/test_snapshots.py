import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

import psycopg
from psycopg.rows import dict_row

from stockapp import db
from stockapp.services import snapshots


class SnapshotSafetyTests(TestCase):
    def test_only_local_archives_and_explicit_confirmation(self):
        with TemporaryDirectory() as folder, patch.object(snapshots, "DIRECTORY", Path(folder)):
            for path in ("../backup.zip", "other/file.zip", "C:/backup.zip", "backup.partial"):
                with self.assertRaises(ValueError):
                    snapshots.local_file(path)
            with self.assertRaisesRegex(ValueError, "库名"):
                snapshots.start(None, "restore", "test.zip", "")
            Path(folder, "broken.zip").write_bytes(b"broken")
            self.assertEqual(snapshots.listing()["files"][0]["kind"], "invalid")


@skipUnless(os.environ.get("ALEI_TEST_DSN"), "需要独立 PostgreSQL 测试库")
class SnapshotDatabaseTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.directory = Path(folder.name)
        self.enterContext(patch.object(snapshots, "DIRECTORY", self.directory))
        dsn = os.environ["ALEI_TEST_DSN"]
        schema = "test_snapshots_" + uuid4().hex
        with psycopg.connect(dsn) as conn:
            conn.execute(f"CREATE SCHEMA {schema}")

        def cleanup():
            with psycopg.connect(dsn) as conn:
                conn.execute(f"DROP SCHEMA {schema} CASCADE")

        self.addCleanup(cleanup)
        self.enterContext(patch.object(db, "connect", lambda: psycopg.connect(
            dsn, options=f"-c search_path={schema}", row_factory=dict_row)))
        db.migrate()
        self.job = uuid4()
        db.execute("INSERT INTO jobs(id,kind,status,config) VALUES(%s,'collect','completed','{}')", (self.job,))
        db.execute("INSERT INTO data_batches(job_id,method,arguments,status) VALUES(%s,'sample','{}','published')", (self.job,))
        db.execute("INSERT INTO data_batches(method,arguments,status) VALUES('private','{}','failed')")
        db.execute("INSERT INTO source_records(dataset,record_key,payload,content_hash,batch_id) VALUES('bars:d','a',%s,'test',1)",
                   (db.jb({"name": "中文\t换行\n", "close": "1.25"}),))
        db.execute("INSERT INTO latest_quotes VALUES('a','2026-01-05',%s,1)", (db.jb({"close": "1.25"}),))
        db.execute("INSERT INTO watchlist(code) VALUES('private')")
        db.execute("ALTER SEQUENCE source_records_id_seq RESTART WITH 100")

    def test_market_and_safety_backup_round_trip(self):
        market = snapshots.create("market", print)
        with ZipFile(self.directory / market) as archive:
            self.assertEqual(set(snapshots.metadata(archive)["tables"]), set(snapshots.MARKET))
            self.assertNotIn(b"private", archive.read("data_batches.copy"))
            self.assertNotIn(str(self.job).encode(), archive.read("data_batches.copy"))
        db.execute("DELETE FROM latest_quotes")
        safety = snapshots.restore(market, print)
        self.assertEqual(str(db.one("SELECT close FROM latest_quotes")["close"]), "1.25")
        self.assertIsNone(db.one("SELECT * FROM jobs"))
        self.assertIsNone(db.one("SELECT job_id FROM data_batches")["job_id"])
        self.assertEqual(db.one("SELECT code FROM watchlist")["code"], "private")
        self.assertEqual(db.one("SELECT nextval('source_records_id_seq') AS n")["n"], 100)
        db.execute("DELETE FROM watchlist")
        snapshots.restore(safety, print)
        self.assertIsNone(db.one("SELECT * FROM latest_quotes"))
        self.assertEqual(db.one("SELECT id FROM jobs")["id"], self.job)
        self.assertEqual(db.one("SELECT code FROM watchlist")["code"], "private")
        self.assertEqual(db.one("SELECT payload FROM source_records")["payload"]["name"], "中文\t换行\n")
        self.assertEqual(len(db.rows("SELECT * FROM data_batches")), 2)

    def test_invalid_digest_rolls_back_all_tables_and_sequences(self):
        name = snapshots.create("market", print)
        with ZipFile(self.directory / name) as src, ZipFile(self.directory / "bad.zip", "w") as dest:
            meta = snapshots.metadata(src)
            for table in snapshots.MARKET:
                dest.writestr(table + ".copy", src.read(table + ".copy"))
            meta["tables"]["dataset_stats"]["sha256"] = "wrong"
            dest.writestr("manifest.json", json.dumps(meta))
        db.execute("ALTER SEQUENCE source_records_id_seq RESTART WITH 200")
        with self.assertRaisesRegex(ValueError, "摘要"):
            snapshots.restore("bad.zip", print)
        self.assertEqual(db.one("SELECT id FROM jobs")["id"], self.job)
        self.assertEqual(db.one("SELECT nextval('source_records_id_seq') AS n")["n"], 200)

    def test_active_job_blocks_restore(self):
        name = snapshots.create("full", print)
        db.execute("UPDATE jobs SET status='running'")
        with self.assertRaisesRegex(ValueError, "采集"):
            snapshots.restore(name, print)
        self.assertEqual(db.one("SELECT status FROM jobs")["status"], "running")
