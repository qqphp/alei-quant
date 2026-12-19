<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { number, percent, api } from '../api'
import { frequencyNames, statusNames, changeClass } from '../composables/fields'
import { Activity, ArrowDownToLine, ArrowUpRight, ChevronLeft, ChevronRight, ArrowRight } from '@lucide/vue'
import Chart from '../components/Chart.vue'
import { useEquityOptions } from '../composables/researchCharts'
const desk = useWorkspace()
const equityOptions = useEquityOptions(desk.research)
const { action, busy } = desk.session

const {
  mode,
  runs,
  report,
  reportSection,
  reportPage,
  reportCurve,
  tradeChartCode,
  curveNames,
  reportRows,
  reportIsMinute,
  reportColumns,
  reportLabels,
  reportCell,
  reportResult,
  reportMetrics,
  reportEtfs,
  reportEtfActions,
  reportGrowth,
  reportCorrections,
  loadRuns,
  showReport,
  showTradeChart,
} = desk.research
</script>
<template>
  <section class="panel report">
    <div class="panel-title">
      <h2>回测报告</h2>
      <span v-if="report" class="tag">{{ report.id.slice(0, 8) }}</span>
      <button
        v-if="report?.manifest.engine_source"
        class="button"
        :disabled="busy"
        @click="
          action(async () => {
            const value = await api('/backtests/' + report.id + '/replay', 'POST')
            await loadRuns()
            await showReport(value.job_id)
          })
        "
      >
        按原版本重算
      </button>
      <a v-if="report" class="button" :href="'/api/backtests/' + report.id + '/export'">
        <ArrowDownToLine :size="14" />
        导出运行清单
      </a>
    </div>
    <template v-if="reportMetrics">
      <details class="report-assumptions run-snapshot">
        <summary>
          {{ report.manifest.strategy.manifest.name || report.manifest.config.strategy_id }} ·
          {{ report.manifest.config.start }} → {{ report.manifest.config.end }} · 数据版本
          {{ report.manifest.data_version }} · 查看运行参数
        </summary>
        <p>
          初始资金 {{ number(report.manifest.config.capital) }} 元 · 基准 {{ report.manifest.config.benchmark }} ·
          {{ report.manifest.config.codes.length }} 只证券
        </p>
        <p>{{ report.manifest.config.codes.join('、') }}</p>
        <p>
          模型 {{ report.manifest.strategy.version }} · 参数
          {{ JSON.stringify(report.manifest.config.parameters) }}
        </p>
        <p>
          佣金 {{ percent(report.manifest.config.commission_rate) }} · 最低
          {{ number(report.manifest.config.minimum_commission) }} 元 · 过户费率
          {{ number(report.manifest.config.transfer_rate, 5) }} · 滑点
          {{ percent(report.manifest.config.slippage) }} · 成交参与上限
          {{ percent(report.manifest.config.participation) }}
        </p>
        <p v-if="report.manifest.validation_note">{{ report.manifest.validation_note }}</p>
      </details>
      <div class="metric-strip">
        <div
          v-for="item in [
            { label: '总收益', value: percent(reportMetrics.total_return), color: reportMetrics.total_return },
            { label: '年化收益', value: percent(reportMetrics.annual_return), color: reportMetrics.annual_return },
            {
              label: reportIsMinute ? '最大回撤（分钟收盘）' : '最大回撤',
              value: percent(reportMetrics.max_drawdown),
            },
            { label: reportIsMinute ? 'Sharpe（日末）' : 'Sharpe', value: number(reportMetrics.sharpe) },
            { label: '成交笔数', value: reportMetrics.trade_count },
            { label: '交易费用', value: number(reportMetrics.fees) },
          ]"
          :key="item.label"
        >
          <small>{{ item.label }}</small>
          <strong :class="changeClass('color' in item ? item.color : undefined)">{{ item.value }}</strong>
        </div>
      </div>
      <div v-if="reportMetrics.benchmark_return !== undefined" class="chart-foot">
        <span>
          基准收益 {{ percent(reportMetrics.benchmark_return) }} · 超额收益
          {{ percent(reportMetrics.excess_return) }}
        </span>
        <span>超额为总收益百分点差；价格指数不含分红</span>
      </div>
      <div class="inline-form dataset-form">
        <label>
          报告曲线
          <select v-model="reportCurve" aria-label="报告曲线">
            <option value="equity">日末净值与基准</option>
            <option value="drawdown">日末回撤</option>
            <option v-if="reportIsMinute" value="intraday_equity">分钟收盘净值</option>
            <option v-if="reportIsMinute" value="intraday_drawdown">分钟收盘回撤</option>
          </select>
        </label>
        <label>
          交易图证券
          <select v-model="tradeChartCode" aria-label="交易图证券">
            <option value="">{{ report.manifest.config.codes[0] }}</option>
            <option v-for="code in report.manifest.config.codes.slice(1)" :key="code" :value="code">
              {{ code }}
            </option>
          </select>
        </label>
        <button class="button" :disabled="busy" @click="action(showTradeChart)">在行情页查看买卖点</button>
      </div>
      <p v-if="reportResult.minute_validation?.close_differences?.length" class="form-note">
        ETF 旧收盘规则：分钟末价与官方日收盘价分别保留，分钟曲线与日末估值可能不同；差异明细随报告导出。
      </p>
      <p v-if="reportResult.minute_validation?.range_differences?.length" class="form-note">
        来源分钟极值与日线有差异，详见成交假设；本报告不验证触价或止损成交。
      </p>
      <p v-if="reportResult.equity.length < 20" class="form-note">
        本次仅 {{ reportResult.equity.length }} 个交易日，年化收益和 Sharpe 为短区间外推，不代表长期表现。
      </p>
      <Chart :option="equityOptions" />
      <div class="chart-foot">
        数据版本 {{ reportResult.data_version }} · {{ frequencyNames[reportResult.signal_frequency || 'd'] }}信号 ·
        {{
          report.manifest.execution_timing === 'same_close'
            ? '信号当日收盘价假设成交（零滑点）'
            : reportIsMinute
              ? '下一bar开盘成交'
              : '日线开盘成交'
        }}
        · {{ curveNames[reportCurve] }} · 252 个交易日年化
        <span>基准：{{ report.manifest.config.benchmark }}（价格指数）</span>
      </div>
      <p v-if="reportResult.universe_input_note" class="form-note">{{ reportResult.universe_input_note }}</p>
      <details v-if="reportEtfs.length" class="report-assumptions">
        <summary>ETF 产品规则与公告权益</summary>
        <p v-for="[code, rule] in reportEtfs" :key="code">
          {{ code }} · {{ rule.category }} · {{ rule.tick }} 元报价 · 百份买入 · {{ rule.settlement }} · 单笔最多
          {{ rule.max_order_quantity }} 份；已核验来源截至 {{ rule.coverage.end }}。
        </p>
        <p v-for="event in reportEtfActions" :key="event.sha256">
          {{ event.code }} 每份现金 {{ number(event.dividCashPsBeforeTax) }} 元 · 登记
          {{ event.dividRegistDate }} · 除息 {{ event.dividOperateDate }} · 派息 {{ event.dividPayDate }} · 税率
          0。
          <a :href="event.source" target="_blank" rel="noreferrer">管理人正式公告</a>
          <small>原件 SHA256：{{ event.sha256 }}</small>
        </p>
        <p>
          正式公告补充 BaoStock 缺失的权益。只核对已知公告和来源参考价，未知事件继续停止，不能推断所有 ETF
          历史完整。
        </p>
      </details>
      <details v-if="reportGrowth.length" class="report-assumptions">
        <summary>科创板 / 创业板规则与更正权益</summary>
        <p v-for="[code, rule] in reportGrowth" :key="code">
          {{ code }} · {{ rule.board === 'star' ? '科创板' : '创业板' }} · 买入最低 {{ rule.buy_minimum }} 股、增量
          {{ rule.lot }} 股 · {{ rule.tick }} 元报价 · 普通/ST 涨跌幅 20% · {{ rule.settlement }} ·
          单笔限价数量上限 {{ rule.max_order_quantity }} 股。{{ rule.order_policy }}
        </p>
        <p v-for="event in reportCorrections" :key="event.code + event.dividOperateDate">
          {{ event.code }} {{ event.dividOperateDate }}：保留 {{ event.source_variants }} 条源版本，仅采用
          {{ event.verified_announcement_date }} 更正版，每股税前
          {{ number(event.dividCashPsBeforeTax) }} 元；原版不另派现金。正式来源与原始版本随运行清单导出。
        </p>
        <p>
          IPO 前五日按上市日期及完整交易日历计数；特殊退市与盘口机制未由 OHLC
          重建。规则版本、正式原件摘要、零股及部分成交政策见成交假设。
        </p>
      </details>
      <details class="report-assumptions">
        <summary>查看成交假设与复现信息</summary>
        <p>回撤包含初始资金，分钟最大回撤取分钟收盘，Sharpe 和年化按日末计算。</p>
        <ul>
          <li v-for="text in report.manifest.assumptions" :key="text">{{ text }}</li>
        </ul>
        <p>{{ reportResult.cash_policy }}</p>
        <p v-for="text in [...(reportMetrics.notes || []), ...(reportResult.warnings || [])]" :key="text">
          {{ text }}
        </p>
        <p>
          引擎 {{ report.manifest.engine_version }} · 模型 {{ report.manifest.strategy.version }} · 摘要
          {{ report.manifest.strategy.digest.slice(0, 16) }}
        </p>
      </details>
      <div class="inline-form dataset-form">
        <select v-model="reportSection" aria-label="报告明细" @change="reportPage = 1">
          <option value="trades">成交记录</option>
          <option value="orders">全部订单与未成交原因</option>
          <option v-if="reportResult.code_transfers?.length" value="code_transfers">代码变更与持仓继承</option>
          <option value="cashflows">公司行动现金流</option>
          <option value="equity">每日现金与持仓</option>
          <option v-if="reportIsMinute" value="intraday_equity">分钟现金与持仓</option>
          <option v-if="reportResult.signal_events" value="signal_events">信号时点与估值日期</option>
          <option v-if="reportResult.financial_reports" value="financial_reports">策略可见财报与公告日期</option>
          <option v-if="reportResult.universe_snapshots" value="universe_snapshots">
            策略可见历史池与来源摘要
          </option>
        </select>
        <span class="subtle">{{ reportRows.length }} 条 · 原始细节均包含在导出清单中</span>
      </div>
      <div class="table-scroll trade-table">
        <table>
          <thead>
            <tr>
              <th v-for="field in reportColumns">
                {{
                  reportSection === 'financial_reports' && field === 'period'
                    ? '报告期'
                    : reportSection === 'universe_snapshots' && field === 'digest'
                      ? '来源池内容摘要'
                      : reportLabels[field]
                }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in reportRows.slice((reportPage - 1) * 100, reportPage * 100)" :key="i">
              <td v-for="field in reportColumns">{{ reportCell(row, field) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="pagination">
        <span>{{ reportPage }} / {{ Math.max(1, Math.ceil(reportRows.length / 100)) }}</span>
        <button :disabled="reportPage <= 1" aria-label="明细上一页" @click="reportPage--">
          <ChevronLeft :size="16" />
        </button>
        <button :disabled="reportPage * 100 >= reportRows.length" aria-label="明细下一页" @click="reportPage++">
          <ChevronRight :size="16" />
        </button>
      </div>
    </template>
    <div v-else-if="!report && runs.length" class="recent-runs">
      <h3>最近运行 · 总收益</h3>
      <button v-for="run in runs.slice(0, 6)" :key="run.id" @click="action(() => showReport(run.id))">
        <span>
          {{ run.strategy_name || run.config.strategy_id }}
          <small>{{ run.config.start }} — {{ run.config.end }}</small>
        </span>
        <span class="status" :class="run.status">{{ statusNames[run.status] }}</span>
        <b :class="changeClass(run.metrics?.total_return)">{{ percent(run.metrics?.total_return) }}</b>
        <ArrowUpRight :size="16" />
      </button>
      <button class="text-button" @click="mode = 'history'">
        全部历史与净值对比
        <ArrowRight :size="16" />
      </button>
    </div>
    <div v-else class="empty report-empty">
      <Activity :size="34" />
      <h3>{{ report ? statusNames[report.status] : '从一个明确的交易假设开始' }}</h3>
      <p>{{ report?.error || '选择模型、日期和证券池，运行后查看净值、成交与完整假设。' }}</p>
      <p v-if="report?.manifest.validation_note">{{ report.manifest.validation_note }}</p>
      <p v-if="report" class="mono">{{ report.id }}</p>
    </div>
  </section>
</template>
