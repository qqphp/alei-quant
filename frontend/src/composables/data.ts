import { computed, ref, watch } from 'vue'
import { api, latestRequest } from '../api'
import { today } from './fields'
import type { Session } from './session'
export function createDataDesk({ notice, catalogue, health }: Session) {
  const section = ref<'collect' | 'quality' | 'sync' | 'universe' | 'jobs' | 'catalog' | 'browse' | 'snapshots'>('collect')
  const qualityDay = ref(''),
    qualityRefresh = ref(0)
  const jobs = ref<any[]>([]),
    focusedJob = ref<any>(null)
  const fetchJobs = latestRequest(),
    fetchLog = latestRequest(),
    fetchPool = latestRequest(),
    fetchData = latestRequest()
  const syncReady = ref(false)
  async function loadSync() {
    if (syncReady.value) return
    const value = await api('/sync')
    if (!syncReady.value) {
      sync.value = value
      syncCodes.value = value.codes.join(',')
      syncReady.value = true
    }
  }
  const jobPage = ref(1),
    jobTotal = ref(0),
    activeJobs = ref(0),
    logPage = ref(1)
  const dataset = ref('profit'),
    datasetCode = ref('sh.600000'),
    datasetData = ref<any>({ data: [], total: 0 })
  const datasetPage = ref(1),
    sync = ref<any>({ enabled: true, codes: [], periods: ['w', 'm'], minutes: [] }),
    syncCodes = ref('')
  const universeDay = ref('2023-01-03'),
    universeQuery = ref(''),
    universePage = ref(1)
  const universeData = ref<any>({ data: [], total: 0 }),
    universeCoverage = ref<any>(null)
  const universeExportUrl = computed(
    () =>
      '/api/universe/export?' +
      new URLSearchParams({
        day: universeData.value.day || universeDay.value,
        version: String(universeData.value.version ?? health.value?.version ?? 0),
      })
  )
  const datasetExportUrl = computed(
    () =>
      '/api/datasets/' +
      dataset.value +
      '/export?' +
      new URLSearchParams({
        code: datasetCode.value,
        version: String(datasetData.value.version ?? health.value?.version ?? 0),
      })
  )
  const method = ref('query_profit_data')
  const endpointArgs = ref<Record<string, string | number>>({
    code: 'sh.600000',
    year: String(Number(today().slice(0, 4)) - 1),
    quarter: 1,
  })
  watch(method, () => {
    endpointArgs.value = {}
  })
  const collect = ref({
    codes: 'sh.600000,sz.000001,sh.600519,sh.000300',
    start: '2023-01-01',
    end: today(),
    frequency: 'd',
  })
  const selectedEndpoint = computed(() => catalogue.value.find((e) => e.method === method.value))
  async function loadJobs() {
    const requestedPage = jobPage.value
    const result = await fetchJobs(`/jobs?paged=true&page=${requestedPage}&size=20`)
    if (result && jobPage.value === requestedPage) {
      jobs.value = result.data
      jobTotal.value = result.total
      activeJobs.value = result.active_count
      if (health.value) health.value = { ...health.value, active_jobs: result.active_count }
    }
  }
  async function submitCollection() {
    const codes = collect.value.codes.split(/[，,\s]+/).filter(Boolean)
    if (!codes.length) throw new Error('请填写证券代码，例如 sh.600000')
    const result = await api('/collect', 'POST', { ...collect.value, codes })
    notice.value = '采集任务已入队，页面查询继续使用已发布数据。'
    await openJob(result.job_id)
  }
  async function submitOperation() {
    const args = Object.fromEntries(Object.entries(endpointArgs.value).filter(([, value]) => value !== ''))
    if (args.start_date && args.end_date && args.start_date > args.end_date)
      throw new Error('接口采集的起始日期不得晚于截止日期')
    const result = await api('/collect', 'POST', { operations: [{ method: method.value, arguments: args }] })
    await openJob(result.job_id)
    notice.value = '接口采集任务已入队。'
  }
  async function openJob(id: string) {
    section.value = 'jobs'
    jobPage.value = 1
    await Promise.all([loadJobs(), focusJob(id)])
  }
  async function focusJob(id: string) {
    if (focusedJob.value?.id !== id) {
      logPage.value = 1
      focusedJob.value = { id, logs: [], logs_total: 0 }
    }
    const requestedPage = logPage.value
    const result = await fetchLog(`/jobs/${id}?log_page=${requestedPage}&log_size=100`)
    if (result && focusedJob.value?.id === id && logPage.value === requestedPage) focusedJob.value = result
  }
  function resetDataset() {
    datasetPage.value = 1
    datasetData.value = { data: [], total: 0 }
  }
  async function loadDataset() {
    const currentDataset = dataset.value,
      currentCode = datasetCode.value,
      currentPage = datasetPage.value
    const values = new URLSearchParams({ code: currentCode, size: '100', page: String(currentPage) })
    if (datasetData.value.version !== undefined) values.set('version', String(datasetData.value.version))
    const result = await fetchData('/datasets/' + currentDataset + '?' + values)
    if (
      result &&
      dataset.value === currentDataset &&
      datasetCode.value === currentCode &&
      datasetPage.value === currentPage
    )
      datasetData.value = result
  }
  async function loadUniverse() {
    const values = new URLSearchParams({
      day: universeDay.value,
      q: universeQuery.value,
      page: String(universePage.value),
      size: '100',
    })
    if (universeData.value.version !== undefined) values.set('version', String(universeData.value.version))
    const data = await fetchPool('/universe?' + values)
    if (data && values.get('day') === universeDay.value && values.get('q') === universeQuery.value)
      universeData.value = { data: [], total: 0, ...data }
  }
  async function checkUniverseCoverage() {
    const params = new URLSearchParams(backfill.value)
    const result = await api('/universe/coverage?' + params)
    if (params.toString() === new URLSearchParams(backfill.value).toString()) universeCoverage.value = result
  }
  async function fillUniverse() {
    const value = await api('/universe/backfill', 'POST', { ...backfill.value })
    notice.value = value.job_id ? '已入队 ' + value.days + ' 个交易日证券池回填；' + value.note : value.note
    if (value.job_id) await openJob(value.job_id)
  }
  async function saveSync() {
    await api('/sync', 'POST', { ...sync.value, codes: syncCodes.value.split(/[，,\s]+/).filter(Boolean) })
    notice.value = '本机定时同步设置已保存，工作进程每分钟检查。'
  }

  const backfill = ref({ start: '2023-01-01', end: today() })
  watch([universeDay, universeQuery], () => {
    universePage.value = 1
    universeData.value = { data: [], total: 0 }
  })
  watch(
    backfill,
    () => {
      universeCoverage.value = null
    },
    { deep: true }
  )
  async function submitBackfill(historical: boolean) {
    const result = await api('/backfill', 'POST', {
      ...backfill.value,
      asset: 'stock',
      pool_mode: historical ? 'historical' : undefined,
    })
    notice.value = '已入队 ' + result.codes + ' 只股票的日线回填。' + result.note
    await openJob(result.job_id)
  }
  async function updateJob(id: string, operation: 'cancel' | 'retry') {
    await api('/jobs/' + id + '/' + operation, 'POST')
    await loadJobs()
    if (focusedJob.value?.id === id) await focusJob(id)
  }
  return {
    section,
    qualityDay,
    qualityRefresh,
    openJob,
    backfill,
    submitBackfill,
    updateJob,
    jobs,
    focusedJob,
    jobPage,
    jobTotal,
    activeJobs,
    logPage,
    dataset,
    datasetCode,
    datasetData,
    datasetPage,
    sync,
    syncReady,
    syncCodes,
    universeDay,
    universeQuery,
    universePage,
    universeData,
    universeCoverage,
    universeExportUrl,
    datasetExportUrl,
    method,
    endpointArgs,
    collect,
    selectedEndpoint,
    loadSync,
    loadJobs,
    submitCollection,
    submitOperation,
    focusJob,
    resetDataset,
    loadDataset,
    loadUniverse,
    checkUniverseCoverage,
    fillUniverse,
    saveSync,
  }
}
