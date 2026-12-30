export type Observation = {
  id: number
  outlet: number
  weight: number
  residence: number
  exposure: number | null
}

export function particleDistribution(recovered: Observation[], outlet: number | undefined,
  metric: 'exposure' | 'residence', count: number) {
  const selected = recovered.filter((p) => p.weight > 0 && (outlet === undefined || p.outlet === outlet))
  const denominator = selected.reduce((sum, p) => sum + p.weight, 0)
  const samples = selected.flatMap((p) => {
    const x = p[metric]
    return x === null || !Number.isFinite(x) ? [] : [{ ...p, x }]
  }).sort((a, b) => a.x - b.x)
  if (!samples.length) return
  const lo = samples[0].x
  const hi = samples[samples.length - 1].x
  const total = samples.reduce((sum, p) => sum + p.weight, 0)
  const mean = samples.reduce((sum, p) => sum + (p.weight / total) * p.x, 0)
  function percentile(fraction: number) {
    let cumulative = 0
    for (const sample of samples) {
      cumulative += sample.weight
      if (cumulative >= total * fraction) return sample.x
    }
    return hi
  }
  // Collapse repeated edges at the available floating-point precision.
  const edges = lo === hi ? [lo, hi] : [...new Set([lo, ...Array.from({ length: count - 1 },
    (_, i) => lo + (hi - lo) * ((i + 1) / count)), hi])]
  const bins = edges.slice(1).map((upper, i) => {
    const lower = edges[i]
    const last = i === edges.length - 2
    const members = samples.filter(({ x }) => lower <= x && (last ? x <= upper : x < upper))
    return { lower, upper, last, members, fraction: members.reduce((sum, p) => sum + p.weight, 0) / denominator }
  })
  return { mean, quantiles: [.1, .5, .9].map(percentile), bins, coverage: total / denominator, samples }
}

// Each point is an observed pair. The slope from the origin is the
// path-averaged fluence rate, defined only for positive residence time.
export function exposurePairs(recovered: Observation[], outlet?: number) {
  return recovered.flatMap(p => {
    if (outlet !== undefined && p.outlet !== outlet) return []
    if (!(p.weight > 0) || !Number.isFinite(p.weight) || !Number.isFinite(p.residence) || p.residence < 0 ||
        p.exposure === null || !Number.isFinite(p.exposure) || p.exposure < 0) return []
    const rate = p.exposure / p.residence
    return [{ ...p, exposure: p.exposure, rate: p.residence > 0 && Number.isFinite(rate) ? rate : null }]
  }).sort((a, b) => a.residence - b.residence || a.id - b.id)
}
