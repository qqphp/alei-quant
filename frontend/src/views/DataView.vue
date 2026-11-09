<script setup lang="ts">
import { inject } from 'vue'
import { Activity, ArrowUpRight, ChevronLeft, ChevronRight, Database, Layers3, RefreshCw, X } from '@lucide/vue'
import { WorkspaceKey, type Workspace } from '../composables/workspace'

const workspace = inject(WorkspaceKey) as Workspace
if (!workspace) throw new Error('Workspace not provided')
const {
  tab,
  tabs,
  error,
  instruments,
  sort,
  screening,
  savedFilters,
  marketAsset,
  marketSnapshot,
  marketGroup,
  marketMovers,
  frequency,
  valuationField,
  valuationData,
  jobs,
  runPage,
  jobPage,
  installedPath,
  modelParameters,
  researchList,
  researchName,
  researchIntervals,
  stageNames,
  researchReady,
  financialCategory,
  dataset,
  datasetPage,
  universeDay,
  universeData,
  universeExportUrl,
  datasetExportUrl,
  reportSection,
  reportCurve,
  curveNames,
  tradeChartContext,
  tradeChartPoints,
  reportRows,
  frequencyNames,
  reportIsMinute,
  reportFields,
  reportColumns,
  reportLabels,
  reportCell,
  method,
  collect,
  form,
  polling,
  stockTypes,
  statusNames,
  labels,
  changeClass,
  chosenStrategy,
  sameClose,
  quotes,
  selectedFinancial,
  reportResult,
  reportMetrics,
  reportEtfs,
  reportEtfActions,
  reportGrowth,
  reportCorrections,
  availableCount,
  selectedEndpoint,
  financeNames,
  action,
  loadStocks,
  saveFilter,
  applyFilter,
  chooseStock,
  loadChart,
  loadRuns,
  loadJobs,
  refresh,
  toggleWatch,
  orderBy,
  submitCollection,
  submitOperation,
  focusJob,
  runConfig,
  submitRun,
  showReport,
  showMarketMover,
  showTradeChart,
  compareRuns,
  loadResearch,
  createResearch,
  lockResearch,
  installStrategy,
  toggleStrategy,
  resetDataset,
  loadDataset,
  loadUniverse,
  checkUniverseCoverage,
  fillUniverse,
  saveSync,
  fieldLabel,
  fieldDescription,
  fieldUnit,
  sourceCell,
  rowFields,
  candleOptions,
  equityOptions,
  comparisonOptions,
  notice,
  busy,
  health,
  overview,
  total,
  page,
  query,
  instrumentType,
  withBars,
  watchOnly,
  direction,
  selected,
  detail,
  priceData,
  selectedFilter,
  filterName,
  marketRanking,
  adjustment,
  detailTab,
  indicator,
  focusedJob,
  strategies,
  runs,
  catalogue,
  runTotal,
  jobTotal,
  activeJobs,
  logPage,
  activeStrategy,
  report,
  compared,
  comparison,
  researchId,
  research,
  candidateText,
  datasetCode,
  datasetData,
  sync,
  syncCodes,
  universeQuery,
  universePage,
  universeCoverage,
  reportPage,
  reportPanel,
  tradeChartCode,
  argumentsText,
  number,
  businessCell,
  percent,
  dateTime,
  valuationFields,
  api
} = workspace
</script>

<template>
        <div class="data-summary"><div class="panel"><Database :size="21" /><span><small>本地存储</small><strong>{{ health?.database || '未连接' }}</strong></span></div><div class="panel"><Layers3 :size="21" /><span><small>官方数据方法</small><strong>{{ catalogue.length }} 个</strong></span></div><div class="panel"><Activity :size="21" /><span><small>今日已记请求</small><strong>{{ overview.usage[0]?.requests || 0 }} <em>/ 45,000 预算</em></strong></span></div></div>
        <div class="data-layout"><section class="panel"><div class="panel-title"><h2>行情与参考数据采集</h2><span class="tag">串行通道</span></div><form class="form" @submit.prevent="action(submitCollection)"><label>证券代码<textarea v-model="collect.codes" rows="2" required></textarea></label><div class="form-pair"><label>起始日期<input type="date" v-model="collect.start" /></label><label>截止日期<input type="date" v-model="collect.end" /></label></div><label>行情频率<select v-model="collect.frequency"><option value="d">日线</option><option value="w">周线</option><option value="m">月线</option><option v-for="f in ['5','15','30','60']" :value="f">{{ f }} 分钟</option></select></label><p class="form-note">同时更新证券资料、交易日历及所选股票的分红/因子。指数没有分钟线。未发布批次不会进入页面或回测。</p><button class="button primary" :disabled="busy"><RefreshCw :size="14" />提交采集任务</button></form></section>
          <section class="panel"><div class="panel-title"><h2>接口采集</h2><span class="subtle">财务 / 行业 / 指数成分 / 宏观</span></div><form class="form" @submit.prevent="action(submitOperation)"><label>官方方法<select v-model="method"><option v-for="endpoint in catalogue" :key="endpoint.method" :value="endpoint.method">{{ endpoint.label }} · {{ endpoint.method }}</option></select></label><code class="signature">{{ selectedEndpoint?.signature }}</code><label>参数（JSON）<textarea v-model="argumentsText" rows="5" class="mono" spellcheck="false"></textarea></label><div class="inline-form"><button class="button" :disabled="busy">提交接口采集</button><a :href="selectedEndpoint?.url" target="_blank" rel="noreferrer" class="text-button">官方字段说明<ArrowUpRight :size="13" /></a></div></form></section></div>
        <section class="panel sync-panel">
          <div class="panel-title"><h2>本机定时同步</h2><span class="tag">北京时间 · Asia/Shanghai</span></div>
          <form class="form sync-form" @submit.prevent="action(saveSync)">
            <div class="sync-toggle-row">
              <label class="sync-toggle"><input type="checkbox" role="switch" v-model="sync.enabled" /><span>启用定时更新</span></label>
              <span class="tag" :class="{'sync-enabled':sync.enabled}">{{ sync.enabled?'已开启':'已暂停' }} · 保存后生效</span>
            </div>
            <p class="form-note">后台工作进程停止期间暂停，重启后从上次完成的位置继续补采。</p>
            <label>公司行动 / 财务 / 多周期证券范围<textarea v-model="syncCodes" rows="2" placeholder="例如：sh.600000, sz.000001, sh.600519" aria-describedby="sync-scope-note"></textarea></label>
            <p id="sync-scope-note" class="form-note">代码用逗号、空格或换行分隔；同步时会合并自选证券。A 股 / ETF 日线与主要指数按就绪日自动更新。</p>
            <div class="sync-frequency-groups">
              <fieldset><legend>周线与月线</legend><div class="sync-options"><label v-for="f in ['w','m']" :key="f"><input type="checkbox" :value="f" v-model="sync.periods" />{{ f==='w'?'周线':'月线' }}</label></div></fieldset>
              <fieldset><legend>分钟线</legend><div class="sync-options"><label v-for="f in ['5','15','30','60']" :key="f"><input type="checkbox" :value="f" v-model="sync.minutes" />{{ f }} 分钟</label></div></fieldset>
            </div>
            <details class="sync-details"><summary>更新时间与补采规则</summary><p class="form-note">参考资料每日、因子 18:10 后、财务次日 01:40 后、分钟 20:10 后、周线周六、月线次月首日。日线、证券池、指数及分钟按各自水位从最早欠缺日起分批补采。首次无水位仅取最新就绪日，更早历史用区间回填。达到本机预算后次日自动续跑；接口失败保留日志供手动重跑。</p></details>
            <div class="sync-actions"><span class="form-note">修改后需保存，设置才会生效。</span><button type="submit" class="button primary" :disabled="busy">保存同步设置</button></div>
          </form>
        </section>
        <section class="panel backfill-panel">
          <div class="panel-title"><h2>历史数据回填</h2><span class="tag">手动任务 · A 股日线</span></div>
          <div class="backfill-body">
            <p class="backfill-range">回填区间 <strong>{{ collect.start }}</strong><span>至</span><strong>{{ collect.end }}</strong></p>
            <p class="form-note">使用上方“行情与参考数据采集”的起始、截止日期。提交后可在任务列表查看进度。</p>
            <div class="backfill-options">
              <article><h3>按结束日名单</h3><p>按区间结束日的 A 股名单回填该区间日线。只覆盖这份名单，不代表多年全市场完整。</p><button type="button" class="button" :disabled="busy" @click="action(async()=>{const value=await api('/backfill','POST',{start:collect.start,end:collect.end,asset:'stock'});notice='已入队 '+value.codes+' 只股票的日线回填；'+value.note;await refresh();await focusJob(value.job_id)})">按结束日名单回填<ArrowUpRight :size="13" /></button></article>
              <article><h3>按历史成员</h3><p>按区间各交易日的历史证券池回填，包含后来退市的成员；要求每日证券池快照完整。</p><button type="button" class="button" :disabled="busy" @click="action(async()=>{const value=await api('/backfill','POST',{start:collect.start,end:collect.end,asset:'stock',pool_mode:'historical'});notice='已入队 '+value.codes+' 只股票的日线回填；'+value.note;await refresh();await focusJob(value.job_id)})">按历史成员回填<ArrowUpRight :size="13" /></button></article>
            </div>
            <details class="sync-details"><summary>数据范围说明</summary><p class="form-note">资产类型按固定版本档案；缺档案仅使用已核验的交易所精确代码分类并随任务说明，其他未知成员仍停止。ETF 可通过本机 API 指定 asset=etf。</p></details>
          </div>
        </section>
        <section class="panel"><div class="panel-title"><h2>历史证券池</h2><span class="subtle">来源回溯成员 / 交易状态</span></div>
          <div class="inline-form dataset-form"><button class="button" :disabled="busy" @click="action(checkUniverseCoverage)">检查采集区间证券池覆盖</button><button class="button" :disabled="busy" @click="action(fillUniverse)">回填历史证券池</button></div>
          <p v-if="universeCoverage" class="research-caption">{{ universeCoverage.start }} → {{ universeCoverage.end }}：{{ universeCoverage.published_days }} / {{ universeCoverage.trading_days }} 个交易日已发布；{{ universeCoverage.complete?'区间快照齐全':'缺少 '+universeCoverage.missing_days.length+' 日，前几个：'+universeCoverage.missing_days.slice(0,5).join('、') }}。数据版本 {{ universeCoverage.version }}；不表示行情已完整。</p>
          <form class="inline-form dataset-form" @submit.prevent="universePage=1; universeData={data:[],total:0}; action(loadUniverse)"><label>证券池日期<input type="date" v-model="universeDay" /></label><input v-model="universeQuery" placeholder="返回名称或证券代码" aria-label="返回名称或证券代码" /><button class="button" :disabled="busy">读取当日证券池</button><a v-if="universeData.day" class="button" :href="universeExportUrl">导出当日完整 CSV</a></form>
          <template v-if="universeData.day"><p class="research-caption">{{ universeData.day }} · {{ universeData.members }} 个来源成员 · 匹配 {{ universeData.total }} 个 · 快照批次 {{ universeData.source_batch }} · 数据版本 {{ universeData.version }}。<span v-if="universeData.missing_name_count">名称缺失 {{ universeData.missing_name_count }} 个。</span>{{ universeData.note }}</p><div class="table-scroll"><table><thead><tr><th>证券代码</th><th>来源回溯名称</th><th>来源交易状态</th></tr></thead><tbody><tr v-for="row in universeData.data" :key="row.code"><td>{{ row.code }}</td><td>{{ row.code_name || '来源未提供名称' }}</td><td>{{ row.tradeStatus==='1'?'交易':'停牌' }}</td></tr></tbody></table></div><div class="pagination"><span>{{ universePage }} / {{ Math.max(1,Math.ceil(universeData.total/100)) }}</span><button :disabled="universePage<=1 || busy" aria-label="证券池上一页" @click="universePage--; action(loadUniverse)"><ChevronLeft :size="16" /></button><button :disabled="universePage*100>=universeData.total || busy" aria-label="证券池下一页" @click="universePage++; action(loadUniverse)"><ChevronRight :size="16" /></button></div></template><p v-else class="empty">按明确交易日读取；缺少快照时停止，不借用当前或相邻日名单。</p>
        </section>
        <section class="panel"><div class="panel-title"><h2>采集与回测任务</h2><span class="subtle">持久化队列 · 检查点与错误可追踪</span></div><div class="table-scroll"><table><thead><tr><th>任务 ID</th><th>类型</th><th>状态</th><th>进度</th><th>创建时间</th><th>操作</th></tr></thead><tbody><tr v-for="job in jobs" :key="job.id"><td class="mono"><button class="text-button" @click="action(()=>focusJob(job.id))">{{ job.id.slice(0,8) }}</button></td><td>{{ job.kind==='collect'?'数据采集':'策略回测' }}</td><td><span class="status" :class="job.status">{{ statusNames[job.status] }}</span></td><td>{{ job.progress }} / {{ job.total || '—' }}<progress v-if="job.total" :value="job.progress" :max="job.total"></progress></td><td>{{ dateTime(job.created_at) }}</td><td><button v-if="['queued','running','waiting'].includes(job.status)" class="text-button" @click="action(async()=>{await api('/jobs/'+job.id+'/cancel','POST');await refresh()})">取消</button><button v-if="['failed','cancelled','interrupted'].includes(job.status)" class="text-button" @click="action(async()=>{await api('/jobs/'+job.id+'/retry','POST');await refresh()})">按检查点重跑</button><button class="text-button" @click="action(()=>focusJob(job.id))">日志</button></td></tr></tbody></table></div><div class="pagination"><span>{{ activeJobs }} 个活动任务始终显示 · 历史 {{ jobTotal }} 条 · 第 {{ jobPage }} / {{ Math.max(1,Math.ceil(jobTotal/20)) }} 页</span><button class="button" :disabled="busy || jobPage===1" @click="action(async()=>{jobPage--;await loadJobs()})" aria-label="历史任务上一页"><ChevronLeft :size="14" />上一页</button><button class="button" :disabled="busy || jobPage*20>=jobTotal" @click="action(async()=>{jobPage++;await loadJobs()})" aria-label="历史任务下一页">下一页<ChevronRight :size="14" /></button></div><div v-if="focusedJob" class="job-log"><div><strong>{{ focusedJob.id }}</strong><span>{{ focusedJob.error }}</span><button class="icon-button" aria-label="关闭日志" @click="focusedJob=null"><X :size="14" /></button></div><p v-for="(log,i) in focusedJob.logs" :key="i"><time>{{ dateTime(log.created_at) }}</time><span :class="{'up':log.level==='error'}">{{ log.message }}</span></p></div><div v-if="focusedJob" class="pagination"><span>日志 {{ focusedJob.logs_total }} 条 · 从新到旧 · 第 {{ logPage }} / {{ Math.max(1,Math.ceil(focusedJob.logs_total/100)) }} 页</span><button class="button" :disabled="busy || logPage===1" @click="action(async()=>{logPage--;await focusJob(focusedJob.id)})" aria-label="任务日志上一页"><ChevronLeft :size="14" />上一页</button><button class="button" :disabled="busy || logPage*100>=focusedJob.logs_total" @click="action(async()=>{logPage++;await focusJob(focusedJob.id)})" aria-label="任务日志下一页">下一页<ChevronRight :size="14" /></button></div></section>
        <section class="panel"><div class="panel-title"><h2>官方接口覆盖目录</h2><span class="subtle">已返回样本不等于全部历史完整</span></div><p class="research-caption">采集非空发布只证明本地取得样本。覆盖按数据集累计来源修订与末期统计，多方法可能共用数据集；不是去重行情数，也不是全区间完成。历史用途、源不支持与待验证范围分别列明。</p><div class="table-scroll"><table class="interface-matrix"><colgroup><col v-for="(width,i) in ['7%','18%','7%','13%','7%','20%','12%','16%']" :key="i" :style="{width}" /></colgroup><thead><tr><th>数据族</th><th>方法</th><th>本地数据集</th><th>采集证据</th><th>最新返回行数</th><th>来源覆盖</th><th>历史读取方式</th><th>说明与边界</th></tr></thead><tbody><tr v-for="endpoint in catalogue" :key="endpoint.method"><td>{{ endpoint.label }}</td><td><a :href="endpoint.url" target="_blank" rel="noreferrer" class="mono">{{ endpoint.method }}</a></td><td>{{ endpoint.dataset }}</td><td><span class="status" :class="endpoint.capabilities.collection_status==='verified'?'completed':endpoint.capabilities.collection_status==='partial'?'waiting':'queued'">{{ endpoint.capabilities.collection_label }}</span><small>{{ endpoint.capabilities.collection_evidence.published_batches }} 个发布批次 · {{ endpoint.capabilities.collection_evidence.nonempty_batches }} 个非空批次</small></td><td>{{ endpoint.verification?.row_count ?? '—' }}</td><td><span class="status" :class="endpoint.capabilities.coverage_status==='partial'?'waiting':'queued'">{{ endpoint.capabilities.coverage_label }}</span><small v-for="item in endpoint.capabilities.source_coverage" :key="item.dataset">{{ item.dataset }} · {{ number(item.revisions,0) }} 个源修订 · 末期 {{ item.latest || '无期间字段' }}</small></td><td>{{ endpoint.capabilities.strategy_access }}</td><td><details><summary>查看支持范围</summary><p>{{ endpoint.capabilities.scope }}</p><p v-if="endpoint.historical_support">{{ endpoint.historical_support.reason }}</p><p v-if="endpoint.capabilities.source_unsupported.length">源不支持：{{ endpoint.capabilities.source_unsupported.join('、') }}</p><p v-if="endpoint.capabilities.pending_verification.length">待验证：{{ endpoint.capabilities.pending_verification.join('、') }}</p><p>{{ endpoint.historical_note }}</p></details></td></tr></tbody></table></div></section>
        <section class="panel"><div class="panel-title"><h2>入库数据浏览</h2><span class="subtle">保留来源字段，单页最多 100 行</span></div><form class="inline-form dataset-form" @submit.prevent="datasetPage=1; action(loadDataset)"><select v-model="dataset" aria-label="入库数据集" @change="resetDataset(); if (['deposit_rate','loan_rate','reserve_ratio','money_month','money_year'].includes(dataset)) datasetCode=''"><option v-for="name in ['official_actions','industry','sz50','hs300','zz500',...Object.keys(financeNames),'deposit_rate','loan_rate','reserve_ratio','money_month','money_year']" :value="name">{{ financeNames[name] || ({official_actions:'ETF 公告权益（补充来源）',industry:'行业',sz50:'上证 50 成分',hs300:'沪深 300 成分',zz500:'中证 500 成分',deposit_rate:'存款利率',loan_rate:'贷款利率',reserve_ratio:'准备金率',money_month:'月货币供应量',money_year:'年货币供应量'} as Record<string,string>)[name] || name }}</option></select><input v-model="datasetCode" placeholder="证券代码，宏观数据留空" @input="resetDataset" /><button class="button">读取本地数据</button><a class="button" :href="datasetExportUrl">导出全部 CSV</a><span class="subtle">{{ datasetData.total }} 行</span></form><p class="research-caption">按官方字段说明显示中文名称，保留来源原值；不同接口的百分数与小数比例口径可能不同，未明确的单位不猜测转换。</p><div v-if="datasetData.historical_support" class="macro-support"><h3>{{ datasetData.historical_support.label }}</h3><p>{{ datasetData.historical_support.reason }}</p><p class="subtle">固定数据版本 {{ datasetData.version }} · {{ datasetData.historical_support.rows }} 条来源记录 · 来源末期 {{ datasetData.historical_support.latest_period || '未提供' }}<template v-if="datasetData.historical_support.latest_effectiveDate"> · 最后执行日期 {{ datasetData.historical_support.latest_effectiveDate }}</template> · 日期无效/缺失字段 {{ datasetData.historical_support.invalid_clock_fields }}</p><p class="subtle">{{ datasetData.historical_support.note }}</p><details class="detail-fold"><summary>本版本全部记录的数值覆盖</summary><div class="table-scroll"><table><thead><tr><th>来源字段</th><th>有效数值</th><th>空值</th><th>非法数值</th><th>有效零值</th><th>最近有效数值期</th></tr></thead><tbody><tr v-for="(counts,field) in datasetData.historical_support.values" :key="field"><td>{{ fieldLabel(String(field)) }}<small>{{ field }}</small></td><td>{{ counts.valid }}</td><td>{{ counts.missing }}</td><td>{{ counts.invalid }}</td><td>{{ counts.zero }}</td><td>{{ counts.latest_valid_period || '无有效数值' }}</td></tr></tbody></table></div></details></div><details v-if="datasetData.data.length && dataset!=='official_actions'" class="detail-fold"><summary>字段说明与来源</summary><div class="table-scroll"><table><thead><tr><th>来源字段</th><th>中文名称</th><th>单位 / 数值口径</th><th>含义</th></tr></thead><tbody><tr v-for="field in rowFields(datasetData.data)" :key="field"><td><code>{{ field }}</code></td><td>{{ fieldLabel(field) }}</td><td>{{ fieldUnit(field) }}</td><td>{{ fieldDescription(field) }}</td></tr></tbody></table></div><a v-if="catalogue.find(endpoint=>endpoint.dataset===dataset)?.url" :href="catalogue.find(endpoint=>endpoint.dataset===dataset)?.url" target="_blank" rel="noreferrer" class="text-button">查看该接口官方字段说明</a></details><div v-if="datasetData.data.length" class="table-scroll"><table><thead><tr><th v-for="field in rowFields(datasetData.data)" :title="fieldDescription(field)">{{ fieldLabel(field,dataset==='official_actions') }}</th></tr></thead><tbody><tr v-for="(row,i) in datasetData.data" :key="i"><td v-for="field in rowFields(datasetData.data)">{{ sourceCell(row[field]) }}</td></tr></tbody></table></div><div v-else class="empty">选择数据集和证券后读取，未采集的数据不会显示为零。</div><div class="pagination"><span>{{ datasetPage }} / {{ Math.max(1,Math.ceil(datasetData.total/100)) }} · 数据版本 {{ datasetData.version || '—' }}</span><button :disabled="datasetPage<=1" aria-label="数据上一页" @click="datasetPage--; action(loadDataset)"><ChevronLeft :size="16" /></button><button :disabled="datasetPage*100>=datasetData.total" aria-label="数据下一页" @click="datasetPage++; action(loadDataset)"><ChevronRight :size="16" /></button></div></section>
      
</template>
