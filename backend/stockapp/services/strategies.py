"""策略安装与启停。"""
from .. import db, plugins

ALLOWED_STRATEGY_IDS = ("alei_red_change", "alei_green_change")


def list_strategies():
    rows = db.rows(
        "SELECT id,version,digest,manifest,enabled,created_at FROM strategies ORDER BY created_at DESC"
    )
    return [row for row in rows if row["id"] in ALLOWED_STRATEGY_IDS]


def install(path: str):
    return plugins.install(path, allowed_ids=ALLOWED_STRATEGY_IDS)


def set_enabled(strategy_id: str, version: str, digest: str, enabled: bool):
    updated = db.execute(
        "UPDATE strategies SET enabled=%s WHERE id=%s AND version=%s AND digest=%s",
        (enabled, strategy_id, version, digest),
    )
    if not updated:
        raise ValueError("未找到此模型版本，请刷新列表")
    return {"ok": True}
