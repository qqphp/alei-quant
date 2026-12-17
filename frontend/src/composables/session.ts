import { computed, ref, shallowRef, watch, onBeforeUnmount } from 'vue'
import { currentTab } from '../navigation'

export function createSession() {
  const tab = ref(currentTab())
  const error = ref(''),
    notice = ref(''),
    pending = ref(0)
  const busy = computed(() => pending.value > 0)
  const health = shallowRef<any>(null)
  const overview = shallowRef<any>({ datasets: [], indices: [], usage: [] })
  const catalogue = shallowRef<any[]>([])
  async function action(work: () => Promise<void>, message = '') {
    error.value = ''
    pending.value++
    try {
      await work()
      if (message) notice.value = message
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    } finally {
      pending.value--
    }
  }
  let hide: ReturnType<typeof setTimeout>
  watch(notice, (value) => {
    clearTimeout(hide)
    if (value)
      hide = setTimeout(() => {
        notice.value = ''
      }, 6500)
  })
  onBeforeUnmount(() => clearTimeout(hide))
  return { tab, health, overview, catalogue, notice, error, busy, action }
}
export type Session = ReturnType<typeof createSession>
