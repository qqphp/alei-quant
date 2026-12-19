# BaoStock Python 接口使用说明

2026-12-19 对照 [官网 Python API](https://www.baostock.com/mainContent?file=pythonAPI.md) 更新。可从[本地总文档](pythonAPI.md)查看登录、登出和完整示例，或按下表直接查找接口。左列打开专题文档，中列是项目使用的 `baostock==0.9.4` 函数签名。

## 请求与响应

- 单只证券跨日期查询用 `query_history_k_data_plus`，通过 `fields` 指定列。常用组合见[项目接口目录](../../../backend/stockapp/catalog.py)，另见[指数行情](indexData.md)和[日频估值](valuationDaily.md)。
- 查询某日全市场数据时，三个每日接口都接受 `date`（`YYYY-MM-DD`）。省略时取当前自然日。每日复权因子只列当日发生除权除息的证券。
- [项目采集逻辑](../../../backend/stockapp/provider.py)先检查 `error_code`，再用 `fields` 和 `next()`、`get_row_data()` 读取各页，结束后再次检查错误码。官网示例中的 DataFrame 由查询结果转换而来。失败时结合 `error_msg` 查阅[错误码](baostock_error_codes.md)。
- `error_code == "0"` 也可能没有行，例如当日行情尚未更新或指定季度财报尚未披露。数值列可能是空字符串，转换前需判断缺失值。
- [每日 ETF 日线](DailyUpdates.md#query_daily_history_k_ETF)的官网代码注释包含 `isST`，样表只列到 `pctChg`。解析时以本次结果的 `fields` 为准。

## 查询接口

| 专题 | Python 调用签名 | 总文档 |
| --- | --- | --- |
| [历史 K 线](stockKData.md) | `query_history_k_data_plus(code, fields, start_date=None, end_date=None, frequency='d', adjustflag='3')` | [参数与返回示例](pythonAPI.md#query_history_k_data_plus) |
| [全市场 A 股日线](DailyUpdates.md) | `query_daily_history_k_AStock(date='')` | [参数与返回示例](pythonAPI.md#query_daily_history_k_AStock) |
| [全市场 ETF 日线](DailyUpdates.md) | `query_daily_history_k_ETF(date='')` | [参数与返回示例](pythonAPI.md#query_daily_history_k_ETF) |
| [证券基本资料](stockBasic.md) | `query_stock_basic(code='', code_name='')` | [参数与返回示例](pythonAPI.md#query_stock_basic) |
| [历史证券池](StockBasicInfoAPI.md) | `query_all_stock(day=None)` | [参数与返回示例](pythonAPI.md#query_all_stock) |
| [交易日历](StockBasicInfoAPI.md) | `query_trade_dates(start_date=None, end_date=None)` | [参数与返回示例](pythonAPI.md#query_trade_dates) |
| [行业分类](stockIndustry.md) | `query_stock_industry(code='', date='')` | [参数与返回示例](pythonAPI.md#query_stock_industry) |
| [上证 50 成分](sz50Stock.md) | `query_sz50_stocks(date='')` | [参数与返回示例](pythonAPI.md#query_sz50_stocks) |
| [沪深 300 成分](hs300Stock.md) | `query_hs300_stocks(date='')` | [参数与返回示例](pythonAPI.md#query_hs300_stocks) |
| [中证 500 成分](zz500Stock.md) | `query_zz500_stocks(date='')` | [参数与返回示例](pythonAPI.md#query_zz500_stocks) |
| [历史复权因子](factorInfo.md) | `query_adjust_factor(code, start_date=None, end_date=None)` | [参数与返回示例](pythonAPI.md#query_adjust_factor) |
| [每日复权因子](DailyUpdates.md) | `query_daily_adjust_factor(date=None)` | [参数与返回示例](pythonAPI.md#query_daily_adjust_factor) |
| [分红送转](dividInfo.md) | `query_dividend_data(code, year=None, yearType='report')` | [参数与返回示例](pythonAPI.md#query_dividend_data) |
| [盈利能力](seasonProfit.md) | `query_profit_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_profit_data) |
| [营运能力](seasonOperation.md) | `query_operation_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_operation_data) |
| [成长能力](seasonGrowth.md) | `query_growth_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_growth_data) |
| [偿债能力](seasonBalance.md) | `query_balance_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_balance_data) |
| [现金流](seasonCashFlow.md) | `query_cash_flow_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_cash_flow_data) |
| [杜邦分析](seasonDupont.md) | `query_dupont_data(code, year=None, quarter=None)` | [参数与返回示例](pythonAPI.md#query_dupont_data) |
| [业绩快报](seasonExpress.md) | `query_performance_express_report(code, start_date=None, end_date=None)` | [参数与返回示例](pythonAPI.md#query_performance_express_report) |
| [业绩预告](seasonForecast.md) | `query_forecast_report(code, start_date=None, end_date=None)` | [参数与返回示例](pythonAPI.md#query_forecast_report) |
| [存款利率](depositRate.md) | `query_deposit_rate_data(start_date='', end_date='')` | [参数与返回示例](pythonAPI.md#query_deposit_rate_data) |
| [贷款利率](loanRate.md) | `query_loan_rate_data(start_date='', end_date='')` | [参数与返回示例](pythonAPI.md#query_loan_rate_data) |
| [存款准备金率](reserveRatio.md) | `query_required_reserve_ratio_data(start_date='', end_date='', yearType='0')` | [参数与返回示例](pythonAPI.md#query_required_reserve_ratio_data) |
| [月度货币供应量](supplyData.md) | `query_money_supply_data_month(start_date='', end_date='')` | [参数与返回示例](pythonAPI.md#query_money_supply_data_month) |
| [年度货币供应量](supplyDataYear.md) | `query_money_supply_data_year(start_date='', end_date='')` | [参数与返回示例](pythonAPI.md#query_money_supply_data_year) |

## 来源核验

[来源清单](sources.json) 记录官网各页的请求方式、原始响应字节数和 SHA-256。核验时对下载的原始响应计算摘要。本地 Markdown 适配了换行、行尾空白和下载链接，摘要可能与原始响应不同。
