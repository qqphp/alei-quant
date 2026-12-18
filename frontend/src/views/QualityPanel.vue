<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { ChevronLeft, RefreshCw, ArrowUpRight } from '@lucide/vue'
import { api, latestRequest } from '../api'
import { coverageText, type Coverage } from '../coverage'
import { useWorkspace } from '../composables/workspace'

type Day = {
  day: string
  pool_version: number | null
  coverage: Record<string, Coverage>
  unknown: number
  pre_listing: number
}
type Issue = { asset: string; code: string; name: string; reason: string }
type Plan = { attempts: number; active: string | null; requests: number; status?: string }
type Report = {
  day: string | null
  latest: string
  older: string | null
  history: Day[]
  issues: Issue[]
  plans: Record<string, Plan>
  max_attempts: number
}

const { session, data } = useWorkspace()
const { action, busy, notice, health, tab } = session
const { qualityDay, openJob, section } = data
const names: Record<string, string> = {
  '1': 'A 股',
  '5': 'ETF',
  '2': '指数',
  basic: '证券档案',
  pool: '证券池',
  pre: '未上市',
}
const report = shallowRef<Report>()
const selected = computed(() => report.value?.history[0])
const records = ref<Day[]>([])
const historyTable = ref<HTMLElement>()
const older = ref<string | null>(null)
const page = ref(1),
  filter = ref(''),
  keyword = ref('')
const input = ref(qualityDay.value)
const find = latestRequest()
const filtered = computed(() =>
  (report.value?.issues || []).filter(
    (i) =>
      (!filter.value || i.asset === filter.value) &&
      (i.code + ' ' + i.name).toLowerCase().includes(keyword.value.trim().toLowerCase())
  )
)
watch([filter, keyword], () => {
  page.value = 1
})

async function show(day = '', reset = true) {
  const value: Report = await find('/quality' + (day ? '?day=' + day : ''))
  if (!value) return
  const changed = report.value?.day !== value.day
  report.value = value
  if (reset || !records.value.length || !records.value.some((r) => r.day === value.day)) {
    records.value = value.history
    older.value = value.older
    if (historyTable.value) historyTable.value.scrollTop = 0
  } else {
    records.value = records.value.map((r) => value.history.find((x) => x.day === r.day) || r)
  }
  qualityDay.value = day ? value.day || day : ''
  if (changed || reset) input.value = value.day || day
  page.value = changed || reset ? 1 : Math.min(page.value, Math.max(1, Math.ceil(filtered.value.length / 50)))
  if (reset) {
    filter.value = ''
    keyword.value = ''
  }
}
function selectDay(day: string) {
  filter.value = ''
  keyword.value = ''
  void action(() => show(day, false))
}
async function repair(asset: string) {
  const day = report.value?.day
  if (!day) return
  const result = await api('/quality/repair?' + new URLSearchParams({ day, asset }), 'POST')
  notice.value = result.reused
    ? '该补采任务已在队列中。'
    : day + ' ' + names[asset] + ' 补采已入队，任务结束后将重新核验。'
  await openJob(result.job_id)
}
onMounted(() => action(() => show(qualityDay.value)))
watch(
  [
    tab,
    () => health.value?.version,
    () => health.value?.market_day,
    () => health.value?.active_jobs,
    data.qualityRefresh,
  ],
  () => {
    if (tab.value === 'data' && section.value === 'quality') void action(() => show(qualityDay.value, false))
  }
)
</script>
<template>
  <div class="quality">
    <section class="panel">
      <div class="panel-title">
        <h2>每日覆盖</h2>
        <button class="text-button" :disabled="busy" @click="action(() => show())">最新交易日</button>
      </div>
      <form class="quality-jump inline-form" @submit.prevent="action(() => show(input))">
        <input aria-label="截至日期" type="date" v-model="input" :max="health?.market_day" required />
        <button class="button" :disabled="busy">查询至该日</button>
      </form>
      <div ref="historyTable" class="table-scroll quality-history">
        <table>
          <thead>
            <tr>
              <th>交易日</th>
              <th>A 股</th>
              <th>ETF</th>
              <th>指数</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in records"
              :key="row.day"
              :class="{ selected: row.day === report?.day }"
              @click="selectDay(row.day)"
            >
              <td>
                <button class="text-button" @click.stop="selectDay(row.day)">{{ row.day }}</button>
              </td>
              <td
                v-for="kind in ['1', '5', '2']"
                :key="kind"
                :class="{ 'gap-warning': row.coverage[kind].missing !== 0 }"
                :title="coverageText(row.coverage[kind])"
              >
                {{
                  row.coverage[kind].missing === null
                    ? '待核验'
                    : row.coverage[kind].missing
                      ? '缺 ' + row.coverage[kind].missing
                      : '齐全'
                }}
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!records.length" class="empty">
          {{ busy ? '正在读取…' : '没有已就绪的交易日，请检查日期或采集日历。' }}
        </div>
      </div>
      <div class="pagination">
        <span>按交易日查看 · 选中日期显示明细</span>
        <button class="button" :disabled="busy || !older" @click="action(() => show(older!))">
          <ChevronLeft :size="14" />
          更早
        </button>
      </div>
    </section>
    <section class="panel" v-if="report && selected">
      <div class="panel-title">
        <h2>日线核验 · {{ report.day }}</h2>
        <span v-if="selected.pool_version" class="tag">证券池 {{ selected.pool_version }}</span>
        <button
          class="icon-button"
          aria-label="重新核验"
          :disabled="busy"
          @click="action(() => show(qualityDay, false))"
        >
          <RefreshCw :size="15" />
        </button>
      </div>
      <div class="quality-metrics">
        <div v-for="kind in ['1', '5', '2']" :key="kind">
          <small>{{ selected.coverage[kind].asset }}</small>
          <strong>{{ coverageText(selected.coverage[kind]) }}</strong>
          <progress
            v-if="selected.coverage[kind].expected"
            :value="selected.coverage[kind].present ?? 0"
            :max="selected.coverage[kind].expected!"
            :class="{ gap: selected.coverage[kind].missing }"
          />
        </div>
      </div>
      <p v-if="!selected.pool_version" class="market-stats-note gap-warning">
        证券池未入库，先补采证券池才能核验股票和 ETF。
      </p>
      <p v-if="selected.unknown" class="market-stats-note gap-warning">
        {{ selected.unknown }} 只证券类型待确认，暂不计入资产分母。
      </p>
      <div class="quality-plans" v-if="Object.keys(report.plans).length">
        <div v-for="(plan, key) in report.plans" :key="key" class="inline-form">
          <strong>{{ names[key] }}</strong>
          <span>已启动 {{ plan.attempts }} / {{ report.max_attempts }} 轮</span>
          <button v-if="plan.active" class="button" @click="action(() => openJob(plan.active!))">
            查看补采任务
            <ArrowUpRight :size="14" />
          </button>
          <span v-else-if="plan.attempts >= report.max_attempts" class="gap-warning">
            已达上限，请检查任务日志和数据来源
          </span>
          <button v-else class="button primary" :disabled="busy" @click="action(() => repair(key))">
            补采{{ names[key] }} · {{ plan.requests }} 项
          </button>
        </div>
      </div>
      <div class="quality-issues">
        <div class="inline-form">
          <h3>缺口与例外 · {{ report.issues.length }}</h3>
          <select v-model="filter" aria-label="核验资产">
            <option value="">全部资产</option>
            <option v-for="k in ['1', '5', '2', 'basic', 'pre']" :value="k">{{ names[k] }}</option>
          </select>
          <input type="search" v-model="keyword" aria-label="查找缺失证券" placeholder="代码或名称" />
        </div>
        <div class="table-scroll">
          <table v-if="filtered.length">
            <thead>
              <tr>
                <th>缺失日 / 核验日</th>
                <th>资产</th>
                <th>代码</th>
                <th>名称</th>
                <th>核验结果</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in filtered.slice((page - 1) * 50, page * 50)" :key="item.asset + item.code">
                <td>{{ report.day }}</td>
                <td>{{ names[item.asset] }}</td>
                <td class="mono">{{ item.code }}</td>
                <td>{{ item.name || '—' }}</td>
                <td class="gap-warning">{{ item.reason }}</td>
              </tr>
            </tbody>
          </table>
          <p v-else class="empty">
            {{
              report.issues.length
                ? '没有匹配的证券'
                : selected.pool_version
                  ? '当日核验范围内未发现缺口'
                  : '请先补齐证券池。'
            }}
          </p>
        </div>
        <div v-if="filtered.length > 50" class="pagination">
          <span>共 {{ filtered.length }} 条 · 第 {{ page }} 页</span>
          <button class="button" :disabled="page === 1" @click="page--">上一页</button>
          <button class="button" :disabled="page * 50 >= filtered.length" @click="page++">下一页</button>
        </div>
      </div>
      <p class="market-stats-note">
        按当日证券池与当前档案核对。未上市不计入分母，停牌缺行情单列。补采覆盖所选日期下整类可补缺口，搜索仅筛选明细。每类最多
        {{ report.max_attempts }} 轮，不补停牌、未上市或超出来源覆盖范围的数据。
      </p>
    </section>
  </div>
</template>
