export type RecoveryView = {
  open: boolean
  axis: 'age' | 'time'
  outlet?: number
  release?: number
  cursor?: number
}

export type Parcel = {
  time_s: number[]
  summary: {
    residence_time: number
    termination_status: string
    termination_boundary: number | null
    statistical_weight: number
  }
}

export function readRecovery(view?: RecoveryView): RecoveryView | undefined {
  if (!view || typeof view.open !== 'boolean' || !['age', 'time'].includes(view.axis)) return
  const { open, axis, outlet, release, cursor } = view
  if (outlet !== undefined && (!Number.isSafeInteger(outlet) || outlet < 1)) return
  if ([release, cursor].some((x) => x !== undefined && (!Number.isFinite(x) || x < 0))) return
  return { open, axis, outlet, release, cursor }
}

// The denominator belongs to the pulse, never to the selected outlet.
// Time ties form one right-continuous jump. Wall hits remain unrecovered.
export function recovery(tracks: Parcel[], view: RecoveryView) {
  const cohort = tracks
    .map((p, i) => ({ ...p, id: i + 1 }))
    .filter((p) => view.release === undefined || p.time_s[0] === view.release)
  const total = cohort.reduce((w, p) => w + p.summary.statistical_weight, 0)
  if (!Number.isFinite(total) || total <= 0 || cohort.some((p) => p.summary.statistical_weight < 0)) return
  const time = (p: Parcel) => (view.axis === 'age' ? p.summary.residence_time : p.time_s.at(-1)!)
  if (cohort.some((p) => !Number.isFinite(time(p)) || time(p) < 0)) return
  const end = Math.max(...cohort.map(time))
  const arrivals = cohort
    .filter(
      ({ summary: s }) =>
        s.termination_status === 'outlet' &&
        s.statistical_weight > 0 &&
        (view.outlet === undefined || s.termination_boundary === view.outlet),
    )
    .sort((a, b) => time(a) - time(b))
  const jumps: { t: number; ids: number[]; fraction: number }[] = []
  let received = 0
  for (const parcel of arrivals) {
    const t = time(parcel)
    received += parcel.summary.statistical_weight
    if (jumps.at(-1)?.t !== t) jumps.push({ t, ids: [], fraction: 0 })
    const last = jumps.at(-1)!
    last.ids.push(parcel.id)
    last.fraction = Math.min(received / total, 1)
  }
  const fraction = jumps.at(-1)?.fraction ?? 0
  const quantiles = jumps.length
    ? [0.1, 0.5, 0.9].map((p) => jumps.find((j) => j.fraction >= p * fraction)!.t)
    : []
  return { jumps, fraction, quantiles, end, total, count: arrivals.length }
}

export function recoveryAt(series: NonNullable<ReturnType<typeof recovery>>, time: number) {
  if (time > series.end || time < 0) return
  const jump = series.jumps.findLast((row) => row.t <= time)
  return { fraction: jump?.fraction ?? 0, ids: jump?.t === time ? jump.ids : [] }
}
