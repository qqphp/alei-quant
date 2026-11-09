"""策略安装与启停。"""
from .. import db, plugins

ALLOWED_STRATEGY_IDS = ("alei_red_change", "alei_green_change")


def list_strategies():
    rows = db.rows(
        "SELECT id,version,digest,manifest,enabled,created_at FROM strategies ORDER BY created_at DESC"
    )
    return [row for row in rows if row["id"] in ALLOWED_STRATEGY_IDS]


def install(path: str):
    result = plugins.install(path)
    if result.get("id") not in ALLOWED_STRATEGY_IDS:
        # Roll back unexpected installs outside the product allowlist.
        db.execute(
            "DELETE FROM strategies WHERE id=%s AND version=%s AND digest=%s",
            (result["id"], result["version"], result["digest"]),
        )
        raise ValueError("当前产品仅保留阿雷红变/阿雷绿变策略")
    return result


def set_enabled(strategy_id: str, version: str, digest: str, enabled: bool):
    db.execute(
        "UPDATE strategies SET enabled=%s WHERE id=%s AND version=%s AND digest=%s",
        (enabled, strategy_id, version, digest),
    )
    return {"ok": True}
