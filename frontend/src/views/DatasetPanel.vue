<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { computed } from 'vue'
import {
  financeNames,
  fieldLabel,
  fieldDescription,
  fieldUnit,
  sourceCell,
  rowFields,
} from '../composables/fields'
import { ChevronLeft, ChevronRight } from '@lucide/vue'
const desk = useWorkspace()
const { action, catalogue } = desk.session

const { dataset, datasetCode, datasetData, datasetPage, datasetExportUrl, resetDataset, loadDataset } = desk.data

const columns = computed(() => rowFields(datasetData.value.data))
const datasetNames = {
  official_actions: 'ETF 公告权益（补充来源）',
  industry: '行业',
  sz50: '上证 50 成分',
  hs300: '沪深 300 成分',
  zz500: '中证 500 成分',
  ...financeNames,
  deposit_rate: '存款利率',
  loan_rate: '贷款利率',
  reserve_ratio: '准备金率',
  money_month: '月货币供应量',
  money_year: '年货币供应量',
}

function selectDataset() {
  resetDataset()
  if (['deposit_rate', 'loan_rate', 'reserve_ratio', 'money_month', 'money_year'].includes(dataset.value))
    datasetCode.value = ''
}
function queryPage(page?: number) {
  if (page === undefined) resetDataset()
  datasetPage.value = page ?? 1
  void action(loadDataset)
}
</script>
<template>
  <section class="panel">
    <div class="panel-title">
      <h2>入库数据浏览</h2>
      <span class="subtle">保留来源字段，单页最多 100 行</span>
    </div>
    <form class="inline-form dataset-form" @submit.prevent="queryPage()">
      <select v-model="dataset" aria-label="入库数据集" @change="selectDataset">
        <option v-for="(label, name) in datasetNames" :key="name" :value="name">{{ label }}</option>
      </select>
      <input
        aria-label="证券代码"
        v-model="datasetCode"
        placeholder="证券代码，宏观数据留空"
        @input="resetDataset"
      />
      <button class="button">读取本地数据</button>
      <a class="button" :href="datasetExportUrl">导出全部 CSV</a>
      <span class="subtle">{{ datasetData.total }} 行</span>
    </form>
    <p class="research-caption">
      按官方字段说明显示中文名称，保留来源原值；不同接口的百分数与小数比例口径可能不同，未明确的单位不猜测转换。
    </p>
    <div v-if="datasetData.historical_support" class="macro-support">
      <h3>{{ datasetData.historical_support.label }}</h3>
      <p>{{ datasetData.historical_support.reason }}</p>
      <p class="subtle">
        固定数据版本 {{ datasetData.version }} · {{ datasetData.historical_support.rows }} 条来源记录 · 来源末期
        {{ datasetData.historical_support.latest_period || '未提供' }}
        <template v-if="datasetData.historical_support.latest_effectiveDate">
          · 最后执行日期 {{ datasetData.historical_support.latest_effectiveDate }}
        </template>
        · 日期无效/缺失字段 {{ datasetData.historical_support.invalid_clock_fields }}
      </p>
      <p class="subtle">{{ datasetData.historical_support.note }}</p>
      <details class="detail-fold">
        <summary>本版本全部记录的数值覆盖</summary>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>来源字段</th>
                <th>有效数值</th>
                <th>空值</th>
                <th>非法数值</th>
                <th>有效零值</th>
                <th>最近有效数值期</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(counts, field) in datasetData.historical_support.values" :key="field">
                <td>
                  {{ fieldLabel(String(field)) }}
                  <small>{{ field }}</small>
                </td>
                <td>{{ counts.valid }}</td>
                <td>{{ counts.missing }}</td>
                <td>{{ counts.invalid }}</td>
                <td>{{ counts.zero }}</td>
                <td>{{ counts.latest_valid_period || '无有效数值' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>
    </div>
    <details v-if="datasetData.data.length && dataset !== 'official_actions'" class="detail-fold">
      <summary>字段说明与来源</summary>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>来源字段</th>
              <th>中文名称</th>
              <th>单位 / 数值口径</th>
              <th>含义</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="field in columns" :key="field">
              <td>
                <code>{{ field }}</code>
              </td>
              <td>{{ fieldLabel(field) }}</td>
              <td>{{ fieldUnit(field) }}</td>
              <td>{{ fieldDescription(field) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <a
        v-if="catalogue.find((endpoint) => endpoint.dataset === dataset)?.url"
        :href="catalogue.find((endpoint) => endpoint.dataset === dataset)?.url"
        target="_blank"
        rel="noreferrer"
        class="text-button"
      >
        查看该接口官方字段说明
      </a>
    </details>
    <div v-if="datasetData.data.length" class="table-scroll">
      <table>
        <thead>
          <tr>
            <th v-for="field in columns" :title="fieldDescription(field)">
              {{ fieldLabel(field, dataset === 'official_actions') }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, i) in datasetData.data" :key="i">
            <td v-for="field in columns">{{ sourceCell(row[field]) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-else class="empty">选择数据集和证券后读取，未采集的数据不会显示为零。</div>
    <div class="pagination">
      <span>
        {{ datasetPage }} / {{ Math.max(1, Math.ceil(datasetData.total / 100)) }} · 数据版本
        {{ datasetData.version || '—' }}
      </span>
      <button :disabled="datasetPage <= 1" aria-label="数据上一页" @click="queryPage(datasetPage - 1)">
        <ChevronLeft :size="16" />
      </button>
      <button
        :disabled="datasetPage * 100 >= datasetData.total"
        aria-label="数据下一页"
        @click="queryPage(datasetPage + 1)"
      >
        <ChevronRight :size="16" />
      </button>
    </div>
  </section>
</template>
