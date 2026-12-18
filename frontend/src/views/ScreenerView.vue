<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { Filter, Play } from '@lucide/vue'
import { useWorkspace } from '../composables/workspace'
import { screenerRules } from '../data/screener-rules'
import { api, number, percent } from '../api'

const {
  session: { action, notice, error, health },
  market: { showMarketMover },
} = useWorkspace()

type VolumeBottomItem = {
  code: string
  name: string
  dry_date: string
  buy_date: string
  dry_volume: number
  avg_volume: number
  buy_volume: number
  dry_close: number
  buy_close: number
  window_high: number
  drawdown_from_high: number
  mild: boolean
  latest_close: number | null
  latest_period: string | null
}

type RubbingWashItem = {
  code: string
  name: string
  upper_date: string
  lower_date: string
  buy_date: string
  upper_high: number
  break_high: number
  body1: number
  body2: number
  upper_shadow: number
  lower_shadow: number
  uptrend_gain: number
  buy_close: number
  latest_close: number | null
  latest_period: string | null
}

type MacdTripleItem = {
  code: string
  name: string
  buy_date: string
  daily_cross_date: string
  weekly_cross_date: string
  monthly_cross_date: string
  daily_dif: number
  daily_dea: number
  weekly_dif: number
  weekly_dea: number
  monthly_dif: number
  monthly_dea: number
  buy_close: number
  align_mode: string
  latest_close: number | null
  latest_period: string | null
}

type HammerLiftItem = {
  code: string
  name: string
  first_date: string
  first_low: number
  first_close: number
  buy_date: string
  buy_close: number
  buy_low: number
  hammer_count: number
  hammer_dates: string[]
  lift_from_first_low: number
  latest_close: number | null
  latest_period: string | null
}

type ScreenerItem = VolumeBottomItem | RubbingWashItem | MacdTripleItem | HammerLiftItem

type ScreenerResult = {
  rule_id: string
  as_of: string
  params: Record<string, unknown>
  eligible: number
  skipped: number
  missing_today: number
  short_history: number
  required_days: number
  unclassified: number
  scanned: number
  matched: number
  elapsed_ms: number
  items: ScreenerItem[]
}

const signalLookback = ref(5)
const exchange = ref<'' | 'sh' | 'sz'>('')
const scanningRuleId = ref('')
const selectedRuleId = ref(screenerRules[0]?.id || 'volume_bottom_price')
const results = reactive<Record<string, ScreenerResult | null>>({})
const alignMode = ref('strict')
const busy = computed(() => !!scanningRuleId.value)
const version = reactive<Record<string, number>>({})
function matches(ruleId: string) {
  const params = results[ruleId]?.params
  return (
    params &&
    results[ruleId]?.as_of === health.value?.market_day &&
    params.signal_lookback === signalLookback.value &&
    params.exchange === exchange.value &&
    (ruleId !== 'macd_triple_cross' || params.align_mode === alignMode.value) &&
    version[ruleId] === health.value?.version
  )
}

const selectedRule = computed(
  () => screenerRules.find((rule) => rule.id === selectedRuleId.value) || screenerRules[0] || null
)

const currentResult = computed(() =>
  selectedRule.value && matches(selectedRule.value.id) ? (results[selectedRule.value.id] ?? null) : null
)

const activeRuleId = computed(() => currentResult.value?.rule_id || selectedRule.value?.id || '')

function selectRule(ruleId: string) {
  selectedRuleId.value = ruleId
}

async function runScan(ruleId: string) {
  scanningRuleId.value = ruleId
  error.value = ''
  try {
    const params = new URLSearchParams({
      signal_lookback: String(signalLookback.value),
    })
    if (exchange.value) params.set('exchange', exchange.value)
    if (ruleId === 'macd_triple_cross') params.set('align_mode', alignMode.value)
    const requestedVersion = health.value?.version
    const data = await api<ScreenerResult>(`/screener/${ruleId}/run?${params}`)
    version[ruleId] = requestedVersion
    results[ruleId] = data
    notice.value = '扫描完成，共命中 ' + data.matched + ' 只证券'
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  } finally {
    scanningRuleId.value = ''
  }
}

function volumeText(value: number | null | undefined) {
  if (value === null || value === undefined) return '—'
  return number(value, 0)
}

function hitCount(ruleId: string) {
  const result = results[ruleId]
  if (!result || !matches(ruleId)) return null
  return result.matched
}

function asVolumeBottom(items: ScreenerItem[]): VolumeBottomItem[] {
  return items as VolumeBottomItem[]
}

function asRubbingWash(items: ScreenerItem[]): RubbingWashItem[] {
  return items as RubbingWashItem[]
}

function asMacdTriple(items: ScreenerItem[]): MacdTripleItem[] {
  return items as MacdTripleItem[]
}

function asHammerLift(items: ScreenerItem[]): HammerLiftItem[] {
  return items as HammerLiftItem[]
}
</script>

<template>
  <div class="screener-page">
    <div class="screener-layout">
      <aside class="panel screener-rules">
        <div class="panel-title">
          <h2>筛选规则</h2>
          <span class="tag">{{ screenerRules.length }} 条</span>
        </div>
        <div class="screener-rule-list">
          <button
            v-for="rule in screenerRules"
            :key="rule.id"
            type="button"
            class="screener-rule-item"
            :class="{ selected: selectedRuleId === rule.id }"
            @click="selectRule(rule.id)"
          >
            <div class="screener-rule-top">
              <strong>{{ rule.name }}</strong>
              <span v-if="hitCount(rule.id) !== null" class="screener-hit-badge">
                命中 {{ hitCount(rule.id) }}
              </span>
            </div>
            <div v-if="rule.tags?.length" class="screener-tags compact">
              <span v-for="tag in rule.tags" :key="tag" class="screener-tag">{{ tag }}</span>
            </div>
          </button>
        </div>
      </aside>

      <section v-if="selectedRule" class="panel screener-detail">
        <div class="screener-detail-head">
          <div class="screener-detail-title">
            <div class="strategy-icon screener-detail-icon"><Filter :size="22" /></div>
            <div>
              <h2>{{ selectedRule.name }}</h2>
            </div>
          </div>
        </div>

        <p class="screener-detail-summary">{{ selectedRule.summary }}</p>
        <div v-if="selectedRule.tags?.length" class="screener-tags">
          <span v-for="tag in selectedRule.tags" :key="tag" class="screener-tag">{{ tag }}</span>
        </div>
        <details class="rules-explainer">
          <summary>查看判定条件</summary>
          <ol class="screener-conditions">
            <li v-for="(item, index) in selectedRule.conditions" :key="index">{{ item }}</li>
          </ol>
        </details>
        <div class="screener-controls">
          <label>
            信号回看
            <select v-model.number="signalLookback" :disabled="busy">
              <option :value="3">近 3 日</option>
              <option :value="5">近 5 日</option>
              <option :value="10">近 10 日</option>
              <option :value="20">近 20 日</option>
            </select>
          </label>
          <label>
            交易所
            <select v-model="exchange" :disabled="busy">
              <option value="">全部</option>
              <option value="sh">上交所</option>
              <option value="sz">深交所</option>
            </select>
          </label>
          <label v-if="selectedRule.id === 'macd_triple_cross'">
            对齐方式
            <select v-model="alignMode" :disabled="busy">
              <option value="strict">严格同步</option>
              <option value="soft">允许提前一期</option>
            </select>
          </label>
          <button class="button primary" :disabled="busy" @click="runScan(selectedRule.id)">
            <Play :size="14" />
            {{ scanningRuleId === selectedRule.id ? '扫描中…' : exchange ? '扫描指定市场' : '全市场扫描' }}
          </button>
        </div>

        <div class="screener-result-block">
          <div class="panel-title screener-result-title">
            <h2>{{ selectedRule.name }} 扫描结果</h2>
            <span v-if="currentResult" class="subtle">
              截至 {{ currentResult.as_of }} · 扫描 {{ currentResult.scanned }} 只 · 命中
              {{ currentResult.matched }} 只 · 耗时 {{ currentResult.elapsed_ms }} ms
            </span>
          </div>

          <template v-if="currentResult">
            <p class="market-stats-note">
              当日范围 {{ currentResult.eligible }} 只 · 跳过 {{ currentResult.skipped }} 只，其中
              {{ currentResult.missing_today }} 只缺当日行情，{{ currentResult.short_history }} 只连续日线不足
              {{ currentResult.required_days }} 个交易日。
              <span v-if="currentResult.unclassified">
                · 全池另有 {{ currentResult.unclassified }} 只资产类型未确认
              </span>
            </p>
            <div v-if="currentResult.items?.length" class="table-scroll">
              <!-- 量见地价 -->
              <table v-if="activeRuleId === 'volume_bottom_price'">
                <thead>
                  <tr>
                    <th>代码</th>
                    <th>名称</th>
                    <th>地量日</th>
                    <th>买点日</th>
                    <th>地量</th>
                    <th>前期均量</th>
                    <th>买点量</th>
                    <th>相对高点回撤</th>
                    <th>最新收盘</th>
                    <th>温和</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in asVolumeBottom(currentResult.items)" :key="row.code + row.buy_date">
                    <td>
                      <button
                        class="text-button mono"
                        :disabled="busy"
                        @click="action(() => showMarketMover(row))"
                      >
                        {{ row.code }}
                      </button>
                    </td>
                    <td>{{ row.name || '—' }}</td>
                    <td>{{ row.dry_date }}</td>
                    <td>{{ row.buy_date }}</td>
                    <td>{{ volumeText(row.dry_volume) }}</td>
                    <td>{{ volumeText(row.avg_volume) }}</td>
                    <td>{{ volumeText(row.buy_volume) }}</td>
                    <td>{{ percent(row.drawdown_from_high) }}</td>
                    <td>
                      {{ row.latest_close == null ? '—' : number(row.latest_close) }}
                      <small v-if="row.latest_period">{{ row.latest_period }}</small>
                    </td>
                    <td>{{ row.mild ? '是' : '放宽' }}</td>
                  </tr>
                </tbody>
              </table>

              <!-- 揉搓线洗盘 -->
              <table v-else-if="activeRuleId === 'rubbing_wash'">
                <thead>
                  <tr>
                    <th>代码</th>
                    <th>名称</th>
                    <th>上影日</th>
                    <th>下影日</th>
                    <th>加仓日</th>
                    <th>上影高点</th>
                    <th>突破高点</th>
                    <th>上升涨幅</th>
                    <th>最新收盘</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in asRubbingWash(currentResult.items)" :key="row.code + row.buy_date">
                    <td>
                      <button
                        class="text-button mono"
                        :disabled="busy"
                        @click="action(() => showMarketMover(row))"
                      >
                        {{ row.code }}
                      </button>
                    </td>
                    <td>{{ row.name || '—' }}</td>
                    <td>{{ row.upper_date }}</td>
                    <td>{{ row.lower_date }}</td>
                    <td>{{ row.buy_date }}</td>
                    <td>{{ number(row.upper_high) }}</td>
                    <td>{{ number(row.break_high) }}</td>
                    <td>{{ percent(row.uptrend_gain - 1) }}</td>
                    <td>
                      {{ row.latest_close == null ? '—' : number(row.latest_close) }}
                      <small v-if="row.latest_period">{{ row.latest_period }}</small>
                    </td>
                  </tr>
                </tbody>
              </table>

              <!-- 多周期 MACD 共振 -->
              <table v-else-if="activeRuleId === 'macd_triple_cross'">
                <thead>
                  <tr>
                    <th>代码</th>
                    <th>名称</th>
                    <th>买点日</th>
                    <th>日线金叉</th>
                    <th>周线金叉</th>
                    <th>月线金叉</th>
                    <th>日 DIF/DEA</th>
                    <th>周 DIF/DEA</th>
                    <th>月 DIF/DEA</th>
                    <th>对齐</th>
                    <th>最新收盘</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in asMacdTriple(currentResult.items)" :key="row.code + row.buy_date">
                    <td>
                      <button
                        class="text-button mono"
                        :disabled="busy"
                        @click="action(() => showMarketMover(row))"
                      >
                        {{ row.code }}
                      </button>
                    </td>
                    <td>{{ row.name || '—' }}</td>
                    <td>{{ row.buy_date }}</td>
                    <td>{{ row.daily_cross_date }}</td>
                    <td>{{ row.weekly_cross_date }}</td>
                    <td>{{ row.monthly_cross_date }}</td>
                    <td class="mono">{{ number(row.daily_dif, 3) }} / {{ number(row.daily_dea, 3) }}</td>
                    <td class="mono">{{ number(row.weekly_dif, 3) }} / {{ number(row.weekly_dea, 3) }}</td>
                    <td class="mono">{{ number(row.monthly_dif, 3) }} / {{ number(row.monthly_dea, 3) }}</td>
                    <td>{{ row.align_mode === 'soft' ? 'soft' : 'strict' }}</td>
                    <td>
                      {{ row.latest_close == null ? '—' : number(row.latest_close) }}
                      <small v-if="row.latest_period">{{ row.latest_period }}</small>
                    </td>
                  </tr>
                </tbody>
              </table>

              <!-- 锤线抬底 -->
              <table v-else-if="activeRuleId === 'hammer_lift_bottom'">
                <thead>
                  <tr>
                    <th>代码</th>
                    <th>名称</th>
                    <th>首根锤线日</th>
                    <th>首根最低价</th>
                    <th>确认锤线日</th>
                    <th>确认收盘</th>
                    <th>锤线次数</th>
                    <th>锤线日期</th>
                    <th>相对首根低点抬升</th>
                    <th>最新收盘</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="row in asHammerLift(currentResult.items)" :key="row.code + row.buy_date">
                    <td>
                      <button
                        class="text-button mono"
                        :disabled="busy"
                        @click="action(() => showMarketMover(row))"
                      >
                        {{ row.code }}
                      </button>
                    </td>
                    <td>{{ row.name || '—' }}</td>
                    <td>{{ row.first_date }}</td>
                    <td>{{ number(row.first_low) }}</td>
                    <td>{{ row.buy_date }}</td>
                    <td>{{ number(row.buy_close) }}</td>
                    <td>{{ row.hammer_count }}</td>
                    <td class="signal-dates">
                      <span v-for="day in row.hammer_dates" :key="day">{{ day }}</span>
                    </td>
                    <td>{{ percent(row.lift_from_first_low) }}</td>
                    <td>
                      {{ row.latest_close == null ? '—' : number(row.latest_close) }}
                      <small v-if="row.latest_period">{{ row.latest_period }}</small>
                    </td>
                  </tr>
                </tbody>
              </table>

              <p v-else class="empty">未知规则结果格式：{{ activeRuleId }}</p>
            </div>
            <p v-else-if="!currentResult.scanned" class="empty">没有足够数据可供扫描，请先检查数据质量。</p>
            <p v-else class="empty">最近信号回看窗口内暂无命中。可加大「信号回看」天数后重试。</p>
          </template>
          <div v-else class="empty screener-result-empty">
            <p>{{ results[selectedRule.id] ? '参数或数据版本已变化，请重新扫描。' : '尚未扫描该规则。' }}</p>
            <p>
              按 {{ health?.market_day || '最近就绪交易日' }} 的 A
              股证券池扫描，缺少当日行情或连续历史不足的证券将被跳过。
            </p>
          </div>
        </div>
      </section>

      <section v-else class="panel screener-detail">
        <div class="empty">暂无筛选规则</div>
      </section>
    </div>
  </div>
</template>
