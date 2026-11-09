// 新版仅公式箭头；2.0报告保留圆点，更早报告继续旧版渲染。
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
const api = load('api.ts'), legacy = load('al001Legacy.ts', { './api': api })
const current = load('al001.ts', { './api': api, './al001Legacy': legacy })
const bars = JSON.parse(fs.readFileSync(path.join(root, 'runtime/rvc001-v2-chart-inputs.json'), 'utf8')).data
  .map(bar => ({ ...bar, al001: bar.al001 ?? bar.rvc001 }))
const dates = bars.map(b => b.date)
const options = current.al001Series(bars, dates, 2), points = options[0].markPoint.data
assert.equal(points.length, 7)
assert.equal(points.filter(p => p.name.includes('转多')).length, 4)
assert.equal(points.filter(p => p.name.includes('转空')).length, 3)
assert.ok(points.every(p => p.symbol.startsWith('path://')))
for (let i = 0; i < bars.length; i++) {
  assert.ok(!/圆点|出场|下一交易日/.test(current.al001Tooltip(bars[i], dates[i], 2)))
}
assert.ok(!/圆点|出场|下一交易日/.test(options[0].markPoint.tooltip.formatter({ data: points[0] })))
assert.equal(current.reportStrategyExits({}), false)
assert.equal(current.reportFormula({ rvc001_formula: 'reconstructed' }), 'reconstructed')
assert.equal(current.reportStrategyExits({ al001_formula: 'reconstructed' }), true)
assert.equal(current.reportStrategyExits({ al001_formula: 'reconstructed', execution_timing: 'same_close' }), false)
assert.equal(current.reportStrategyExits({ al001_formula: 'reconstructed', execution_timing: 'next_open' }), false)
const old = current.al001Series(bars, dates, 2, true)
assert.equal(old[0].markPoint.data.length, 14)
assert.equal(old[0].markPoint.data.filter(p => p.symbol === 'circle').length, 7)
assert.deepEqual(options[0].data, old[0].data)
assert.deepEqual(options.slice(1), old.slice(1))
console.log(JSON.stringify({ verified: true, bars: bars.length, arrows: points.length, circles: 0, old_v2_markers: 14 }))
