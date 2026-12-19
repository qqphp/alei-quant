# 阿雷量化

在 Windows 上筛选 A 股、回测日线策略。BaoStock 历史行情存入本机 PostgreSQL，不提供实时行情或实盘下单。

<img src="./assets/readme/al001-signals.svg" width="100%" alt="603833 的 AL001 日线样例，2026 年 7 月至 9 月共出现四次转多、三次转空信号。">

**为什么有信号却没买入？** 在 [603833 的回测样例](docs/al001.md) 中，7 月 29 日出现转多红箭头，但当日收盘涨停，买单未成交。打开回测报告的 **全部订单与未成交原因** 就能查到这类记录。

## Windows 启停

首次使用请先完成下方的环境配置。之后在项目根目录双击相应脚本即可。

- **start.bat** 启动 API 和后台任务进程，确认数据库连接正常后自动打开浏览器。
- **stop.bat** 停止本项目登记的服务，保留 PostgreSQL 和本地数据。

默认地址为 <http://127.0.0.1:8000>。关掉网页后服务仍在运行。关闭服务前请等采集或回测完成，以免任务中断。

<details>
<summary><strong>首次安装与配置</strong></summary>

准备 Python 3.12、Node.js 22.12+ 和已启动的 PostgreSQL。在项目根目录打开 PowerShell，依次执行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
npm --prefix frontend ci
```

全新安装时，继续在同一窗口执行以下命令，按提示输入本机 PostgreSQL 管理员 `postgres` 的密码。初始化程序连接 `localhost:5432`，创建应用账号和数据库，并生成 `.env`。已有可用的 `.env` 和数据库时跳过此步。

```powershell
$env:PYTHONPATH = "$PWD\backend"
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m stockapp.bootstrap
```

双击 **start.bat**。缺少前端构建产物时，脚本会先构建网页。看到右上角显示“数据库 / 后台已连接”即可使用。

</details>

## 行情与数据质量

市场概览按上海时间 17:30 已就绪的最近交易日展示，分别核对 A 股、ETF 和四个指数。缺失行情不参与统计，也不会用旧报价填充。点击 **行情日期** 可回看上一交易日，个股 K 线保留自己的日期范围。

在 **数据中心 → 数据质量** 选择区间和资产，点击 **核验区间**。勾选 **只看缺口与待核验** 可按日查看原因。**补采缺口** 只请求缺失数据，**重查证券池** 会重新拉取区间名单，遇到成员减少时保留原快照并列出差异。每个交易日每类最多补采 3 轮，任务支持断点续跑，结束后自动复核。

自动同步开启且工作进程运行时，上海时间 20:30 起检查近 5 个交易日，周五检查近 30 个交易日，每月 1 日核验 2023 年以来的日线并抽查历史证券池。ETF 日线核验从 2023 年开始，分钟线和回测适用范围保持原有规则。回测使用冻结的数据版本。

历史证券池按交易日和来源批次保存完整名单，名称与交易状态通过字典复用。回测按冻结版本读取当日快照。原始修订可通过 `all_source_records` 视图核查。

**代码变更** 目前已核验 [中航电测 → 中航成飞](docs/research/300114-code-change-20250217.pdf)。2025-02-17 起使用 `sz.302132`，此前使用 `sz.300114`。两个代码均可查询连续行情。数据质量将停用标记列为已核验例外，点击例外数量可查看公告。新回测沿用原持仓的买入批次和成本，详见报告中的 **代码变更与持仓继承**。旧回测按原清单和归档引擎复现。

旧库首次升级到数据库版本 10 时，请先停止应用并运行 `.\scripts\backup.ps1`。启动时会自动迁移并核验证券池，数据量大时可能需要几分钟。迁移期间请勿中断。

## 比较红变和绿变

两套策略都在 AL001 出现转多红箭头时发出买入信号。持仓后，**红变**遇到首根粉 K 或绿 K 就发出卖出信号，**绿变**则等到首根绿 K。

1. 在 **数据中心** 保留默认证券代码和日线频率，点击 **提交采集任务**，等待数据发布。
2. 在 **策略模型** 分别填入 [红变](strategies/alei_red_change) 和 [绿变](strategies/alei_green_change) 在本机的完整目录路径，安装并启用两个模型。
3. 在 **回测研究** 用相同的证券池、日期和资金各运行一次。在 **历史与对比** 勾选两份报告，点击 **对比净值**，再查看成交记录。

> 两套策略均用完整日线确认信号，回测假设按当日原始收盘价成交、滑点为零。实盘中无法保证以该价格成交。

<details>
<summary><strong>排查启动问题、更新前端与备份</strong></summary>

- 端口冲突时，修改 `.env` 中的 `STOCK_API_PORT` 后重新启动。启动失败可查看 `runtime/api.err.log` 和 `runtime/worker.err.log`。
- 修改前端后，先关闭服务，在项目根目录执行 `npm --prefix frontend run build`，再双击启动。
- 在 PowerShell 中运行 `.\scripts\backup.ps1` 备份数据。请勿提交 `.env` 或 `runtime/`。

</details>

[AL001 规则](docs/al001.md) · [样例验证数据](docs/research/al001-603833-verification.json) · [策略契约](docs/strategy-contract.md) · [回测引擎](docs/engine-decision.md) · [维护脚本](scripts/README.md)
