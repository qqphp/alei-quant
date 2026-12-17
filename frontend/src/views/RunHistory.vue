<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { percent } from '../api'
import { statusNames, changeClass } from '../composables/fields'
import { ArrowUpRight, ChevronLeft, ChevronRight, Layers3 } from '@lucide/vue'
import Chart from '../components/Chart.vue'
import { useComparisonOptions } from '../composables/researchCharts'
const desk = useWorkspace()
const comparisonOptions = useComparisonOptions(desk.research)
const { action, busy } = desk.session
const { runs, runPage, runTotal, compared, comparison, comparisonNote, loadRuns, showReport, compareRuns } =
  desk.research
</script>
<template>
  <section class="panel">
    <div class="panel-title">
      <h2>历史运行</h2>
      <button class="button" :disabled="compared.length < 2" @click="action(compareRuns)">
        <Layers3 :size="14" />
        对比净值 ({{ compared.length }})
      </button>
    </div>
    <template v-if="comparison.length">
      <p class="form-note comparison-note">{{ comparisonNote }}</p>
      <Chart :option="comparisonOptions" />
    </template>
    <div class="table-scroll">
      <table>
        <thead>
          <tr>
            <th></th>
            <th>运行 / 模型</th>
            <th>回测区间</th>
            <th>状态</th>
            <th>总收益</th>
            <th>最大回撤</th>
            <th>数据版本</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="run in runs" :key="run.id">
            <td>
              <input
                v-model="compared"
                type="checkbox"
                :value="run.id"
                :disabled="run.status !== 'completed'"
                aria-label="选择运行对比"
              />
            </td>
            <td>
              <strong>{{ run.strategy_name || run.config.strategy_id }}</strong>
              <small class="mono">{{ run.id.slice(0, 8) }}</small>
            </td>
            <td>{{ run.config.start }} → {{ run.config.end }}</td>
            <td>
              <span class="status" :class="run.status">{{ statusNames[run.status] }}</span>
            </td>
            <td :class="changeClass(run.metrics?.total_return)">{{ percent(run.metrics?.total_return) }}</td>
            <td>{{ percent(run.metrics?.max_drawdown) }}</td>
            <td>{{ run.data_version }}</td>
            <td>
              <button class="text-button" @click="action(() => showReport(run.id))">
                查看
                <ArrowUpRight :size="12" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!runs.length" class="empty">此页没有回测运行</div>
    </div>
    <div class="pagination">
      <span>共 {{ runTotal }} 条 · 第 {{ runPage }} / {{ Math.max(1, Math.ceil(runTotal / 20)) }} 页</span>
      <button
        class="button"
        :disabled="busy || runPage === 1"
        @click="
          action(async () => {
            runPage--
            await loadRuns()
          })
        "
        aria-label="历史运行上一页"
      >
        <ChevronLeft :size="14" />
        上一页
      </button>
      <button
        class="button"
        :disabled="busy || runPage * 20 >= runTotal"
        @click="
          action(async () => {
            runPage++
            await loadRuns()
          })
        "
        aria-label="历史运行下一页"
      >
        下一页
        <ChevronRight :size="14" />
      </button>
    </div>
  </section>
</template>
