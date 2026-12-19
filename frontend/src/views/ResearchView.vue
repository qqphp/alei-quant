<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import RunConfig from './RunConfig.vue'
import RunReport from './RunReport.vue'
import RunHistory from './RunHistory.vue'
import ParameterStudy from './ParameterStudy.vue'
import ResearchHelp from './ResearchHelp.vue'
const desk = useWorkspace()

const { mode, runTotal } = desk.research
const modes = [
  { id: 'report', name: '回测工作区' },
  { id: 'history', name: '历史与对比' },
  { id: 'study', name: '分段参数研究' },
  { id: 'help', name: '使用说明' },
] as const
</script>
<template>
  <div>
    <div class="section-tabs">
      <button v-for="item in modes" :key="item.id" :class="{ active: mode === item.id }" @click="mode = item.id">
        {{ item.name }}
        <small v-if="item.id === 'history'">{{ runTotal }}</small>
      </button>
    </div>
    <RunHistory v-if="mode === 'history'" />
    <ResearchHelp v-else-if="mode === 'help'" />
    <div v-else class="research-layout">
      <RunConfig />
      <RunReport v-if="mode === 'report'" />
      <ParameterStudy v-else />
    </div>
  </div>
</template>

<style scoped>
@media (max-width: 400px) {
  .section-tabs {
    gap: 4px;
    justify-content: space-between;
  }
  .section-tabs button:not(.button) {
    padding-inline: 0;
    font-size: 12px;
  }
}
</style>
