# 阿雷量化

本地单用户 A 股研究与回测工作台：采集与浏览行情、管理策略包、提交回测并查看报告。面向 Windows 本机部署，不对外提供多租户服务。

## 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Vue 3、TypeScript、Vite、ECharts |
| 后端 | FastAPI、Uvicorn、后台 worker |
| 数据 | PostgreSQL、BaoStock 0.9.4 |
| 运行 | PowerShell 启停脚本、`.venv`、`runtime/` |

## 功能概览

- **数据中心**：按证券 / 区间 / 周期采集；浏览已发布的行情、财务与公司行动。
- **市场行情**：列表筛选、K 线与估值副图；阿雷策略相关 AL001 变形 K 线与轨道展示。
- **回测研究**：选定模型与股票池后提交回测 / 分段参数研究；报告含净值、成交与图表。
- **策略模型**：仅安装与展示白名单内的阿雷红变、阿雷绿变（均为 **3.0.0**）。

## 目录结构

```text
alei-quant/
├── backend/stockapp/     # API、worker、引擎
│   ├── routes/           # 薄路由层
│   ├── services/         # 业务与 SQL 编排
│   ├── engine*.py        # 回测引擎（fees / metrics / lifecycle / core）
│   └── …
├── frontend/src/
│   ├── views/            # Market / Research / Strategies / Data
│   └── composables/      # 工作区状态
├── strategies/           # 仅 alei_red_change、alei_green_change
├── docs/                 # 契约与验证索引（见下文）
├── scripts/
│   ├── start.ps1         # 薄包装 → ops/start.ps1
│   ├── stop.ps1 / backup.ps1
│   └── ops/ verify/ audit/ research/
├── runtime/
│   ├── strategies/       # 已安装策略归档
│   ├── engines/          # 引擎版本归档（报告重算）
│   ├── proofs/           # 验证回执 JSON
│   ├── backups/          # 备份输出目录（可为空）
│   └── processes.json    # 本机进程登记
└── .env                  # 本机密钥与端口（勿提交）
```

## 环境与启动

**前提**：已安装 Python 3、Node.js、本机 PostgreSQL；项目根目录存在 `.env`。

首次安装：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
$env:PYTHONPATH = "$PWD\backend"
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m stockapp.bootstrap
cd frontend
npm ci
npm run build
cd ..
```

日常启动 / 停止（根目录为薄包装，实际逻辑在 `scripts/ops/`）：

```powershell
.\scripts\start.ps1          # 可选 -Build 先构建前端
.\scripts\stop.ps1
.\scripts\backup.ps1         # 输出到 runtime/backups/
```

- 浏览器入口默认：<http://127.0.0.1:8000>（可用 `.env` 中 `STOCK_API_PORT` 覆盖）。
- 启动脚本会迁移数据库、拉起 API 与 worker，并在约 20 秒内等待就绪；进程登记写入 `runtime/processes.json`，日志为 `runtime/api.*.log`、`runtime/worker.*.log`。
- 修改前端后若需更新托管静态资源：先 `.\scripts\stop.ps1`，再 `.\scripts\start.ps1 -Build`。

## 策略说明

当前产品路径**仅保留**两套日线模型（安装与列表均受后端白名单约束）：

| 策略 ID | 名称 | 版本 | 要点 |
|---|---|---|---|
| `alei_red_change` | 阿雷红变策略 | 3.0.0 | AL001 转多红箭头入场；持有后首次粉 K 或绿 K 出场 |
| `alei_green_change` | 阿雷绿变策略 | 3.0.0 | 同上入场；持有后首次绿 K 出场 |

源码目录：`strategies/alei_*`；安装副本：`runtime/strategies/alei_*/3.0.0-<digest>/`。  
成交研究假设为信号当日原始收盘价、固定零滑点；细则见 [AL001 说明](docs/al001.md) 与 [策略契约](docs/strategy-contract.md)。

## 文档索引

| 文档 | 内容 |
|---|---|
| [strategy-contract.md](docs/strategy-contract.md) | 策略包清单、回调输入输出、缺失与成交策略 |
| [al001.md](docs/al001.md) | 阿雷红 / 绿变 3.0 规则与副图口径 |
| [development-plan.md](docs/development-plan.md) | 总体目标与阶段规划 |
| [engine-decision.md](docs/engine-decision.md) | 回测引擎取舍与账本边界 |
| [verification-proofs.md](docs/verification-proofs.md) | `runtime/proofs/` 验证回执索引 |
| `docs/research/` | 字段原文（`field-docs/`）、代码引用的公告原件等 |

## 备注

- 本机单用户研究工具：行情与公司行动来自 BaoStock 等外部源，覆盖与修订以已发布库版本及 `runtime/proofs` 为准，不声称全市场或历史首次发布真值完备。
- `.env` 含数据库账号等秘密，勿提交版本库；`runtime/` 默认已忽略。
