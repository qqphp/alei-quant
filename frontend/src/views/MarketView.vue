<script setup lang="ts">
import { inject } from 'vue'
import { ArrowDownToLine, ChevronLeft, ChevronRight, Database, Layers3, Search, Star } from '@lucide/vue'
import Chart from '../components/Chart.vue'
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
        <section class="index-strip">
          <article v-for="item in [{code:'sh.000001',name:'上证指数'},{code:'sh.000300',name:'沪深 300'},{code:'sh.000905',name:'中证 500'},{code:'sz.399001',name:'深证成指'}]" :key="item.code"><span>{{ item.name }}<small>{{ item.code }}</small></span><template v-for="quote in [overview.indices.find((q: any) => q.code === item.code)]"><strong :class="changeClass(quote?.pctChg)">{{ number(quote?.close) }}</strong><div class="index-bottom"><span :class="changeClass(quote?.pctChg)">{{ quote?.pctChg ? (Number(quote.pctChg)>0?'+':'') + number(quote.pctChg) + '%' : '暂未采集' }}</span><small>{{ quote?.date || '可在数据中心补充' }}</small></div></template></article>
        </section>
        <section class="panel market-summary" aria-label="同日市场统计">
          <div class="panel-title"><h2>共同完整日 · {{ marketSnapshot?.date || '待核验' }}</h2><label>统计资产<select v-model="marketAsset" aria-label="统计资产"><option value="1">A 股</option><option value="5">ETF</option></select></label></div>
          <template v-if="marketSnapshot?.status==='complete' && marketGroup">
            <div class="breadth-stats"><span><small>成员</small><strong>{{ number(marketGroup.members,0) }}</strong></span><span><small>上涨</small><strong class="up">{{ number(marketGroup.up,0) }}</strong></span><span><small>下跌</small><strong class="down">{{ number(marketGroup.down,0) }}</strong></span><span><small>平盘</small><strong>{{ number(marketGroup.flat,0) }}</strong></span><span><small>停牌</small><strong>{{ number(marketGroup.paused,0) }}</strong></span><span><small>已知成交额</small><strong>{{ number(Number(marketGroup.amount)/100000000) }}<em>亿元</em></strong></span></div>
            <p class="market-stats-note">{{ marketGroup.trading }} 个交易 · 涨跌缺值 {{ marketGroup.unknown_change }} · 状态未知 {{ marketGroup.unknown_status }} · 交易成交额缺值 {{ marketGroup.missing_amount }}；不把缺值当成零。类型按当前档案，涨跌按来源 pctChg；停牌不参与排行。</p>
            <details class="market-movers"><summary>当日异动 · 查看前 10 名</summary><div class="inline-form"><label>榜单<select v-model="marketRanking" aria-label="市场榜单"><option value="gainers">涨幅榜</option><option value="losers">跌幅榜</option><option value="turnover">成交额榜</option></select></label><span class="subtle">{{ marketSnapshot.date }} · {{ marketGroup.asset }} · 同值按代码升序</span></div><div class="table-scroll"><table><thead><tr><th>证券</th><th>收盘价（元）</th><th>涨跌幅</th><th>成交额（亿元）</th></tr></thead><tbody><tr v-for="item in marketMovers" :key="item.code"><td><button class="text-button" @click="action(()=>showMarketMover(item))">{{ item.code_name }} · {{ item.code }}</button></td><td>{{ number(item.close,item.type==='5'?3:2) }}</td><td :class="changeClass(item.pctChg)">{{ item.pctChg==='' || item.pctChg===null || item.pctChg===undefined?'—':number(item.pctChg)+'%' }}</td><td>{{ item.amount==='' || item.amount===null || item.amount===undefined?'—':number(Number(item.amount)/100000000) }}</td></tr></tbody></table><div v-if="!marketMovers.length" class="empty">本资产当日没有符合该榜单条件的证券。</div></div></details>
            <p class="market-stats-note">{{ marketSnapshot.note }} · 证券池版本 {{ marketSnapshot.pool_version }} · 数据版本 {{ marketSnapshot.version }}</p>
          </template><p v-else class="market-stats-note">{{ marketSnapshot?.reason || '正在核验共同完整交易日。' }}</p>
        </section>
        <div class="coverage-line"><Database :size="13" /><span>{{ number(availableCount, 0) }} 条已发布日线修订<span v-for="item in overview.market_coverage" :key="item.asset"> · {{ item.date }} {{ item.asset }} {{ item.present }}/{{ item.expected }}（缺 {{ item.missing }}）</span> · 按当日证券池与当前类型映射核对；不代表全历史完整</span></div>
        <div class="market-layout">
          <section class="panel securities"><div class="panel-title"><h2>证券列表</h2><span class="tag">{{ total }} 个</span></div>
            <form class="search" @submit.prevent="page = 1; action(loadStocks)"><Search :size="16" /><input v-model="query" placeholder="搜索名称或证券代码" aria-label="搜索名称或证券代码" /><button type="submit">搜索</button></form>
            <div class="list-filters"><select v-model="instrumentType" aria-label="证券类型" @change="page=1; action(loadStocks)"><option value="">全部类型</option><option value="1">A 股</option><option value="2">指数</option><option value="5">ETF</option></select><label><input v-model="withBars" type="checkbox" @change="page=1; action(loadStocks)" />已有行情</label><label><input v-model="watchOnly" type="checkbox" @change="page=1; action(loadStocks)" />自选</label></div>
            <details class="screening"><summary>估值 / 行业筛选与排行</summary>
              <form class="form" @submit.prevent="page=1; action(loadStocks)">
                <div class="form-pair"><label>交易所<select v-model="screening.exchange" aria-label="筛选交易所"><option value="">全部交易所</option><option value="sh">上海</option><option value="sz">深圳</option></select></label><label>当前上市状态<select v-model="screening.status" aria-label="筛选上市状态"><option value="">全部状态</option><option value="1">上市</option><option value="0">退市</option></select></label></div>
                <div class="form-pair"><label>PE 下限<input type="number" v-model="screening.pe_min" step="any" /></label><label>PE 上限<input type="number" v-model="screening.pe_max" step="any" /></label><label>PB 下限<input type="number" v-model="screening.pb_min" step="any" /></label><label>PB 上限<input type="number" v-model="screening.pb_max" step="any" /></label></div>
                <label>最低成交额（元）<input type="number" v-model="screening.amount_min" min="0" /></label><label>行业名称<input v-model="screening.industry" placeholder="需与入库行业名称一致" /></label>
                <div class="form-pair"><label>排序<select v-model="sort"><option value="code">证券代码</option><option value="code_name">证券名称</option><option value="pctChg">涨跌幅</option><option value="amount">成交额</option><option value="peTTM">PE TTM</option><option value="pbMRQ">市净率</option></select></label><label>顺序<select v-model="direction"><option value="asc">由低到高</option><option value="desc">由高到低</option></select></label></div>
                <button class="button">应用筛选</button><label>筛选名称<input v-model="filterName" maxlength="80" /></label><button type="button" class="button" :disabled="!filterName.trim()" @click="action(saveFilter)">保存当前条件</button>
                <select v-model="selectedFilter" aria-label="保存的筛选" @change="action(applyFilter)"><option value="">选择已保存条件</option><option v-for="item in savedFilters" :value="item.id">{{ item.name }}</option></select><a v-if="selectedFilter" class="button" :href="'/api/filters/'+selectedFilter+'/export'"><ArrowDownToLine :size="14" />导出已保存条件</a><button v-if="selectedFilter" type="button" class="text-button" @click="action(async()=>{await api('/filters/'+selectedFilter,'DELETE');selectedFilter='';await refresh()})">删除所选条件</button>
                <p class="form-note">筛选使用各证券最新入库日期；缺少估值字段的证券不会通过相应区间筛选。导出仅包含所选已保存条件；修改条件后请先保存。上市状态来自当前档案，不是历史可交易状态。</p>
              </form>
            </details>
            <div class="table-scroll"><table class="stock-table"><thead><tr><th @click="orderBy('code')">名称 / 代码</th><th @click="orderBy('close')">最新价</th><th @click="orderBy('pctChg')">涨跌幅</th><th></th></tr></thead><tbody><tr v-for="item in instruments" :key="item.code" :class="{ selected: selected?.code === item.code }" @click="action(() => chooseStock(item))"><td><strong>{{ item.code_name }}</strong><small>{{ item.code }}</small></td><td :class="changeClass(item.quote?.pctChg)">{{ number(item.quote?.close,item.type==='5'?3:2) }}</td><td :class="changeClass(item.quote?.pctChg)">{{ item.quote?.pctChg ? number(item.quote.pctChg) + '%' : '—' }}</td><td><button class="icon-button" :aria-label="item.watched?'移出自选':'加入自选'" @click.stop="action(() => toggleWatch(item))"><Star :size="14" :class="{ starred: item.watched }" /></button></td></tr></tbody></table><div v-if="!instruments.length" class="empty">暂无匹配证券。可关闭“已有行情”或前往数据中心采集。</div></div>
            <div class="pagination"><span>{{ page }} / {{ Math.max(1, Math.ceil(total/30)) }}</span><button :disabled="page<=1" aria-label="上一页" @click="page--; action(loadStocks)"><ChevronLeft :size="16" /></button><button :disabled="page*30>=total" aria-label="下一页" @click="page++; action(loadStocks)"><ChevronRight :size="16" /></button></div>
          </section>
          <div class="security-main" v-if="selected">
            <section class="panel quote-panel"><div class="security-heading"><div><h2>{{ selected.code_name }}<span class="tag">{{ stockTypes[selected.type] }}</span></h2><p>{{ selected.code }}<span>{{ detail?.industry?.at(-1)?.industry || '行业尚未采集' }}</span></p></div><div class="price"><strong :class="changeClass(quotes.pctChg)">{{ number(quotes.close,selected.type==='5'?3:2) }}</strong><span :class="changeClass(quotes.pctChg)">{{ quotes.pctChg ? number(quotes.pctChg)+'%' : '暂无行情' }}</span><small>{{ quotes.date || '待采集' }} · 非实时</small></div></div>
              <dl class="quote-fields"><div v-for="item in [{label:'开盘',value:quotes.open,digits:selected.type==='5'?3:2},{label:'最高',value:quotes.high,digits:selected.type==='5'?3:2},{label:'最低',value:quotes.low,digits:selected.type==='5'?3:2},{label:'成交额',value:quotes.amount?Number(quotes.amount)/100000000:null,unit:' 亿'},{label:'PE TTM',value:quotes.peTTM},{label:'市净率',value:quotes.pbMRQ},{label:'昨收参考',value:quotes.preclose,digits:selected.type==='5'?3:2},{label:'成交量（股/份）',value:quotes.volume,digits:0},{label:'换手率',value:quotes.turn,unit:'%'},{label:'PS TTM',value:quotes.psTTM},{label:'PCF TTM',value:quotes.pcfNcfTTM},{label:'交易状态',value:quotes.tradestatus,digits:0}]" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.label==='交易状态' ? (item.value==='1'?'交易':item.value==='0'?'停牌':'—') : number(item.value,'digits' in item?item.digits:2) }}{{ item.value!==null && item.value!==undefined && item.value!=='' && 'unit' in item ? item.unit : '' }}</dd></div></dl>
              <div class="chart-toolbar"><div class="segmented"><button v-for="f in [{value:'d',label:'日 K'},{value:'w',label:'周 K'},{value:'m',label:'月 K'},{value:'5',label:'5 分钟'},{value:'15',label:'15 分钟'},{value:'30',label:'30 分钟'},{value:'60',label:'60 分钟'}]" :key="f.value" :class="{active:frequency===f.value}" @click="frequency=f.value; adjustment='raw'; tradeChartContext=null; action(loadChart)">{{ f.label }}</button></div><select v-model="indicator" aria-label="副图指标"><option value="volume">成交量</option><option value="macd">MACD 12/26/9</option><option value="al001">AL001 四轨道趋势</option><option v-for="item in valuationFields" :key="item.field" :value="item.field" :disabled="frequency!=='d' || selected?.type!=='1'">{{ item.label }}</option></select><select v-model="adjustment" aria-label="复权方式" @change="action(loadChart)"><option value="raw">不复权</option><option value="forward">前复权（展示）</option><option value="backward">后复权（展示）</option></select></div>
              <div v-if="tradeChartContext" class="inline-form dataset-form"><span class="subtle">运行 {{ tradeChartContext.run.slice(0,8) }} · 固定数据版本 {{ priceData.version }} · {{ tradeChartContext.start }} → {{ tradeChartContext.end }} · 买入/卖出 {{ tradeChartPoints.points.length }} 个成交点<span v-if="tradeChartPoints.missing.length">；{{ tradeChartPoints.missing.length }} 笔未在当前行情窗口定位</span></span><button class="button" @click="action(async()=>{tradeChartContext=null;await loadChart()})">返回最新行情</button></div>
              <p v-if="tradeChartContext" class="form-note">头部为最新盘后报价；K 线使用报告版本。标记为模拟成交，复权时仅换算图上坐标，提示保留原始成交价。切换周期退出买卖点视图；周/月信号以日线定位成交日。{{ tradeChartContext.executionTiming==='same_close'?'本报告使用完整当日K线确认信号，假设按同日原始收盘价成交。':'本报告信号确认后按原版本开盘成交。' }}</p>
              <Chart v-if="priceData.data.length" :option="candleOptions" :class="{'al001-chart':indicator==='al001'}" /><div v-else class="empty chart-empty"><Layers3 :size="30" /><p>该证券 / 周期尚无入库行情</p><button class="button" @click="collect.codes=selected.code; collect.frequency=frequency; tab='data'">采集这个周期</button></div>
              <div class="chart-foot">MA10 / MA30 · {{ indicator==='al001'?(priceData.al001_formula==='legacy'?'AL001 · 旧版EMA3/8 · 四轨道10':'AL001 · MA5 / 变形振幅8 · '+(frequency==='d'?'前复权展示':'本周期原始价')):valuationField?valuationField.label+' · 来源比值':indicator==='macd'?'MACD 12/26/9':'成交量：股 / 份' }} · 价格：人民币元<span>{{ priceData.data.length }} 根 K 线{{ priceData.not_ready?' · '+priceData.not_ready+' 根未到就绪时间':'' }}{{ priceData.truncated?'（区间已截断，请缩小日期范围）':'' }}</span></div>
              <p v-if="valuationField && priceData.version!==undefined" class="form-note" role="note">估值仅用 A 股日频来源原值，不随价格复权换算；显示窗口内 {{ valuationData?.available }} 个有效值、{{ valuationData?.missing }} 个缺值，缺值断开且不前填，负值和零保持。固定数据版本 {{ priceData.version }}。<a href="https://www.baostock.com/mainContent?file=valuationDaily.md" target="_blank" rel="noreferrer">官方日频估值说明</a></p>
              <p v-if="indicator==='al001'" class="form-note" role="note">{{ priceData.al001_note }}</p>
              <p v-if="priceData.price_note" class="form-note">{{ priceData.price_note }}<span v-if="priceData.factor_version"> 因子版本 {{ priceData.factor_version }}。</span></p>
            </section>
            <section class="panel detail-panel"><div class="detail-tabs"><button v-for="item in [{id:'profile',label:'基本资料'},{id:'financial',label:'财务与业绩'},{id:'dividends',label:'分红送转'}]" :key="item.id" :class="{active:detailTab===item.id}" @click="detailTab=item.id">{{ item.label }}</button></div>
              <dl v-if="detailTab==='profile'" class="profile-fields"><div><dt>上市日期</dt><dd>{{ detail?.basic?.ipoDate || '—' }}</dd></div><div><dt>{{ detail?.code_change ? '旧代码停用日期' : '退市日期' }}</dt><dd>{{ detail?.basic?.outDate || '—' }}</dd></div><div><dt>当前状态</dt><dd>{{ detail?.code_change ? '代码变更' : detail?.basic?.status==='1'?'上市':detail?.basic?.status==='0'?'退市':'—' }}</dd></div><div><dt>数据来源</dt><dd>BaoStock</dd></div></dl><p v-if="detailTab==='profile' && detail?.code_change" class="form-note">{{ detail.code_change.effective_date }} 起改为 {{ detail.code_change.successor }}。{{ detail.code_change.note }} <a :href="detail.code_change.source_url" target="_blank" rel="noreferrer">实施公告</a></p><p v-if="detailTab==='dividends' && detail?.collection_only_action_note" class="form-note">{{ detail.collection_only_action_note }}</p>
              <template v-if="detailTab==='financial'"><div class="inline-form"><select v-model="financialCategory"><option v-for="(name,key) in financeNames" :value="key">{{ name }}</option></select><span class="subtle">公告日与报告期分别保存；数值按源口径保留两位小数，比例不自动乘 100；空值表示缺失</span></div><div v-if="selectedFinancial.length" class="table-scroll"><table><thead><tr><th v-for="field in rowFields(selectedFinancial)" :key="field">{{ fieldLabel(field) }}</th></tr></thead><tbody><tr v-for="(row,i) in selectedFinancial" :key="i"><td v-for="field in rowFields(selectedFinancial)">{{ businessCell(row[field],field) }}</td></tr></tbody></table></div><p v-else class="empty">此类指标尚未采集，可在数据中心选择对应接口。</p></template>
              <template v-if="detailTab==='dividends'"><p class="form-note" style="padding:12px 20px">保留原始方案阶段；同一派息可能有多条源记录，回测仅合并经济条款一致的同一行动。</p><div v-if="detail?.dividends?.length" class="table-scroll"><table><thead><tr><th v-for="field in ['dividPlanAnnounceDate','dividPlanDate','dividRegistDate','dividOperateDate','dividPayDate','dividCashPsBeforeTax','dividStocksPs','dividReserveToStockPs']">{{ fieldLabel(field) }}</th></tr></thead><tbody><tr v-for="(row,i) in detail.dividends" :key="i"><td v-for="field in ['dividPlanAnnounceDate','dividPlanDate','dividRegistDate','dividOperateDate','dividPayDate','dividCashPsBeforeTax','dividStocksPs','dividReserveToStockPs']">{{ businessCell(row[field],field) }}</td></tr></tbody></table></div><p v-else class="empty">暂无已入库分红事件，不能据此推断从未分红。</p><div v-if="detail?.official_actions?.length" style="padding:12px 20px"><h3>正式公告补充权益</h3><p class="form-note">以下条款存于本地数据库，来源为基金管理人公告，独立于 BaoStock 分红返回。</p><p v-for="event in detail.official_actions" :key="event.sha256">每份现金 {{ number(event.dividCashPsBeforeTax) }} 元 · 登记 {{ event.dividRegistDate }} · 除息 {{ event.dividOperateDate }} · 派息 {{ event.dividPayDate }}。<a :href="event.source" target="_blank" rel="noreferrer">查看正式公告</a></p></div></template>
            </section>
          </div><div v-else class="panel empty">选择证券查看资料和行情。</div>
        </div>
      
</template>
