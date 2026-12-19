"""回测清单冻结、持久化与提交。"""
from datetime import datetime
import importlib.metadata
import sys
from uuid import uuid4
from zoneinfo import ZoneInfo

from .engine_fees import ENGINE_VERSION
from .minute_bars import FREQUENCIES as MINUTE_FREQUENCIES
from .asset_rules import rules_for
from .corporate_actions import VERIFIED_REFERENCES
from . import code_changes


def _eng():
    from stockapp import engine
    return engine


def manifest(config):
    eng = _eng()
    if config["start"] < "2023-01-01":
        raise ValueError("首版历史交易规则从 2023 年起，较早区间须扩充规则后开放")
    if config["start"] >= config["end"]:
        raise ValueError("结束日期必须晚于开始日期")
    strategy = eng.db.one("SELECT * FROM strategies WHERE id=%s AND version=%s AND digest=%s AND enabled",
                      (config["strategy_id"], config["strategy_version"], config["strategy_digest"]))
    if not strategy:
        raise ValueError("模型版本不存在或已停用")
    eng.plugins.validate_manifest(strategy["manifest"])
    config = dict(config)
    execution_timing = strategy["manifest"].get("execution_timing", "next_open")
    same_close = execution_timing == "same_close"
    if same_close:
        config["slippage"] = 0
    config["parameters"] = eng.plugins.validate_parameters(strategy["manifest"], config.get("parameters", {}))
    requested = list(dict.fromkeys(config["codes"]))
    codes = list(dict.fromkeys(code_changes.trading_code(c, config["start"]) for c in requested))
    linked = any(c in code_changes.CODES for c in codes)
    uses_pool = "universe" in strategy["manifest"].get("datasets", [])
    if linked or uses_pool:
        code_changes.verify_document()
    if not codes:
        raise ValueError("至少选择一只证券")
    config["codes"] = codes
    minute = strategy["manifest"]["frequency"] in MINUTE_FREQUENCIES
    version = eng.db.latest_version()
    instruments = {r["code"]: r for r in eng.db.payloads("instruments", version=version)}
    asset_rules = {code: rules_for(code, instruments.get(code), config["start"], config["end"]) for code in codes}
    if same_close:
        for rule in asset_rules.values():
            if rule.get("order_policy"):
                rule["order_policy"] = rule["order_policy"].replace("下一开盘", "同日收盘")
    etf = any(rule["kind"] == "etf" for rule in asset_rules.values())
    growth = any(rule.get("board") for rule in asset_rules.values())
    eng.verify_reference_documents(codes)
    dependencies = dict(sorted((distribution.metadata["Name"], distribution.version) for distribution in eng.importlib.metadata.distributions()))
    return {"config": config, "data_version": version, "strategy": strategy,
            "code_mapping_version": code_changes.MAPPING_VERSION,
            "code_changes": [dict(code_changes.CHANGE)] if linked or uses_pool else [],
            "requested_codes": requested,
            "engine_version": ENGINE_VERSION, "dependencies": dependencies,
            "al001_formula": "reconstructed", "execution_timing": execution_timing,
            "python_version": sys.version.split()[0],
            "as_of": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
            "resource_limits": {"memory_bytes": 2*1024**3, "timeout_seconds": 3600},
            "rules_version": "mainboard-2023-v2" + ("+domestic-etf-2026-v1" if etf else "") + ("+growth-2023-2026-v1" if growth else ""),
            "asset_rules": asset_rules, "eng.supplemental_actions": eng.supplemental_actions(codes, version),
            "trading_rule_documents": eng.growth_documents() if growth else [],
            "company_action_references": VERIFIED_REFERENCES, "seed": 0,
            "assumptions": ["现金做多、T+1；主板/创业板百股买入，科创板最低 200 股、增量 1 股；ETF 百份买入、每笔最多 100 万份；不融资、不借券、不模拟一级申赎",
                "使用当日完整K线确认信号、按同日原始收盘价假设成交；固定零滑点，属于研究口径；目标变化才下单，未成交余量当日到期" if same_close else "历史分钟 bar 结束后决策，下一 bar 开盘执行，零时延成交近似；午休/隔夜顺延到下一常规竞价 bar，目标变化才下单、订单只对下一 bar 有效" if minute else "日线收盘后、周线周六 17:30、月线次月 1 日 17:30 产生对应周期信号；目标变化才下单，订单只在下一可用交易日有效",
                "分钟上下文按当前已结束 bar 估值；财务只有日期，公告日后的首个交易日才可用" if minute else "周/月信号以最近已结束日线估值；财务截至该已结束交易日按披露日期过滤，不提前使用下一交易日才可用的公告",
                "按原始收盘价和前收盘参考判断边界；涨停收盘不买、跌停收盘不卖；卖单先于买单，保留T+1、数量、资金和费用约束" if same_close else "开盘只读取开盘价/前收盘参考/已知交易状态；涨停开盘不买、跌停开盘不卖，属于保守近似",
                "成交量上限使用前一交易日成交量；收盘成交后登记分红权益，费用计入当日日末净值" if same_close else "成交量上限使用前一根已完成分钟 bar 的量；价格边界取当天开市已知前收盘基准，不读取执行 bar 的未来高低/收盘/成交量" if minute else "成交量上限使用前一交易日成交量；不使用执行日的未来全天量价",
                "佣金含经手/监管等券商收费；股票另列印花税/过户费与固定股息税，已核验 ETF 二级交易无印花税/过户费、公告现金分红税率为零" if etf else "佣金含用户选择的经手/监管等券商收费，另列卖方印花税和过户费；分红使用用户固定税率假设",
                "财报为按公告/快报更新日期过滤的当前回溯版本，日期次一交易日可用；缺少声明的数据/字段则停止",
                *(["同一证券只保留一个账本，代码生效日继承原持仓、成本、持有期和未执行目标，代码切换不产生交易费用。"] if linked else []),
                *([eng.UNIVERSE_NOTE] if uses_pool else []),
                "分红源记录保留方案阶段；相容条款合并，只有逐字段匹配正式更正公告的已核验事件择更正版一次记账，未知经济条款冲突停止",
                "送转除权日开盘前，跨日待执行目标按已知原始开盘价及含权益的开盘净资产重算数量；数量按各资产规则，零股不得拆分申报；这属于平台目标执行政策，不模拟券商隔夜委托自动调整",
                "已核验的差异化分红区分实收股利与摊薄除息金额，公告来源与条款固定在清单；未知特殊行动继续停止",
                "主板风险警示/上市初期继续拒绝；科创/创业普通及 ST 为 20%，IPO 前五个完整日历交易日无涨跌幅；未知特殊事件停止核验，不从名称推断退市整理",
                ("科创/创业采用限价数量上限约束的收盘成交近似" if same_close else "科创/创业采用限价数量上限约束的开盘成交近似") + "，未模拟价格笼子、保护限价、临停与盘口排队；不称为真实市价申报；未平仓按期末价格估值，不伪造卖出"],
            "sources": ["https://www.baostock.com/mainContent?file=dividInfo.md",
                        "https://fgk.chinatax.gov.cn/zcfgk/c102416/c5211343/content.html",
                        "https://one.sse.com.cn/onething/gptz/",
                        "https://www.sse.com.cn/lawandrules/sselawsrules2025/stocks/exchange/c/c_20260424_10816482.shtml",
                        "https://investor.szse.cn/institute/rules/t20230629_601434.html"]}

def freeze(config):
    eng = _eng()
    frozen = eng.manifest(config)
    source = eng.ROOT / "backend" / "stockapp"
    digest = eng.plugins.digest_directory(source)
    archived = eng.ROOT / "runtime" / "engines" / digest / "stockapp"
    eng.plugins.archive_directory(source, archived, digest)
    frozen["engine_source"] = {"digest": digest, "package": str(archived.parent)}
    return frozen

def persist_run(conn, frozen):
    eng = _eng()
    job_id = uuid4()
    conn.execute("INSERT INTO jobs(id,kind,config) VALUES(%s,'backtest',%s)", (job_id, eng.db.jb(frozen["config"])))
    conn.execute("INSERT INTO backtest_runs(id,manifest) VALUES(%s,%s)", (job_id, eng.db.jb(frozen)))
    return str(job_id)

def submit_backtest(config):
    eng = _eng()
    frozen = eng.freeze(config)
    with eng.db.connect() as conn:
        return eng.persist_run(conn, frozen)

def replay(run_id):
    from .archive_runner import locate

    eng = _eng()
    previous = eng.db.one("SELECT manifest FROM backtest_runs WHERE id=%s", (run_id,))
    if not previous or not previous["manifest"].get("engine_source"):
        raise ValueError("该开发期运行没有完整引擎归档，请重新提交一次回测")
    try:
        frozen = locate(previous["manifest"], eng.ROOT)
    except FileNotFoundError as exc:
        raise ValueError(str(exc)) from exc
    with eng.db.connect() as conn:
        return eng.persist_run(conn, frozen)

