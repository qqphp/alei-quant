// 新版图表字段、变形实体、转折箭头与策略退出圆点；并验证旧版分流。
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const root = path.resolve(__dirname, '..')
const ts = require(path.join(root, 'frontend/node_modules/typescript'))
function load(file, imports = {}) {
  const code = ts.transpileModule(fs.readFileSync(path.join(root, 'frontend/src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText
  const exports = {}
  new Function('require', 'exports', code)(name => { assert.ok(name in imports, name); return imports[name] }, exports)
  return exports
}
const api = load('api.ts')
const legacy = load('al001Legacy.ts', { './api': api })
const current = load('al001.ts', { './api': api, './al001Legacy': legacy })
assert.equal(current.reportFormula({}), 'legacy')
assert.equal(current.reportFormula({ rvc001_formula: 'reconstructed' }), 'reconstructed')
assert.equal(current.reportRedExitMode('cash-ledger-0.13.0'), 'pink')
assert.equal(current.reportRedExitMode('cash-ledger-0.13.1'), 'pink_or_green')
const input = JSON.parse(fs.readFileSync(path.join(root, 'runtime/rvc001-v2-chart-inputs.json'), 'utf8'))
const bars = input.data.map(b => ({ ...b, al001: b.al001 ?? b.rvc001 })), dates = bars.map(b => b.date)
const series = current.al001Series(bars, dates, 2, true)
let markers = 0, shared = 0
for (let i = 0; i < bars.length; i++) {
  const value = bars[i].al001, candle = series[0].data[i]
  assert.deepEqual(candle.value, [value.open, value.close, value.low, value.high])
  assert.equal(candle.itemStyle.color, current.al001Colors[value.state])
  const points = series[0].markPoint.data.filter(p => p.coord[0] === i)
  assert.equal(points.length, [value.buy, value.sell, value.pink_exit, value.green_exit || (value.red_exit && value.state === 'green')].filter(Boolean).length)
  if (value.buy) assert.ok(points.some(p => p.name.includes('内轨突破转多') && p.symbol.startsWith('path://')))
  if (value.sell) assert.ok(points.some(p => p.name.includes('内轨突破转空') && p.symbol.startsWith('path://')))
  if (value.pink_exit) assert.ok(points.some(p => p.name.includes('阿雷红变') && p.symbol === 'circle'))
  if (value.green_exit && value.red_exit) {
    assert.equal(points.filter(p => p.symbol === 'circle').length, 1)
    assert.ok(points.some(p => p.name.includes('阿雷红变、阿雷绿变')))
    shared++
  }
  const tooltip = current.al001Tooltip(bars[i], dates[i], 2, true)
  assert.ok(tooltip.includes('MA5') && tooltip.includes('8日平均振幅') && tooltip.includes('副图价'))
  assert.ok(!/EMA|死叉|金叉|NaN|undefined/.test(tooltip))
  assert.ok(points.every(p => p.symbol !== 'triangle'))
  markers += points.length
}
for (const [i, field] of ['up', 'down', 'up1', 'down1'].entries()) {
  assert.deepEqual(series[i + 1].data, bars.map(b => b.al001[field]))
  assert.equal(series[i + 1].lineStyle.color, '#808080')
}
const old = JSON.parse(fs.readFileSync(path.join(root, 'runtime/rvc001-chart-inputs.json'), 'utf8')).map(fixture => ({ ...fixture, bars: fixture.bars.map(b => ({ ...b, al001: b.al001 ?? b.rvc001 })) }))
for (const fixture of old) {
  const days = fixture.bars.map(b => b.date)
  assert.equal(JSON.stringify(current.al001Series(fixture.bars, days, 2)), JSON.stringify(legacy.al001LegacySeries(fixture.bars, days, 2)))
  assert.equal(current.al001Tooltip(fixture.bars[0], days[0], 2), legacy.al001LegacyTooltip(fixture.bars[0], days[0], 2))
}
const blueTurn = { ...bars[0], al001: { ...bars[0].al001, state: 'blue', buy: false, sell: true,
  red_exit: false, pink_exit: false, green_exit: false, down_cross: true } }
const bluePoints = current.al001Series([blueTurn], ['2026-01-01'], 2)[0].markPoint.data
assert.equal(bluePoints.length, 1)
assert.ok(bluePoints[0].name.includes('转空'))
const sharedExit = { ...blueTurn, al001: { ...blueTurn.al001, state: 'green', red_exit: true, green_exit: true } }
const sharedPoints = current.al001Series([sharedExit], ['2026-01-01'], 2, true)[0].markPoint.data
assert.equal(sharedPoints.length, 2)
assert.equal(sharedPoints.filter(p => p.symbol === 'circle').length, 1)
assert.ok(sharedPoints.find(p => p.symbol === 'circle').name.includes('阿雷红变、阿雷绿变'))
assert.ok(current.al001Tooltip(sharedExit, '2026-01-01', 2, true).includes('阿雷红变、阿雷绿变出场'))
const initial = { ...bars[0], al001: { ...bars[0].al001, open: null, high: null, low: null, state: null,
  buy: false, sell: false, red_exit: false, pink_exit: false, green_exit: false } }
assert.deepEqual(current.al001Series([initial], ['2026-01-01'], 2)[0].data[0].value, ['-', initial.al001.close, '-', '-'])
assert.ok(!/undefined|NaN/.test(current.al001Tooltip(initial, '2026-01-01', 2)))
console.log(JSON.stringify({ verified: true, bars: bars.length, markers, shared_exits: shared, legacy_cases: old.length }))
