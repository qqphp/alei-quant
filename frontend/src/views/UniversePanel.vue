<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { computed } from 'vue'
import { ArrowUpRight, ChevronLeft, ChevronRight } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy } = desk.session

const {
  backfill,
  submitBackfill,
  universeDay,
  universeQuery,
  universePage,
  universeData,
  universeCoverage,
  universeExportUrl,
  loadUniverse,
  checkUniverseCoverage,
  fillUniverse,
} = desk.data

const invalidRange = computed(
  () => !backfill.value.start || !backfill.value.end || backfill.value.start > backfill.value.end
)

function readPool(page?: number) {
  if (page === undefined) universeData.value = { data: [], total: 0 }
  universePage.value = page ?? 1
  void action(loadUniverse)
}
</script>
<template>
  <div class="stack">
    <section class="panel backfill-panel">
      <div class="panel-title">
        <h2>历史数据回填</h2>
        <span class="tag">手动任务 · A 股日线</span>
      </div>
      <div class="backfill-body">
        <div class="inline-form">
          <label>
            回填开始日
            <input type="date" v-model="backfill.start" :max="backfill.end" />
          </label>
          <label>
            截止日
            <input type="date" v-model="backfill.end" :min="backfill.start" />
          </label>
        </div>
        <p class="form-note">此区间用于行情回填与下方的证券池覆盖检查。任务进度可在任务队列中查看。</p>
        <div class="backfill-options">
          <article>
            <h3>按结束日名单</h3>
            <p>按区间结束日的 A 股名单回填该区间日线。只覆盖这份名单，不代表多年全市场完整。</p>
            <button
              type="button"
              class="button"
              :disabled="busy || invalidRange"
              @click="action(() => submitBackfill(false))"
            >
              按结束日名单回填
              <ArrowUpRight :size="13" />
            </button>
          </article>
          <article>
            <h3>按历史成员</h3>
            <p>按区间各交易日的历史证券池回填，包含后来退市的成员；要求每日证券池快照完整。</p>
            <button
              type="button"
              class="button"
              :disabled="busy || invalidRange"
              @click="action(() => submitBackfill(true))"
            >
              按历史成员回填
              <ArrowUpRight :size="13" />
            </button>
          </article>
        </div>
        <details class="sync-details">
          <summary>数据范围说明</summary>
          <p class="form-note">
            资产类型按固定版本档案；缺档案时使用该版本已发布的 ETF 日线接口或已核验的交易所代码分类。其他未知成员仍停止。ETF 日线从 2023 年起可在数据质量中按区间补采。
          </p>
        </details>
      </div>
    </section>
    <section class="panel">
      <div class="panel-title">
        <h2>历史证券池</h2>
        <span class="subtle">有效成员 / 交易状态</span>
      </div>
      <div class="inline-form dataset-form">
        <button class="button" :disabled="busy || invalidRange" @click="action(checkUniverseCoverage)">
          检查回填区间证券池覆盖
        </button>
        <button class="button" :disabled="busy || invalidRange" @click="action(fillUniverse)">
          回填历史证券池
        </button>
      </div>
      <p v-if="universeCoverage" class="research-caption">
        {{ universeCoverage.start }} → {{ universeCoverage.end }}：{{ universeCoverage.published_days }} /
        {{ universeCoverage.trading_days }} 个交易日已发布；{{
          universeCoverage.complete
            ? '区间快照齐全'
            : '缺少 ' +
              universeCoverage.missing_days.length +
              ' 日，前几个：' +
              universeCoverage.missing_days.slice(0, 5).join('、')
        }}。数据版本 {{ universeCoverage.version }}；不表示行情已完整。
      </p>
      <form class="inline-form dataset-form" @submit.prevent="readPool()">
        <label>
          证券池日期
          <input type="date" v-model="universeDay" />
        </label>
        <input v-model="universeQuery" placeholder="返回名称或证券代码" aria-label="返回名称或证券代码" />
        <button class="button" :disabled="busy">读取当日证券池</button>
        <a v-if="universeData.day" class="button" :href="universeExportUrl">导出当日完整 CSV</a>
      </form>
      <template v-if="universeData.day">
        <p class="research-caption">
          {{ universeData.day }} · {{ universeData.members }} 个有效成员 · 匹配 {{ universeData.total }} 个 ·
          快照批次 {{ universeData.source_batch }} · 数据版本 {{ universeData.version }}。
          <span v-if="universeData.missing_name_count">名称缺失 {{ universeData.missing_name_count }} 个。</span>
          <span v-if="universeData.excluded_aliases?.length">已排除重复代码 {{ universeData.excluded_aliases.join('、') }}。</span>
          {{ universeData.note }}
        </p>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>证券代码</th>
                <th>来源回溯名称</th>
                <th>来源交易状态</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in universeData.data" :key="row.code">
                <td>{{ row.code }}</td>
                <td>{{ row.code_name || '来源未提供名称' }}</td>
                <td>{{ row.tradeStatus === '1' ? '交易' : '停牌' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="pagination">
          <span>{{ universePage }} / {{ Math.max(1, Math.ceil(universeData.total / 100)) }}</span>
          <button
            :disabled="universePage <= 1 || busy"
            aria-label="证券池上一页"
            @click="readPool(universePage - 1)"
          >
            <ChevronLeft :size="16" />
          </button>
          <button
            :disabled="universePage * 100 >= universeData.total || busy"
            aria-label="证券池下一页"
            @click="readPool(universePage + 1)"
          >
            <ChevronRight :size="16" />
          </button>
        </div>
      </template>
      <p v-else class="empty">按明确交易日读取；缺少快照时停止，不借用当前或相邻日名单。</p>
    </section>
  </div>
</template>
