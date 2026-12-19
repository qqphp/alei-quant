<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { dateTime } from '../api'
import { statusNames } from '../composables/fields'
import { ChevronLeft, ChevronRight, X } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy } = desk.session
const { updateJob, jobs, focusedJob, jobPage, jobTotal, activeJobs, logPage, loadJobs, focusJob } = desk.data
</script>
<template>
  <section class="panel">
    <div class="panel-title">
      <h2>任务队列</h2>
      <span class="subtle">持久化队列 · 检查点与错误可追踪</span>
    </div>
    <div class="table-scroll job-list">
      <table>
        <thead>
          <tr>
            <th>任务 ID</th>
            <th>类型</th>
            <th>状态</th>
            <th>进度</th>
            <th>创建时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="job in jobs" :key="job.id">
            <td class="mono">
              <button class="text-button" @click="action(() => focusJob(job.id))">
                {{ job.id.slice(0, 8) }}
              </button>
            </td>
            <td>
              {{
                job.history
                  ? job.history.action === 'refresh'
                    ? '重查证券池'
                    : '区间核验'
                  : job.quality
                    ? '缺口补采'
                    : job.kind === 'collect'
                      ? '数据采集'
                      : '策略回测'
              }}
              <small v-if="job.history">{{ job.history.start }} 至 {{ job.history.end }}</small>
              <small v-if="job.quality">{{ job.quality.day }}</small>
            </td>
            <td>
              <span class="status" :class="job.status">{{ statusNames[job.status] }}</span>
            </td>
            <td>
              {{ job.progress }} / {{ job.total || '—' }}
              <progress v-if="job.total" :value="job.progress" :max="job.total"></progress>
            </td>
            <td>{{ dateTime(job.created_at) }}</td>
            <td>
              <button
                v-if="['queued', 'running', 'waiting'].includes(job.status)"
                class="text-button"
                :disabled="busy"
                @click="action(() => updateJob(job.id, 'cancel'))"
              >
                取消
              </button>
              <button
                v-if="
                  !job.quality &&
                  (!job.history || job.progress < job.total) &&
                  ['failed', 'cancelled', 'interrupted'].includes(job.status)
                "
                class="text-button"
                :disabled="busy"
                @click="action(() => updateJob(job.id, 'retry'))"
              >
                按检查点重跑
              </button>
              <button class="text-button" @click="action(() => focusJob(job.id))">日志</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pagination">
      <span>
        {{ activeJobs }} 个活动任务始终显示 · 历史 {{ jobTotal }} 条 · 第 {{ jobPage }} /
        {{ Math.max(1, Math.ceil(jobTotal / 20)) }} 页
      </span>
      <button
        class="button"
        :disabled="busy || jobPage === 1"
        @click="
          action(async () => {
            jobPage--
            await loadJobs()
          })
        "
        aria-label="历史任务上一页"
      >
        <ChevronLeft :size="14" />
        上一页
      </button>
      <button
        class="button"
        :disabled="busy || jobPage * 20 >= jobTotal"
        @click="
          action(async () => {
            jobPage++
            await loadJobs()
          })
        "
        aria-label="历史任务下一页"
      >
        下一页
        <ChevronRight :size="14" />
      </button>
    </div>
    <div v-if="focusedJob" class="job-log">
      <div>
        <strong>{{ focusedJob.id }}</strong>
        <span>{{ focusedJob.error }}</span>
        <button class="icon-button" aria-label="关闭日志" @click="focusedJob = null">
          <X :size="14" />
        </button>
      </div>
      <p v-for="(log, i) in focusedJob.logs" :key="i">
        <time>{{ dateTime(log.created_at) }}</time>
        <span :class="{ up: log.level === 'error' }">{{ log.message }}</span>
      </p>
    </div>
    <div v-if="focusedJob" class="pagination">
      <span>
        日志 {{ focusedJob.logs_total }} 条 · 从新到旧 · 第 {{ logPage }} /
        {{ Math.max(1, Math.ceil(focusedJob.logs_total / 100)) }} 页
      </span>
      <button
        class="button"
        :disabled="busy || logPage === 1"
        @click="
          action(async () => {
            logPage--
            await focusJob(focusedJob.id)
          })
        "
        aria-label="任务日志上一页"
      >
        <ChevronLeft :size="14" />
        上一页
      </button>
      <button
        class="button"
        :disabled="busy || logPage * 100 >= focusedJob.logs_total"
        @click="
          action(async () => {
            logPage++
            await focusJob(focusedJob.id)
          })
        "
        aria-label="任务日志下一页"
      >
        下一页
        <ChevronRight :size="14" />
      </button>
    </div>
  </section>
</template>
