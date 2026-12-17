import { defineAsyncComponent, type Component } from 'vue'
import { CandlestickChart, ScanSearch, FlaskConical, Boxes, Database } from '@lucide/vue'

export const pages = [
  {
    id: 'market',
    label: '市场行情',
    icon: CandlestickChart,
    view: defineAsyncComponent<Component>(() => import('./views/MarketView.vue')),
  },
  {
    id: 'screener',
    label: '股票筛选',
    icon: ScanSearch,
    view: defineAsyncComponent<Component>(() => import('./views/ScreenerView.vue')),
  },
  {
    id: 'research',
    label: '回测研究',
    icon: FlaskConical,
    view: defineAsyncComponent<Component>(() => import('./views/ResearchView.vue')),
  },
  {
    id: 'strategies',
    label: '策略模型',
    icon: Boxes,
    view: defineAsyncComponent<Component>(() => import('./views/StrategiesView.vue')),
  },
  {
    id: 'data',
    label: '数据中心',
    icon: Database,
    view: defineAsyncComponent<Component>(() => import('./views/DataView.vue')),
  },
] as const
export type Tab = (typeof pages)[number]['id']
export function currentTab() {
  return pages.find((page) => page.id === location.hash.slice(1))?.id || 'market'
}
