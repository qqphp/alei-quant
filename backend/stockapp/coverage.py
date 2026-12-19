"""盘后行情统一日期与每日覆盖投影。只在发布事务中维护证券池及缺口。"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .market import ready_at
from .code_changes import CHANGE

INDICES = ["sh.000001", "sh.000300", "sh.000905", "sz.399001"]
ASSETS = {"1": "A 股", "5": "ETF", "2": "主要指数"}
ETF_DAILY_START = date(2023, 1, 1)
BASIC = """WITH profiles AS MATERIALIZED (
  SELECT DISTINCT ON(r.code) r.code,r.payload FROM source_records r JOIN data_batches b ON b.id=r.batch_id
  WHERE r.dataset='instruments' AND b.status='published'
  ORDER BY r.code,r.batch_id DESC
), basic AS MATERIALIZED (
  SELECT code,payload FROM profiles
  UNION ALL
  SELECT e.code,jsonb_build_object('code',e.code,'type','5')
  FROM etf_classification e WHERE NOT EXISTS (SELECT 1 FROM profiles p WHERE p.code=e.code)
) """


def migrate_etfs(conn):
    """仅用已发布的全市场 ETF 接口证明资产类型。不补写证券档案、上市日期或历史池。"""
    conn.execute("""CREATE TABLE etf_classification (
        code text PRIMARY KEY, first_batch bigint NOT NULL REFERENCES data_batches(id)
    )""")
    conn.execute("""INSERT INTO etf_classification
        SELECT r.code,min(b.id) FROM data_batches b JOIN source_records r ON r.batch_id=b.id
        WHERE b.status='published' AND b.method='query_daily_history_k_ETF' AND r.dataset='bars:d'
        GROUP BY r.code""")
    days = conn.execute("SELECT day FROM daily_coverage WHERE cardinality(unknown_codes)>0").fetchall()
    if days:
        rebuild(conn, [r["day"] for r in days])


def record_etfs(conn, batch):
    added = conn.execute("""INSERT INTO etf_classification(code,first_batch)
        SELECT code,%s FROM incoming_records WHERE dataset='bars:d'
        ON CONFLICT DO NOTHING RETURNING code""", (batch,)).fetchall()
    if added:
        days = conn.execute("SELECT day FROM daily_coverage WHERE unknown_codes && %s::text[]",
                            ([r["code"] for r in added],)).fetchall()
        if days:
            rebuild(conn, [r["day"] for r in days])


def cutoff(now=None):
    now = now or datetime.now(ZoneInfo("Asia/Shanghai"))
    today = now.date()
    return today if now >= ready_at(str(today), "d") else today - timedelta(days=1)


CALENDAR_SQL = """SELECT day::date AS day FROM (
             SELECT DISTINCT ON(r.period) r.period AS day,r.payload->>'is_trading_day' AS trading
             FROM source_records r JOIN data_batches b ON b.id=r.batch_id
             WHERE r.dataset='calendar' AND b.status='published' AND r.period<=%s
             ORDER BY r.period DESC,r.batch_id DESC
           ) calendar WHERE trading='1' ORDER BY day DESC LIMIT %s"""


def trading_days(conn, end=None, limit=1):
    """从最新发布的日历选日，不依赖当天是否已有行情或证券池。返回由近到远的日期。"""
    last = cutoff()
    rows = conn.execute(
        CALENDAR_SQL,
        (str(min(end, last) if end else last), limit),
    ).fetchall()
    return [r["day"] for r in rows]


def rebuild(conn, days=None):
    """首次迁移、证券池重发或档案分类变化才需要重新确定分母。"""
    basic = conn.execute(BASIC + """SELECT code,payload->>'type' AS kind,
                                    payload->>'ipoDate' AS ipo FROM basic""").fetchall()
    types = {r["code"]: (r["kind"], r["ipo"] or "") for r in basic}
    # 每个日期只扫描一次 (day, code) 主键范围。即使首次迁移也不在内存展开整个历史。
    with conn.cursor(name="coverage_pools") as pools, conn.cursor() as writer:
        pools.itersize = 16
        pools.execute(
            """SELECT p.*,ARRAY(SELECT code FROM daily_bar_index WHERE day=p.day) AS present
               FROM (SELECT DISTINCT ON(s.day) s.day,s.codes,s.batch_id
                     FROM effective_universe_snapshots s JOIN data_batches b ON b.id=s.batch_id
                     WHERE b.status='published' AND (%s::date[] IS NULL OR s.day=ANY(%s::date[]))
                     ORDER BY s.day,s.batch_id DESC) p""", (days, days),
        )
        for pool in pools:
            day = str(pool["day"])
            present = set(pool["present"])
            totals = {"1": 0, "5": 0}
            gaps = {"1": [], "5": []}
            unknown, pre = [], []
            for code in pool["codes"]:
                kind, ipo = types.get(code, (None, ""))
                if ipo > day:
                    pre.append(code)
                elif kind in totals:
                    totals[kind] += 1
                    if code not in present:
                        gaps[kind].append(code)
                elif kind not in ("2", "3", "4"):
                    unknown.append(code)
            writer.execute(
                """INSERT INTO daily_coverage(day,pool_version,stock_total,etf_total,stock_gaps,etf_gaps,unknown_codes,pre_listing)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT(day) DO UPDATE SET pool_version=excluded.pool_version,
                     stock_total=excluded.stock_total,etf_total=excluded.etf_total,
                     stock_gaps=excluded.stock_gaps,etf_gaps=excluded.etf_gaps,
                     unknown_codes=excluded.unknown_codes,pre_listing=excluded.pre_listing""",
                (day, pool["batch_id"], totals["1"], totals["5"], gaps["1"], gaps["5"], unknown, pre),
            )


def on_publish(conn, batch, dataset, arguments, additions):
    if dataset == "universe":
        rebuild(conn, [arguments["day"]])
    elif dataset == "instruments" and additions:
        # 名称或上市状态修订不需要重算历史分母。
        affected = conn.execute(
            """WITH changed AS (
                 SELECT array_agg(r.code) AS codes FROM source_records r
                 LEFT JOIN LATERAL (
                   SELECT o.payload FROM source_records o JOIN data_batches b ON b.id=o.batch_id
                   WHERE o.dataset='instruments' AND o.code=r.code AND b.status='published' AND o.batch_id<r.batch_id
                   ORDER BY o.batch_id DESC LIMIT 1
                 ) old ON true
                 WHERE r.batch_id=%s AND r.dataset='instruments'
                   AND (r.payload->>'type',r.payload->>'ipoDate') IS DISTINCT FROM
                       (old.payload->>'type',old.payload->>'ipoDate')
               ) SELECT c.day FROM changed JOIN universe_snapshots s ON s.codes && changed.codes
                 JOIN daily_coverage c ON c.pool_version=s.batch_id""", (batch,),
        ).fetchall()
        if affected:
            rebuild(conn, [r["day"] for r in affected])
    elif any(row["dataset"] == "bars:d" for row in additions):
        # 多年单股回填只移除真正补到的缺口，避免反复遍历每天数千个成员。
        conn.execute(
            """WITH arrivals AS (
                SELECT period::date AS day,array_agg(code) AS codes FROM incoming_records
                WHERE dataset='bars:d' GROUP BY period
              ) UPDATE daily_coverage c SET
                stock_gaps=ARRAY(SELECT code FROM unnest(c.stock_gaps) code WHERE NOT(code=ANY(a.codes))),
                etf_gaps=ARRAY(SELECT code FROM unnest(c.etf_gaps) code WHERE NOT(code=ANY(a.codes)))
              FROM arrivals a WHERE c.day=a.day AND (c.stock_gaps && a.codes OR c.etf_gaps && a.codes)"""
        )


def read_days(conn, days, *, compact=False):
    """即使证券池缺失也能单独核验四个指数。"""
    rows = conn.execute(
        """SELECT t.day,c.pool_version,c.stock_total,c.etf_total,
                  cardinality(c.stock_gaps) AS stock_missing,cardinality(c.etf_gaps) AS etf_missing,
                  CASE WHEN NOT %s OR cardinality(c.stock_gaps)<=20 THEN c.stock_gaps END AS stock_gaps,
                  CASE WHEN NOT %s OR cardinality(c.etf_gaps)<=20 THEN c.etf_gaps END AS etf_gaps,
                  c.unknown_codes,c.pre_listing,
                  ARRAY(SELECT k FROM unnest(%s::text[]) k WHERE NOT EXISTS (
                    SELECT 1 FROM daily_bar_index d WHERE d.day=t.day AND d.code=k)) AS index_gaps
           FROM unnest(%s::date[]) t(day) LEFT JOIN daily_coverage c ON c.day=t.day
           ORDER BY t.day DESC""", (compact, compact, INDICES, days),
    ).fetchall()
    for row in rows:
        if str(row["day"]) == CHANGE["effective_date"] and row["pool_version"]:
            exception = conn.execute("""SELECT 1 FROM effective_universe_snapshots s
                JOIN daily_bar_index i ON i.day=s.day AND i.code=%s
                WHERE s.batch_id=%s AND %s=ANY(s.excluded)""",
                (CHANGE["successor"], row["pool_version"], CHANGE["code"])).fetchone()
            if exception:
                row["exception"] = CHANGE
    return rows


def counts(row):
    result = {}
    for kind, key in (("1", "stock"), ("5", "etf"), ("2", "index")):
        expected = len(INDICES) if kind == "2" else row[key + "_total"]
        missing = row.get(key + "_missing")
        if expected is not None and missing is None:
            missing = len(row[key + "_gaps"] or [])
        result[kind] = {"asset": ASSETS[kind], "expected": expected, "missing": missing,
                        "present": expected - missing if expected is not None else None}
    return result
