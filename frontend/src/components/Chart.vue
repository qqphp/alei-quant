<script setup lang="ts">
import { onActivated, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { CandlestickChart, LineChart, BarChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  MarkPointComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsOption } from 'echarts'
echarts.use([
  CandlestickChart,
  LineChart,
  BarChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  MarkPointComponent,
  CanvasRenderer,
])

const props = defineProps<{ option: EChartsOption }>()
const element = ref<HTMLDivElement>()
let chart: echarts.EChartsType | undefined
let observer: ResizeObserver | undefined
onMounted(() => {
  chart = echarts.init(element.value, {
    color: ['#589eff', '#43d4ad', '#e8b467', '#ae91fc', '#ee7384'],
    textStyle: { color: '#b7c7dc', fontFamily: 'Segoe UI, Microsoft YaHei, sans-serif' },
    legend: { textStyle: { color: '#b7c7dc' } },
    tooltip: { backgroundColor: '#111e30', borderColor: '#374b66', textStyle: { color: '#eef5ff' } },
    categoryAxis: { axisLine: { lineStyle: { color: '#34445b' } }, axisLabel: { color: '#94a5bd' } },
    valueAxis: { axisLabel: { color: '#94a5bd' }, splitLine: { lineStyle: { color: '#263447' } } },
  })
  chart.setOption(props.option)
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(element.value!)
})
watch(
  () => props.option,
  (option) => chart?.setOption(option, true)
)
onActivated(() => chart?.resize())
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template><div ref="element" class="chart" role="img" aria-label="可缩放的行情或回测图表"></div></template>
