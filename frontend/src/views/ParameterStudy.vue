<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { percent } from '../api'
import { statusNames, changeClass } from '../composables/fields'
const desk = useWorkspace()
const { action, busy } = desk.session

const {
  modelParameters,
  researchList,
  researchId,
  research,
  researchName,
  candidateText,
  researchIntervals,
  stageNames,
  researchReady,
  showReport,
  loadResearch,
  createResearch,
  lockResearch,
  loadStudies,
} = desk.research
</script>
<template>
  <section class="panel">
    <div class="panel-title">
      <h2>分段参数研究</h2>
      <span class="tag">训练 → 验证 → 锁定 → 样本外</span>
    </div>
    <details class="research-editor">
      <summary>创建一项参数研究</summary>
      <div class="form">
        <label>
          研究名称
          <input v-model="researchName" maxlength="100" />
        </label>
        <div class="form-pair" v-for="(interval, key) in researchIntervals" :key="key">
          <label>
            {{ stageNames[key] }}开始
            <input v-model="interval.start" type="date" />
          </label>
          <label>
            {{ stageNames[key] }}结束
            <input v-model="interval.end" type="date" />
          </label>
        </div>
        <label>
          候选参数（JSON 数组，每项一组）
          <textarea v-model="candidateText" rows="5" placeholder='[{"exposure":0.8},{"exposure":0.95}]' />
        </label>
        <button class="button" @click="candidateText = JSON.stringify([modelParameters], null, 2)">
          填入当前模型参数
        </button>
        <p class="form-note">
          使用研究配置中的模型、股票池、资金及费用配置。三个区间依次排列且不重叠，每段独立初始资金、不继承持仓。一次最多
          20 组；先运行全部训练与验证，再选择一组锁定并运行样本外。重新查看已知历史不能证明它从未被用于调参。
        </p>
        <button class="button primary" :disabled="busy" @click="action(createResearch)">创建训练与验证任务</button>
      </div>
    </details>
    <div class="inline-form dataset-form">
      <select v-model="researchId" aria-label="选择参数研究" @change="action(loadResearch)">
        <option value="">选择已保存研究</option>
        <option v-for="item in researchList" :key="item.id" :value="item.id">
          {{ item.name }} · {{ item.id.slice(0, 8) }}
        </option>
      </select>
      <button
        class="button"
        @click="
          action(async () => {
            await loadStudies()
            await loadResearch()
          })
        "
      >
        刷新研究
      </button>
    </div>
    <template v-if="research">
      <p class="research-caption">
        数据版本 {{ research.data_version }} · 引擎 {{ research.engine_version }} ·
        {{ research.selected === null ? '尚未锁定参数' : '已锁定候选 ' + (research.selected + 1) }}
      </p>
      <p class="research-caption" v-for="(interval, key) in research.intervals" :key="key">
        {{ stageNames[key] }}：{{ interval.start }} → {{ interval.end }}
      </p>
      <div class="table-scroll">
        <table>
          <thead>
            <tr>
              <th>候选 / 参数</th>
              <th>区间</th>
              <th>状态</th>
              <th>总收益</th>
              <th>最大回撤</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in research.runs" :key="row.run_id">
              <td>{{ row.candidate + 1 }} · {{ JSON.stringify(research.candidates[row.candidate]) }}</td>
              <td>{{ stageNames[row.stage] }}</td>
              <td>
                <span class="status" :class="row.status">{{ statusNames[row.status] }}</span>
                <small v-if="row.error">{{ row.error }}</small>
              </td>
              <td :class="changeClass(row.metrics?.total_return)">{{ percent(row.metrics?.total_return) }}</td>
              <td>{{ percent(row.metrics?.max_drawdown) }}</td>
              <td>
                <button class="text-button" @click="action(() => showReport(row.run_id))">报告</button>
                <button
                  v-if="row.stage === 'validation' && research.selected === null"
                  class="button"
                  :disabled="busy || !researchReady"
                  @click="action(() => lockResearch(row.candidate))"
                >
                  锁定此组并运行样本外
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </section>
</template>
