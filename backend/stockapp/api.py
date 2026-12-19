"""FastAPI 应用入口：中间件、路由挂载与静态前端。

为兼容现有单测对 stockapp.api 的属性补丁/直接调用，保留少量 re-export。
"""
from datetime import date, datetime
from ipaddress import IPv4Interface, IPv4Network, ip_address
import socket
from zoneinfo import ZoneInfo

import psutil
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import db, universe
from .config import ROOT, settings
from .market import chart
from .routes import sync, universe as universe_routes, system, market, data, jobs, strategies, backtests, screener
from .routes.models import (
    CollectRequest,
    BacktestRequest,
    InstallRequest,
    ResearchInterval,
    ExperimentRequest,
    ResearchChoice,
    SyncRequest,
    UniverseRange,
    HistoryRequest,
    SavedFilterRequest,
)
from .routes.universe import backfill_universe, backfill, universe_coverage, universe_rows, universe_export
from .routes.market import bars, instruments, instrument_detail

app = FastAPI(title="阿雷 · 本地量化", version="0.1.0")
origins = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (5173, settings().api_port)}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(origins),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "X-Stock-Local"],
)


def local_networks(port):
    hosts = {}
    private = [IPv4Network(prefix) for prefix in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
    stats = psutil.net_if_stats()
    for name, addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        for addr in addresses:
            if addr.family != socket.AF_INET or not addr.netmask:
                continue
            interface = IPv4Interface((addr.address, addr.netmask))
            if any(interface.network.subnet_of(block) for block in private):
                host = addr.address if port == 80 else f"{addr.address}:{port}"
                hosts[host] = interface.network
    return hosts


lan_hosts = local_networks(settings().api_port)


@app.middleware("http")
async def local_requests(request: Request, call_next):
    host = request.headers.get("host", "").lower()
    network = lan_hosts.get(host)
    if network is None and host.split(":")[0] not in {"localhost", "127.0.0.1", "testserver"}:
        return JSONResponse({"detail": "无效的服务地址"}, status_code=400)
    client = ip_address(request.client.host) if request.client else None
    if not client or (client not in network if network else not client.is_loopback):
        return JSONResponse({"detail": "仅允许本机或同一局域网访问"}, status_code=403)
    if network and request.scope["path"].rstrip("/") in {"/api/snapshots", "/api/strategies/install"}:
        return JSONResponse({"detail": "数据库快照和模型安装仅允许本机操作"}, status_code=403)
    if request.method in {"POST", "PATCH", "DELETE", "PUT"}:
        allowed = {f"http://{host}"} if network else origins
        if request.headers.get("origin") not in allowed | {None} or request.headers.get("x-stock-local") != "1":
            return JSONResponse({"detail": "请从当前平台页面提交请求"}, status_code=403)
    return await call_next(request)


@app.exception_handler(ValueError)
async def invalid_input(_request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


for module in (sync, universe_routes, system, market, data, jobs, strategies, backtests, screener):
    app.include_router(module.router, prefix="/api")


if (ROOT / "frontend" / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "frontend" / "dist", html=True), name="web")

