<script setup lang="ts">
import { provide } from 'vue'
import { Activity, RefreshCw, X } from '@lucide/vue'
import MarketView from './views/MarketView.vue'
import ResearchView from './views/ResearchView.vue'
import StrategiesView from './views/StrategiesView.vue'
import ScreenerView from './views/ScreenerView.vue'
import DataView from './views/DataView.vue'
import { createWorkspace, WorkspaceKey } from './composables/workspace'

const workspace = createWorkspace()
provide(WorkspaceKey, workspace)

const {
  tab,
  tabs,
  error,
  notice,
  busy,
  health,
  overview,
  action,
  refresh,
  loadStocks,
} = workspace
</script>

<template>

  <div class="workspace">
    <header class="topbar">
      <a href="#" class="brand" @click.prevent="tab = 'market'"><span class="brand-icon"><Activity :size="21" /></span><span>阿雷量化<small>RESEARCH TERMINAL</small></span></a>
      <nav aria-label="主导航"><button v-for="item in tabs" :key="item.id" :class="{ active: tab === item.id }" @click="tab = item.id">{{ item.label }}</button></nav>
      <div class="connection"><i :class="{ connected: health }"></i>{{ health ? (health.worker?'数据库 / 后台已连接':'数据库已连接 · 后台未运行') : '连接中' }}<span>v0.1</span></div>
    </header>
    <div v-if="error" class="message error" role="alert">{{ error }}<button aria-label="关闭错误" @click="error = ''"><X :size="16" /></button></div>
    <div v-if="notice" class="message notice" role="status">{{ notice }}<button aria-label="关闭提示" @click="notice = ''"><X :size="16" /></button></div>
    <main>
      <div class="page-heading"><div><div class="eyebrow">LOCAL / BAOSTOCK / POSTGRESQL</div><h1>{{ tabs.find(t => t.id === tab)?.label }}</h1></div><div class="heading-actions"><span class="subtle">数据版本 {{ overview.version || 0 }} · 历史及盘后数据</span><button class="button" :disabled="busy" @click="action(async () => { await refresh(); await loadStocks() })"><RefreshCw :size="14" :class="{ spinning: busy }" />刷新</button></div></div>
      <MarketView v-if="tab === 'market'" />
      <ResearchView v-if="tab === 'research'" />
      <StrategiesView v-if="tab === 'strategies'" />
      <ScreenerView v-if="tab === 'screener'" />
      <DataView v-if="tab === 'data'" />
</main><footer><span><i></i>数据保存在本机 · PostgreSQL</span><span>BaoStock 历史数据 · 不提供实时行情 / 实盘下单</span><span>阿雷量化 / 研究工作台</span></footer>
  </div>

</template>
