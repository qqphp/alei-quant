"""同步设置读写。"""
from .. import db


def get_settings():
    return db.one("SELECT config FROM sync_settings WHERE id=1")["config"]


def save_settings(config: dict):
    db.execute("UPDATE sync_settings SET config=%s WHERE id=1", (db.jb(config),))
    return {"ok": True}
