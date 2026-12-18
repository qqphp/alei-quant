"""证券池迁移集成测试。ALEI_TEST_DSN 指向独立 PostgreSQL 测试库，所有对象在回滚事务内。"""
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from stockapp import archive_runner, db, plugins, universe_store


class ArchiveTests(unittest.TestCase):
    def test_relocation_preserves_original_and_requires_matching_digests(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            content = root / "content"
            content.mkdir()
            (content / "strategy.py").write_text("original")
            digest = plugins.digest_directory(content)
            strategy = root / "runtime/strategies/probe" / ("1-" + digest[:16])
            engine = root / "runtime/engines" / digest / "stockapp"
            for target in (engine, strategy):
                target.parent.mkdir(parents=True)
                plugins.archive_directory(content, target, digest)
            frozen = {"strategy": {"id": "probe", "version": "1", "digest": digest, "source_path": "old"},
                      "engine_source": {"package": "old", "digest": digest}}
            resolved = archive_runner.locate(frozen, root)
            self.assertEqual(resolved["strategy"]["source_path"], str(strategy.resolve()))
            self.assertEqual(frozen["strategy"]["source_path"], "old")
            (strategy / "strategy.py").write_text("changed")
            with self.assertRaisesRegex(ValueError, "摘要"):
                archive_runner.locate(frozen, root)


@unittest.skipUnless(os.environ.get("ALEI_TEST_DSN"), "需要独立 PostgreSQL 测试库")
class UniverseStoreTests(unittest.TestCase):
    def setUp(self):
        conn = psycopg.connect(os.environ["ALEI_TEST_DSN"], row_factory=dict_row)
        self.addCleanup(conn.close)
        self.addCleanup(conn.rollback)
        self.conn = conn
        schema = "test_pool_" + uuid4().hex
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET LOCAL search_path TO {schema}")
        conn.execute(Path(db.__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        self.day = "2026-12-17"
        self.a = {"code": "sh.600000", "tradeStatus": "1", "code_name": "浦发银行"}
        self.b = {"code": "sz.000001", "tradeStatus": "0", "code_name": ""}
        self.batch(1, [self.a, self.b], [self.a, self.b])
        self.batch(2, [self.a], [])
        self.batch(3, [self.a, self.b], [dict(self.a, tradeStatus="0")])

    def batch(self, key, members, changes):
        self.conn.execute("""INSERT INTO data_batches(id,method,arguments,status,changed_count)
                             VALUES(%s,'query_all_stock','{}','published',%s)""", (key, len(changes)))
        self.conn.execute("INSERT INTO universe_snapshots(batch_id,day,codes) VALUES(%s,%s,%s)",
                          (key, self.day, [row["code"] for row in members]))
        for row in changes:
            self.conn.execute("""INSERT INTO source_records(dataset,record_key,code,period,payload,content_hash,batch_id)
                                 VALUES('universe',%s,%s,%s,%s,%s,%s)""",
                              (self.day + "|" + row["code"], row["code"], self.day, db.jb(row),
                               hashlib.sha256(db.dumps(row).encode()).hexdigest(), key))

    def test_revisions_removals_and_repeated_states(self):
        original = self.conn.execute("SELECT * FROM source_records ORDER BY id").fetchall()
        universe_store.migrate(self.conn)
        self.assertEqual(original, self.conn.execute("SELECT * FROM all_source_records ORDER BY id").fetchall())
        self.assertEqual(self.conn.execute("SELECT count(*) n FROM source_records").fetchone()["n"], 0)
        self.assertEqual(self.conn.execute("SELECT count(*) n FROM universe_states").fetchone()["n"], 3)
        self.conn.execute("""CREATE TEMP TABLE incoming_records AS
                             SELECT code,payload,content_hash FROM universe_members WHERE batch_id=3""")
        for key, day, changed in [(4, self.day, 0), (5, "2026-12-18", 2)]:
            self.conn.execute("""INSERT INTO data_batches(id,method,arguments,status)
                                 VALUES(%s,'query_all_stock','{}','published')""", (key,))
            added = universe_store.publish(self.conn, key, day)
            self.assertEqual(sum(a["count"] for a in added), changed)
        rows = self.conn.execute("SELECT * FROM universe_snapshot_status ORDER BY batch_id").fetchall()
        self.assertEqual([r["states"] for r in rows], ["10", "1", "00", "00", "00"])
        self.assertTrue(all(r["invalid"] == 0 for r in rows))
        self.assertEqual(self.conn.execute("SELECT count(*) n FROM universe_states").fetchone()["n"], 3)
        total, payloads = universe_store.payloads(self.conn, self.b["code"], 2)
        self.assertEqual((total, list(payloads)), (0, []))
        total, payloads = universe_store.payloads(self.conn, None, 5, offset=1, limit=2)
        self.assertEqual((total, list(payloads)), (4, [self.b, dict(self.a, tradeStatus="0")]))

    def test_incomplete_source_aborts_without_removing_originals(self):
        self.conn.execute("DELETE FROM source_records WHERE batch_id=3")
        with self.assertRaises(ValueError), self.conn.transaction():
            universe_store.migrate(self.conn)
        self.assertEqual(self.conn.execute("SELECT count(*) n FROM source_records").fetchone()["n"], 2)
        self.assertIsNone(self.conn.execute("SELECT to_regclass('universe_states') t").fetchone()["t"])
