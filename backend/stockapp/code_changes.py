"""经公告核验的证券身份、代码有效期与非价格标记。"""
from hashlib import sha256

from . import db
from .config import ROOT


REFERENCE = {
    "code": "sz.300114", "successor": "sz.302132", "effective_date": "2025-02-17",
    "source_url": "https://static.cninfo.com.cn/finalpage/2025-02-15/1222544408.PDF",
    "announcement": "2025-028", "document": "docs/research/300114-code-change-20250217.pdf",
    "sha256": "dd68049c48df826848f361fd9e7b23dd20b6805144a2e5bc36e54db638611488",
    "name": "中航电测", "successor_name": "中航成飞",
    "security_id": "CN-SZ-300114-20100827", "valid_from": "2010-08-27",
    "note": "同一上市主体。生效日前使用原代码，自生效日起按新代码连续展示，原始记录分别保留。",
}
MARKER = {
    "date": "2025-02-17", "code": "sz.300114", "open": "", "high": "", "low": "", "close": "",
    "preclose": "", "volume": "", "amount": "", "turn": "", "pctChg": "", "adjustflag": "3",
    "tradestatus": "0", "isST": "0", "peTTM": "0.000000", "pbMRQ": "0.000000",
    "psTTM": "0.000000", "pcfNcfTTM": "0.000000",
}


# 同一证券的交易代码按开市日切换，结束日期不含当天。规则随引擎归档。
MAPPING_VERSION = 1
CHANGE = REFERENCE
SECURITY_ID = CHANGE["security_id"]
CODES = (CHANGE["code"], CHANGE["successor"])


def verify_document():
    document = ROOT / CHANGE["document"]
    if not document.is_file() or sha256(document.read_bytes()).hexdigest() != CHANGE["sha256"]:
        raise ValueError("代码变更公告原件缺失或摘要不一致")


def trading_code(code, day):
    if code not in CODES:
        return code
    return CHANGE["code"] if str(day) < CHANGE["effective_date"] else CHANGE["successor"]


def series_rows(dataset, code, version, end=None):
    """只拼接有效期内的原始记录。有效代码缺行时绝不借同日别名补价。"""
    if code not in CODES:
        return db.payloads(dataset, code=code, version=version, end=end)
    version = db.latest_version() if version is None else version
    rows = []
    for alias in CODES:
        for row in db.payloads(dataset, code=alias, version=version, end=end):
            day = row["date"] if dataset.startswith("bars:") else row.get("dividOperateDate")
            if not day or trading_code(alias, day) == alias:
                rows.append(row)
    return rows


def migrate(conn):
    verify_document()
    conn.execute("""CREATE TABLE security_codes (
        code text PRIMARY KEY, security_id text NOT NULL, valid_from date NOT NULL,
        valid_until date, evidence jsonb NOT NULL, mapping_version integer NOT NULL,
        CHECK(valid_until IS NULL OR valid_until>valid_from),
        UNIQUE(security_id,valid_from)
    )""")
    for code, start, stop in ((CODES[0], CHANGE["valid_from"], CHANGE["effective_date"]),
                              (CODES[1], CHANGE["effective_date"], None)):
        conn.execute("INSERT INTO security_codes VALUES(%s,%s,%s,%s,%s,%s)",
                     (code, SECURITY_ID, start, stop, db.jb(CHANGE), MAPPING_VERSION))
    # 只在同一快照确实含有当日有效代码时去掉别名，绝不凭空生成证券池成员。
    conn.execute("""CREATE VIEW effective_universe_snapshots AS
        SELECT s.day,s.batch_id,
          CASE WHEN cardinality(x.excluded)=0 THEN s.codes ELSE
            ARRAY(SELECT k FROM unnest(s.codes) k WHERE k<>ALL(x.excluded)) END AS codes,
          x.excluded
        FROM universe_snapshots s CROSS JOIN LATERAL (
          SELECT ARRAY(SELECT old.code FROM security_codes old JOIN security_codes active
            ON old.security_id=active.security_id AND active.code<>old.code
            WHERE s.day>=active.valid_from AND (active.valid_until IS NULL OR s.day<active.valid_until)
              AND old.code=ANY(s.codes) AND active.code=ANY(s.codes)) AS excluded
        ) x""")


def marker_reference(dataset, row):
    # 精确匹配已收到的完整原始行；别的空价格、日期、字段或复权标记仍校验失败。
    if dataset != "bars:d" or row != MARKER:
        return None
    verify_document()
    return {"raw": dict(row), "reference": dict(REFERENCE)}


def published_markers(code, start, end, version):
    return db.rows("SELECT DISTINCT ON(marker->'raw'->>'date') id AS source_batch,marker "
                   "FROM data_batches CROSS JOIN LATERAL jsonb_array_elements("
                   "COALESCE(coverage->'non_price_markers','[]'::jsonb)) marker "
                   "WHERE status='published' AND id<=%s AND arguments->>'code'=%s "
                   "AND marker->'raw'->>'date' BETWEEN %s AND %s "
                   "ORDER BY marker->'raw'->>'date',id DESC", (version,code,start,end))
