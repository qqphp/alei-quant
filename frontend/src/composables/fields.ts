import sourceFields from '../data-fields.json'
const frequencyNames: Record<string, string> = {
  d: '日线',
  w: '周线',
  m: '月线',
  '5': '5分钟',
  '15': '15分钟',
  '30': '30分钟',
  '60': '60分钟',
}
const stockTypes: Record<string, string> = { '1': '股票', '2': '指数', '3': '其他', '4': '可转债', '5': 'ETF' }
const statusNames: Record<string, string> = {
  waiting: '等待额度 / 续跑',
  queued: '排队中',
  running: '运行中',
  completed: '已完成',
  failed: '失败',
  cancelled: '已取消',
  interrupted: '已中断',
}
const labels: Record<string, string> = {
  date: '日期',
  code: '证券代码',
  pubDate: '公告日期',
  statDate: '报告期',
  updateDate: '更新日期',
  roeAvg: '净资产收益率',
  npMargin: '净利率',
  gpMargin: '毛利率',
  netProfit: '净利润',
  epsTTM: '每股收益 TTM',
  MBRevenue: '主营业务收入',
  peTTM: '市盈率 TTM',
  pbMRQ: '市净率',
  performanceExpPubDate: '快报公告日',
  performanceExpUpdateDate: '快报更新日',
  dividPlanAnnounceDate: '方案公告日',
  dividPlanDate: '实施公告日',
  dividOperateDate: '除权日',
  dividPayDate: '派息日',
  dividRegistDate: '登记日',
  dividCashPsBeforeTax: '每股税前股利',
  dividStocksPs: '每股送股',
  dividReserveToStockPs: '每股转增',
  dividStockMarketDate: '红股上市日',
}
const changeClass = (value: unknown) => (Number(value) > 0 ? 'up' : Number(value) < 0 ? 'down' : '')
const financeNames: Record<string, string> = {
  profit: '盈利能力',
  operation: '营运能力',
  growth: '成长能力',
  balance: '偿债能力',
  cash_flow: '现金流',
  dupont: '杜邦分析',
  express: '业绩快报',
  forecast: '业绩预告',
}
function fieldLabel(field: string, etfAnnouncement = false) {
  if (etfAnnouncement) {
    const announcementLabels: Record<string, string> = {
      sha256: '原件 SHA256',
      source: '公告来源',
      document: '本地原件',
      tax_rate: '分红税率',
      source_type: '来源类型',
      announcement_date: '公告日期',
      dividCashPsBeforeTax: '每份现金（元）',
      dividStocksPs: '每份送份',
      dividReserveToStockPs: '每份转增',
    }
    if (announcementLabels[field]) return announcementLabels[field]
  }
  const item = (sourceFields as Record<string, { label: string; unit: string }>)[field]
  return item ? item.label + (item.unit ? '（' + item.unit + '）' : '') : labels[field] || field
}
function fieldDescription(field: string) {
  return (
    (sourceFields as Record<string, { description: string }>)[field]?.description ||
    '来源未提供该字段说明，保留原值。'
  )
}
function fieldUnit(field: string) {
  if (field === 'code') return '完整证券代码'
  if (field === 'statYear') return '年'
  if (field === 'statMonth') return '月'
  if (field.endsWith('Date') || field === 'date' || field === 'calendar_date') return 'YYYY-MM-DD'
  if (
    ['code_name', 'industry', 'industryClassification', 'profitForcastAbstract', 'dividCashStock'].includes(field)
  )
    return '来源文本'
  if (
    [
      'status',
      'type',
      'tradeStatus',
      'tradestatus',
      'isST',
      'is_trading_day',
      'adjustflag',
      'profitForcastType',
    ].includes(field)
  )
    return '编码原值（见含义）'
  return (sourceFields as Record<string, { unit: string }>)[field]?.unit || '文档未注明单位；原值未换算'
}
function sourceCell(value: unknown) {
  return value === null || value === undefined || value === '' ? '—' : value
}
function rowFields(data: any[]) {
  return [...new Set(data.flatMap((row) => Object.keys(row)))]
}

export {
  frequencyNames,
  stockTypes,
  statusNames,
  changeClass,
  financeNames,
  fieldLabel,
  fieldDescription,
  fieldUnit,
  sourceCell,
  rowFields,
}
export const today = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Shanghai' })
