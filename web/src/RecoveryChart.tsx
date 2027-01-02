import { recovery, recoveryAt, type Parcel, type RecoveryView } from './recovery'
import { describe } from './ScientificChart'

type Series = NonNullable<ReturnType<typeof recovery>>
const pct = (v: number) => describe(v * 100) + '%'
const sorted = (data: number[]) => [...new Set(data)].sort((a, b) => a - b)
const y = (v: number) => 160 - 144 * v

export function RecoveryChart({
  tracks,
  other,
  view,
  change,
  select,
  exportRows,
}: {
  tracks: Parcel[]
  other?: Parcel[]
  view: RecoveryView
  change: (view: RecoveryView) => void
  select: (index: number) => void
  exportRows: (header: string, rows: (number | string)[][]) => void
}) {
  const releases = sorted(tracks.map((p) => p.time_s[0]))
  const outlets = sorted(
    [...tracks, ...(other ?? [])].flatMap(({ summary: s }) =>
      s.termination_status === 'outlet' && s.termination_boundary != null ? [s.termination_boundary] : [],
    ),
  )
  const chosen = { ...view, outlet: outlets.includes(view.outlet!) ? view.outlet : undefined }
  const a = recovery(tracks, chosen)
  const b = other && recovery(other, chosen)
  if (!a) return null
  const series: Series[] = b ? [a, b] : [a]
  const times = sorted(series.flatMap((s) => [0, ...s.jumps.map((j) => j.t), s.end]))
  const end = times.at(-1)!
  const x = (t: number) => 44 + (end ? t / end : 0) * 256
  const index =
    view.cursor === undefined
      ? times.length - 1
      : Math.max(
          0,
          times.findLastIndex((t) => t <= view.cursor!),
        )
  const t = times[index]
  const axisTitle = view.axis === 'age' ? 'Time since release' : 'Simulation time'
  function move(i: number) {
    change({ ...chosen, cursor: times[i] })
  }
  function exportCurve() {
    exportRows(
      'series,axis,pulse_s,outlet,time_s,released_weight,cumulative_recovery,arrival_parcels',
      series.flatMap((s, i) =>
        times.flatMap((time) => {
          const value = recoveryAt(s, time)
          return value
            ? [
                [
                  i ? 'B' : 'A',
                  view.axis,
                  view.release ?? 'all',
                  chosen.outlet ?? 'all',
                  time,
                  s.total,
                  value.fraction,
                  value.ids.join(' '),
                ],
              ]
            : []
        }),
      ),
    )
  }
  return (
    <details
      className="recovery-chart"
      open={view.open}
      onToggle={(e) => {
        if (view.open !== e.currentTarget.open) change({ ...chosen, open: e.currentTarget.open })
      }}
    >
      <summary>Cumulative outlet recovery</summary>
      <label>
        Time basis
        <select
          value={view.axis}
          onChange={(e) =>
            change({ ...chosen, axis: e.target.value === 'time' ? 'time' : 'age', cursor: undefined })
          }
        >
          <option value="age">Time since release</option>
          <option value="time">Simulation time</option>
        </select>
      </label>
      {releases.length > 1 && (
        <label>
          Release pulse
          <select
            value={view.release ?? ''}
            onChange={(e) =>
              change({
                ...chosen,
                release: e.target.value ? Number(e.target.value) : undefined,
                cursor: undefined,
              })
            }
          >
            <option value="">All pulses</option>
            {releases.map((value) => (
              <option key={value} value={value}>
                {value} s
              </option>
            ))}
          </select>
        </label>
      )}
      {outlets.length > 1 && (
        <label>
          Outlet boundary
          <select
            value={chosen.outlet ?? ''}
            onChange={(e) =>
              change({
                ...chosen,
                outlet: e.target.value ? Number(e.target.value) : undefined,
                cursor: undefined,
              })
            }
          >
            <option value="">All outlets</option>
            {outlets.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      )}
      <svg
        viewBox="0 0 316 186"
        role="img"
        aria-label="Cumulative fraction of released weight at outlets"
        onPointerDown={(event) => {
          const box = event.currentTarget.getBoundingClientRect()
          const px = ((event.clientX - box.left) * 316) / box.width
          move(
            times.reduce((i, time, j) => (Math.abs(x(time) - px) < Math.abs(x(times[i]) - px) ? j : i), 0),
          )
        }}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((f) => (
          <g key={f}>
            <line x1={44} x2={300} y1={y(f)} y2={y(f)} stroke="var(--line)" />
            <text x={38} y={y(f) + 4} textAnchor="end">
              {pct(f)}
            </text>
          </g>
        ))}
        <text x={44} y={180}>
          0 s
        </text>
        <text x={300} y={180} textAnchor="end">
          {describe(end)} s
        </text>
        <line x1={x(t)} x2={x(t)} y1={9} y2={166} stroke="var(--muted)" />
        {series.map((s, i) => {
          const value = recoveryAt(s, t)
          return (
            <g key={i} stroke={i ? 'var(--color-info)' : 'var(--teal)'} strokeWidth={2.3} fill="none">
              <path
                d={
                  'M44,160 ' +
                  s.jumps.map((j) => 'H' + x(j.t) + 'V' + y(j.fraction)).join(' ') +
                  ' H' +
                  x(s.end)
                }
                strokeDasharray={i ? '6 4' : undefined}
              />
              {value && <circle cx={x(t)} cy={y(value.fraction)} r={i ? 6 : 3} />}
            </g>
          )
        })}
      </svg>
      <input
        aria-label="Recovery event"
        type="range"
        min="0"
        max={times.length - 1}
        value={index}
        aria-valuetext={describe(t) + ' s'}
        onChange={(e) => move(+e.target.value)}
      />
      <output>
        {axisTitle} · {describe(t)} s
      </output>
      {series.map((s, i) => {
        const v = recoveryAt(s, t)
        return (
          <div key={i} className="recovery-trace">
            <b>
              {i ? 'B · Replay' : 'A · Saved'} · {v ? pct(v.fraction) : 'Beyond observation'}
            </b>
            <div>
              {s.count} arrivals · final {pct(s.fraction)}
            </div>
            {!!s.count && <div>P10 / P50 / P90 · {s.quantiles.map(describe).join(' / ')} s</div>}
            {!i &&
              v?.ids.map((id) => (
                <button key={id} type="button" onClick={() => select(id - 1)}>
                  Show arrival {id}
                </button>
              ))}
          </div>
        )
      })}
      <small>
        Recovery uses all weight released in the selected pulses. Percentiles use only observed arrivals. No
        interpolation between events.
      </small>
      <button type="button" onClick={exportCurve}>
        Export recovery CSV
      </button>
    </details>
  )
}
