<script setup lang="ts">
import { computed, nextTick, onMounted, ref, shallowRef, watch } from 'vue'
import { RefreshCw, ArrowUpRight } from '@lucide/vue'
import { statusNames } from '../composables/fields'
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
type Issue = { asset: string; code: string; name: string; reason: string; source_url?: string; announcement?: string }
type Plan = {
  attempts: number
  active: string | null
  requests: number
}
type Report = {
  day: string | null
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
  change: '代码变更',
}
const report = shallowRef<Report>()
const selected = computed(() => report.value?.history[0])
type RangeRow = {
  day: string
  coverage: Record<string, Coverage & { state: string }>
  removed: string[]
  exception: boolean
}
type RangeReport = {
  start: string
  end: string
  asset: string
  version: number
  rows: RangeRow[]
  requests: number
  refresh: number
  summary: Record<
    string,
    {
      expected: number
      present: number
      missing: number
      pending: number
      failed: number
      limited: number
      unsupported: number
      empty: number
      complete: number
      exceptions: number
    }
  >
  active: {
    id: string
    asset: string
    progress: number
    total: number
    status: string
  }[]
}
const range = shallowRef<RangeReport>()
const start = ref(qualityDay.value && qualityDay.value < '2023-01-01' ? qualityDay.value : '2023-01-01')
const end = ref(health.value?.market_day || '')
const asset = ref('all')
const onlyGaps = ref(false)
const rangePage = ref(1)
const historyTable = ref<HTMLElement>()
const findRange = latestRequest()
const kinds = computed(() =>
  range.value?.asset === 'all' ? ['1', '5', '2'] : range.value ? [range.value.asset] : []
)
const records = computed(() =>
  (range.value?.rows || []).filter(
    (r) =>
      !onlyGaps.value ||
      Object.values(r.coverage).some((c) => ['缺失', '采集失败', '待核验'].includes(c.state))
  )
)
const currentRow = computed(() => records.value.find((r) => r.day === report.value?.day))
const dirty = computed(
  () =>
    range.value?.asset !== asset.value || range.value.start !== start.value || range.value.end !== end.value
)
const page = ref(1),
  filter = ref(''),
  keyword = ref('')
const find = latestRequest()
const filtered = computed(() =>
  (report.value?.issues || []).filter(
    (i) =>
      (!filter.value || i.asset === filter.value || (filter.value === '1' && i.asset === 'change')) &&
      (i.code + ' ' + i.name).toLowerCase().includes(keyword.value.trim().toLowerCase())
  )
)
watch([filter, keyword], () => {
  page.value = 1
})
watch(rangePage, () => {
  if (historyTable.value) historyTable.value.scrollTop = 0
})
watch(onlyGaps, () => void action(() => selectPage(1)), { flush: 'sync' })
let selection = 0
async function show(day: string, reset = true) {
  const request = ++selection
  qualityDay.value = day
  if (!day) {
    report.value = undefined
    return
  }
  if (reset) {
    filter.value = range.value?.asset === 'all' ? '' : range.value?.asset || ''
    keyword.value = ''
    page.value = 1
  }
  const value: Report = await find('/quality?day=' + day)
  if (!value || request !== selection) return
  report.value = value
  page.value = Math.min(page.value, Math.max(1, Math.ceil(filtered.value.length / 50)))
}
async function selectPage(n: number) {
  rangePage.value = n
  await show(records.value[(n - 1) * 20]?.day || '')
}
async function scan(reset = true) {
  if (!end.value) end.value = health.value?.market_day || ''
  if (!end.value) return
  const query =
    !reset && range.value ? range.value : { start: start.value, end: end.value, asset: asset.value }
  const value: RangeReport = await findRange(
    '/quality/history?' +
      new URLSearchParams({
        start: query.start,
        end: query.end,
        asset: query.asset,
      })
  )
  if (!value) return
  range.value = value
  const index = records.value.findIndex((r) => r.day === qualityDay.value)
  rangePage.value = Math.floor(Math.max(0, index) / 20) + 1
  await show(records.value[Math.max(0, index)]?.day || '', reset || index < 0)
}
function full() {
  start.value = '2023-01-01'
  end.value = health.value?.market_day || ''
  asset.value = 'all'
  return scan()
}
function showException() {
  onlyGaps.value = false
  const index = range.value!.rows.findIndex((r) => r.exception)
  if (index < 0) return
  rangePage.value = Math.floor(index / 20) + 1
  const day = range.value!.rows[index].day
  void action(async () => {
    await show(day)
    await nextTick()
    historyTable.value?.querySelector('tr.selected')?.scrollIntoView({block:'nearest'})
  })
}
async function enqueue(mode: string) {
  if (!range.value || dirty.value) return
  const { start, end, asset } = range.value
  const result = await api(
    '/quality/history?' + new URLSearchParams({ start, end, asset, action: mode }),
    'POST'
  )
  notice.value = '已入队 ' + result.requests + ' 项操作，完成后自动复核。'
  await openJob(result.job_id)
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
onMounted(() => action(() => scan()))
watch(
  [
    tab,
    () => health.value?.version,
    () => health.value?.market_day,
    () => health.value?.active_jobs,
    data.qualityRefresh,
  ],
  ([, , latest], [, , previous]) => {
    if (tab.value !== 'data' || section.value !== 'quality') return
    const follow = !!latest && latest !== previous && end.value === previous && !dirty.value
    if (follow) {
      end.value = latest
      if (qualityDay.value === previous) qualityDay.value = latest
    }
    void action(() => scan(follow))
  }
)
</script>
<template>
  <div class="quality">
    <section class="panel quality-range">
      <div class="panel-title">
        <h2>历史日线核验</h2>
        <span class="subtle" v-if="range">{{ range.rows.length }} 个交易日 · 版本 {{ range.version }}</span>
        <button class="text-button" :disabled="busy" @click="action(full)">全量核验 · 2023 年至今</button>
      </div>
      <form class="quality-jump inline-form" @submit.prevent="action(() => scan())">
        <input aria-label="开始日期" type="date" v-model="start" :max="end" required />
        <span>至</span>
        <input
          aria-label="结束日期"
          type="date"
          v-model="end"
          :min="start"
          :max="health?.market_day"
          required
        />
        <select aria-label="区间资产" v-model="asset">
          <option value="all">全部资产</option>
          <option v-for="k in ['1', '5', '2']" :key="k" :value="k">
            {{ names[k] }}
          </option>
        </select>
        <button class="button" :disabled="busy"><RefreshCw :size="15" />核验区间</button>
        <button
          type="button"
          class="button primary"
          :disabled="busy || dirty || !range?.requests || !!range?.active.length"
          @click="action(() => enqueue('repair'))"
        >
          补采缺口{{ range && !dirty ? ' · ' + range.requests + ' 项' : '' }}
        </button>
        <button
          type="button"
          class="button"
          :disabled="busy || dirty || !range?.refresh || !!range?.active.length || asset === '2'"
          @click="action(() => enqueue('refresh'))"
        >
          重查证券池{{ range && !dirty && asset !== '2' ? ' · ' + range.refresh + ' 天' : '' }}
        </button>
      </form>
      <template v-if="range">
        <p v-if="dirty" class="market-stats-note gap-warning">条件有变化，下面仍是上次结果。请先核验区间。</p>
        <div class="quality-totals">
          <div v-for="k in kinds" :key="k">
            <strong>{{ names[k] }}</strong>
            <span>{{ range.summary[k].complete }} 天齐全</span>
            <span :class="{ 'gap-warning': range.summary[k].missing }"
              >缺 {{ range.summary[k].missing.toLocaleString() }} 条</span
            >
            <button v-if="range.summary[k].exceptions" class="text-button" :disabled="busy" @click="showException">
              已核验例外 {{ range.summary[k].exceptions }} 条
            </button>
            <span v-if="range.summary[k].pending" class="gap-warning"
              >{{ range.summary[k].pending }} 天待核验</span
            >
            <span v-if="range.summary[k].failed" class="gap-warning"
              >{{ range.summary[k].failed }} 天采集失败</span
            >
            <span v-if="range.summary[k].limited" class="gap-warning"
              >{{ range.summary[k].limited }} 天达上限</span
            >
            <span v-if="range.summary[k].unsupported">{{ range.summary[k].unsupported }} 天不支持</span>
            <span v-if="range.summary[k].empty">{{ range.summary[k].empty }} 天无成员</span>
          </div>
        </div>
        <div v-if="range.active.length" class="quality-progress inline-form">
          <button
            v-for="job in range.active"
            :key="job.id"
            class="text-button"
            @click="action(() => openJob(job.id))"
          >
            {{ names[job.asset] || '区间' }} ·
            {{ job.status === 'waiting' ? '等待续跑' : statusNames[job.status] }} {{ job.progress }} /
            {{ job.total || '—' }}
            <ArrowUpRight :size="14" />
          </button>
        </div>
        <p class="market-stats-note">
          缺口按已知成员计算。补采会跳过停牌个股，重查证券池会重新请求区间名单并保留旧版本。操作数为预估，分页和重试另计。
        </p>
      </template>
    </section>
    <section class="panel">
      <div class="panel-title">
        <h2>每日覆盖</h2>
        <label><input type="checkbox" v-model="onlyGaps" /> 只看缺口与待核验</label>
      </div>
      <div ref="historyTable" class="table-scroll quality-history">
        <table>
          <thead>
            <tr>
              <th>交易日</th>
              <th v-for="k in kinds" :key="k">{{ names[k] }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in records.slice((rangePage - 1) * 20, rangePage * 20)"
              :key="row.day"
              :class="{ selected: row.day === report?.day }"
              @click="action(() => show(row.day))"
            >
              <td>
                <button class="text-button" @click.stop="action(() => show(row.day))">
                  {{ row.day }}
                </button>
              </td>
              <td
                v-for="k in kinds"
                :key="k"
                :class="{ 'gap-warning': row.coverage[k].state !== '齐全' }"
                :title="coverageText(row.coverage[k])"
              >
                {{
                  row.coverage[k].state === '缺失' ? '缺 ' + row.coverage[k].missing : row.coverage[k].state
                }}
                <span v-if="k === '1' && row.exception" title="含已核验的代码变更"> · 例外</span>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!records.length" class="empty">
          {{ busy ? '正在读取…' : range ? '没有符合筛选条件的交易日' : '请检查日期与交易日历。' }}
        </div>
      </div>
      <div class="pagination">
        <span>{{ records.length }} 天 · 第 {{ rangePage }} 页</span>
        <button
          class="button"
          :disabled="busy || rangePage === 1"
          @click="action(() => selectPage(rangePage - 1))"
        >
          较新
        </button>
        <button
          class="button"
          :disabled="busy || rangePage * 20 >= records.length"
          @click="action(() => selectPage(rangePage + 1))"
        >
          更早
        </button>
      </div>
    </section>
    <section class="panel" v-if="report && selected">
      <div class="panel-title">
        <h2>日线核验 · {{ report.day }}</h2>
        <span v-if="selected.pool_version" class="tag">证券池 {{ selected.pool_version }}</span>
        <button class="icon-button" aria-label="重新核验" :disabled="busy" @click="action(() => scan(false))">
          <RefreshCw :size="15" />
        </button>
      </div>
      <p class="market-stats-note gap-warning" v-if="currentRow?.removed.length">
        新名单少了 {{ currentRow.removed.length }} 个成员，已保留旧快照。请核对
        {{ currentRow.removed.slice(0, 8).join('、') }} 等代码。
      </p>
      <div class="quality-metrics">
        <div v-for="kind in ['1', '5', '2']" :key="kind">
          <small>{{ selected.coverage[kind].asset }}</small>
          <strong>{{
            currentRow?.coverage[kind] && !selected.coverage[kind].expected
              ? currentRow.coverage[kind].state
              : coverageText(selected.coverage[kind])
          }}</strong>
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
            <option v-for="k in ['1', '5', '2', 'basic', 'pre', 'change']" :value="k">
              {{ names[k] }}
            </option>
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
                <td :class="{ 'gap-warning': !item.source_url }">
                  {{ item.reason }}
                  <a v-if="item.source_url" :href="item.source_url" target="_blank" rel="noreferrer">公告 {{ item.announcement }}</a>
                </td>
              </tr>
            </tbody>
          </table>
          <p v-else class="empty">
            {{
              report.issues.length
                ? '没有匹配的证券'
                : currentRow && Object.values(currentRow.coverage).some((c) => c.state !== '齐全')
                  ? '请核对当日覆盖状态和证券池。'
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
