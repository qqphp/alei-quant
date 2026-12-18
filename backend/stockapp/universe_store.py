"""每日全量成员对齐状态字典。record_ids 仅在该批首次写入或修订时有值。"""
from pathlib import Path


def migrate(conn):
    conn.execute("LOCK TABLE source_records, universe_snapshots IN ACCESS EXCLUSIVE MODE")
    conn.execute(Path(__file__).with_name("universe_store.sql").read_text(encoding="utf-8"))
    conn.execute("SET LOCAL work_mem='64MB'")
    conn.execute("""
        INSERT INTO universe_states(content_hash,payload)
        SELECT content_hash COLLATE "C",payload FROM source_records
        WHERE dataset='universe' GROUP BY 1,2
    """)
    conn.execute("ANALYZE universe_states")
    batches = conn.execute("""
        SELECT s.batch_id,s.day,b.changed_count,b.status FROM universe_snapshots s
        JOIN data_batches b ON b.id=s.batch_id ORDER BY s.day,s.batch_id
    """).fetchall()
    previous_day = None
    known = {}
    copied = 0
    for batch in batches:
        day, key = batch["day"], batch["batch_id"]
        if day != previous_day:
            known.clear()
            previous_day = day
        # 旧批次只保存有变化的源行，名单则始终取该批自己的完整快照。
        codes = conn.execute("SELECT codes FROM universe_snapshots WHERE batch_id=%s", (key,)).fetchone()["codes"]
        rows = conn.execute("""
            SELECT r.code,r.id,u.id AS state_id
            FROM source_records r JOIN universe_states u ON u.content_hash=r.content_hash AND u.payload=r.payload
            WHERE r.batch_id=%s AND r.dataset='universe' AND r.period=%s
              AND r.record_key=r.period||'|'||r.code AND r.code=r.payload->>'code'
        """, (key, str(day))).fetchall()
        changed = {r["code"]: r["id"] for r in rows}
        known.update((r["code"], r["state_id"]) for r in rows)
        if (batch["status"] != "published" or len(rows) != batch["changed_count"]
                or len(changed) != len(rows) or codes != sorted(set(codes))
                or not changed.keys() <= set(codes) or not known.keys() >= set(codes)):
            raise ValueError(f"证券池批次 {key} 的名单、状态或修订数不一致，迁移已中止")
        conn.execute("UPDATE universe_snapshots SET state_ids=%s,record_ids=%s WHERE batch_id=%s",
                     ([known[c] for c in codes], [changed.get(c) for c in codes], key))
        copied += len(rows)
    conn.execute("""ALTER TABLE universe_snapshots ALTER state_ids SET NOT NULL, ALTER record_ids SET NOT NULL""")
    if copied:
        # 删除原行时外键需要反查日线指针，避免逐行扫描整张指针表。
        conn.execute("CREATE INDEX universe_migration_fk ON daily_bar_index(source_id)")
    removed = conn.execute("DELETE FROM source_records WHERE dataset='universe'").rowcount
    if removed != copied:
        raise ValueError(f"存在未归入完整证券池快照的源行，迁移已中止：{removed} / {copied}")
    if copied:
        conn.execute("DROP INDEX universe_migration_fk")
    conn.execute("ALTER TABLE source_records ADD CONSTRAINT separate_universe CHECK(dataset<>'universe')")


def publish(conn, batch, day):
    """与批次发布共用事务。完整快照不丢成员；同日重采只为内容变化分配新源行 ID。"""
    conn.execute("""
        INSERT INTO universe_states(content_hash,payload)
        SELECT content_hash,payload FROM incoming_records
        ON CONFLICT(content_hash) DO NOTHING
    """)
    result = conn.execute("""
        WITH previous AS (
            SELECT DISTINCT ON (m.code) m.code,m.state_id FROM universe_members m
            JOIN data_batches b ON b.id=m.batch_id
            WHERE m.day=%s AND b.status='published' AND m.batch_id<%s
            ORDER BY m.code,m.batch_id DESC
        ), members AS (
            SELECT i.code,u.id AS state_id,
                   CASE WHEN u.id IS DISTINCT FROM p.state_id
                     THEN nextval('source_records_id_seq') END AS record_id
            FROM incoming_records i LEFT JOIN universe_states u
              ON u.content_hash=i.content_hash AND u.payload=i.payload
            LEFT JOIN previous p ON p.code=i.code
        )
        INSERT INTO universe_snapshots(batch_id,day,codes,state_ids,record_ids)
        SELECT %s,%s,array_agg(code ORDER BY code COLLATE "C"),
               array_agg(state_id ORDER BY code COLLATE "C"),array_agg(record_id ORDER BY code COLLATE "C")
        FROM members RETURNING cardinality(array_remove(record_ids,NULL)) AS changed
    """, (day, batch, batch, day)).fetchone()
    n = result["changed"]
    return [{"dataset": "universe", "count": n, "latest": day}] if n else []


def payloads(conn, code, version, *, offset=0, limit=None):
    """按天定位快照再展开页面，避免按数百万个记录键重新排序。"""
    slices = conn.execute("""
        WITH latest AS (
            SELECT DISTINCT ON(s.day) s.day,s.batch_id,s.state_ids,s.codes
            FROM universe_snapshots s JOIN data_batches b ON b.id=s.batch_id
            WHERE s.batch_id<=%s AND b.status='published' ORDER BY s.day,s.batch_id DESC
        )
        SELECT batch_id,cardinality(state_ids) AS n,
               CASE WHEN %s::text IS NOT NULL THEN array_position(codes,%s) END AS pos
        FROM latest ORDER BY day
    """, (version, code, code)).fetchall()
    total = 0
    parts = []
    for row in slices:
        if code is not None and row["pos"] is None:
            continue
        n = 1 if code is not None else row["n"]
        start = max(offset-total, 0)
        end = n if limit is None else min(n, offset+limit-total)
        if start < end:
            first = row["pos"] or 1
            parts.append((row["batch_id"], first+start, first+end-1))
        total += n

    def stream():
        for key, start, end in parts:
            rows = conn.execute("""
                SELECT u.payload FROM universe_snapshots s
                CROSS JOIN LATERAL unnest(s.state_ids[%s:%s]) WITH ORDINALITY m(id,pos)
                JOIN universe_states u ON u.id=m.id WHERE s.batch_id=%s ORDER BY m.pos
            """, (start, end, key)).fetchall()
            if len(rows) != end-start+1:
                raise ValueError(f"证券池批次 {key} 的状态字典缺失")
            for row in rows:
                yield row["payload"]
    return total, stream()
