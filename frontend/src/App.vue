<script setup lang="ts">
import { computed, provide, ref } from 'vue'
import { PanelLeft, RefreshCw, X, ListChecks, ChevronRight, Server, CircleAlert } from '@lucide/vue'
import { pages } from './navigation'
import { createWorkspace, WorkspaceKey } from './composables/workspace'
const desk = createWorkspace()
provide(WorkspaceKey, desk)
const { tab, health, error, notice, action, busy } = desk.session
const page = computed(() => pages.find((p) => p.id === tab.value)!)
const collapsed = ref(localStorage.getItem('compact-nav') === '1')
function toggleNav() {
  collapsed.value = !collapsed.value
  localStorage.setItem('compact-nav', collapsed.value ? '1' : '0')
}
function showTasks() {
  desk.data.section.value = 'jobs'
  if (tab.value === 'data') void action(desk.data.loadJobs)
  tab.value = 'data'
}
</script>
<template>
  <div class="terminal" :class="{ collapsed }">
    <aside class="rail">
      <a href="#market" class="brand" aria-label="阿雷量化">
        <img src="./mark.svg" width="34" height="34" alt="" />
        <strong>阿雷量化</strong>
      </a>
      <nav aria-label="工作区">
        <a
          v-for="item in pages"
          :key="item.id"
          :href="'#' + item.id"
          :aria-label="item.label"
          :aria-current="tab === item.id ? 'page' : undefined"
          :title="item.label"
        >
          <component :is="item.icon" :size="19" />
          <span>{{ item.label }}</span>
        </a>
      </nav>
      <div class="rail-foot">
        <Server :size="17" />
        <div>
          本地工作区
          <small>PostgreSQL</small>
        </div>
      </div>
    </aside>
    <div class="desk">
      <header class="bar">
        <button
          class="icon-button nav-toggle"
          @click="toggleNav"
          :aria-label="collapsed ? '展开导航' : '收起导航'"
        >
          <PanelLeft :size="18" />
        </button>
        <ChevronRight class="crumb" :size="14" />
        <h1>{{ page.label }}</h1>
        <div class="system">
          <span class="version">
            数据版本
            <b>{{ health?.version ?? '—' }}</b>
          </span>
          <span class="connection" :class="{ online: health?.worker }">
            <i />
            {{ health ? (health.worker ? '数据库 / 后台已连接' : '后台未运行') : busy ? '连接中' : '未连接' }}
          </span>
          <button class="button task-button" @click="showTasks" title="打开任务队列">
            <ListChecks :size="16" />
            任务
            <b>{{ health?.active_jobs ?? '—' }}</b>
          </button>
          <button
            class="icon-button"
            :disabled="busy"
            aria-label="刷新当前页面"
            title="刷新当前页面"
            @click="action(desk.refresh)"
          >
            <RefreshCw :size="16" :class="{ spinning: busy }" />
          </button>
        </div>
      </header>
      <main>
        <div v-if="error" class="message error" role="alert">
          <CircleAlert :size="16" />
          {{ error }}
          <button aria-label="关闭错误" @click="error = ''"><X :size="16" /></button>
        </div>
        <div v-if="notice" class="message notice" role="status">
          {{ notice }}
          <button aria-label="关闭提示" @click="notice = ''"><X :size="16" /></button>
        </div>
        <KeepAlive><component :is="page.view" /></KeepAlive>
      </main>
    </div>
  </div>
</template>
