<script setup lang="ts">
import { computed } from 'vue'
import { useWorkspace } from '../composables/workspace'
import { number, businessCell } from '../api'
import { stockTypes, changeClass, financeNames, fieldLabel, rowFields } from '../composables/fields'
import { Layers3, CalendarDays } from '@lucide/vue'
import Chart from '../components/Chart.vue'
import { useCandleOptions } from '../composables/marketCharts'
const desk = useWorkspace()
const candleOptions = useCandleOptions(desk.market)
const { action, tab } = desk.session
const {
  selected,
  detail,
  priceData,
  frequency,
  adjustment,
  detailTab,
  indicator,
  valuationField,
  valuationData,
  valuationFields,
  financialCategory,
  tradeChartContext,
  tradeChartPoints,
  quotes,
  selectedFinancial,
  loadChart,
  range,
  chartLoading,
} = desk.market
const { collect } = desk.data

const financialColumns = computed(() => rowFields(selectedFinancial.value))

function selectFrequency(value: string) {
  frequency.value = value
  adjustment.value = 'raw'
  tradeChartContext.value = null
  void action(loadChart)
}
function collectPeriod() {
  collect.value.codes = selected.value.code
  collect.value.frequency = frequency.value
  desk.data.section.value = 'collect'
  tab.value = 'data'
}
</script>
<template>
  <div class="security-main" v-if="selected">
    <section class="panel quote-panel">
      <div class="security-heading">
        <div>
          <h2>
            {{ selected.code_name }}
            <span class="tag">{{ stockTypes[selected.type] }}</span>
          </h2>
          <p>
            {{ selected.code }}
            <span>{{ detail ? detail.industry?.at(-1)?.industry || '暂无行业资料' : '读取资料中' }}</span>
          </p>
        </div>
        <div class="price">
          <strong :class="changeClass(quotes.pctChg)">
            {{ number(quotes.close, selected.type === '5' ? 3 : 2) }}
          </strong>
          <span :class="changeClass(quotes.pctChg)">
            {{ quotes.pctChg != null && quotes.pctChg !== '' ? number(quotes.pctChg) + '%' : '暂无行情' }}
          </span>
          <small>{{ quotes.date || '待采集' }} · 非实时</small>
        </div>
      </div>
      <dl class="quote-fields">
        <div
          v-for="item in [
            { label: '开盘', value: quotes.open, digits: selected.type === '5' ? 3 : 2 },
            { label: '最高', value: quotes.high, digits: selected.type === '5' ? 3 : 2 },
            { label: '最低', value: quotes.low, digits: selected.type === '5' ? 3 : 2 },
            {
              label: '成交额',
              value: quotes.amount != null && quotes.amount !== '' ? Number(quotes.amount) / 100000000 : null,
              unit: ' 亿',
            },
            { label: 'PE TTM', value: quotes.peTTM },
            { label: '市净率', value: quotes.pbMRQ },
            { label: '昨收参考', value: quotes.preclose, digits: selected.type === '5' ? 3 : 2 },
            { label: '成交量（股/份）', value: quotes.volume, digits: 0 },
            { label: '换手率', value: quotes.turn, unit: '%' },
            { label: 'PS TTM', value: quotes.psTTM },
            { label: 'PCF TTM', value: quotes.pcfNcfTTM },
            { label: '交易状态', value: quotes.tradestatus, digits: 0 },
          ]"
          :key="item.label"
        >
          <dt>{{ item.label }}</dt>
          <dd>
            {{
              item.label === '交易状态'
                ? item.value === '1'
                  ? '交易'
                  : item.value === '0'
                    ? '停牌'
                    : '—'
                : number(item.value, 'digits' in item ? item.digits : 2)
            }}{{
              item.value !== null && item.value !== undefined && item.value !== '' && 'unit' in item
                ? item.unit
                : ''
            }}
          </dd>
        </div>
      </dl>
      <div class="chart-toolbar">
        <div class="segmented">
          <button
            v-for="f in [
              { value: 'd', label: '日 K' },
              { value: 'w', label: '周 K' },
              { value: 'm', label: '月 K' },
              { value: '5', label: '5 分钟' },
              { value: '15', label: '15 分钟' },
              { value: '30', label: '30 分钟' },
              { value: '60', label: '60 分钟' },
            ]"
            :key="f.value"
            :class="{ active: frequency === f.value }"
            @click="selectFrequency(f.value)"
          >
            {{ f.label }}
          </button>
        </div>
        <select v-model="indicator" aria-label="副图指标">
          <option value="volume">成交量</option>
          <option value="macd">MACD 12/26/9</option>
          <option value="al001">AL001 四轨道趋势</option>
          <option
            v-for="item in valuationFields"
            :key="item.field"
            :value="item.field"
            :disabled="frequency !== 'd' || selected?.type !== '1'"
          >
            {{ item.label }}
          </option>
        </select>
        <select
          v-model="adjustment"
          aria-label="复权方式"
          :disabled="frequency !== 'd'"
          @change="action(loadChart)"
        >
          <option value="raw">不复权</option>
          <option value="forward">前复权（展示）</option>
          <option value="backward">后复权（展示）</option>
        </select>
      </div>
      <form v-if="!tradeChartContext" class="chart-range" @submit.prevent="action(loadChart)">
        <CalendarDays :size="14" />
        <input type="date" aria-label="行情开始日" required v-model="range.start" :max="range.end" />
        <span>至</span>
        <input type="date" aria-label="行情截止日" required v-model="range.end" :min="range.start" />
        <button class="text-button">应用区间</button>
      </form>
      <div v-if="tradeChartContext" class="inline-form dataset-form">
        <span class="subtle">
          运行 {{ tradeChartContext.run.slice(0, 8) }} · 固定数据版本 {{ priceData.version }} ·
          {{ tradeChartContext.start }} → {{ tradeChartContext.end }} · 买入/卖出
          {{ tradeChartPoints.points.length }} 个成交点
          <span v-if="tradeChartPoints.missing.length">
            ；{{ tradeChartPoints.missing.length }} 笔未在当前行情窗口定位
          </span>
        </span>
        <button
          class="button"
          @click="
            action(async () => {
              tradeChartContext = null
              await loadChart()
            })
          "
        >
          返回最新行情
        </button>
      </div>
      <p v-if="tradeChartContext" class="form-note">
        头部为最新盘后报价；K
        线使用报告版本。标记为模拟成交，复权时仅换算图上坐标，提示保留原始成交价。切换周期退出买卖点视图；周/月信号以日线定位成交日。{{
          tradeChartContext.executionTiming === 'same_close'
            ? '本报告使用完整当日K线确认信号，假设按同日原始收盘价成交。'
            : '本报告信号确认后按原版本开盘成交。'
        }}
      </p>
      <Chart
        v-if="priceData.data.length"
        :option="candleOptions"
        :class="{ 'al001-chart': indicator === 'al001' }"
      />
      <div v-else-if="chartLoading" class="empty chart-empty">正在加载行情…</div>
      <div v-else class="empty chart-empty">
        <Layers3 :size="30" />
        <p>该证券 / 周期尚无入库行情</p>
        <button class="button" @click="collectPeriod">采集这个周期</button>
      </div>
      <div class="chart-foot">
        MA10 / MA30 ·
        {{
          indicator === 'al001'
            ? priceData.al001_formula === 'legacy'
              ? 'AL001 · 旧版EMA3/8 · 四轨道10'
              : 'AL001 · MA5 / 变形振幅8 · ' + (frequency === 'd' ? '前复权展示' : '本周期原始价')
            : valuationField
              ? valuationField.label + ' · 来源比值'
              : indicator === 'macd'
                ? 'MACD 12/26/9'
                : '成交量：股 / 份'
        }}
        · 价格：人民币元
        <span>
          {{ priceData.data.length }} 根 K 线{{
            priceData.not_ready ? ' · ' + priceData.not_ready + ' 根未到就绪时间' : ''
          }}{{ priceData.truncated ? '（区间已截断，请缩小日期范围）' : '' }}
        </span>
      </div>
      <details class="chart-note">
        <summary>价格与指标口径</summary>
        <p v-if="valuationField && priceData.version !== undefined" class="form-note" role="note">
          估值仅用 A 股日频来源原值，不随价格复权换算；显示窗口内 {{ valuationData?.available }} 个有效值、{{
            valuationData?.missing
          }}
          个缺值，缺值断开且不前填，负值和零保持。固定数据版本 {{ priceData.version }}。
          <a href="https://www.baostock.com/mainContent?file=valuationDaily.md" target="_blank" rel="noreferrer">
            官方日频估值说明
          </a>
        </p>
        <p v-if="indicator === 'al001'" class="form-note" role="note">{{ priceData.al001_note }}</p>
        <p v-if="priceData.price_note" class="form-note">
          {{ priceData.price_note }}
          <span v-if="priceData.factor_version">因子版本 {{ priceData.factor_version }}。</span>
        </p>
      </details>
    </section>
    <section class="panel detail-panel">
      <div class="detail-tabs">
        <button
          v-for="item in [
            { id: 'profile', label: '基本资料' },
            { id: 'financial', label: '财务与业绩' },
            { id: 'dividends', label: '分红送转' },
          ]"
          :key="item.id"
          :class="{ active: detailTab === item.id }"
          @click="detailTab = item.id"
        >
          {{ item.label }}
        </button>
      </div>
      <dl v-if="detailTab === 'profile'" class="profile-fields">
        <div>
          <dt>上市日期</dt>
          <dd>{{ detail?.basic?.ipoDate || '—' }}</dd>
        </div>
        <div>
          <dt>{{ detail?.code_change && detail.code_change.code === detail.basic.code ? '旧代码停用日期' : '退市日期' }}</dt>
          <dd>{{ detail?.basic?.outDate || '—' }}</dd>
        </div>
        <div>
          <dt>当前状态</dt>
          <dd>
            {{
              detail?.code_change && detail.code_change.code === detail.basic.code
                ? '代码变更'
                : detail?.basic?.status === '1'
                  ? '上市'
                  : detail?.basic?.status === '0'
                    ? '退市'
                    : '—'
            }}
          </dd>
        </div>
        <div>
          <dt>数据来源</dt>
          <dd>BaoStock</dd>
        </div>
      </dl>
      <p v-if="detailTab === 'profile' && detail?.code_change" class="form-note">
        {{ detail.code_change.code }} → {{ detail.code_change.successor }} · {{ detail.code_change.effective_date }} 生效。
        {{ detail.code_change.note }}
        <a :href="detail.code_change.source_url" target="_blank" rel="noreferrer">实施公告</a>
      </p>
      <p v-if="detailTab === 'dividends' && detail?.collection_only_action_note" class="form-note">
        {{ detail.collection_only_action_note }}
      </p>
      <template v-if="detailTab === 'financial'">
        <div class="inline-form">
          <select v-model="financialCategory">
            <option v-for="(name, key) in financeNames" :value="key">{{ name }}</option>
          </select>
          <span class="subtle">
            公告日与报告期分别保存；数值按源口径保留两位小数，比例不自动乘 100；空值表示缺失
          </span>
        </div>
        <div v-if="selectedFinancial.length" class="table-scroll">
          <table>
            <thead>
              <tr>
                <th v-for="field in financialColumns" :key="field">{{ fieldLabel(field) }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in selectedFinancial" :key="i">
                <td v-for="field in financialColumns">{{ businessCell(row[field], field) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">此类指标尚未采集，可在数据中心选择对应接口。</p>
      </template>
      <template v-if="detailTab === 'dividends'">
        <p class="form-note" style="padding: 12px 20px">
          保留原始方案阶段；同一派息可能有多条源记录，回测仅合并经济条款一致的同一行动。
        </p>
        <div v-if="detail?.dividends?.length" class="table-scroll">
          <table>
            <thead>
              <tr>
                <th
                  v-for="field in [
                    'dividPlanAnnounceDate',
                    'dividPlanDate',
                    'dividRegistDate',
                    'dividOperateDate',
                    'dividPayDate',
                    'dividCashPsBeforeTax',
                    'dividStocksPs',
                    'dividReserveToStockPs',
                  ]"
                >
                  {{ fieldLabel(field) }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in detail.dividends" :key="i">
                <td
                  v-for="field in [
                    'dividPlanAnnounceDate',
                    'dividPlanDate',
                    'dividRegistDate',
                    'dividOperateDate',
                    'dividPayDate',
                    'dividCashPsBeforeTax',
                    'dividStocksPs',
                    'dividReserveToStockPs',
                  ]"
                >
                  {{ businessCell(row[field], field) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">暂无已入库分红事件，不能据此推断从未分红。</p>
        <div v-if="detail?.official_actions?.length" style="padding: 12px 20px">
          <h3>正式公告补充权益</h3>
          <p class="form-note">以下条款存于本地数据库，来源为基金管理人公告，独立于 BaoStock 分红返回。</p>
          <p v-for="event in detail.official_actions" :key="event.sha256">
            每份现金 {{ number(event.dividCashPsBeforeTax) }} 元 · 登记 {{ event.dividRegistDate }} · 除息
            {{ event.dividOperateDate }} · 派息 {{ event.dividPayDate }}。
            <a :href="event.source" target="_blank" rel="noreferrer">查看正式公告</a>
          </p>
        </div>
      </template>
    </section>
  </div>
  <div v-else class="panel empty">选择证券查看资料和行情。</div>
</template>
