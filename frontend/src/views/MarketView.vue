<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { ref } from 'vue'
import { coverageText } from '../coverage'
import { number } from '../api'
import { changeClass } from '../composables/fields'
import { ChevronRight, Database } from '@lucide/vue'
import SecuritiesPanel from './SecuritiesPanel.vue'
import QuotePanel from './QuotePanel.vue'
const desk = useWorkspace()
const { action, overview } = desk.session
const { marketAsset, marketRanking, marketSnapshot, marketGroup, marketMovers, availableCount, showMarketMover } =
  desk.market
const expanded = ref(false)
function showQuality() {
  desk.data.qualityDay.value = desk.market.marketDay.value
  desk.data.section.value = 'quality'
  desk.session.tab.value = 'data'
}
</script>
<template>
  <div>
    <section class="ticker panel" aria-label="盘后行情">
      <button
        class="ticker-summary"
        title="查看当日市场统计与数据覆盖"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        <span>
          行情日期
          <ChevronRight :size="14" :class="{ turned: expanded }" />
        </span>
        <b>{{ marketSnapshot?.date || (overview.version == null ? '加载中' : '待核验') }}</b>
      </button>
      <button
        class="index-quote"
        @click="action(() => showMarketMover(item))"
        v-for="item in [
          { code: 'sh.000001', name: '上证指数' },
          { code: 'sh.000300', name: '沪深 300' },
          { code: 'sh.000905', name: '中证 500' },
          { code: 'sz.399001', name: '深证成指' },
        ]"
        :key="item.code"
      >
        <span>{{ item.name }}</span>
        <template v-for="quote in [overview.indices.find((q: any) => q.code === item.code)]">
          <strong :class="changeClass(quote?.pctChg)">{{ number(quote?.close) }}</strong>
          <div class="index-bottom">
            <span :class="changeClass(quote?.pctChg)">
              {{
                quote?.pctChg != null && quote.pctChg !== ''
                  ? (Number(quote.pctChg) > 0 ? '+' : '') + number(quote.pctChg) + '%'
                  : overview.version == null
                    ? '加载中'
                    : '当日暂无'
              }}
            </span>
          </div>
        </template>
      </button>
      <button class="breadth" @click="expanded = !expanded" :aria-expanded="expanded">
        <template v-if="marketGroup">
          <span>
            {{ marketGroup.asset }}
            <b class="up">涨 {{ marketGroup.up }}</b>
            <b class="down">跌 {{ marketGroup.down }}</b>
          </span>
          <div class="ratio">
            <i :style="{ flex: marketGroup.up }" />
            <i :style="{ flex: marketGroup.flat }" />
            <i :style="{ flex: marketGroup.down }" />
          </div>
          <small>平 {{ marketGroup.flat }} · 停牌 {{ marketGroup.paused }} · 详情</small>
        </template>
        <span v-else>当日暂无行情</span>
      </button>
    </section>
    <div v-if="marketSnapshot?.date" class="coverage-strip">
      <span class="session-label">
        {{ marketSnapshot.date === marketSnapshot.latest ? '盘后行情' : '历史行情' }}
      </span>
      <span v-for="kind in ['1', '5', '2']" :key="kind" class="asset-coverage">
        <i :class="{ partial: marketSnapshot.coverage[kind].missing !== 0 }" />
        {{ marketSnapshot.coverage[kind].asset }}
        <b>{{ coverageText(marketSnapshot.coverage[kind]) }}</b>
        <em v-if="marketSnapshot.coverage[kind].missing">缺 {{ marketSnapshot.coverage[kind].missing }}</em>
      </span>
      <span v-if="marketSnapshot.unknown" class="gap-warning">未分类 {{ marketSnapshot.unknown }}</span>
      <button class="text-button" @click="showQuality">
        数据质量
        <ChevronRight :size="13" />
      </button>
    </div>
    <p v-if="marketSnapshot?.reason" class="market-stats-note">{{ marketSnapshot.reason }}</p>
    <section class="panel market-summary" v-if="expanded" aria-label="同日市场统计">
      <div class="panel-title">
        <h2>行情日期 · {{ marketSnapshot?.date || (overview.version == null ? '加载中' : '待核验') }}</h2>
        <button
          class="button"
          :disabled="!marketSnapshot?.previous || desk.session.busy.value"
          @click="action(() => desk.loadOverview(marketSnapshot.previous))"
        >
          上一交易日
        </button>
        <button v-if="desk.market.marketDay.value" class="button" @click="action(() => desk.loadOverview(''))">
          回到最新
        </button>
        <label>
          统计资产
          <select v-model="marketAsset" aria-label="统计资产">
            <option value="1">A 股</option>
            <option value="5">ETF</option>
          </select>
        </label>
      </div>
      <template v-if="marketGroup">
        <div class="breadth-stats">
          <span>
            <small>已入库 / 成员</small>
            <strong>
              {{ number(marketGroup.members, 0) }} / {{ number(marketSnapshot.coverage[marketAsset].expected, 0) }}
            </strong>
          </span>
          <span>
            <small>上涨</small>
            <strong class="up">{{ number(marketGroup.up, 0) }}</strong>
          </span>
          <span>
            <small>下跌</small>
            <strong class="down">{{ number(marketGroup.down, 0) }}</strong>
          </span>
          <span>
            <small>平盘</small>
            <strong>{{ number(marketGroup.flat, 0) }}</strong>
          </span>
          <span>
            <small>停牌</small>
            <strong>{{ number(marketGroup.paused, 0) }}</strong>
          </span>
          <span>
            <small>已知成交额</small>
            <strong>
              {{ number(Number(marketGroup.amount) / 100000000) }}
              <em>亿元</em>
            </strong>
          </span>
        </div>
        <p class="market-stats-note">
          {{ marketGroup.trading }} 个交易 · 涨跌缺值 {{ marketGroup.unknown_change }} · 状态未知
          {{ marketGroup.unknown_status }} · 交易成交额缺值
          {{ marketGroup.missing_amount }}；不把缺值当成零。类型按当前档案，涨跌按来源 pctChg；停牌不参与排行。
        </p>
        <details class="market-movers">
          <summary>当日异动 · 查看前 10 名</summary>
          <div class="inline-form">
            <label>
              榜单
              <select v-model="marketRanking" aria-label="市场榜单">
                <option value="gainers">涨幅榜</option>
                <option value="losers">跌幅榜</option>
                <option value="turnover">成交额榜</option>
              </select>
            </label>
            <span class="subtle">{{ marketSnapshot.date }} · {{ marketGroup.asset }} · 同值按代码升序</span>
          </div>
          <div class="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>证券</th>
                  <th>收盘价（元）</th>
                  <th>涨跌幅</th>
                  <th>成交额（亿元）</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in marketMovers" :key="item.code">
                  <td>
                    <button class="text-button" @click="action(() => showMarketMover(item))">
                      {{ item.code_name }} · {{ item.code }}
                    </button>
                  </td>
                  <td>{{ number(item.close, item.type === '5' ? 3 : 2) }}</td>
                  <td :class="changeClass(item.pctChg)">
                    {{
                      item.pctChg === '' || item.pctChg === null || item.pctChg === undefined
                        ? '—'
                        : number(item.pctChg) + '%'
                    }}
                  </td>
                  <td>
                    {{
                      item.amount === '' || item.amount === null || item.amount === undefined
                        ? '—'
                        : number(Number(item.amount) / 100000000)
                    }}
                  </td>
                </tr>
              </tbody>
            </table>
            <div v-if="!marketMovers.length" class="empty">本资产当日没有符合该榜单条件的证券。</div>
          </div>
        </details>
        <p class="market-stats-note">
          {{ marketSnapshot.note }} · 证券池版本 {{ marketSnapshot.pool_version }} · 数据版本
          {{ marketSnapshot.version }}
        </p>
      </template>
      <p v-else class="market-stats-note">
        {{ marketSnapshot?.date ? '当日该资产暂无可用行情，可单独查看上一交易日。' : '请先核验交易日历。' }}
      </p>
      <div class="coverage-line">
        <Database :size="13" />
        <span>
          {{ number(availableCount, 0) }} 条已发布日线修订 · 当日 17:30 后按交易日历切换。个股报价与 K
          线保留各自的日期，不随市场统计回看。
        </span>
      </div>
    </section>
    <div class="market-layout">
      <SecuritiesPanel />
      <QuotePanel />
    </div>
  </div>
</template>
