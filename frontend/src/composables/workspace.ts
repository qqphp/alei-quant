import { inject, onMounted, onBeforeUnmount, watch, type InjectionKey } from 'vue'
import { api, latestRequest } from '../api'
import { currentTab } from '../navigation'
import { createSession } from './session'
import { createMarket } from './market'
import { createDataDesk } from './data'
import { createResearchDesk } from './research'
import { createStrategies } from './strategies'

export function createWorkspace() {
  const session = createSession()
  const { health, tab, overview, catalogue, action, error } = session
  const market = createMarket(session)
  const data = createDataDesk(session)
  const models = createStrategies()
  const research = createResearchDesk(session, market, models)
  const fetchOverview = latestRequest(),
    fetchHealth = latestRequest()
  let marketLoaded = false
  let checking: Promise<void> | undefined
  let timer: ReturnType<typeof setInterval> | undefined

  async function loadOverview(day = market.marketDay.value) {
    const value = await fetchOverview('/overview' + (day ? '?day=' + day : ''))
    if (value) {
      market.marketDay.value = day
      overview.value = value
    }
  }
  async function loadCatalogue() {
    catalogue.value = await api('/catalog')
  }
  async function loadPage(force = false) {
    const tasks: Promise<void>[] = []
    if (tab.value === 'market') {
      if (
        force ||
        !marketLoaded ||
        overview.value.version !== health.value?.version ||
        overview.value.market_summary?.latest !== health.value?.market_day
      ) {
        tasks.push(
          loadOverview(),
          market.loadFilters(),
          market.loadStocks(true).then(() => {
            marketLoaded = true
          })
        )
      }
    } else if (tab.value === 'research') {
      tasks.push(models.loadStrategies(), research.loadRuns(), research.loadStudies())
      if (research.researchId.value) tasks.push(research.loadResearch())
      if (
        research.report.value &&
        (force || ['queued', 'running', 'waiting'].includes(research.report.value.status))
      )
        tasks.push(research.showReport(research.report.value.id, false))
      if (!catalogue.value.length) tasks.push(loadCatalogue())
    } else if (tab.value === 'strategies') {
      tasks.push(models.loadStrategies())
    } else if (tab.value === 'data') {
      if (force && data.section.value === 'quality') data.qualityRefresh.value++
      tasks.push(data.loadSync(), data.loadJobs(), loadCatalogue())
      if (data.focusedJob.value && data.section.value === 'jobs')
        tasks.push(data.focusJob(data.focusedJob.value.id))
    }
    await Promise.all(tasks)
  }
  async function checkHealth() {
    try {
      const result = await fetchHealth('/health')
      if (result) health.value = result
    } catch (e) {
      health.value = null
      throw e
    }
  }
  async function refresh() {
    await Promise.all([checkHealth(), loadPage(true)])
  }
  async function poll() {
    const previous = health.value
    await checkHealth()
    if (!previous) {
      await loadPage(true)
      return
    }
    const active = previous.active_jobs || health.value.active_jobs
    if (
      tab.value === 'market' &&
      (overview.value.version !== health.value.version ||
        overview.value.market_summary?.latest !== health.value.market_day) &&
      !session.busy.value
    ) {
      await Promise.all([loadOverview(), market.loadStocks(true)])
    }
    if (tab.value === 'data') {
      if (data.section.value === 'jobs') {
        await data.loadJobs()
        const job = data.focusedJob.value
        if (job && ['queued', 'running', 'waiting'].includes(job.status)) await data.focusJob(job.id)
      } else if (previous.version !== health.value.version && data.section.value === 'catalog')
        await loadCatalogue()
    }
    if (tab.value === 'research') {
      const report = research.report.value
      if (report && ['queued', 'running', 'waiting'].includes(report.status))
        await research.showReport(report.id, false)
      if (active || research.mode.value === 'history') await research.loadRuns()
      if (research.research.value?.runs.some((r: any) => ['queued', 'running', 'waiting'].includes(r.status)))
        await research.loadResearch()
    }
  }
  function tick() {
    if (document.hidden || checking || session.busy.value) return
    checking = poll()
      .catch((e) => {
        error.value = e.message
      })
      .finally(() => {
        checking = undefined
      })
  }
  function followHash() {
    tab.value = currentTab()
  }
  watch(tab, (id) => {
    if (location.hash !== '#' + id) location.hash = id
    window.scrollTo(0, 0)
    void action(() => loadPage())
  })
  onMounted(() => {
    void action(refresh)
    timer = setInterval(tick, 8000)
    document.addEventListener('visibilitychange', tick)
    window.addEventListener('hashchange', followHash)
  })
  onBeforeUnmount(() => {
    clearInterval(timer)
    document.removeEventListener('visibilitychange', tick)
    window.removeEventListener('hashchange', followHash)
  })
  return { session, market, data, models, research, refresh, loadOverview }
}

export const WorkspaceKey: InjectionKey<ReturnType<typeof createWorkspace>> = Symbol('workspace')
export function useWorkspace() {
  const desk = inject(WorkspaceKey)
  if (!desk) throw new Error('Workspace not provided')
  return desk
}
