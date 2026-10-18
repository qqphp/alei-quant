import type { SeriesOption } from 'echarts'
import { number } from './api'
import { al001LegacySeries as legacySeries, al001LegacyTooltip as legacyTooltip, type Al001LegacyBar as LegacyBar } from './al001Legacy'

type State = 'red' | 'pink' | 'blue' | 'green'
type Indicator = {
  formula?: 'legacy' | 'reconstructed'
  open: number | null; close: number; low: number | null; high: number | null
  fast: number | null; slow: number | null; mid: number | null; sd: number | null
  width?: number | null; bullish?: boolean; sell?: boolean
  up: number | null; down: number | null; up1: number | null; down1: number | null
  state: State | null; buy: boolean; down_cross: boolean; red_exit: boolean; pink_exit: boolean; green_exit: boolean
}
export type Al001Bar = { open: number; close: number; low: number; high: number; al001: Indicator }
export const al001Colors = { red: '#ff0000', pink: '#ff80ff', blue: '#0080ff', green: '#00ff00' }
const stateNames = { red: '红K · 多头阳实体', pink: '粉K · 多头阴实体', blue: '蓝K · 空头阳实体', green: '绿K · 空头阴实体' }
const arrow = 'path://M0,-8L-6,0L-2,0L-2,8L2,8L2,0L6,0Z'
const tracks = ['up', 'down', 'up1', 'down1'] as const

function greenExitName(value: Indicator) {
  return [value.red_exit && value.state === 'green' ? '阿雷红变' : '', value.green_exit ? '阿雷绿变' : ''].filter(Boolean).join('、')
}

export function reportRedExitMode(engineVersion: string) {
  return engineVersion === 'cash-ledger-0.13.0' ? 'pink' : 'pink_or_green'
}

export function reportFormula(manifest: { al001_formula?: string; rvc001_formula?: string }) {
  return (manifest.al001_formula ?? manifest.rvc001_formula) === 'reconstructed' ? 'reconstructed' : 'legacy'
}

export function reportStrategyExits(manifest: { al001_formula?: string; rvc001_formula?: string; execution_timing?: string }) {
  return reportFormula(manifest) === 'reconstructed' && manifest.execution_timing === undefined
}

export function al001Series(bars: Al001Bar[], dates: string[], digits: number, showStrategyExits = false): SeriesOption[] {
  if (bars.length && bars[0].al001.formula !== 'reconstructed') return legacySeries(bars as LegacyBar[], dates, digits)
  const points: any[] = []
  bars.forEach((bar, index) => {
    const value = bar.al001
    const add = (name: string, color: string, price: number, down = false, exit = false) => points.push({
      name, coord: [index, price], value: price, date: dates[index],
      symbol: exit ? 'circle' : arrow, symbolSize: exit ? 9 : 17,
      symbolRotate: down ? 180 : 0, symbolOffset: exit ? [13, 0] : [0, 0],
      itemStyle: { color }, label: { show: false },
    })
    if (value.low === null || value.high === null) return
    if (value.buy) add('红箭头 · 内轨突破转多', al001Colors.red, value.low * 0.985)
    if (value.sell) add('绿箭头 · 内轨突破转空', al001Colors.green, value.high * 1.015, true)
    if (showStrategyExits && value.pink_exit) add('粉圆点 · 阿雷红变出场信号', al001Colors.pink, value.high * 1.015, false, true)
    if (showStrategyExits && (value.green_exit || (value.red_exit && value.state === 'green'))) add(`绿圆点 · ${greenExitName(value)}出场信号`, al001Colors.green, value.high * 1.015, false, true)
  })
  return [
    { name: 'AL001', type: 'candlestick', xAxisIndex: 1, yAxisIndex: 1,
      data: bars.map(bar => {
        const value = bar.al001, color = value.state ? al001Colors[value.state] : '#888888'
        return { value: [value.open ?? '-', value.close, value.low ?? '-', value.high ?? '-'],
          itemStyle: { color, color0: color, borderColor: color, borderColor0: color, borderColorDoji: color } }
      }),
      markPoint: { data: points, tooltip: { trigger: 'item', formatter: (params: any) =>
        `${params.data.date}<br/>${params.data.name}<br/>${showStrategyExits ? '信号价格' : '标记坐标'} ${number(params.data.value, digits)} 元<br/>${showStrategyExits ? '日线策略在信号确认后下一交易日执行，实际成交见报告。' : '公式趋势转折；实际成交日期和价格见报告。'}` } },
    },
    ...tracks.map(field => ({ name: field.toUpperCase(), type: 'line' as const,
      xAxisIndex: 1, yAxisIndex: 1, showSymbol: false, connectNulls: false,
      data: bars.map(bar => bar.al001[field]), itemStyle: { color: '#808080' },
      lineStyle: { width: 1, color: '#808080' },
    })),
  ]
}

export function al001Tooltip(bar: Al001Bar, date: string, digits: number, showStrategyExits = false) {
  if (bar.al001.formula !== 'reconstructed') return legacyTooltip(bar as LegacyBar, date, digits)
  const value = bar.al001
  const ohlc = (item: Al001Bar | Indicator) => `开 ${number(item.open, digits)} · 收 ${number(item.close, digits)} · 低 ${number(item.low, digits)} · 高 ${number(item.high, digits)}`
  const signals = [value.buy ? '红箭头：内轨突破转多' : '', value.sell ? '绿箭头：内轨突破转空' : '',
    showStrategyExits && value.pink_exit ? '粉圆点：阿雷红变出场' : '',
    showStrategyExits && (value.green_exit || (value.red_exit && value.state === 'green')) ? `绿圆点：${greenExitName(value)}出场` : ''].filter(Boolean)
  return `${date}<br/>主图：${ohlc(bar)}<br/>AL001 · ${value.state ? stateNames[value.state] : '初始K线'}<br/>副图价：${ohlc(value)}<br/>MA5 ${number(value.mid, digits)} · 8日平均振幅 ${number(value.width == null ? null : value.width * 2, digits)} · ${value.bullish ? '多头' : '空头'}<br/>` +
    tracks.map(field => `${field.toUpperCase()} ${number(value[field], digits)}`).join(' · ') + `<br/>${signals.join('；') || '无新增信号'}`
}
