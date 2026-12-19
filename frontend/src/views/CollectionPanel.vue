<script setup lang="ts">
import { frequencyNames } from '../composables/fields'
import { useWorkspace } from '../composables/workspace'
import { ArrowUpRight, RefreshCw } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy, catalogue } = desk.session
const { method, endpointArgs, collect, selectedEndpoint, submitCollection, submitOperation } = desk.data

const labels: Record<string, string> = {
  code: '证券代码',
  code_name: '证券名称',
  fields: '返回字段（逗号分隔）',
  year: '年份',
  quarter: '季度',
  yearType: '日期口径',
  date: '日期',
  day: '证券池日期',
  start_date: '开始日期',
  end_date: '结束日期',
  frequency: '行情周期',
  adjustflag: '复权方式',
}
function inputType(name: string) {
  if (['start_date', 'end_date', 'date', 'day'].includes(name)) {
    if (selectedEndpoint.value.dataset === 'money_month') return 'month'
    if (selectedEndpoint.value.dataset !== 'money_year') return 'date'
  }
  return 'text'
}

function selectFrequency(event: Event) {
  const frequency = (event.target as HTMLSelectElement).value
  endpointArgs.value.frequency = frequency
  if (frequency && frequency !== 'd') delete endpointArgs.value.adjustflag
}
</script>
<template>
  <div class="data-layout">
    <section class="panel">
      <div class="panel-title">
        <h2>行情与参考数据采集</h2>
        <span class="tag">串行通道</span>
      </div>
      <form class="form" @submit.prevent="action(submitCollection)">
        <label>
          证券代码
          <textarea v-model="collect.codes" rows="2" required></textarea>
        </label>
        <div class="form-pair">
          <label>
            起始日期
            <input type="date" required :max="collect.end" v-model="collect.start" />
          </label>
          <label>
            截止日期
            <input type="date" required :min="collect.start" v-model="collect.end" />
          </label>
        </div>
        <label>
          行情频率
          <select v-model="collect.frequency">
            <option value="d">日线</option>
            <option value="w">周线</option>
            <option value="m">月线</option>
            <option v-for="f in ['5', '15', '30', '60']" :value="f">{{ f }} 分钟</option>
          </select>
        </label>
        <p class="form-note">
          同时更新证券资料、交易日历及所选股票的分红/因子。指数没有分钟线。未发布批次不会进入页面或回测。
        </p>
        <button class="button primary" :disabled="busy">
          <RefreshCw :size="14" />
          提交采集任务
        </button>
      </form>
    </section>
    <section class="panel">
      <div class="panel-title">
        <h2>接口采集</h2>
        <span class="subtle">财务 / 行业 / 指数成分 / 宏观</span>
      </div>
      <form class="form" @submit.prevent="action(submitOperation)">
        <label>
          官方方法
          <select v-model="method">
            <option v-for="endpoint in catalogue" :key="endpoint.method" :value="endpoint.method">
              {{ endpoint.label }} · {{ endpoint.method }}
            </option>
          </select>
        </label>
        <div class="parameter-grid">
          <label
            v-for="field in selectedEndpoint?.parameters"
            :key="method + field.name"
            :class="{ wide: field.name === 'fields' }"
          >
            {{ labels[field.name] || field.name }}{{ field.required ? ' *' : '' }}
            <select
              v-if="field.name === 'quarter'"
              :value="endpointArgs.quarter ?? ''"
              @change="endpointArgs.quarter = Number(($event.target as HTMLSelectElement).value) || ''"
            >
              <option value="">默认</option>
              <option v-for="i in 4" :key="i" :value="i">第 {{ i }} 季度</option>
            </select>
            <select
              v-else-if="field.name === 'frequency'"
              :value="endpointArgs.frequency ?? ''"
              @change="selectFrequency($event)"
            >
              <option value="">默认（日线）</option>
              <option v-for="(name, key) in frequencyNames" :key="key" :value="key">{{ name }}</option>
            </select>
            <select
              v-else-if="field.name === 'adjustflag'"
              :disabled="!!endpointArgs.frequency && endpointArgs.frequency !== 'd'"
              :value="endpointArgs.adjustflag ?? ''"
              @change="endpointArgs.adjustflag = ($event.target as HTMLSelectElement).value"
            >
              <option value="">不复权</option>
              <option value="2">前复权对照</option>
              <option value="1">后复权对照</option>
            </select>
            <select
              v-else-if="field.name === 'yearType'"
              :value="endpointArgs.yearType ?? ''"
              @change="endpointArgs.yearType = ($event.target as HTMLSelectElement).value"
            >
              <template v-if="selectedEndpoint.dataset === 'dividends'">
                <option value="">预案公告年份</option>
                <option value="operate">除权除息年份</option>
              </template>
              <template v-else>
                <option value="">公告日期</option>
                <option value="1">生效日期</option>
              </template>
            </select>
            <input
              v-else
              v-model.trim="endpointArgs[field.name]"
              :type="inputType(field.name)"
              :required="field.required"
              :pattern="
                field.name === 'code'
                  ? '(sh|sz)[.][0-9]{6}'
                  : field.name === 'year' || selectedEndpoint.dataset === 'money_year'
                    ? '[0-9]{4}'
                    : undefined
              "
              :placeholder="
                field.name === 'code'
                  ? 'sh.600000'
                  : field.name === 'year' || selectedEndpoint.dataset === 'money_year'
                    ? 'YYYY'
                    : field.default || '使用接口默认值'
              "
            />
          </label>
        </div>
        <p v-if="method === 'query_history_k_data_plus'" class="form-note">
          至少填写 date,code,open,high,low,close,adjustflag，分钟线还需 time。不复权采集会按证券类型和周期补全字段。指数仅支持不复权日、周、月线。
        </p>
        <p v-if="['query_deposit_rate_data', 'query_loan_rate_data'].includes(method)" class="form-note">
          基准利率数据仅更新至 2015 年。请选取历史日期，2016 年起的区间会返回空结果。
        </p>
        <details>
          <summary>查看接口参数</summary>
          <code class="signature">{{ selectedEndpoint?.signature }}</code>
          <pre>{{ JSON.stringify(endpointArgs, null, 2) }}</pre>
        </details>
        <div class="inline-form">
          <button class="button primary" :disabled="busy || !selectedEndpoint">提交接口采集</button>
          <a :href="selectedEndpoint?.url" target="_blank" rel="noreferrer" class="text-button">
            官方字段说明
            <ArrowUpRight :size="13" />
          </a>
        </div>
      </form>
    </section>
  </div>
</template>
