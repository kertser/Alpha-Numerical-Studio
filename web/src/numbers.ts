// Presentation only. Renderers, comparisons and evidence keep the source value.
export const notations = ['auto', 'scientific', 'engineering'] as const
export type Display = { digits: number; notation: (typeof notations)[number]; temperature: string }
export type UnitScale = [label: string, factor: number, offset: number]
export const defaults: Display = { digits: 6, notation: 'auto', temperature: 'K' }
export function settings(value?: Partial<Display>): Display {
  const { digits, notation, temperature } = value ?? {}
  return {
    digits: digits && Number.isInteger(digits) && digits >= 3 && digits <= 12 ? digits : defaults.digits,
    notation: notation && notations.includes(notation) ? notation : defaults.notation,
    temperature: typeof temperature === 'string' ? temperature : defaults.temperature,
  }
}
export const rawValue = (v: number) => (Object.is(v, -0) ? '-0' : String(v))
export function presentation(options: Display, scales: UnitScale[]) {
  const { digits, notation } = options
  const [unit, factor, offset] = scales.find(([label]) => label === options.temperature) ?? ['K', 1, 0]
  function formatter(mode: Intl.NumberFormatOptions['notation']) {
    return new Intl.NumberFormat('en-US', {
      notation: mode,
      useGrouping: false,
      maximumSignificantDigits: digits,
    }).format
  }
  const plain = formatter('standard'),
    exponent = formatter(notation === 'engineering' ? 'engineering' : 'scientific')
  function number(v: number) {
    if (!Number.isFinite(v)) return '—'
    if (v === 0) return '0'
    return notation === 'auto' && Math.abs(v) >= 1e-3 && Math.abs(v) < 1e6 ? plain(v) : exponent(v)
  }
  return { unit, number, temperature: (kelvin: number) => number((kelvin - offset) / factor) }
}
export function contextLabel(revision: number, current: number, kind: string) {
  return revision === current
    ? 'Current model r' + current
    : 'Historical ' + kind + ' r' + revision + ' · current model r' + current
}

// Split only a complete numeric literal. The original string remains the model input.
export function displayLiteral(value: string, unit: string, choices: string[]) {
  const match = value.trim().match(/^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(?:\[([^\]]+)\])?$/i)
  if (!match || (match[2] && !choices.includes(match[2]))) return
  return { expression: match[1], source_unit: match[2] || unit }
}
