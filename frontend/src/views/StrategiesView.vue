<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { computed, ref } from 'vue'
import { frequencyNames } from '../composables/fields'
import { localAccess } from '../api'
import { ArrowUpRight, FolderPlus, Plus, ChartCandlestick } from '@lucide/vue'
const desk = useWorkspace()
const { action, busy, tab } = desk.session

const { installedPath, activeStrategy, strategies, installStrategy, toggleStrategy } = desk.models
const { mode } = desk.research
const filter = ref('全部模型'),
  installOpen = ref(false)
const visible = computed(() =>
  strategies.value.filter((item) => filter.value === '全部模型' || item.enabled === (filter.value === '已启用'))
)

function configure(digest: string) {
  mode.value = 'report'
  activeStrategy.value = digest
  tab.value = 'research'
}
</script>
<template>
  <div class="stack">
    <div class="section-tabs">
      <button
        v-for="choice in ['全部模型', '已启用', '已停用']"
        :key="choice"
        :class="{ active: filter === choice }"
        @click="filter = choice"
      >
        {{ choice }}
      </button>
      <button v-if="localAccess" class="button primary" @click="installOpen = !installOpen">
        <Plus :size="15" />
        安装模型
      </button>
    </div>
    <p v-if="!localAccess && !strategies.length" class="form-note">请先在运行服务的电脑上通过 127.0.0.1 安装模型。</p>
    <section v-if="localAccess && (installOpen || !strategies.length)" class="panel install-panel">
      <div>
        <h2>安装本地 Python 模型</h2>
        <p>仅支持阿雷红变、阿雷绿变。输入包含 manifest.json 和 Python 入口的完整目录路径。</p>
      </div>
      <form class="inline-form" @submit.prevent="action(installStrategy, '模型已安装，版本已固化。')">
        <input v-model="installedPath" placeholder="例如项目下的 strategies\alei_red_change 的完整路径" required />
        <button class="button primary" :disabled="busy">
          <FolderPlus :size="15" />
          安装模型
        </button>
      </form>
      <p class="form-note">独立进程用于故障隔离。请安装自己编写或了解来源的代码。</p>
    </section>
    <div class="strategy-grid">
      <article
        v-for="strategy in visible"
        :key="strategy.digest"
        class="panel strategy-card"
        :class="{ green: strategy.id === 'alei_green_change' }"
      >
        <div class="strategy-icon"><ChartCandlestick :size="22" /></div>
        <div class="card-heading">
          <h2>{{ strategy.manifest.name || strategy.id }}</h2>
          <span class="tag">{{ strategy.enabled ? '已启用' : '已停用' }}</span>
        </div>
        <p>{{ strategy.manifest.description }}</p>
        <dl>
          <div>
            <dt>版本</dt>
            <dd>{{ strategy.version }}</dd>
          </div>
          <div>
            <dt>频率</dt>
            <dd>{{ frequencyNames[strategy.manifest.frequency] || strategy.manifest.frequency }}</dd>
          </div>
          <div>
            <dt>预热</dt>
            <dd>{{ strategy.manifest.lookback }} 根</dd>
          </div>
        </dl>
        <div class="card-foot">
          <code :title="strategy.digest">{{ strategy.digest.slice(0, 12) }}</code>
          <button class="text-button" :disabled="busy" @click="action(() => toggleStrategy(strategy))">
            {{ strategy.enabled ? '停用' : '启用' }}
          </button>
          <button class="button" :disabled="!strategy.enabled" @click="configure(strategy.digest)">
            配置回测
            <ArrowUpRight :size="13" />
          </button>
        </div>
      </article>
    </div>
    <p v-if="!visible.length && strategies.length" class="panel empty">当前分类下没有模型。</p>
  </div>
</template>
