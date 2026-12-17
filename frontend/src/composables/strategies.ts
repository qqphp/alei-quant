import { computed, ref } from 'vue'
import { api, latestRequest } from '../api'

export function createStrategies() {
  const installedPath = ref(''),
    activeStrategy = ref(''),
    strategies = ref<any[]>([])
  const chosenStrategy = computed(() => strategies.value.find((s) => s.digest === activeStrategy.value))
  const sameClose = computed(() => chosenStrategy.value?.manifest.execution_timing === 'same_close')

  const fetchStrategies = latestRequest()
  async function loadStrategies() {
    const result = await fetchStrategies('/strategies')
    if (!result) return
    strategies.value = result
    if (!strategies.value.some((s) => s.digest === activeStrategy.value && s.enabled)) {
      activeStrategy.value =
        (
          strategies.value.find((s) => s.enabled && s.id === 'alei_red_change') ||
          strategies.value.find((s) => s.enabled)
        )?.digest || ''
    }
  }
  async function installStrategy() {
    await api('/strategies/install', 'POST', { path: installedPath.value })
    await loadStrategies()
  }
  async function toggleStrategy(strategy: any) {
    await api(
      `/strategies/${strategy.id}/${strategy.version}/${strategy.digest}?enabled=${!strategy.enabled}`,
      'PATCH'
    )
    await loadStrategies()
  }

  return {
    installedPath,
    activeStrategy,
    strategies,
    chosenStrategy,
    sameClose,
    installStrategy,
    toggleStrategy,
    loadStrategies,
  }
}
export type Strategies = ReturnType<typeof createStrategies>
