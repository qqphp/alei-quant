<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { ref } from 'vue'
import { number, api } from '../api'
import { changeClass } from '../composables/fields'
import { ArrowDownToLine, ChevronLeft, ChevronRight, Search, Star } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy } = desk.session
const {
  instruments,
  total,
  page,
  query,
  instrumentType,
  withBars,
  watchOnly,
  sort,
  direction,
  selected,
  screening,
  savedFilters,
  selectedFilter,
  filterName,
  loadStocks,
  saveFilter,
  applyFilter,
  chooseStock,
  toggleWatch,
  orderBy,
  loadFilters,
} = desk.market

const filtersPanel = ref<HTMLDetailsElement>()

function searchPage(value: number) {
  page.value = value
  if (filtersPanel.value) filtersPanel.value.open = false
  void action(loadStocks)
}
</script>
<template>
  <section class="panel securities">
    <div class="panel-title">
      <h2>证券池</h2>
      <span class="tag">{{ total }} 个</span>
    </div>
    <form class="search" @submit.prevent="searchPage(1)">
      <Search :size="16" />
      <input v-model="query" placeholder="搜索名称或证券代码" aria-label="搜索名称或证券代码" />
      <button type="submit">查询</button>
    </form>
    <div class="list-filters">
      <select v-model="instrumentType" aria-label="证券类型" @change="searchPage(1)">
        <option value="">全部类型</option>
        <option value="1">A 股</option>
        <option value="2">指数</option>
        <option value="5">ETF</option>
      </select>
      <label>
        <input v-model="withBars" type="checkbox" @change="searchPage(1)" />
        已有行情
      </label>
      <label>
        <input v-model="watchOnly" type="checkbox" @change="searchPage(1)" />
        自选
      </label>
    </div>
    <details class="screening" ref="filtersPanel">
      <summary>估值 / 行业筛选与排行</summary>
      <form class="form" @submit.prevent="searchPage(1)">
        <div class="form-pair">
          <label>
            交易所
            <select v-model="screening.exchange" aria-label="筛选交易所">
              <option value="">全部交易所</option>
              <option value="sh">上海</option>
              <option value="sz">深圳</option>
            </select>
          </label>
          <label>
            当前上市状态
            <select v-model="screening.status" aria-label="筛选上市状态">
              <option value="">全部状态</option>
              <option value="1">上市</option>
              <option value="0">退市</option>
            </select>
          </label>
        </div>
        <div class="form-pair">
          <label>
            PE 下限
            <input type="number" v-model="screening.pe_min" step="any" />
          </label>
          <label>
            PE 上限
            <input type="number" v-model="screening.pe_max" step="any" />
          </label>
          <label>
            PB 下限
            <input type="number" v-model="screening.pb_min" step="any" />
          </label>
          <label>
            PB 上限
            <input type="number" v-model="screening.pb_max" step="any" />
          </label>
        </div>
        <label>
          最低成交额（元）
          <input type="number" v-model="screening.amount_min" min="0" />
        </label>
        <label>
          行业名称
          <input v-model="screening.industry" placeholder="需与入库行业名称一致" />
        </label>
        <div class="form-pair">
          <label>
            排序
            <select v-model="sort">
              <option value="code">证券代码</option>
              <option value="code_name">证券名称</option>
              <option value="close">最新价</option>
              <option value="pctChg">涨跌幅</option>
              <option value="amount">成交额</option>
              <option value="peTTM">PE TTM</option>
              <option value="pbMRQ">市净率</option>
            </select>
          </label>
          <label>
            顺序
            <select v-model="direction">
              <option value="asc">由低到高</option>
              <option value="desc">由高到低</option>
            </select>
          </label>
        </div>
        <button class="button">应用筛选</button>
        <label>
          筛选名称
          <input v-model="filterName" maxlength="80" />
        </label>
        <button type="button" class="button" :disabled="!filterName.trim()" @click="action(saveFilter)">
          保存当前条件
        </button>
        <select v-model="selectedFilter" aria-label="保存的筛选" @change="action(applyFilter)">
          <option value="">选择已保存条件</option>
          <option v-for="item in savedFilters" :value="item.id">{{ item.name }}</option>
        </select>
        <a v-if="selectedFilter" class="button" :href="'/api/filters/' + selectedFilter + '/export'">
          <ArrowDownToLine :size="14" />
          导出已保存条件
        </a>
        <button
          v-if="selectedFilter"
          type="button"
          class="text-button"
          @click="
            action(async () => {
              await api('/filters/' + selectedFilter, 'DELETE')
              selectedFilter = ''
              await loadFilters()
            })
          "
        >
          删除所选条件
        </button>
        <p class="form-note">
          行情排序、估值与成交额筛选只用最近就绪交易日的数据，普通检索展示各证券最新报价。缺少估值字段的证券不会通过相应区间筛选。导出仅包含所选已保存条件；修改条件后请先保存。上市状态来自当前档案，不是历史可交易状态。
        </p>
      </form>
    </details>
    <div class="table-scroll">
      <table class="stock-table">
        <thead>
          <tr>
            <th>
              <button @click="orderBy('code')">
                名称 / 代码
                <span v-if="sort === 'code'">{{ direction === 'asc' ? '↑' : '↓' }}</span>
              </button>
            </th>
            <th>
              <button @click="orderBy('close')">
                最新价
                <span v-if="sort === 'close'">{{ direction === 'asc' ? '↑' : '↓' }}</span>
              </button>
            </th>
            <th>
              <button @click="orderBy('pctChg')">
                涨跌幅
                <span v-if="sort === 'pctChg'">{{ direction === 'asc' ? '↑' : '↓' }}</span>
              </button>
            </th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="item in instruments"
            :key="item.code"
            :class="{ selected: selected?.code === item.code }"
            @click="action(() => chooseStock(item))"
          >
            <td>
              <button class="stock-name" @click.stop="action(() => chooseStock(item))">
                {{ item.code_name }}
              </button>
              <small>{{ item.code }}</small>
              <small v-if="item.quote?.date && item.quote.date !== desk.session.health.value?.market_day">
                {{ item.quote.date }}
              </small>
            </td>
            <td :class="changeClass(item.quote?.pctChg)">
              {{ number(item.quote?.close, item.type === '5' ? 3 : 2) }}
            </td>
            <td :class="changeClass(item.quote?.pctChg)">
              {{ item.quote?.pctChg != null && item.quote.pctChg !== '' ? number(item.quote.pctChg) + '%' : '—' }}
            </td>
            <td>
              <button
                class="icon-button"
                :disabled="busy"
                :aria-label="item.watched ? '移出自选' : '加入自选'"
                @click.stop="action(() => toggleWatch(item))"
              >
                <Star :size="14" :class="{ starred: item.watched }" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!instruments.length" class="empty">
        {{ busy ? '正在加载…' : '暂无匹配证券。' }}可关闭“已有行情”或前往数据中心采集。
      </div>
    </div>
    <div class="pagination">
      <span>{{ page }} / {{ Math.max(1, Math.ceil(total / 30)) }}</span>
      <button :disabled="page <= 1" aria-label="上一页" @click="searchPage(page - 1)">
        <ChevronLeft :size="16" />
      </button>
      <button :disabled="page * 30 >= total" aria-label="下一页" @click="searchPage(page + 1)">
        <ChevronRight :size="16" />
      </button>
    </div>
  </section>
</template>
