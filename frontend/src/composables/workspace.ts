import { computed, onMounted, onBeforeUnmount, nextTick, ref, watch, type InjectionKey } from 'vue'
import type { EChartsOption } from 'echarts'
import { api, number, businessCell, percent, dateTime } from '../api'
import sourceFields from '../data-fields.json'
import { drawdowns, tradeMarkers } from '../report-charts'
import { valuationFields, valuationSeries } from '../valuation'
import { al001Series, al001Tooltip, reportRedExitMode, reportFormula, reportStrategyExits } from '../al001'

export type Tab = 'market' | 'research' | 'strategies' | 'screener' | 'data'

export function createWorkspace() {
const tab = ref<Tab>('market')
const tabs = [{ id: 'market', label: '市场行情' }, { id: 'research', label: '回测研究' }, { id: 'strategies', label: '策略模型' }, { id: 'screener', label: '股票筛选' }, { id: 'data', label: '数据中心' }] as const
const error = ref(''), notice = ref(''), busy = ref(false), health = ref<any>(null), overview = ref<any>({ datasets: [], indices: [], usage: [] })
const instruments = ref<any[]>([]), total = ref(0), page = ref(1), query = ref(''), instrumentType = ref('1'), withBars = ref(true), watchOnly = ref(false)
const sort = ref('code'), direction = ref('asc'), selected = ref<any>(null), detail = ref<any>(null), priceData = ref<any>({ data: [] })
const screening = ref({ pe_min: '', pe_max: '', pb_min: '', pb_max: '', amount_min: '', industry: '', exchange: '', status: '' })
const savedFilters = ref<any[]>([]), selectedFilter = ref(''), filterName = ref('')
const marketAsset = ref('1'), marketRanking = ref('gainers')
const marketSnapshot = computed(()=>overview.value.market_summary)
const marketGroup = computed(()=>marketSnapshot.value?.groups[marketAsset.value])
const marketMovers = computed(()=>marketGroup.value?.[marketRanking.value] || [])
const frequency = ref('d'), adjustment = ref('raw'), detailTab = ref('profile'), indicator = ref('volume')
const valuationField = computed(()=>valuationFields.find(item=>item.field===indicator.value))
const valuationData = computed(()=>valuationField.value?valuationSeries(priceData.value.data,valuationField.value.field):null)
watch([frequency,()=>selected.value?.type],()=>{ if(valuationField.value && (frequency.value!=='d' || selected.value?.type!=='1')) indicator.value='volume' })
const jobs = ref<any[]>([]), focusedJob = ref<any>(null), strategies = ref<any[]>([]), runs = ref<any[]>([]), catalogue = ref<any[]>([])
const runPage = ref(1), runTotal = ref(0)
const jobPage = ref(1), jobTotal = ref(0), activeJobs = ref(0), logPage = ref(1)
const installedPath = ref(''), activeStrategy = ref(''), report = ref<any>(null), compared = ref<string[]>([]), comparison = ref<any[]>([])
const modelParameters = ref<Record<string, any>>({})
const researchList = ref<any[]>([]), researchId = ref(''), research = ref<any>(null)
const researchName = ref('阿雷红变参数研究'), candidateText = ref('')
const researchIntervals = ref({ train:{start:'2024-06-01',end:'2024-12-31'}, validation:{start:'2025-01-01',end:'2025-12-31'}, out_of_sample:{start:'2026-01-01',end:'2026-10-09'} })
const stageNames: Record<string,string> = {train:'训练',validation:'验证',out_of_sample:'样本外'}
const researchReady = computed(()=>research.value?.runs.length===research.value?.candidates.length*2 && research.value?.runs.every((r:any)=>r.status==='completed'))
const financialCategory = ref('profit')
const dataset = ref('profit'), datasetCode = ref('sh.600000'), datasetData = ref<any>({ data: [], total: 0 })
const datasetPage = ref(1), sync = ref<any>({ enabled: true, codes: [], periods: ['w','m'], minutes: [] }), syncCodes = ref('')
const universeDay = ref('2023-01-03'), universeQuery = ref(''), universePage = ref(1)
const universeData = ref<any>({data:[],total:0}), universeCoverage = ref<any>(null)
const universeExportUrl = computed(()=>'/api/universe/export?'+new URLSearchParams({day:universeData.value.day || universeDay.value,version:String(universeData.value.version ?? overview.value.version)}))
const datasetExportUrl = computed(()=>'/api/datasets/'+dataset.value+'/export?'+new URLSearchParams({code:datasetCode.value,version:String(datasetData.value.version ?? overview.value.version)}))
const reportSection = ref('trades'), reportPage = ref(1), reportPanel = ref<HTMLElement|null>(null)
const reportCurve = ref('equity'), tradeChartCode = ref('')
const curveNames: Record<string,string> = {equity:'日末净值',drawdown:'日末回撤',intraday_equity:'分钟收盘净值',intraday_drawdown:'分钟收盘回撤'}
const tradeChartContext = ref<any>(null)
const tradeChartPoints = computed(()=>tradeMarkers(priceData.value.data, tradeChartContext.value?.trades || [], frequency.value))
const reportRows = computed(()=>reportResult.value?.[reportSection.value] || [])
const frequencyNames: Record<string,string> = {d:'日线',w:'周线',m:'月线','5':'5分钟','15':'15分钟','30':'30分钟','60':'60分钟'}
const reportIsMinute = computed(()=>['5','15','30','60'].includes(reportResult.value?.signal_frequency))
const reportFields: Record<string,string[]> = { trades: ['date','code','side','quantity','price','fees'], orders: ['signal_date','execution_date','code','side','quantity','filled','status','reason'], cashflows: ['date','code','type','cash','receivable','bonus'], equity: ['date','nav','cash','frozen_cash','receivable','positions','sellable','value','benchmark'], intraday_equity: ['at','nav','cash','frozen_cash','receivable','positions','sellable','value'], signal_events: ['at','period','valuation_date'] }
const reportColumns = computed(()=> {
  if(reportIsMinute.value && reportSection.value==='trades') return ['signal_at','execution_at','code','side','quantity','price','fees']
  if(reportSection.value==='orders') {
    const columns = reportIsMinute.value?['signal_at','execution_at','code','side','quantity','filled','status','reason']:reportFields.orders
    return reportRows.value.some((row:any)=>row.corporate_action_adjustment)?[...columns,'corporate_action_adjustment']:columns
  }
  if(reportSection.value==='financial_reports') return ['dataset','code','period','published','updated','available_after','digest','payload']
  if(reportSection.value==='universe_snapshots') return ['day','source_batch','data_version','available_at','members','digest']
  if(reportSection.value==='signal_events') return [...reportFields.signal_events,...(reportResult.value?.financial_reports?['financial_refs']:[]),...(reportResult.value?.universe_snapshots?['universe_ref']:[])]
  return reportFields[reportSection.value] || []
})
const reportLabels: Record<string,string> = { day:'来源池日期',source_batch:'完整快照批次',data_version:'数据版本',available_at:'平台就绪时刻',members:'源成员数',universe_ref:'当次历史池批次', corporate_action_adjustment:'送转订单调整',dataset:'数据族',published:'公告日',updated:'更新日',available_after:'保守可用规则',digest:'财报内容摘要',payload:'来源财报原值',financial_refs:'策略可见财报',at:'上海时刻',signal_at:'信号时刻',execution_at:'执行时刻',period:'行情周期末日/时刻',valuation_date:'账户与财务截止日',date:'日期',code:'证券',side:'方向',quantity:'数量',price:'成交价',fees:'总费用',signal_date:'信号日',execution_date:'执行日',filled:'成交数量',status:'状态',reason:'原因',type:'事项',cash:'现金（元）',frozen_cash:'冻结现金（元）',sellable:'可卖数量（股/份）',receivable:'应收（元）',bonus:'送股',nav:'净资产（元）',positions:'持仓（股/份）',value:'策略净值',benchmark:'基准净值' }
function reportCell(row:any, field:string) {
  const value = row[field]
  if(field==='corporate_action_adjustment') return value?`${value.original.quantity} → ${value.quantity} 股；目标 ${percent(value.target_weight)}；开盘 ${number(value.opening_price)} 元；含权益净资产 ${number(value.opening_nav)} 元`:'—'
  if(field==='dataset') return catalogue.value.find((item:any)=>item.dataset===value)?.label || value
  if(field==='digest') return value?.slice(0,16)
  if(field==='available_after') return value+' 后首个交易日'
  if(field==='financial_refs') return value?.map((digest:string)=> {
    const source = reportResult.value.financial_reports.find((r:any)=>r.digest===digest)
    return source?source.code+' / '+source.period+'（公告 '+source.published+'）':digest.slice(0,16)
  }).join('；') || '—'
  if (field==='fees') return number(value?.total)
  if (field==='price') return number(value,4)
  if (['quantity','filled','bonus','members'].includes(field)) return number(value,0)
  if (['cash','frozen_cash','receivable','nav','value','benchmark'].includes(field)) return businessCell(value,field)
  if (field==='side') return value==='buy'?'买入':'卖出'
  if (field==='status') return ({filled:'全部成交',partial:'部分成交',rejected:'拒绝',expired:'到期',cancelled:'已撤销'} as Record<string,string>)[value] || value
  return value == null ? '—' : typeof value==='object' ? JSON.stringify(value) : value
}
const method = ref('query_profit_data'), argumentsText = ref('{\n  "code": "sh.600000",\n  "year": "2025",\n  "quarter": 1\n}')
const collect = ref({ codes: 'sh.600000,sz.000001,sh.600519,sh.000300', start: '2023-01-01', end: new Date().toLocaleDateString('sv-SE'), frequency: 'd' })
const form = ref({ codes: 'sh.600000,sz.000001,sh.600519', start: '2024-06-01', end: new Date().toLocaleDateString('sv-SE'), benchmark: 'sh.000300', capital: 1000000, fast: 10, slow: 30, exposure: 0.95, commission_rate: 0.0003, minimum_commission: 5, transfer_rate: 0.00001, slippage: 0.0005, participation: 0.05, dividend_tax: 0.1, risk_free: 0.02 })
let polling: ReturnType<typeof setInterval> | undefined
const stockTypes: Record<string, string> = { '1': '股票', '2': '指数', '3': '其他', '4': '可转债', '5': 'ETF' }
const statusNames: Record<string, string> = { waiting: '等待额度 / 续跑', queued: '排队中', running: '运行中', completed: '已完成', failed: '失败', cancelled: '已取消', interrupted: '已中断' }
const labels: Record<string, string> = { date: '日期', code: '证券代码', pubDate: '公告日期', statDate: '报告期', updateDate: '更新日期', roeAvg: '净资产收益率', npMargin: '净利率', gpMargin: '毛利率', netProfit: '净利润', epsTTM: '每股收益 TTM', MBRevenue: '主营业务收入', peTTM: '市盈率 TTM', pbMRQ: '市净率', performanceExpPubDate: '快报公告日', performanceExpUpdateDate: '快报更新日', dividPlanAnnounceDate: '方案公告日', dividPlanDate: '实施公告日', dividOperateDate: '除权日', dividPayDate: '派息日', dividRegistDate: '登记日', dividCashPsBeforeTax: '每股税前股利', dividStocksPs: '每股送股', dividReserveToStockPs: '每股转增', dividStockMarketDate: '红股上市日' }
const changeClass = (value: unknown) => Number(value) > 0 ? 'up' : Number(value) < 0 ? 'down' : ''
const chosenStrategy = computed(() => strategies.value.find(s => s.digest === activeStrategy.value))
const sameClose = computed(() => chosenStrategy.value?.manifest.execution_timing === 'same_close')
const quotes = computed(() => selected.value?.quote || {})
const selectedFinancial = computed(() => detail.value?.financial?.[financialCategory.value] || [])
const reportResult = computed(() => report.value?.result)
const reportMetrics = computed(() => reportResult.value?.metrics)
const reportEtfs = computed(()=>Object.entries(report.value?.manifest.asset_rules || {}).filter(([,rule]:[string,any])=>rule.kind==='etf') as [string,any][])
const reportEtfActions = computed(()=>report.value?.manifest.supplemental_actions || [])
const reportGrowth = computed(()=>Object.entries(report.value?.manifest.asset_rules || {}).filter(([,rule]:[string,any])=>rule.board) as [string,any][])
const reportCorrections = computed(()=>(reportResult.value?.corporate_actions || []).filter((event:any)=>event.verified_revision))
const availableCount = computed(() => overview.value.datasets.find((d: any) => d.dataset === 'bars:d')?.revisions || 0)
const selectedEndpoint = computed(() => catalogue.value.find(e => e.method === method.value))
watch(activeStrategy, () => { modelParameters.value = Object.fromEntries(Object.entries(chosenStrategy.value?.manifest.parameters || {}).map(([key, value]: [string, any]) => [key, value.default])) })
const financeNames: Record<string, string> = { profit: '盈利能力', operation: '营运能力', growth: '成长能力', balance: '偿债能力', cash_flow: '现金流', dupont: '杜邦分析', express: '业绩快报', forecast: '业绩预告' }

async function action(work: () => Promise<void>, message = '') {
  error.value = ''; busy.value = true
  try { await work(); if (message) notice.value = message } catch (e) { error.value = e instanceof Error ? e.message : String(e) }
  finally { busy.value = false }
}
async function loadStocks() {
  const values = new URLSearchParams({ q: query.value, type: instrumentType.value, page: String(page.value), size: '30', sort: sort.value, direction: direction.value, with_bars: String(withBars.value), watch_only: String(watchOnly.value) })
  Object.entries(screening.value).forEach(([key, value]) => { if (value !== '') values.set(key, String(value)) })
  const result = await api('/instruments?' + values)
  instruments.value = result.data; total.value = result.total
  if (!selected.value && result.data.length) await chooseStock(result.data[0])
  else if (selected.value) {
    const updated = result.data.find((item: any) => item.code === selected.value.code)
    if (updated) await chooseStock(updated)
  }
}
async function saveFilter() {
  const config = { q: query.value, type: instrumentType.value, sort: sort.value, direction: direction.value, with_bars: withBars.value, watch_only: watchOnly.value,
    ...Object.fromEntries(Object.entries(screening.value).filter(([,v])=>v!=='').map(([k,v])=>[k,['industry','exchange','status'].includes(k)?v:Number(v)])) }
  const value = await api('/filters', 'POST', { name: filterName.value, config })
  savedFilters.value = await api('/filters'); selectedFilter.value = value.id; notice.value = '筛选条件已保存。'
}
async function applyFilter() {
  const config = savedFilters.value.find(item=>item.id===selectedFilter.value)?.config
  if (!config) return
  query.value=config.q; instrumentType.value=config.type; sort.value=config.sort; direction.value=config.direction
  withBars.value=config.with_bars; watchOnly.value=config.watch_only
  Object.keys(screening.value).forEach(key=>{ (screening.value as any)[key]=config[key] ?? '' })
  page.value=1; await loadStocks()
}
async function chooseStock(item: any) {
  if(tradeChartContext.value && tradeChartContext.value.code!==item.code) tradeChartContext.value=null
  if (selected.value?.code !== item.code) { detail.value = null; priceData.value = { data: [] } }
  selected.value = item
  await Promise.all([loadChart(), api('/instruments/' + item.code).then(value => { if (selected.value?.code === item.code) detail.value = value })])
}
async function loadChart() {
  if (!selected.value) return
  const code=selected.value.code
  const context=tradeChartContext.value
  const params=new URLSearchParams({ start:context?.start || collect.value.start, end:context?.end || collect.value.end, frequency:frequency.value, adjustment:adjustment.value })
  if(context) { params.set('version',String(context.version)); params.set('al001_red_exit',context.al001RedExit); params.set('al001_formula',context.al001Formula) }
  const values=await api('/bars/'+code+'?'+params)
  if(selected.value?.code===code) priceData.value=values
}
async function loadRuns() {
  const requestedPage=runPage.value
  const result = await api(`/backtests?paged=true&page=${requestedPage}&size=20`)
  if(runPage.value===requestedPage) { runs.value=result.data; runTotal.value=result.total }
}
async function loadJobs() {
  const requestedPage=jobPage.value
  const result=await api(`/jobs?paged=true&page=${requestedPage}&size=20`)
  if(jobPage.value===requestedPage) { jobs.value=result.data; jobTotal.value=result.total; activeJobs.value=result.active_count }
}
async function refresh() {
  const values = await Promise.all([api('/health'), api('/overview'), loadJobs(), api('/strategies'), loadRuns(), api('/catalog'), api('/filters')])
  ;[health.value, overview.value, , strategies.value, , catalogue.value, savedFilters.value] = values
    strategies.value = strategies.value.filter((s: any) => ['alei_red_change','alei_green_change'].includes(s.id))
  if (!strategies.value.some(s=>s.digest===activeStrategy.value && s.enabled)) activeStrategy.value = (strategies.value.find(s=>s.enabled && s.id==='alei_red_change') || strategies.value.find(s=>s.enabled && s.id==='alei_green_change') || strategies.value.find(s=>s.enabled))?.digest || ''
}
async function toggleWatch(item: any) {
  await api('/watchlist/' + item.code, item.watched ? 'DELETE' : 'POST')
  item.watched = !item.watched
}
function orderBy(field: string) {
  direction.value = sort.value === field && direction.value === 'asc' ? 'desc' : 'asc'
  sort.value = field; page.value = 1; void action(loadStocks)
}
async function submitCollection() {
  const result = await api('/collect', 'POST', { ...collect.value, codes: collect.value.codes.split(/[，,\s]+/).filter(Boolean) })
  notice.value = '采集任务已入队，页面查询继续使用已发布数据。'; tab.value = 'data'
  await refresh(); await focusJob(result.job_id)
}
async function submitOperation() {
  const result = await api('/collect', 'POST', { operations: [{ method: method.value, arguments: JSON.parse(argumentsText.value) }] })
  await refresh(); await focusJob(result.job_id); notice.value = '接口采集任务已入队。'
}
async function focusJob(id: string) {
  if(focusedJob.value?.id!==id) { logPage.value=1; focusedJob.value={id,logs:[],logs_total:0} }
  const requestedPage=logPage.value
  const result=await api(`/jobs/${id}?log_page=${requestedPage}&log_size=100`)
  if(focusedJob.value?.id===id && logPage.value===requestedPage) focusedJob.value=result
}
function runConfig() {
  if (!chosenStrategy.value) throw new Error('请先安装并启用一个策略')
  const { fast, slow, exposure, codes, ...config } = form.value
  return { ...config, slippage: sameClose.value ? 0 : config.slippage, codes: codes.split(/[，,\s]+/).filter(Boolean), parameters: modelParameters.value, strategy_id: chosenStrategy.value.id, strategy_version: chosenStrategy.value.version, strategy_digest: chosenStrategy.value.digest }
}
async function submitRun() {
  const result = await api('/backtests', 'POST', runConfig())
  notice.value = '回测已提交，模型、参数和数据版本已固定。'
  runPage.value=1; await refresh(); await showReport(result.job_id)
}
async function showReport(id: string, scroll = true) {
  if(report.value?.id!==id) { reportPage.value=1; reportCurve.value='equity'; reportSection.value='trades'; tradeChartCode.value='' }
  report.value = await api('/backtests/' + id); tab.value = 'research'
  if(scroll) { await nextTick(); reportPanel.value?.scrollIntoView({behavior:'smooth',block:'start'}) }
}
async function showMarketMover(item: any) {
  const result = await api('/instruments?'+new URLSearchParams({q:item.code,size:'30'}))
  const stock = result.data.find((row:any)=>row.code===item.code)
  if (!stock) throw new Error('该证券档案暂不可读。')
  tradeChartContext.value=null
  await chooseStock(stock)
}
async function showTradeChart() {
  if(!reportResult.value) return
  const code=tradeChartCode.value || report.value.manifest.config.codes[0]
  const config=report.value.manifest.config
  const found=await api('/instruments?'+new URLSearchParams({q:code,size:'30'}))
  const item=found.data.find((value:any)=>value.code===code)
  if(!item) throw new Error('该报告证券尚无本地基本资料')
  tradeChartContext.value={code,run:report.value.id,version:report.value.manifest.data_version,start:config.start,end:config.end,al001RedExit:reportRedExitMode(report.value.manifest.engine_version),al001Formula:reportFormula(report.value.manifest),showStrategyExits:reportStrategyExits(report.value.manifest),executionTiming:report.value.manifest.execution_timing || 'next_open',trades:reportResult.value.trades.filter((trade:any)=>trade.code===code)}
  frequency.value=reportIsMinute.value?reportResult.value.signal_frequency:'d'; adjustment.value='raw'
  if(['alei_red_change','alei_green_change'].includes(config.strategy_id)) indicator.value='al001'
  await chooseStock(item); tab.value='market'
}
async function compareRuns() {
  comparison.value = await Promise.all(compared.value.map(id => api('/backtests/' + id)))
  const dimensions = ['data_version','engine_version','engine_source','python_version','dependencies','rules_version','seed']
  const costFields = ['start','end','benchmark','codes','capital','commission_rate','minimum_commission','transfer_rate','slippage','participation','dividend_tax','risk_free']
  const differs = dimensions.some(key=>new Set(comparison.value.map(r=>JSON.stringify(r.manifest[key]))).size>1) || costFields.some(key=>new Set(comparison.value.map(r=>JSON.stringify(r.manifest.config[key]))).size>1)
  notice.value = differs ? '这些运行的日期、股票池、资金、数据/引擎/规则/环境版本、成本或基准不同；此图仅供并列查看，不能据此判断参数优劣。' : '比较使用相同区间、股票池、资金、数据/引擎/规则/环境版本、成本与基准；参数选择仍需独立验证和样本外区间。'
}
async function loadResearch() { research.value = researchId.value ? await api('/experiments/'+researchId.value) : null }
async function createResearch() {
  const candidates = JSON.parse(candidateText.value)
  if (!Array.isArray(candidates)) throw new Error('候选参数须为 JSON 数组，每项是一组模型参数')
  const value = await api('/experiments','POST',{name:researchName.value,config:runConfig(),intervals:researchIntervals.value,candidates})
  researchList.value=await api('/experiments'); researchId.value=value.experiment_id; await loadResearch(); await refresh()
  notice.value='训练与验证任务已提交；数据、模型、引擎、成本及区间已固定，尚未运行样本外区间。'
}
async function lockResearch(candidate:number) {
  await api('/experiments/'+researchId.value+'/lock','POST',{candidate}); await loadResearch(); await refresh()
  notice.value='参数已锁定并提交样本外任务。此研究不再改换参数，失败任务可按原清单重跑。'
}
async function installStrategy() { await api('/strategies/install', 'POST', { path: installedPath.value }); await refresh() }
async function toggleStrategy(strategy: any) {
  await api(`/strategies/${strategy.id}/${strategy.version}/${strategy.digest}?enabled=${!strategy.enabled}`, 'PATCH'); await refresh()
}
function resetDataset() { datasetPage.value=1; datasetData.value={data:[],total:0} }
async function loadDataset() {
  const currentDataset=dataset.value, currentCode=datasetCode.value, currentPage=datasetPage.value
  const values = new URLSearchParams({ code: currentCode, size:'100', page:String(currentPage) })
  if(currentPage>1 && datasetData.value.version!==undefined) values.set('version',String(datasetData.value.version))
  const result = await api('/datasets/' + currentDataset + '?' + values)
  if(dataset.value===currentDataset && datasetCode.value===currentCode && datasetPage.value===currentPage) datasetData.value=result
}
async function loadUniverse() {
  const values = new URLSearchParams({day:universeDay.value,q:universeQuery.value,page:String(universePage.value),size:'100'})
  if(universePage.value>1 && universeData.value.version!==undefined) values.set('version',String(universeData.value.version))
  universeData.value={data:[],total:0,...await api('/universe?'+values)}
}
async function checkUniverseCoverage() {
  universeCoverage.value=await api('/universe/coverage?'+new URLSearchParams({start:collect.value.start,end:collect.value.end}))
}
async function fillUniverse() {
  const value=await api('/universe/backfill','POST',{start:collect.value.start,end:collect.value.end})
  notice.value=value.job_id?'已入队 '+value.days+' 个交易日证券池回填；'+value.note:value.note
  await refresh(); if(value.job_id) await focusJob(value.job_id)
}
async function saveSync() {
  await api('/sync','POST',{ ...sync.value, codes: syncCodes.value.split(/[，,\s]+/).filter(Boolean) }); notice.value='本机定时同步设置已保存，工作进程每分钟检查。'
}
function fieldLabel(field: string, etfAnnouncement = false) {
  if(etfAnnouncement) {
    const announcementLabels: Record<string,string> = { sha256:'原件 SHA256',source:'公告来源',document:'本地原件',tax_rate:'分红税率',source_type:'来源类型',announcement_date:'公告日期',dividCashPsBeforeTax:'每份现金（元）',dividStocksPs:'每份送份',dividReserveToStockPs:'每份转增' }
    if(announcementLabels[field]) return announcementLabels[field]
  }
  const item=(sourceFields as Record<string,{label:string,unit:string}>)[field]
  return item ? item.label+(item.unit?'（'+item.unit+'）':'') : labels[field] || field
}
function fieldDescription(field: string) {
  return (sourceFields as Record<string,{description:string}>)[field]?.description || '来源未提供该字段说明，保留原值。'
}
function fieldUnit(field: string) {
  if(field==='code') return '完整证券代码'
  if(field==='statYear') return '年'
  if(field==='statMonth') return '月'
  if(field.endsWith('Date') || field==='date' || field==='calendar_date') return 'YYYY-MM-DD'
  if(['code_name','industry','industryClassification','profitForcastAbstract','dividCashStock'].includes(field)) return '来源文本'
  if(['status','type','tradeStatus','tradestatus','isST','is_trading_day','adjustflag','profitForcastType'].includes(field)) return '编码原值（见含义）'
  return (sourceFields as Record<string,{unit:string}>)[field]?.unit || '文档未注明单位；原值未换算'
}
function sourceCell(value:unknown) { return value===null || value===undefined || value==='' ? '—' : value }
function rowFields(data: any[]) { return data.length ? Object.keys(data[0]) : [] }

const candleOptions = computed<EChartsOption>(() => {
  const bars = priceData.value.data
  const isAl001 = indicator.value === 'al001'
  const dates = bars.map((b: any) => b.time ? b.date+' '+b.time.slice(8,10)+':'+b.time.slice(10,12) : b.date)
  const priceDigits = selected.value?.type === '5' ? 3 : 2
  const priceTooltip = { valueFormatter: (value: unknown) => Array.isArray(value) ? value.map(item => number(item, priceDigits)).join(' ') : number(value, priceDigits) }
  return {
    animation: false, color: ['#c3963e', '#537baa', '#735b9a'], backgroundColor: 'transparent',
    tooltip: { trigger: 'axis', valueFormatter: (value:unknown)=>number(value), axisPointer: { type: 'cross' }, ...(isAl001?{formatter:(params:any)=>{ const index=(Array.isArray(params)?params[0]:params)?.dataIndex; return bars[index]?al001Tooltip(bars[index],dates[index],priceDigits,tradeChartContext.value?.showStrategyExits):'' }}:{}) },
    axisPointer: { link: [{ xAxisIndex: [0, 1] }] },
    legend: { ...(isAl001?{type:'scroll' as const}:{}), data: ['K线', 'MA10', 'MA30', ...(isAl001?['AL001','UP','DOWN','UP1','DOWN1']:valuationField.value?[valuationField.value.label]:indicator.value==='macd'?['DIF','DEA']:[])], top: 4, right: 16, textStyle: { color: '#74818b' } },
    grid: [{ top: 38, left: 56, right: 22, height: isAl001?'43%':'54%' }, { top: isAl001?'60%':'71%', left: 56, right: 22, height: isAl001?'30%':'13%', ...(isAl001?{show:true,borderWidth:0,backgroundColor:{type:'linear' as const,x:0,y:0,x2:0,y2:1,colorStops:[{offset:0,color:'#4b0000'},{offset:1,color:'#0f0000'}]}}:{}) }],
    xAxis: [{ type: 'category', data: dates, boundaryGap: true, axisLine: { lineStyle: { color: '#dae2e6' } }, axisLabel: { color: '#87929b', hideOverlap: true } }, { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false } }],
    yAxis: [{ scale: true, splitLine: { lineStyle: { color: '#edf1f3' } }, axisLabel: { color: '#87929b' } }, { gridIndex: 1, scale: true, splitNumber: isAl001?3:2, axisLabel: { formatter: (v: number) => isAl001?number(v,priceDigits):valuationField.value || indicator.value==='macd'?v.toFixed(2):(v/10000).toFixed(0) + '万', color: '#87929b' }, splitLine: { show: false } }],
    dataZoom: [{ type: 'inside', xAxisIndex: [0, 1], start: tradeChartContext.value?0:65, end: 100 }, { type: 'slider', xAxisIndex: [0, 1], bottom: 4, height: 17, borderColor: 'transparent', fillerColor: '#0c887f20', handleStyle: { color: '#0c887f' } }],
    series: [
      { name: 'K线', type: 'candlestick', data: bars.map((b: any) => [b.open, b.close, b.low, b.high]), tooltip: priceTooltip, itemStyle: { color: '#d45d5d', color0: '#309d87', borderColor: '#d45d5d', borderColor0: '#309d87' }, markPoint: { data:tradeChartPoints.value.points, tooltip:{formatter:(params:any)=>`${params.data.name} · ${params.data.execution}<br/>原始成交价 ${number(params.data.value,4)} 元 · 数量 ${params.data.quantity}`} } },
      ...[10, 30].map((n, i) => ({ name: 'MA' + n, type: 'line' as const, data: bars.map((b: any) => b['ma' + n]), tooltip: priceTooltip, showSymbol: false, lineStyle: { width: 1.3, color: ['#c3963e', '#537baa'][i] } })),
      ...(isAl001?al001Series(bars,dates,priceDigits,tradeChartContext.value?.showStrategyExits):valuationField.value?[{name:valuationField.value.label,type:'line' as const,xAxisIndex:1,yAxisIndex:1,showSymbol:false,connectNulls:false,data:valuationData.value!.values,lineStyle:{color:'#735b9a',width:1.5}}]:[{ name: indicator.value==='macd'?'MACD':'成交量', type: 'bar' as const, xAxisIndex: 1, yAxisIndex: 1, tooltip:{valueFormatter:(value:unknown)=>number(value,indicator.value==='macd'?2:0)}, data: bars.map((b: any) => ({ value: indicator.value==='macd'?b.macd:b.volume, itemStyle: { color: (indicator.value==='macd'?b.macd>=0:b.close>=b.open) ? '#d45d5d99' : '#309d8799' } })) }]),
      ...(indicator.value==='macd'?['dif','dea'].map((field)=>({name:field.toUpperCase(),type:'line' as const,xAxisIndex:1,yAxisIndex:1,showSymbol:false,data:bars.map((b:any)=>b[field])})):[]),
    ],
  }
})
const equityOptions = computed<EChartsOption>(() => {
  const intraday = reportIsMinute.value && ['intraday_equity','intraday_drawdown'].includes(reportCurve.value)
  const values = reportResult.value?.[intraday?'intraday_equity':'equity'] || []
  if(['drawdown','intraday_drawdown'].includes(reportCurve.value)) return {animation:false,tooltip:{trigger:'axis',valueFormatter:(value:unknown)=>percent(value)},legend:{top:10,right:20,data:[intraday?'分钟收盘回撤':'日末回撤']},grid:{left:55,right:25,top:48,bottom:36},xAxis:{type:'category',data:values.map((point:any)=>intraday?point.at:point.date),axisLabel:{hideOverlap:true,color:'#84919a'}},yAxis:{max:0,axisLabel:{formatter:(value:number)=>percent(value)},splitLine:{lineStyle:{color:'#edf1f3'}}},series:[{name:intraday?'分钟收盘回撤':'日末回撤',type:'line',data:drawdowns(values),showSymbol:false,lineStyle:{color:'#d45d5d',width:2},areaStyle:{color:'#d45d5d18'}}]}
  return { animation: false, tooltip: { trigger: 'axis', valueFormatter:(value:unknown)=>number(value) }, legend: { top: 10, right: 20, data: intraday?['策略净值']:['策略净值', '基准（价格指数）'] }, grid: { left: 55, right: 25, top: 48, bottom: 36 }, xAxis: { type: 'category', data: values.map((e: any) => intraday?e.at:e.date), axisLabel: { hideOverlap: true, color: '#84919a' } }, yAxis: { scale: true, splitLine: { lineStyle: { color: '#edf1f3' } } }, series: [{ name: '策略净值', type: 'line', data: values.map((e: any) => e.value), showSymbol: false, lineStyle: { color: '#0d8a80', width: 2 }, areaStyle: { color: '#0d8a8010' } }, ...(intraday?[]:[{ name: '基准（价格指数）', type: 'line' as const, data: values.map((e: any) => e.benchmark), showSymbol: false, lineStyle: { color: '#97a7b5', type: 'dashed' as const } }])] }
})
const comparisonOptions = computed<EChartsOption>(() => {
  const dates: string[] = [...new Set<string>(comparison.value.flatMap(r => r.result?.equity.map((e: any) => e.date) || []))].sort()
  return { tooltip: { trigger: 'axis', valueFormatter:(value:unknown)=>number(value) }, legend: { top: 10, type: 'scroll' }, grid: { left: 55, right: 25, top: 48, bottom: 36 }, xAxis: { type: 'category', data: dates }, yAxis: { scale: true }, series: comparison.value.filter(r => r.result).map(r => {
    const byDate = new Map(r.result.equity.map((e: any) => [e.date,e.value])); return { name: r.id.slice(0, 8), type: 'line', showSymbol: false, connectNulls: false, data: dates.map(day=>byDate.get(day) ?? null) as (number|null)[] }
  }) }
})

onMounted(() => {
  void action(async () => { await refresh(); researchList.value=await api('/experiments'); sync.value=await api('/sync'); syncCodes.value=sync.value.codes.join(','); await loadStocks() })
  polling = setInterval(async () => {
    try { await refresh(); if (research.value) await loadResearch(); if (focusedJob.value) await focusJob(focusedJob.value.id); if (report.value && ['queued', 'running'].includes(report.value.status)) await showReport(report.value.id,false) }
    catch (e) { error.value = e instanceof Error ? e.message : String(e) }
  }, 6000)
})
onBeforeUnmount(() => { if (polling) clearInterval(polling) })

  return {
    tab,
    tabs,
    error,
    instruments,
    sort,
    screening,
    savedFilters,
    marketAsset,
    marketSnapshot,
    marketGroup,
    marketMovers,
    frequency,
    valuationField,
    valuationData,
    jobs,
    runPage,
    jobPage,
    installedPath,
    modelParameters,
    researchList,
    researchName,
    researchIntervals,
    stageNames,
    researchReady,
    financialCategory,
    dataset,
    datasetPage,
    universeDay,
    universeData,
    universeExportUrl,
    datasetExportUrl,
    reportSection,
    reportCurve,
    curveNames,
    tradeChartContext,
    tradeChartPoints,
    reportRows,
    frequencyNames,
    reportIsMinute,
    reportFields,
    reportColumns,
    reportLabels,
    reportCell,
    method,
    collect,
    form,
    polling,
    stockTypes,
    statusNames,
    labels,
    changeClass,
    chosenStrategy,
    sameClose,
    quotes,
    selectedFinancial,
    reportResult,
    reportMetrics,
    reportEtfs,
    reportEtfActions,
    reportGrowth,
    reportCorrections,
    availableCount,
    selectedEndpoint,
    financeNames,
    action,
    loadStocks,
    saveFilter,
    applyFilter,
    chooseStock,
    loadChart,
    loadRuns,
    loadJobs,
    refresh,
    toggleWatch,
    orderBy,
    submitCollection,
    submitOperation,
    focusJob,
    runConfig,
    submitRun,
    showReport,
    showMarketMover,
    showTradeChart,
    compareRuns,
    loadResearch,
    createResearch,
    lockResearch,
    installStrategy,
    toggleStrategy,
    resetDataset,
    loadDataset,
    loadUniverse,
    checkUniverseCoverage,
    fillUniverse,
    saveSync,
    fieldLabel,
    fieldDescription,
    fieldUnit,
    sourceCell,
    rowFields,
    candleOptions,
    equityOptions,
    comparisonOptions,
    notice,
    busy,
    health,
    overview,
    total,
    page,
    query,
    instrumentType,
    withBars,
    watchOnly,
    direction,
    selected,
    detail,
    priceData,
    selectedFilter,
    filterName,
    marketRanking,
    adjustment,
    detailTab,
    indicator,
    focusedJob,
    strategies,
    runs,
    catalogue,
    runTotal,
    jobTotal,
    activeJobs,
    logPage,
    activeStrategy,
    report,
    compared,
    comparison,
    researchId,
    research,
    candidateText,
    datasetCode,
    datasetData,
    sync,
    syncCodes,
    universeQuery,
    universePage,
    universeCoverage,
    reportPage,
    reportPanel,
    tradeChartCode,
    argumentsText,
    number,
    businessCell,
    percent,
    dateTime,
    valuationFields,
    api
  }
}

export type Workspace = ReturnType<typeof createWorkspace>
export const WorkspaceKey: InjectionKey<Workspace> = Symbol('workspace')
