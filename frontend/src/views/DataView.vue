<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'

import { localAccess, number } from '../api'
import { Activity, Database, Layers3 } from '@lucide/vue'
import CollectionPanel from './CollectionPanel.vue'
import SyncPanel from './SyncPanel.vue'
import UniversePanel from './UniversePanel.vue'
import QualityPanel from './QualityPanel.vue'
import TaskPanel from './TaskPanel.vue'
import CatalogPanel from './CatalogPanel.vue'
import DatasetPanel from './DatasetPanel.vue'
import SnapshotPanel from './SnapshotPanel.vue'
const desk = useWorkspace()
const { action, health, catalogue } = desk.session
const { section, activeJobs } = desk.data
const choices = [
  { id: 'collect', name: '手动采集' },
  { id: 'sync', name: '定时同步' },
  { id: 'quality', name: '数据质量' },
  { id: 'universe', name: '回填与证券池' },
  { id: 'jobs', name: '任务队列' },
  { id: 'browse', name: '数据浏览' },
  { id: 'catalog', name: '接口目录' },
  { id: 'snapshots', name: '数据库快照' },
] as const

function selectSection(id: typeof section.value) {
  section.value = id
  if (id === 'jobs') void action(desk.data.loadJobs)
}
</script>
<template>
  <div class="data-desk">
    <div class="data-summary panel">
      <div>
        <Database :size="18" />
        <span>本地数据库</span>
        <strong>{{ health?.database || '—' }}</strong>
      </div>
      <div>
        <Layers3 :size="18" />
        <span>数据接口</span>
        <strong>{{ catalogue.length }}</strong>
      </div>
      <div>
        <Activity :size="18" />
        <span>今日请求</span>
        <strong>
          {{ number(health?.requests_today, 0) }}
          <small>/ {{ number(health?.request_budget, 0) }}</small>
        </strong>
      </div>
    </div>
    <div class="section-tabs">
      <button
        v-for="item in choices"
        :key="item.id"
        :class="{ active: section === item.id }"
        @click="selectSection(item.id)"
      >
        {{ item.name }}
        <small v-if="item.id === 'jobs'">{{ health?.active_jobs ?? activeJobs }}</small>
      </button>
    </div>
    <CollectionPanel v-if="section === 'collect'" />
    <SyncPanel v-else-if="section === 'sync'" />
    <UniversePanel v-else-if="section === 'universe'" />
    <QualityPanel v-else-if="section === 'quality'" />
    <TaskPanel v-else-if="section === 'jobs'" />
    <CatalogPanel v-else-if="section === 'catalog'" />
    <template v-else-if="section === 'snapshots'">
      <SnapshotPanel v-if="localAccess" />
      <p v-else class="panel empty">数据库快照仅限本机管理。请在运行服务的电脑上通过 127.0.0.1 打开。</p>
    </template>
    <DatasetPanel v-else />
  </div>
</template>
