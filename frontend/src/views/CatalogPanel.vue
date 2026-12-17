<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
import { computed, ref } from 'vue'
import { number } from '../api'
const desk = useWorkspace()
const { catalogue } = desk.session

const query = ref('')
const filtered = computed(() =>
  catalogue.value.filter((item) =>
    (item.label + ' ' + item.method).toLowerCase().includes(query.value.trim().toLowerCase())
  )
)
</script>
<template>
  <section class="panel">
    <div class="panel-title">
      <h2>接口覆盖目录</h2>
      <input type="search" v-model="query" placeholder="搜索接口名称或方法" aria-label="搜索接口" />
      <span class="subtle">已返回样本不等于全部历史完整</span>
    </div>
    <p class="research-caption">
      采集非空发布只证明本地取得样本。覆盖按数据集累计来源修订与末期统计，多方法可能共用数据集；不是去重行情数，也不是全区间完成。历史用途、源不支持与待验证范围分别列明。
    </p>
    <div class="table-scroll">
      <table class="interface-matrix">
        <colgroup>
          <col
            v-for="(width, i) in ['7%', '18%', '7%', '13%', '7%', '20%', '12%', '16%']"
            :key="i"
            :style="{ width }"
          />
        </colgroup>
        <thead>
          <tr>
            <th>数据族</th>
            <th>方法</th>
            <th>本地数据集</th>
            <th>采集证据</th>
            <th>最新返回行数</th>
            <th>来源覆盖</th>
            <th>历史读取方式</th>
            <th>说明与边界</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="endpoint in filtered" :key="endpoint.method">
            <td>{{ endpoint.label }}</td>
            <td>
              <a :href="endpoint.url" target="_blank" rel="noreferrer" class="mono">{{ endpoint.method }}</a>
            </td>
            <td>{{ endpoint.dataset }}</td>
            <td>
              <span
                class="status"
                :class="
                  endpoint.capabilities.collection_status === 'verified'
                    ? 'completed'
                    : endpoint.capabilities.collection_status === 'partial'
                      ? 'waiting'
                      : 'queued'
                "
              >
                {{ endpoint.capabilities.collection_label }}
              </span>
              <small>
                {{ endpoint.capabilities.collection_evidence.published_batches }} 个发布批次 ·
                {{ endpoint.capabilities.collection_evidence.nonempty_batches }} 个非空批次
              </small>
            </td>
            <td>{{ endpoint.verification?.row_count ?? '—' }}</td>
            <td>
              <span
                class="status"
                :class="endpoint.capabilities.coverage_status === 'partial' ? 'waiting' : 'queued'"
              >
                {{ endpoint.capabilities.coverage_label }}
              </span>
              <small v-for="item in endpoint.capabilities.source_coverage" :key="item.dataset">
                {{ item.dataset }} · {{ number(item.revisions, 0) }} 个源修订 · 末期
                {{ item.latest || '无期间字段' }}
              </small>
            </td>
            <td>{{ endpoint.capabilities.strategy_access }}</td>
            <td>
              <details>
                <summary>查看支持范围</summary>
                <p>{{ endpoint.capabilities.scope }}</p>
                <p v-if="endpoint.historical_support">{{ endpoint.historical_support.reason }}</p>
                <p v-if="endpoint.capabilities.source_unsupported.length">
                  源不支持：{{ endpoint.capabilities.source_unsupported.join('、') }}
                </p>
                <p v-if="endpoint.capabilities.pending_verification.length">
                  待验证：{{ endpoint.capabilities.pending_verification.join('、') }}
                </p>
                <p>{{ endpoint.historical_note }}</p>
              </details>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
