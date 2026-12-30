export type Observation = {
  id: number
  outlet: number
  weight: number
  residence: number
  exposure: number | null
  lowerBound?: number | null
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

export type ExposureTrack = {
  particle: number; band: number | null
  start_s?: number | null; elapsed_s: number[]; covered_s: number[]
  samples_J_m2: number[]; all_bands_J_m2?: number[] | null
  coverage: 'complete' | 'lower_bound' | 'undefined'
}

// A recorded chord gives an interval average, never an instantaneous field.
// A partial interval cannot distinguish a dark region from missing coverage.
export function exposureIntervals(track: ExposureTrack, absolute: boolean) {
  const { elapsed_s: time, covered_s: covered, samples_J_m2: band, all_bands_J_m2: all } = track
  const origin = absolute ? track.start_s ?? 0 : 0
  return time.slice(1).map((end, i) => {
    const dt = end - time[i]
    const known = covered[i + 1] - covered[i]
    const tolerance = 1e-12 * dt + 8 * Number.EPSILON * end
    const complete = dt > 0 && known > 0 && Math.abs(known - dt) <= tolerance
    const rate = (values: number[]) => {
      if (!complete) return null
      const mean = (values[i + 1] - values[i]) / dt
      return Number.isFinite(mean) && mean >= 0 ? mean : null
    }
    return { start: origin + time[i], end: origin + end, coordinate: origin + time[i] + dt / 2,
      covered: known, value: rate(band), total: all ? rate(all) : null }
  })
}

export type DoseView = {
  band: string; metric: string; outlet: string; count: number; bin?: number
  particle: number; history: boolean; flowClock: boolean
  compare: boolean; rate: boolean; cursor: number
  cutoff_s?: number; cutoff_J_m2?: number
}

export function restoreDoseView(saved: DoseView | undefined, bands: number, particles: number[], outlets: number[]): DoseView {
  const count = saved && [5, 10, 20].includes(saved.count) ? saved.count : 10
  const band = saved?.band ?? 'all'
  const metric = saved?.metric ?? 'dose'
  const outlet = saved?.outlet ?? ''
  return {
    count, band: typeof band === 'string' && /^(0|[1-9]\d*)$/.test(band) && Number(band) < bands ? band : 'all',
    metric: ['dose', 'time', 'pairs', 'exposureCDF', 'timeCDF'].includes(metric) ? metric : 'dose',
    ...(saved?.cutoff_s != null && Number.isFinite(saved.cutoff_s) && saved.cutoff_s >= 0 ? { cutoff_s: saved.cutoff_s } : {}),
    ...(saved?.cutoff_J_m2 != null && Number.isFinite(saved.cutoff_J_m2) && saved.cutoff_J_m2 >= 0
      ? { cutoff_J_m2: saved.cutoff_J_m2 } : {}),
    outlet: outlets.some(id => id > 0 && String(id) === outlet) ? outlet : '',
    bin: saved?.bin != null && Number.isInteger(saved.bin) && saved.bin >= 0 && saved.bin < count ? saved.bin : undefined,
    particle: saved && particles.includes(saved.particle) ? saved.particle : particles[0],
    history: saved?.history === true, flowClock: saved?.flowClock === true,
    compare: saved?.compare !== false, rate: saved?.rate === true,
    cursor: saved && Number.isSafeInteger(saved.cursor) && saved.cursor >= 0 ? saved.cursor : 0,
  }
}

// Input contains outlet arrivals only. An incompletely covered exposure is bounded
// from below by the observed integral of nonnegative fluence rate. Unknown paths
// contribute to the possible fraction only above that bound, never to the known sum.
export function outletCurve(tracks: Observation[], outlet: number | undefined, time: boolean) {
  const events = tracks.flatMap(p => {
    if (outlet !== undefined && p.outlet !== outlet || !(p.weight > 0) || !Number.isFinite(p.weight)) return []
    const observation = time ? p.residence : p.exposure
    const known = observation !== null && Number.isFinite(observation) && observation >= 0
    const x = known ? observation : !time && p.lowerBound != null &&
      Number.isFinite(p.lowerBound) && p.lowerBound >= 0 ? p.lowerBound : 0
    return [{ ...p, x, known }]
  }).sort((a, b) => a.x - b.x || a.id - b.id)
  const total = events.reduce((s, p) => s+p.weight, 0)
  if (!events.length || !Number.isFinite(total)) return
  const steps: { x: number; minimum: number; maximum: number }[] = []
  let lower = 0, upper = 0
  for (const [i, p] of events.entries()) {
    if (p.known) lower += p.weight
    upper += p.weight
    if (events[i+1]?.x !== p.x) steps.push({ x:p.x, minimum:lower/total, maximum:upper/total })
  }
  function below(limit: number) {
    let left = 0, right = steps.length
    while (left < right) {
      const mid = Math.floor((left+right)/2)
      if (steps[mid].x < limit) left = mid+1
      else right = mid
    }
    const step = steps[left-1]
    return { minimum:step?.minimum ?? 0, maximum:step?.maximum ?? 0 }
  }
  return { steps, events, total, below, coverage:lower/total }
}
