import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import { number } from '../api'
import { al001Series, al001Tooltip } from '../al001'
import type { Market } from './market'

export function useCandleOptions({
  priceData,
  indicator,
  selected,
  tradeChartContext,
  tradeChartPoints,
  valuationField,
  valuationData,
}: Market) {
  return computed<EChartsOption>(() => {
    const bars = priceData.value.data
    const isAl001 = indicator.value === 'al001'
    const dates = bars.map((b: any) =>
      b.time ? b.date + ' ' + b.time.slice(8, 10) + ':' + b.time.slice(10, 12) : b.date
    )
    const priceDigits = selected.value?.type === '5' ? 3 : 2
    const priceTooltip = {
      valueFormatter: (value: unknown) =>
        Array.isArray(value)
          ? value.map((item) => number(item, priceDigits)).join(' ')
          : number(value, priceDigits),
    }
    return {
      animation: false,
      color: ['#c3963e', '#5dacf9', '#bc92ff'],
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        valueFormatter: (value: unknown) => number(value),
        axisPointer: { type: 'cross' },
        ...(isAl001
          ? {
              formatter: (params: any) => {
                const index = (Array.isArray(params) ? params[0] : params)?.dataIndex
                return bars[index]
                  ? al001Tooltip(
                      bars[index],
                      dates[index],
                      priceDigits,
                      tradeChartContext.value?.showStrategyExits
                    )
                  : ''
              },
            }
          : {}),
      },
      axisPointer: { link: [{ xAxisIndex: [0, 1] }] },
      legend: {
        ...(isAl001 ? { type: 'scroll' as const } : {}),
        data: [
          'K线',
          'MA10',
          'MA30',
          ...(isAl001
            ? ['AL001', 'UP', 'DOWN', 'UP1', 'DOWN1']
            : valuationField.value
              ? [valuationField.value.label]
              : indicator.value === 'macd'
                ? ['DIF', 'DEA']
                : []),
        ],
        top: 4,
        right: 16,
        textStyle: { color: '#afbed2' },
      },
      grid: [
        { top: 38, left: 56, right: 22, height: isAl001 ? '43%' : '54%' },
        {
          top: isAl001 ? '60%' : '71%',
          left: 56,
          right: 22,
          height: isAl001 ? '30%' : '13%',
          ...(isAl001
            ? {
                show: true,
                borderWidth: 0,
                backgroundColor: {
                  type: 'linear' as const,
                  x: 0,
                  y: 0,
                  x2: 0,
                  y2: 1,
                  colorStops: [
                    { offset: 0, color: '#4b0000' },
                    { offset: 1, color: '#0f0000' },
                  ],
                },
              }
            : {}),
        },
      ],
      xAxis: [
        {
          type: 'category',
          data: dates,
          boundaryGap: true,
          axisLine: { lineStyle: { color: '#314059' } },
          axisLabel: { color: '#94a5bd', hideOverlap: true },
        },
        { type: 'category', data: dates, gridIndex: 1, axisLabel: { show: false } },
      ],
      yAxis: [
        { scale: true, splitLine: { lineStyle: { color: '#253246' } }, axisLabel: { color: '#94a5bd' } },
        {
          gridIndex: 1,
          scale: true,
          splitNumber: isAl001 ? 3 : 2,
          axisLabel: {
            hideOverlap: true,
            formatter: (v: number) =>
              isAl001
                ? number(v, priceDigits)
                : valuationField.value || indicator.value === 'macd'
                  ? v.toFixed(2)
                  : v >= 1e8
                    ? (v / 1e8).toFixed(1) + '亿'
                    : (v / 10000).toFixed(0) + '万',
            color: '#94a5bd',
          },
          splitLine: { show: false },
        },
      ],
      dataZoom: [
        {
          type: 'inside',
          xAxisIndex: [0, 1],
          start: tradeChartContext.value ? 0 : Math.max(0, 100 - 12000 / bars.length),
          end: 100,
        },
        {
          type: 'slider',
          xAxisIndex: [0, 1],
          bottom: 4,
          height: 17,
          borderColor: 'transparent',
          fillerColor: '#4a9eff20',
          handleStyle: { color: '#4a9eff' },
        },
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: bars.map((b: any) => [b.open, b.close, b.low, b.high]),
          tooltip: priceTooltip,
          itemStyle: { color: '#fa657a', color0: '#26c5a4', borderColor: '#fa657a', borderColor0: '#26c5a4' },
          markPoint: {
            data: tradeChartPoints.value.points,
            tooltip: {
              formatter: (params: any) =>
                `${params.data.name} · ${params.data.execution}<br/>原始成交价 ${number(params.data.value, 4)} 元 · 数量 ${params.data.quantity}`,
            },
          },
        },
        ...[10, 30].map((n, i) => ({
          name: 'MA' + n,
          type: 'line' as const,
          data: bars.map((b: any) => b['ma' + n]),
          tooltip: priceTooltip,
          showSymbol: false,
          lineStyle: { width: 1.3, color: ['#c3963e', '#5dacf9'][i] },
        })),
        ...(isAl001
          ? al001Series(bars, dates, priceDigits, tradeChartContext.value?.showStrategyExits)
          : valuationField.value
            ? [
                {
                  name: valuationField.value.label,
                  type: 'line' as const,
                  xAxisIndex: 1,
                  yAxisIndex: 1,
                  showSymbol: false,
                  connectNulls: false,
                  data: valuationData.value!.values,
                  lineStyle: { color: '#bc92ff', width: 1.5 },
                },
              ]
            : [
                {
                  name: indicator.value === 'macd' ? 'MACD' : '成交量',
                  type: 'bar' as const,
                  xAxisIndex: 1,
                  yAxisIndex: 1,
                  tooltip: {
                    valueFormatter: (value: unknown) => number(value, indicator.value === 'macd' ? 2 : 0),
                  },
                  data: bars.map((b: any) => ({
                    value: indicator.value === 'macd' ? b.macd : b.volume,
                    itemStyle: {
                      color: (indicator.value === 'macd' ? b.macd >= 0 : b.close >= b.open)
                        ? '#fa657a99'
                        : '#26c5a499',
                    },
                  })),
                },
              ]),
        ...(indicator.value === 'macd'
          ? ['dif', 'dea'].map((field) => ({
              name: field.toUpperCase(),
              type: 'line' as const,
              xAxisIndex: 1,
              yAxisIndex: 1,
              showSymbol: false,
              data: bars.map((b: any) => b[field]),
            }))
          : []),
      ],
    }
  })
}
