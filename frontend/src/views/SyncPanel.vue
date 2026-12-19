<script setup lang="ts">
import { useWorkspace } from '../composables/workspace'
const desk = useWorkspace()
const { action, busy } = desk.session
const { sync, syncReady, syncCodes, saveSync } = desk.data
</script>
<template>
  <section class="panel sync-panel">
    <div class="panel-title">
      <h2>本机定时同步</h2>
      <span class="tag">北京时间 · Asia/Shanghai</span>
    </div>
    <form v-if="syncReady" class="form sync-form" @submit.prevent="action(saveSync)">
      <div class="sync-toggle-row">
        <label class="sync-toggle">
          <input type="checkbox" role="switch" v-model="sync.enabled" />
          <span>启用定时更新</span>
        </label>
        <span class="tag" :class="{ 'sync-enabled': sync.enabled }">
          {{ sync.enabled ? '已开启' : '已暂停' }} · 保存后生效
        </span>
      </div>
      <p class="form-note">后台工作进程停止期间暂停，重启后从上次完成的位置继续补采。</p>
      <label>
        公司行动 / 财务 / 多周期证券范围
        <textarea
          v-model="syncCodes"
          rows="2"
          placeholder="例如：sh.600000, sz.000001, sh.600519"
          aria-describedby="sync-scope-note"
        ></textarea>
      </label>
      <p id="sync-scope-note" class="form-note">
        代码用逗号、空格或换行分隔；同步时会合并自选证券。A 股 / ETF 日线与主要指数按就绪日自动更新。
      </p>
      <div class="sync-frequency-groups">
        <fieldset>
          <legend>周线与月线</legend>
          <div class="sync-options">
            <label v-for="f in ['w', 'm']" :key="f">
              <input type="checkbox" :value="f" v-model="sync.periods" />
              {{ f === 'w' ? '周线' : '月线' }}
            </label>
          </div>
        </fieldset>
        <fieldset>
          <legend>分钟线</legend>
          <div class="sync-options">
            <label v-for="f in ['5', '15', '30', '60']" :key="f">
              <input type="checkbox" :value="f" v-model="sync.minutes" />
              {{ f }} 分钟
            </label>
          </div>
        </fieldset>
      </div>
      <details class="sync-details">
        <summary>更新时间与补采规则</summary>
        <p class="form-note">
          参考资料每日、因子 18:10 后、财务次日 01:40 后、分钟 20:10
          后、周线周六、月线次月首日。日线、证券池、指数及分钟按各自水位从最早欠缺日起分批补采。首次无水位仅取最新就绪日，更早历史用区间回填。达到本机预算后次日自动续跑；接口失败保留日志供手动重跑。开启自动同步后，上海时间 20:30 起核验并补采近 5 个交易日，周五覆盖近 30 个交易日，每月 1 日核验 2023 年以来的日线并抽查历史证券池。
        </p>
      </details>
      <div class="sync-actions">
        <span class="form-note">修改后需保存，设置才会生效。</span>
        <button type="submit" class="button primary" :disabled="busy">保存同步设置</button>
      </div>
    </form>
    <p class="empty" v-else>正在读取同步配置…</p>
  </section>
</template>
