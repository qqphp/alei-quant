import { computed } from 'vue'
import type { EChartsOption } from 'echarts'
import { number, percent } from '../api'
import { drawdowns } from '../report-charts'
import type { Research } from './research'

export function useEquityOptions({ reportResult, reportIsMinute, reportCurve }: Research) {
  return computed<EChartsOption>(() => {
    const intraday = reportIsMinute.value && ['intraday_equity', 'intraday_drawdown'].includes(reportCurve.value)
    const values = reportResult.value?.[intraday ? 'intraday_equity' : 'equity'] || []
    if (['drawdown', 'intraday_drawdown'].includes(reportCurve.value))
      return {
        animation: false,
        tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => percent(value) },
        legend: { top: 10, right: 20, data: [intraday ? '分钟收盘回撤' : '日末回撤'] },
        grid: { left: 55, right: 25, top: 48, bottom: 36 },
        xAxis: {
          type: 'category',
          data: values.map((point: any) => (intraday ? point.at : point.date)),
          axisLabel: { hideOverlap: true, color: '#94a5bd' },
        },
        yAxis: {
          max: 0,
          axisLabel: { formatter: (value: number) => percent(value) },
          splitLine: { lineStyle: { color: '#253246' } },
        },
        series: [
          {
            name: intraday ? '分钟收盘回撤' : '日末回撤',
            type: 'line',
            data: drawdowns(values),
            showSymbol: false,
            lineStyle: { color: '#fa657a', width: 2 },
            areaStyle: { color: '#fa657a18' },
          },
        ],
      }
    return {
      animation: false,
      tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => number(value) },
      legend: { top: 10, right: 20, data: intraday ? ['策略净值'] : ['策略净值', '基准（价格指数）'] },
      grid: { left: 55, right: 25, top: 48, bottom: 36 },
      xAxis: {
        type: 'category',
        data: values.map((e: any) => (intraday ? e.at : e.date)),
        axisLabel: { hideOverlap: true, color: '#94a5bd' },
      },
      yAxis: { scale: true, splitLine: { lineStyle: { color: '#253246' } } },
      series: [
        {
          name: '策略净值',
          type: 'line',
          data: values.map((e: any) => e.value),
          showSymbol: false,
          lineStyle: { color: '#519fff', width: 2 },
          areaStyle: { color: '#519fff10' },
        },
        ...(intraday
          ? []
          : [
              {
                name: '基准（价格指数）',
                type: 'line' as const,
                data: values.map((e: any) => e.benchmark),
                showSymbol: false,
                lineStyle: { color: '#97a7b5', type: 'dashed' as const },
              },
            ]),
      ],
    }
  })
}

export function useComparisonOptions({ comparison }: Research) {
  return computed<EChartsOption>(() => {
    const dates: string[] = [
      ...new Set<string>(comparison.value.flatMap((r) => r.equity?.map((e: any) => e.date) || [])),
    ].sort()
    return {
      tooltip: { trigger: 'axis', valueFormatter: (value: unknown) => number(value) },
      legend: { top: 10, type: 'scroll' },
      grid: { left: 55, right: 25, top: 48, bottom: 36 },
      xAxis: { type: 'category', data: dates },
      yAxis: { scale: true },
      series: comparison.value
        .filter((r) => r.equity)
        .map((r) => {
          const byDate = new Map(r.equity.map((e: any) => [e.date, e.value]))
          return {
            name: r.id.slice(0, 8),
            type: 'line',
            showSymbol: false,
            connectNulls: false,
            data: dates.map((day) => byDate.get(day) ?? null) as (number | null)[],
          }
        }),
    }
  })
}
