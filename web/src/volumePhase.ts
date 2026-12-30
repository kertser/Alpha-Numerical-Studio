import type { VolumePhase } from '../../experiments/p2/contracts'

export type PhaseDraft = { law: 'auto' | VolumePhase['law']; text: string }
export const initialPhase = (phase?: VolumePhase | null): PhaseDraft => ({
  law: phase?.law || 'auto',
  text: phase?.table?.map(row => row.join('\t')).join('\n') || '',
})

export function angularDensity(text: string) {
  const lines = text.trim().split(/\r?\n/)
  if (lines.length < 2 || lines.length > 4096)
    throw Error('Enter 2–4096 pairs from backscatter (−1) to forward scatter (+1).')
  const rows: [number, number][] = []
  let total = 0, first = 0
  for (const [i, line] of lines.entries()) {
    const columns = line.trim().split(line.includes(',') ? /\s*,\s*/ : /\s+/)
    const [x, y] = columns.map(Number)
    const previous = rows.at(-1)
    if (columns.length !== 2 || columns.some(s => !/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(s)) ||
        !Number.isFinite(x) || !Number.isFinite(y) || x < -1 || x > 1 || y < 0 || y > 1e12)
      throw Error('Row ' + (i + 1) + ' needs a cosine in [−1, 1] and a nonnegative density per sr.')
    if (previous) {
      const [a, b] = previous
      if (x <= a) throw Error('Cosines must increase at row ' + (i + 1) + '.')
      // Exact solid-angle integrals of p and cos(theta) p for each linear segment.
      total += Math.PI * (x - a) * (b + y)
      first += Math.PI * (x - a) * ((2*a+x)*b + (a+2*x)*y) / 3
    }
    rows.push([x, y])
  }
  if (rows[0][0] !== -1 || rows.at(-1)![0] !== 1)
    throw Error('The first cosine must be −1 and the last +1.')
  if (!total) throw Error('At least one angular density must be positive.')
  return { rows: rows as NonNullable<VolumePhase['table']>, mean: first / total, total,
    normalized: Math.abs(total - 1) <= 1e-6 }
}

export function phaseInput(draft: PhaseDraft): VolumePhase | undefined {
  if (draft.law === 'auto') return undefined
  if (draft.law !== 'tabulated') return { law: draft.law }
  const density = angularDensity(draft.text)
  if (!density.normalized) throw Error('The phase function must integrate to one over solid angle.')
  return { law: draft.law, table: density.rows }
}
