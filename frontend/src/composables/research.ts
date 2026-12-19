import { computed, ref, shallowRef, watch } from 'vue'
import { api, number, businessCell, percent, latestRequest } from '../api'
import { reportFormula, reportRedExitMode, reportStrategyExits } from '../al001'
import { today } from './fields'
import type { Session } from './session'
import type { Market } from './market'
import type { Strategies } from './strategies'

export function createResearchDesk(
  { notice, tab, catalogue, health }: Session,
  market: Market,
  models: Strategies
) {
  const { activeStrategy, chosenStrategy, sameClose } = models
  const { tradeChartContext, frequency, adjustment, indicator, chooseStock } = market
  const mode = ref<'report' | 'history' | 'study' | 'help'>('report')
  const runs = ref<any[]>([]),
    report = shallowRef<any>(null),
    compared = ref<string[]>([]),
    comparison = shallowRef<any[]>([])
  const comparisonNote = ref('')
  const fetchComparison = latestRequest(),
    fetchReport = latestRequest(),
    fetchRuns = latestRequest(),
    fetchStudy = latestRequest()
  const runPage = ref(1),
    runTotal = ref(0)
  const modelParameters = ref<Record<string, any>>({})
  const researchList = ref<any[]>([]),
    researchId = ref(''),
    research = ref<any>(null)
  const researchName = ref('分段参数研究'),
    candidateText = ref('')
  const researchIntervals = ref({
    train: { start: '2024-06-01', end: '2024-12-31' },
    validation: { start: '2025-01-01', end: '2025-12-31' },
    out_of_sample: { start: '2026-01-01', end: '2026-10-09' },
  })
  const stageNames: Record<string, string> = { train: '训练', validation: '验证', out_of_sample: '样本外' }
  const researchReady = computed(
    () =>
      research.value?.runs.length === research.value?.candidates.length * 2 &&
      research.value?.runs.every((r: any) => r.status === 'completed')
  )
  const reportSection = ref('trades'),
    reportPage = ref(1)
  const reportCurve = ref('equity'),
    tradeChartCode = ref('')
  const curveNames: Record<string, string> = {
    equity: '日末净值',
    drawdown: '日末回撤',
    intraday_equity: '分钟收盘净值',
    intraday_drawdown: '分钟收盘回撤',
  }
  const reportRows = computed(() => reportResult.value?.[reportSection.value] || [])
  const reportIsMinute = computed(() => ['5', '15', '30', '60'].includes(reportResult.value?.signal_frequency))
  const reportFields: Record<string, string[]> = {
    code_transfers: ['date', 'old_code', 'new_code', 'quantity', 'cost', 'fees', 'lots'],
    trades: ['date', 'code', 'side', 'quantity', 'price', 'fees'],
    orders: ['signal_date', 'execution_date', 'code', 'side', 'quantity', 'filled', 'status', 'reason'],
    cashflows: ['date', 'code', 'type', 'cash', 'receivable', 'bonus'],
    equity: ['date', 'nav', 'cash', 'frozen_cash', 'receivable', 'positions', 'sellable', 'value', 'benchmark'],
    intraday_equity: ['at', 'nav', 'cash', 'frozen_cash', 'receivable', 'positions', 'sellable', 'value'],
    signal_events: ['at', 'period', 'valuation_date'],
  }
  const reportColumns = computed(() => {
    if (reportIsMinute.value && reportSection.value === 'trades')
      return ['signal_at', 'execution_at', 'code', 'side', 'quantity', 'price', 'fees']
    if (reportSection.value === 'orders') {
      const columns = reportIsMinute.value
        ? ['signal_at', 'execution_at', 'code', 'side', 'quantity', 'filled', 'status', 'reason']
        : reportFields.orders
      return reportRows.value.some((row: any) => row.corporate_action_adjustment)
        ? [...columns, 'corporate_action_adjustment']
        : columns
    }
    if (reportSection.value === 'financial_reports')
      return ['dataset', 'code', 'period', 'published', 'updated', 'available_after', 'digest', 'payload']
    if (reportSection.value === 'universe_snapshots')
      return ['day', 'source_batch', 'data_version', 'available_at', 'members', 'digest']
    if (reportSection.value === 'signal_events')
      return [
        ...reportFields.signal_events,
        ...(reportResult.value?.financial_reports ? ['financial_refs'] : []),
        ...(reportResult.value?.universe_snapshots ? ['universe_ref'] : []),
      ]
    return reportFields[reportSection.value] || []
  })
  const reportLabels: Record<string, string> = {
    old_code: '原代码',
    new_code: '新代码',
    cost: '继承成本（元）',
    lots: '原始买入批次',
    day: '来源池日期',
    source_batch: '完整快照批次',
    data_version: '数据版本',
    available_at: '平台就绪时刻',
    members: '成员数',
    universe_ref: '当次历史池批次',
    corporate_action_adjustment: '送转订单调整',
    dataset: '数据族',
    published: '公告日',
    updated: '更新日',
    available_after: '保守可用规则',
    digest: '财报内容摘要',
    payload: '来源财报原值',
    financial_refs: '策略可见财报',
    at: '上海时刻',
    signal_at: '信号时刻',
    execution_at: '执行时刻',
    period: '行情周期末日/时刻',
    valuation_date: '账户与财务截止日',
    date: '日期',
    code: '证券',
    side: '方向',
    quantity: '数量',
    price: '成交价',
    fees: '总费用',
    signal_date: '信号日',
    execution_date: '执行日',
    filled: '成交数量',
    status: '状态',
    reason: '原因',
    type: '事项',
    cash: '现金（元）',
    frozen_cash: '冻结现金（元）',
    sellable: '可卖数量（股/份）',
    receivable: '应收（元）',
    bonus: '送股',
    nav: '净资产（元）',
    positions: '持仓（股/份）',
    value: '策略净值',
    benchmark: '基准净值',
  }
  function reportCell(row: any, field: string) {
    const value = row[field]
    if (field === 'corporate_action_adjustment')
      return value
        ? `${value.original.quantity} → ${value.quantity} 股；目标 ${percent(value.target_weight)}；开盘 ${number(value.opening_price)} 元；含权益净资产 ${number(value.opening_nav)} 元`
        : '—'
    if (field === 'dataset') return catalogue.value.find((item: any) => item.dataset === value)?.label || value
    if (field === 'digest') return value?.slice(0, 16)
    if (field === 'available_after') return value + ' 后首个交易日'
    if (field === 'financial_refs')
      return (
        value
          ?.map((digest: string) => {
            const source = reportResult.value.financial_reports.find((r: any) => r.digest === digest)
            return source
              ? source.code + ' / ' + source.period + '（公告 ' + source.published + '）'
              : digest.slice(0, 16)
          })
          .join('；') || '—'
      )
    if (field === 'fees') return number(value?.total ?? value)
    if (field === 'lots') return value.map((lot: any) => lot.bought + ' · ' + lot.quantity + ' 股').join('，') || '空仓'
    if (field === 'price') return number(value, 4)
    if (['quantity', 'filled', 'bonus', 'members'].includes(field)) return number(value, 0)
    if (['cash', 'frozen_cash', 'receivable', 'nav', 'value', 'benchmark'].includes(field))
      return businessCell(value, field)
    if (field === 'side') return value === 'buy' ? '买入' : '卖出'
    if (field === 'status')
      return (
        (
          {
            filled: '全部成交',
            partial: '部分成交',
            rejected: '拒绝',
            expired: '到期',
            cancelled: '已撤销',
          } as Record<string, string>
        )[value] || value
      )
    return value == null ? '—' : typeof value === 'object' ? JSON.stringify(value) : value
  }
  const form = ref({
    codes: 'sh.600000,sz.000001,sh.600519',
    start: '2024-06-01',
    end: today(),
    benchmark: 'sh.000300',
    capital: 1000000,
    commission_rate: 0.0003,
    minimum_commission: 5,
    transfer_rate: 0.00001,
    slippage: 0.0005,
    participation: 0.05,
    dividend_tax: 0.1,
    risk_free: 0.02,
  })
  watch(
    () => health.value?.market_day,
    (day) => {
      if (day && form.value.end === today()) form.value.end = day
    },
    { once: true }
  )
  const reportResult = computed(() => report.value?.result)
  const reportMetrics = computed(() => reportResult.value?.metrics)
  const reportEtfs = computed(
    () =>
      Object.entries(report.value?.manifest.asset_rules || {}).filter(
        ([, rule]: [string, any]) => rule.kind === 'etf'
      ) as [string, any][]
  )
  const reportEtfActions = computed(() => report.value?.manifest.supplemental_actions || [])
  const reportGrowth = computed(
    () =>
      Object.entries(report.value?.manifest.asset_rules || {}).filter(([, rule]: [string, any]) => rule.board) as [
        string,
        any,
      ][]
  )
  const reportCorrections = computed(() =>
    (reportResult.value?.corporate_actions || []).filter((event: any) => event.verified_revision)
  )
  watch(activeStrategy, () => {
    modelParameters.value = Object.fromEntries(
      Object.entries(chosenStrategy.value?.manifest.parameters || {}).map(([key, value]: [string, any]) => [
        key,
        value.default,
      ])
    )
  })
  async function loadRuns() {
    const requestedPage = runPage.value
    const result = await fetchRuns(`/backtests?paged=true&page=${requestedPage}&size=20`)
    if (result && runPage.value === requestedPage) {
      runs.value = result.data
      runTotal.value = result.total
    }
  }
  function runConfig() {
    if (!chosenStrategy.value?.enabled) throw new Error('请先安装并启用一个策略')
    const { codes, ...config } = form.value
    const pool = [...new Set(codes.split(/[，,\s]+/).filter(Boolean))]
    if (!pool.length) throw new Error('请填写证券池，例如 sh.600000')
    return {
      ...config,
      slippage: sameClose.value ? 0 : config.slippage,
      codes: pool,
      parameters: modelParameters.value,
      strategy_id: chosenStrategy.value.id,
      strategy_version: chosenStrategy.value.version,
      strategy_digest: chosenStrategy.value.digest,
    }
  }
  async function submitRun() {
    const result = await api('/backtests', 'POST', runConfig())
    notice.value = '回测已提交，模型、参数和数据版本已固定。'
    runPage.value = 1
    await loadRuns()
    await showReport(result.job_id)
  }

  async function showReport(id: string, open = true) {
    if (open) {
      if (mode.value !== 'report') window.scrollTo(0, 0)
      mode.value = 'report'
      if (report.value?.id !== id) {
        reportPage.value = 1
        reportCurve.value = 'equity'
        reportSection.value = 'trades'
        tradeChartCode.value = ''
        report.value = null
      }
    }
    const value = await fetchReport('/backtests/' + id)
    if (value) report.value = value
  }
  async function loadStudies() {
    researchList.value = await api('/experiments')
  }
  watch(compared, () => {
    comparison.value = []
  })
  watch(researchId, () => {
    research.value = null
  })
  async function showTradeChart() {
    if (!reportResult.value) return
    const code = tradeChartCode.value || report.value.manifest.config.codes[0]
    const config = report.value.manifest.config
    const run = report.value
    const found = await api('/instruments?' + new URLSearchParams({ q: code, size: '30' }))
    if (tab.value !== 'research' || run !== report.value || mode.value !== 'report') return
    const item = found.data.find((value: any) => value.code === code)
    if (!item) throw new Error('该报告证券尚无本地基本资料')
    tradeChartContext.value = {
      code,
      run: report.value.id,
      version: report.value.manifest.data_version,
      start: config.start,
      end: config.end,
      al001RedExit: reportRedExitMode(report.value.manifest.engine_version),
      al001Formula: reportFormula(report.value.manifest),
      showStrategyExits: reportStrategyExits(report.value.manifest),
      executionTiming: report.value.manifest.execution_timing || 'next_open',
      continuous: !!report.value.manifest.code_mapping_version,
      trades: reportResult.value.trades.filter((trade: any) => (trade.ledger_code || trade.code) === code),
    }
    frequency.value = reportIsMinute.value ? reportResult.value.signal_frequency : 'd'
    adjustment.value = 'raw'
    if (['alei_red_change', 'alei_green_change'].includes(config.strategy_id)) indicator.value = 'al001'
    tab.value = 'market'
    await chooseStock(item)
  }
  async function compareRuns() {
    const selected = compared.value
    const params = new URLSearchParams()
    selected.forEach((id) => params.append('ids', id))
    const value = await fetchComparison('/backtests/compare?' + params)
    if (!value || selected !== compared.value) return
    comparison.value = value
    const dimensions = [
      'data_version',
      'engine_version',
      'engine_source',
      'python_version',
      'dependencies',
      'rules_version',
      'seed',
    ]
    const costFields = [
      'start',
      'end',
      'benchmark',
      'codes',
      'capital',
      'commission_rate',
      'minimum_commission',
      'transfer_rate',
      'slippage',
      'participation',
      'dividend_tax',
      'risk_free',
    ]
    const differs =
      dimensions.some((key) => new Set(comparison.value.map((r) => JSON.stringify(r.manifest[key]))).size > 1) ||
      costFields.some(
        (key) => new Set(comparison.value.map((r) => JSON.stringify(r.manifest.config[key]))).size > 1
      )
    comparisonNote.value = differs
      ? '这些运行的日期、股票池、资金、数据/引擎/规则/环境版本、成本或基准不同；此图仅供并列查看，不能据此判断参数优劣。'
      : '比较使用相同区间、股票池、资金、数据/引擎/规则/环境版本、成本与基准；参数选择仍需独立验证和样本外区间。'
  }
  async function loadResearch() {
    const id = researchId.value
    if (!id) {
      research.value = null
      return
    }
    const result = await fetchStudy('/experiments/' + id)
    if (result && researchId.value === id) research.value = result
  }
  async function createResearch() {
    let candidates
    try {
      candidates = JSON.parse(candidateText.value)
    } catch {
      throw new Error('请填写有效的候选参数 JSON 数组，可先填入当前模型参数。')
    }
    if (!Array.isArray(candidates)) throw new Error('候选参数须为 JSON 数组，每项是一组模型参数')
    const value = await api('/experiments', 'POST', {
      name: researchName.value,
      config: runConfig(),
      intervals: researchIntervals.value,
      candidates,
    })
    researchList.value = await api('/experiments')
    researchId.value = value.experiment_id
    await loadResearch()
    await loadRuns()
    notice.value = '训练与验证任务已提交；数据、模型、引擎、成本及区间已固定，尚未运行样本外区间。'
  }
  async function lockResearch(candidate: number) {
    await api('/experiments/' + researchId.value + '/lock', 'POST', { candidate })
    await loadResearch()
    await loadRuns()
    notice.value = '参数已锁定并提交样本外任务。此研究不再改换参数，失败任务可按原清单重跑。'
  }

  return {
    comparisonNote,
    mode,
    runs,
    runPage,
    runTotal,
    report,
    compared,
    comparison,
    modelParameters,
    researchList,
    researchId,
    research,
    researchName,
    candidateText,
    researchIntervals,
    stageNames,
    researchReady,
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
    form,
    reportResult,
    reportMetrics,
    reportEtfs,
    reportEtfActions,
    reportGrowth,
    reportCorrections,
    loadRuns,
    submitRun,
    showReport,
    showTradeChart,
    compareRuns,
    loadResearch,
    createResearch,
    lockResearch,
    loadStudies,
  }
}

export type Research = ReturnType<typeof createResearchDesk>
