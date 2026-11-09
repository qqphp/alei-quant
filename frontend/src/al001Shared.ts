/** AL001 / legacy chart shared helpers. Prefer AL001 names in new code. */
export type Al001State = 'red' | 'pink' | 'blue' | 'green'

export const AL001_TRACKS = ['up', 'down', 'up1', 'down1'] as const
export const AL001_ARROW = 'path://M0,-8L-6,0L-2,0L-2,8L2,8L2,0L6,0Z'

/** Old engine 0.13.0 used pink-only red-exit; newer builds use pink_or_green. */
export function reportRedExitMode(engineVersion: string) {
  return engineVersion === 'cash-ledger-0.13.0' ? 'pink' : 'pink_or_green'
}

/** Resolve formula from current AL001 fields, falling back to legacy rvc001_* on old manifests. */
export function reportFormula(manifest: { al001_formula?: string; rvc001_formula?: string }) {
  return (manifest.al001_formula ?? manifest.rvc001_formula) === 'reconstructed' ? 'reconstructed' : 'legacy'
}

export function reportStrategyExits(manifest: { al001_formula?: string; rvc001_formula?: string; execution_timing?: string }) {
  return reportFormula(manifest) === 'reconstructed' && manifest.execution_timing === undefined
}

export function greenExitName(value: { red_exit?: boolean; green_exit?: boolean; state?: Al001State | null }) {
  return [value.red_exit && value.state === 'green' ? '阿雷红变' : '', value.green_exit ? '阿雷绿变' : ''].filter(Boolean).join('·')
}
