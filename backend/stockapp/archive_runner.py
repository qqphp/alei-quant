"""给旧引擎的证券池输入提供原查询的四列结果，不修改归档或交易逻辑。"""
from pathlib import Path
import sys


def locate(manifest, root):
    """项目移动后只按冻结摘要查找本地原件，不改历史清单，也不替换模型版本。"""
    from .plugins import digest_directory

    engine, strategy = manifest["engine_source"], manifest["strategy"]
    runtime = (root / "runtime").resolve()
    package = (runtime / "engines" / engine["digest"]).resolve()
    source = (runtime / "strategies" / strategy["id"] /
              (strategy["version"] + "-" + strategy["digest"][:16])).resolve()
    for folder, path, expected in (("engines", package / "stockapp", engine["digest"]),
                                   ("strategies", source, strategy["digest"])):
        if not path.is_relative_to(runtime / folder) or not path.is_dir():
            raise FileNotFoundError(f"未找到该回测的原始归档：{folder} / {expected}")
        if digest_directory(path) != expected:
            raise ValueError(f"回测归档摘要不符：{folder} / {expected}")
    return {**manifest, "engine_source": {**engine, "package": str(package)},
            "strategy": {**strategy, "source_path": str(source)}}


def command(job_id, manifest=None):
    args = [sys.executable, "-m", "stockapp.runner", str(job_id)]
    if manifest and manifest.get("engine_source") and "universe" in manifest["strategy"]["manifest"].get("datasets", []):
        package = Path(manifest["engine_source"]["package"]) / "stockapp"
        if not (package / "universe_store.py").is_file():
            args[1] = str(Path(__file__).resolve())
    return args


if __name__ == "__main__":
    # PYTHONPATH 指向已校验的归档。只适配旧版 HistoricalUniverse 的批量状态查询。
    from types import SimpleNamespace
    from stockapp import db, runner, universe_input

    def rows(query, params=()):
        if "r.dataset='universe' AND r.record_key=s.day::text||'|'||member.code" in query:
            query = "SELECT * FROM universe_snapshot_status WHERE batch_id=ANY(%s)"
        return db.rows(query, params)

    universe_input.db = SimpleNamespace(rows=rows)
    runner.main(sys.argv[2])
