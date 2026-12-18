<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'

import { frequencyNames } from '../composables/fields'
import { Play, Settings2 } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy, health } = desk.session
const { activeStrategy, strategies, chosenStrategy, sameClose } = desk.models
const { mode, modelParameters, form, submitRun } = desk.research
</script>
<template>
  <section class="panel config-panel">
    <div class="panel-title">
      <h2>{{ mode === 'study' ? '研究配置' : '新回测配置' }}</h2>
      <Settings2 :size="16" />
    </div>
    <form class="form" @submit.prevent="mode === 'report' && action(submitRun)">
      <label>
        策略版本
        <select v-model="activeStrategy">
          <option v-for="s in strategies.filter((s) => s.enabled)" :key="s.digest" :value="s.digest">
            {{ s.manifest.name || s.id }} · {{ s.version }}
          </option>
        </select>
      </label>
      <p v-if="!chosenStrategy" class="form-note">
        暂无启用的模型。
        <a href="#strategies">前往策略模型</a>
      </p>
      <label>
        证券池
        <textarea required v-model="form.codes" rows="2" placeholder="sh.600000,sz.000001"></textarea>
      </label>
      <details>
        <summary>可用证券与规则区间</summary>
        <p class="form-note">
          支持沪深主板、科创板及创业板 A 股；两板规则区间 {{ health?.backtest_assets?.growth_start }} 至
          {{ health?.backtest_assets?.growth_end }}。同时支持已核验的
          {{ Object.keys(health?.backtest_assets?.etf_codes || {}).join(' / ') || 'ETF 样例' }} 国内股票 ETF；ETF
          区间 {{ health?.backtest_assets?.etf_start }} 至
          {{ health?.backtest_assets?.etf_end }}。固定证券池有选择偏差，报告保留此标记。
        </p>
      </details>
      <div v-if="mode === 'report'" class="form-pair">
        <label>
          开始日期
          <input type="date" :max="form.end" v-model="form.start" min="2023-01-01" required />
        </label>
        <label>
          结束日期
          <input type="date" :min="form.start" :max="health?.market_day" v-model="form.end" required />
        </label>
      </div>
      <label>
        初始资金（元）
        <input type="number" v-model.number="form.capital" min="0.01" step="0.01" max="1000000000000" required />
      </label>
      <label>
        基准代码
        <input v-model="form.benchmark" required />
      </label>
      <div class="form-section">模型参数</div>
      <div class="form-pair">
        <label v-for="(spec, key) in chosenStrategy?.manifest.parameters || {}" :key="key">
          {{ spec.label || key }}
          <select v-if="spec.enum" v-model="modelParameters[key]">
            <option v-for="choice in spec.enum" :value="choice">{{ choice }}</option>
          </select>
          <input v-else-if="spec.type === 'boolean'" type="checkbox" v-model="modelParameters[key]" />
          <input
            v-else-if="['number', 'integer'].includes(spec.type)"
            type="number"
            v-model.number="modelParameters[key]"
            :min="spec.minimum"
            :max="spec.maximum"
            :step="spec.type === 'integer' ? 1 : 'any'"
            required
          />
          <input v-else v-model="modelParameters[key]" />
        </label>
      </div>
      <details>
        <summary>费用与成交假设</summary>
        <p class="form-note">费率和比例填写小数。0.0003 表示万分之三，0.05 表示 5%。</p>
        <div class="form-pair">
          <label>
            佣金费率
            <input type="number" v-model.number="form.commission_rate" max="0.02" step="any" required min="0" />
          </label>
          <label>
            最低佣金（元）
            <input
              type="number"
              v-model.number="form.minimum_commission"
              required
              step="0.01"
              max="10000"
              min="0"
            />
          </label>
          <label>
            股票过户费率
            <input type="number" v-model.number="form.transfer_rate" required step="any" max="0.01" min="0" />
          </label>
          <label>
            滑点比例
            <input v-if="sameClose" type="number" :value="0" readonly aria-label="滑点比例（固定零）" />
            <input v-else type="number" v-model.number="form.slippage" max="0.1" step="any" required min="0" />
          </label>
          <label>
            {{
              ['5', '15', '30', '60'].includes(chosenStrategy?.manifest.frequency)
                ? '前一bar量参与上限'
                : '前日量参与上限'
            }}
            <input type="number" v-model.number="form.participation" required step="any" min="0.000001" max="1" />
          </label>
          <label>
            股票分红固定税率
            <input type="number" v-model.number="form.dividend_tax" required step="any" min="0" max="0.2" />
          </label>
          <label>
            年化无风险利率
            <input type="number" required v-model.number="form.risk_free" step="any" min="0" max="0.2" />
          </label>
        </div>
        <p class="form-note">
          股票印花税按历史日期处理，股息税为固定假设。已核验 ETF
          无印花税/二级过户费，现金分红按公告免税；佣金含规费，最低额按用户合同配置。
        </p>
      </details>
      <button v-if="mode === 'report'" class="button primary full" :disabled="busy || !chosenStrategy">
        <Play :size="15" />
        运行{{ frequencyNames[chosenStrategy?.manifest.frequency] || '日线' }}信号回测
      </button>
    </form>
  </section>
</template>
