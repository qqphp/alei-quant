export type Coverage = { asset: string; expected: number | null; present: number | null; missing: number | null }
export function coverageText(c: Coverage) {
  if (c.expected === null || c.present === null) return '待核验'
  if (!c.expected) return '无成员'
  const pct = c.present === c.expected ? '100' : Math.min(99.99, (100 * c.present) / c.expected).toFixed(2)
  return `${c.present.toLocaleString('zh-CN')}/${c.expected.toLocaleString('zh-CN')} · ${pct}%`
}
