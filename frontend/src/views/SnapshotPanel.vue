<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { ChartNoAxesCombined, DatabaseBackup, RefreshCw } from '@lucide/vue'
import { api } from '../api'
import { useWorkspace } from '../composables/workspace'

type Snapshot = {
  name: string
  kind: 'market' | 'full' | 'invalid'
  created: string
  size: number
  rows: number
  version: number
}
type Task = { state: string; action?: string; message: string }
type Listing = { directory: string; database: string; files: Snapshot[]; task: Task }
const { action, busy } = useWorkspace().session
const info = ref<Listing>()
const selected = ref<Snapshot>()
const confirmation = ref('')
const running = computed(() => info.value?.task.state === 'running')
const reload = () => window.location.reload()
const labels = { market: '纯行情', full: '个人完整备份', invalid: '无法识别' }
let timer: number
let mounted = true

async function refresh() {
  window.clearTimeout(timer)
  info.value = await api<Listing>('/snapshots')
  if (mounted && running.value) timer = window.setTimeout(() => action(refresh), 2500)
}
async function start(operation: 'market' | 'full' | 'restore') {
  if (!info.value || running.value) return
  info.value.task = await api<Task>('/snapshots', 'POST', {
    action: operation,
    name: selected.value?.name || '',
    confirm: confirmation.value,
  })
  selected.value = undefined
  confirmation.value = ''
  await refresh()
}
onMounted(() => action(refresh))
onUnmounted(() => {
  mounted = false
  window.clearTimeout(timer)
})
</script>

<template>
  <div class="stack">
    <div class="data-layout">
      <section class="panel">
        <div class="panel-title"><ChartNoAxesCombined :size="18" /><h2>纯行情数据导出</h2></div>
        <div class="form">
          <p>保存已发布的行情、财务、宏观、证券池、复权及公司行动数据，保留数据版本和索引。</p>
          <p class="form-note">不含自选股、策略、回测、任务日志和个人设置。</p>
          <button class="button primary" :disabled="!info || busy || running" @click="action(() => start('market'))">导出纯行情</button>
        </div>
      </section>
      <section class="panel">
        <div class="panel-title"><DatabaseBackup :size="18" /><h2>个人完整数据库备份</h2></div>
        <div class="form">
          <p>保存所有项目数据表，包括行情、自选股、筛选条件、任务、回测报告、参数研究及同步设置。</p>
          <p class="form-note">含个人数据，请妥善保管。数据库外的策略代码、引擎归档和 .env 需另行保存。</p>
          <button class="button" :disabled="!info || busy || running" @click="action(() => start('full'))">备份完整数据库</button>
        </div>
      </section>
    </div>
    <section class="panel">
      <div class="panel-title">
        <h2>本地快照与恢复</h2>
        <button class="button" :disabled="busy" @click="action(refresh)"><RefreshCw :size="14" />刷新列表</button>
      </div>
      <div v-if="info" class="form">
        <p>保存目录　<code>{{ info.directory }}</code></p>
        <p class="form-note">如需恢复其他本地快照，将本功能生成的可信 ZIP 文件放入该目录后刷新。完整备份和恢复前，请先结束所有采集和回测任务。</p>
        <div v-if="info.task.message" role="status" class="task-state" :class="info.task.state">
          {{ info.task.message }}
          <span v-if="running"> · 请保持本地服务运行</span>
          <button v-if="info.task.state === 'done' && info.task.action === 'restore'" class="text-button" @click="reload">刷新页面</button>
        </div>
        <form v-if="selected" class="restore" @submit.prevent="action(() => start('restore'))">
          <h3>确认恢复 {{ selected.name }}</h3>
          <p v-if="selected.kind === 'market'">将替换行情并清空关联任务、日志、回测和参数研究。保留自选股、筛选条件、策略及同步设置。</p>
          <p v-else>将用备份替换当前库的全部项目数据，包括个人记录及设置。</p>
          <p>系统会先生成一份完整备份。恢复期间数据库暂停读写，请勿关闭服务。校验失败会回滚。</p>
          <label>输入当前数据库名 {{ info.database }} 确认
            <input v-model="confirmation" autocomplete="off" required />
          </label>
          <div class="inline-form">
            <button class="button" type="button" @click="selected = undefined">取消</button>
            <button class="button" :disabled="busy || running || confirmation !== info.database">确认替换并恢复</button>
          </div>
        </form>
      </div>
      <div v-if="info?.files.length" class="table-scroll">
        <table>
          <thead><tr><th>文件名</th><th>类型</th><th>创建时间</th><th>数据版本</th><th>来源记录</th><th>压缩大小</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="file in info.files" :key="file.name">
              <td class="mono">{{ file.name }}</td>
              <td><span class="tag">{{ labels[file.kind] }}</span></td>
              <td>{{ file.created ? new Date(file.created).toLocaleString('zh-CN') : '—' }}</td>
              <td>{{ file.version ?? '—' }}</td>
              <td>{{ file.rows?.toLocaleString() ?? '—' }}</td>
              <td>{{ file.size ? (file.size / 1048576).toFixed(2) + ' MiB' : '—' }}</td>
              <td><button class="text-button" :disabled="busy || running || file.kind === 'invalid'" @click="selected = file; confirmation = ''">恢复</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else-if="info" class="empty">暂无本地快照</div>
    </section>
  </div>
</template>

<style scoped>
.panel-title svg, .task-state { color: var(--blue); }
code, .restore { overflow-wrap: anywhere; }
.task-state, .restore { background: var(--surface); padding: 12px 16px; border-radius: 6px; }
.task-state.done { color: var(--down); }
.task-state.failed, .restore h3 { color: var(--up); }
.restore { display: grid; gap: 10px; border: 1px solid var(--edge); }
.restore input { width: min(100%, 360px); }
</style>
