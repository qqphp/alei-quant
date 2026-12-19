import { computed, ref, shallowRef, watch } from 'vue'
import { api, latestRequest } from '../api'
import { today } from './fields'
import { tradeMarkers } from '../report-charts'
import type { Session } from './session'
import { valuationFields, valuationSeries } from '../valuation'

export function createMarket({ overview, notice, action, tab }: Session) {
  const range = ref({ start: '2023-01-01', end: today() })
  const fetchList = latestRequest(),
    fetchChart = latestRequest(),
    fetchDetail = latestRequest()
  const chartLoading = ref(false)
  const instruments = ref<any[]>([]),
    total = ref(0),
    page = ref(1),
    query = ref(''),
    instrumentType = ref('1'),
    withBars = ref(true),
    watchOnly = ref(false)
  const sort = ref('code'),
    direction = ref('asc'),
    selected = ref<any>(null),
    detail = ref<any>(null),
    priceData = shallowRef<any>({ data: [] })
  const screening = ref({
    pe_min: '',
    pe_max: '',
    pb_min: '',
    pb_max: '',
    amount_min: '',
    industry: '',
    exchange: '',
    status: '',
  })
  const savedFilters = ref<any[]>([]),
    selectedFilter = ref(''),
    filterName = ref('')
  const marketDay = ref('')
  const marketAsset = ref('1'),
    marketRanking = ref('gainers')
  const marketSnapshot = computed(() => overview.value.market_summary)
  const marketGroup = computed(() => marketSnapshot.value?.groups[marketAsset.value])
  const marketMovers = computed(() => marketGroup.value?.[marketRanking.value] || [])
  const frequency = ref('d'),
    adjustment = ref('raw'),
    detailTab = ref('profile'),
    indicator = ref('volume')
  const valuationField = computed(() => valuationFields.find((item) => item.field === indicator.value))
  const valuationData = computed(() =>
    valuationField.value ? valuationSeries(priceData.value.data, valuationField.value.field) : null
  )
  watch([frequency, () => selected.value?.type], () => {
    if (valuationField.value && (frequency.value !== 'd' || selected.value?.type !== '1'))
      indicator.value = 'volume'
  })
  const financialCategory = ref('profit')
  const tradeChartContext = ref<any>(null)
  const tradeChartPoints = computed(() =>
    tradeMarkers(priceData.value.data, tradeChartContext.value?.trades || [], frequency.value)
  )
  const quotes = computed(() => selected.value?.quote || {})
  const selectedFinancial = computed(() => detail.value?.financial?.[financialCategory.value] || [])
  const availableCount = computed(
    () => overview.value.datasets.find((d: any) => d.dataset === 'bars:d')?.revisions || 0
  )
  let selectionSequence = 0
  async function loadStocks(refresh = false) {
    const selection = selectionSequence
    const values = new URLSearchParams({
      q: query.value,
      type: instrumentType.value,
      page: String(page.value),
      size: '30',
      sort: sort.value,
      direction: direction.value,
      with_bars: String(withBars.value),
      watch_only: String(watchOnly.value),
    })
    Object.entries(screening.value).forEach(([key, value]) => {
      if (value !== '') values.set(key, String(value))
    })
    const result = await fetchList('/instruments?' + values)
    if (!result) return
    instruments.value = result.data
    total.value = result.total
    if (selection !== selectionSequence) return
    if (!refresh && !result.data.length) {
      selected.value = null
      detail.value = null
      tradeChartContext.value = null
      chartSequence++
      chartLoading.value = false
      priceData.value = { data: [] }
      return
    }
    if (!selected.value && result.data.length) await chooseStock(result.data[0])
    else if (selected.value) {
      const updated = result.data.find((item: any) => item.code === selected.value.code)
      if (updated) selected.value = updated
      else if (!refresh) return chooseStock(result.data[0])
      if (refresh && !tradeChartContext.value && !chartLoading.value) await chooseStock(selected.value)
    }
  }
  async function saveFilter() {
    const config = {
      q: query.value,
      type: instrumentType.value,
      sort: sort.value,
      direction: direction.value,
      with_bars: withBars.value,
      watch_only: watchOnly.value,
      ...Object.fromEntries(
        Object.entries(screening.value)
          .filter(([, v]) => v !== '')
          .map(([k, v]) => [k, ['industry', 'exchange', 'status'].includes(k) ? v : Number(v)])
      ),
    }
    const value = await api('/filters', 'POST', { name: filterName.value, config })
    savedFilters.value = await api('/filters')
    selectedFilter.value = value.id
    notice.value = '筛选条件已保存。'
  }
  async function applyFilter() {
    const config = savedFilters.value.find((item) => item.id === selectedFilter.value)?.config
    if (!config) return
    query.value = config.q
    instrumentType.value = config.type
    sort.value = config.sort
    direction.value = config.direction
    withBars.value = config.with_bars
    watchOnly.value = config.watch_only
    Object.keys(screening.value).forEach((key) => {
      ;(screening.value as any)[key] = config[key] ?? ''
    })
    page.value = 1
    await loadStocks()
  }

  async function chooseStock(item: any) {
    selectionSequence++
    const code = item.code
    if (tradeChartContext.value?.code !== code) tradeChartContext.value = null
    if (selected.value?.code !== code) detail.value = null
    selected.value = item
    await Promise.all([
      loadChart(),
      fetchDetail('/instruments/' + code).then((value) => {
        if (value && selected.value?.code === code) detail.value = value
      }),
    ])
  }
  let chartSequence = 0
  async function loadChart() {
    if (!selected.value) return
    const id = ++chartSequence
    const context = tradeChartContext.value
    const { start, end } = context || range.value
    if (!start || !end || start > end) {
      chartLoading.value = false
      priceData.value = { data: [] }
      throw new Error('请选择有效的行情起止日期')
    }
    const params = new URLSearchParams({
      start,
      end,
      frequency: frequency.value,
      adjustment: adjustment.value,
      compact: 'true',
    })
    if (context) {
      params.set('version', String(context.version))
      params.set('continuous', String(context.continuous))
      params.set('al001_red_exit', context.al001RedExit)
      params.set('al001_formula', context.al001Formula)
    }
    chartLoading.value = true
    priceData.value = { data: [] }
    try {
      const result = await fetchChart('/bars/' + selected.value.code + '?' + params)
      if (result && id === chartSequence) priceData.value = result
    } finally {
      if (id === chartSequence) chartLoading.value = false
    }
  }
  const loadFilters = async () => {
    savedFilters.value = await api('/filters')
  }
  async function toggleWatch(item: any) {
    await api('/watchlist/' + item.code, item.watched ? 'DELETE' : 'POST')
    item.watched = !item.watched
    if (selected.value?.code === item.code) selected.value.watched = item.watched
    if (watchOnly.value && !item.watched) {
      if (instruments.value.length === 1 && page.value > 1) page.value--
      await loadStocks()
    }
  }
  function orderBy(field: string) {
    direction.value = sort.value === field && direction.value === 'asc' ? 'desc' : 'asc'
    sort.value = field
    page.value = 1
    void action(loadStocks)
  }
  async function showMarketMover(item: any) {
    const id = ++selectionSequence
    const result = await api('/instruments?' + new URLSearchParams({ q: item.code, size: '30' }))
    if (id !== selectionSequence || !['market', 'screener'].includes(tab.value)) return
    const stock = result.data.find((row: any) => row.code === item.code)
    if (!stock) throw new Error('该证券档案暂不可读。')
    tradeChartContext.value = null
    tab.value = 'market'
    await chooseStock(stock)
  }

  return {
    instruments,
    total,
    page,
    query,
    instrumentType,
    withBars,
    watchOnly,
    sort,
    direction,
    selected,
    detail,
    priceData,
    screening,
    savedFilters,
    selectedFilter,
    filterName,
    marketDay,
    marketAsset,
    marketRanking,
    marketSnapshot,
    marketGroup,
    marketMovers,
    frequency,
    adjustment,
    detailTab,
    indicator,
    valuationField,
    valuationData,
    valuationFields,
    financialCategory,
    tradeChartContext,
    tradeChartPoints,
    quotes,
    selectedFinancial,
    availableCount,
    loadStocks,
    saveFilter,
    applyFilter,
    chooseStock,
    loadChart,
    toggleWatch,
    orderBy,
    showMarketMover,
    range,
    chartLoading,
    loadFilters,
  }
}
export type Market = ReturnType<typeof createMarket>
