"""行情页：筛选、证券详情、自选。"""
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.responses import Response

from .. import db
from ..code_changes import REFERENCE as CODE_CHANGE_REFERENCE
from ..screening import MarketFilter, search
from ..source_revisions import ZHONGYAN_LIMIT


def list_filters():
    return db.rows("SELECT * FROM saved_filters ORDER BY created_at DESC")


def export_filter(filter_id: UUID):
    saved = db.one("SELECT * FROM saved_filters WHERE id=%s", (filter_id,))
    if not saved:
        raise HTTPException(404, "筛选条件不存在")
    document = {
        "format": "stock-alei-market-filter",
        "format_version": 1,
        "source_id": saved["id"],
        "saved_at": saved["created_at"],
        "name": saved["name"],
        "config": saved["config"],
        "notes": [
            "使用当前档案、行业与自选。行情排序和估值、成交额筛选限定最近就绪交易日，普通检索保留各证券最新报价。",
            "PE/PB 为来源比值，成交额下限单位为元；条件为空不设限制，来源缺值不按零参与区间筛选。",
            "排序缺值置后；非代码排序同值时按代码升序。自选条件引用本机当前自选，不包含成员副本。",
            "导出保存的条件，不包含当前未保存修改、证券结果、数据版本或回测配置。",
        ],
    }
    return Response(
        db.dumps(document),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="market-filter-{filter_id}.json"'},
    )


def save_filter(name: str, config: MarketFilter):
    if not name.strip():
        raise ValueError("筛选名称不能为空白")
    filter_id = uuid4()
    search(config, 1, 1)
    db.execute(
        "INSERT INTO saved_filters(id,name,config) VALUES(%s,%s,%s)",
        (filter_id, name.strip(), db.jb(config.model_dump())),
    )
    return {"id": str(filter_id)}


def delete_filter(filter_id: UUID):
    db.execute("DELETE FROM saved_filters WHERE id=%s", (filter_id,))
    return {"ok": True}


def instrument_detail(code: str):
    financial = ("profit", "operation", "growth", "balance", "cash_flow", "dupont", "express", "forecast")
    datasets = {name: [] for name in ("instruments", "industry", "dividends", "factors", "official_actions", *financial)}
    # A single statement sees one publication snapshot across all datasets.
    rows = db.rows(
        """SELECT dataset,payload FROM (
             SELECT DISTINCT ON (r.dataset,r.record_key) r.dataset,r.record_key,r.period,r.payload
             FROM source_records r JOIN data_batches b ON b.id=r.batch_id
             WHERE r.code=%s AND r.dataset=ANY(%s) AND b.status='published'
             ORDER BY r.dataset,r.record_key,r.batch_id DESC
           ) latest ORDER BY dataset,period,record_key""",
        (code, list(datasets)),
    )
    for row in rows:
        datasets[row["dataset"]].append(row["payload"])
    basic = datasets.pop("instruments")
    if not basic:
        raise HTTPException(404, "证券未入库")
    reports = {name: datasets.pop(name) for name in financial}
    return {
        "basic": basic[-1],
        "code_change": CODE_CHANGE_REFERENCE if code == CODE_CHANGE_REFERENCE["code"] else None,
        "collection_only_action_note": ZHONGYAN_LIMIT if code == "sz.003001" else None,
        **datasets,
        "financial": reports,
    }


def watch_add(code: str):
    if not db.payloads("instruments", code=code):
        raise ValueError("证券未入库")
    db.execute("INSERT INTO watchlist(code) VALUES(%s) ON CONFLICT DO NOTHING", (code,))
    return {"ok": True}


def watch_remove(code: str):
    db.execute("DELETE FROM watchlist WHERE code=%s", (code,))
    return {"ok": True}
