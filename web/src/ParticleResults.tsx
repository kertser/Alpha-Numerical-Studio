import { useState } from 'react'
import { download } from './api'
import { XYChart } from './ScientificChart'
import { chartScale } from './fieldCatalogue'
import type { ParticleInertia } from '../../experiments/p2/contracts'
import type { ParticlePath } from './scene'

type Track = {
  summary: {
    termination_status: string
    residence_time: number
    statistical_weight: number
    termination_boundary: number | null
  }
  time_s: number[]
  position_m: number[][]
  velocity_m_s?: number[][]
  pressure_integral_Pa_s?: number[]
}
type Distribution = {
  mean: number | null
  median: number | null
  std: number | null
  outlet_recovery_fraction: number
  incomplete_fraction: number
  counts: Record<string, number>
  bin_edges: number[]
  histogram_weight: number[]
  cdf: number[]
  pdf: number[]
}
export type Tracking = (
  Track | { tracks: Track[]; injection: { distribution: string; mode?: string }; step_limit: number }
) & {
  release?: { inertia?: ParticleInertia }
  hydraulic?: { time?: number; outflow?: number; volume?: number } | null
  rtd?: Distribution
  pressure_statistics?: Distribution | null
}

export function ParticleResults({ data, run, path, preview }: {
  data: Tracking
  run: string
  path?: ParticlePath
  preview?: (path?: ParticlePath) => void
}) {
  const [particle, pick] = useState(path?.particle ?? 0)
  const [index, select] = useState(path?.sample ?? 0)
  const tracks = 'tracks' in data ? data.tracks : [data]
  const track = tracks[particle] || tracks[0]
  const n = Math.min(index, track.time_s.length - 1)
  const stats = data.rtd
  const inertia = data.release?.inertia
  const [axis, setAxis] = useState('Speed')
  const values = track.velocity_m_s?.map(v => axis === 'Speed' ? Math.hypot(...v) : v['XYZ'.indexOf(axis)]) ?? []
  const [unit, factor] = chartScale('m/s', Math.max(0, ...values.map(Math.abs)))
  function inspect(sample: number) {
    select(sample)
    if (path) preview?.({ ...path, sample })
  }
  const number = (x: number) => Number(x.toPrecision(7))
  const csv = (name: string, header: string, rows: (string | number)[][]) =>
    download(
      new Blob([[header, ...rows.map((row) => row.join(','))].join('\n')], { type: 'text/csv' }),
      run + '-' + name + '.csv',
    )
  return (
    <section className="particle-analysis" aria-label="Particle analysis">
      {inertia && <>
        <h4>Inertial particle · linear drag</h4>
        <p>τ = {number(inertia.relaxation_s)} s · Initial slip (m/s) {inertia.initial_slip_m_s.map(number).join(', ')}</p>
      </>}
      {stats && (
        <>
          <h4>Residence time distribution</h4>
          <p>
            {tracks.length} released · {number(stats.outlet_recovery_fraction * 100)}% recovered at outlets
          </p>
          <p>
            {Object.entries(stats.counts)
              .map(([k, v]) => k.replaceAll('_', ' ') + ' ' + v)
              .join(' · ')}
          </p>
          {'injection' in data && (
            <small>
              {data.injection.distribution === 'flux' ? 'Inward-flux sampling' :
                data.injection.mode === 'line' ? 'Line sampling' :
                data.injection.mode === 'region' ? 'Volume sampling' : 'Area sampling'} · equal
              parcel weights · {data.step_limit} steps per particle maximum
            </small>
          )}
          {stats.mean === null ? (
            <p>No outlet arrivals. Residence time statistics are unavailable.</p>
          ) : (
            <>
              <p>
                Outlet mean {number(stats.mean)} s · median {number(stats.median!)} s · standard deviation{' '}
                {number(stats.std!)} s
              </p>
              <details>
                <summary>Distribution by elapsed time</summary>
                <small>Moments use outlet arrivals. Cumulative recovery uses all released weight.</small>
                <table>
                  <thead>
                    <tr>
                      <th>Upper edge (s)</th>
                      <th>Recovered</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stats.cdf.map((v, i) => (
                      <tr key={i}>
                        <td>{number(stats.bin_edges[i + 1])}</td>
                        <td>
                          <meter min="0" max="1" value={v} /> {number(v * 100)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <button
                  onClick={() =>
                    csv(
                      'residence',
                      'lower_s,upper_s,weight,pdf_per_s,cumulative_recovery',
                      stats.cdf.map((v, i) => [
                        stats.bin_edges[i],
                        stats.bin_edges[i + 1],
                        stats.histogram_weight[i],
                        stats.pdf[i],
                        v,
                      ]),
                    )
                  }
                >
                  Export RTD CSV
                </button>
              </details>
            </>
          )}
          {data.hydraulic?.time != null && (
            <p>
              Nominal V/Q · {number(data.hydraulic.time)} s<br />
              Volume {number(data.hydraulic.volume!)} m³ · outlet flow {number(data.hydraulic.outflow!)}{' '}
              m³/s
            </p>
          )}
          {data.pressure_statistics?.mean != null && (
            <p>Mean integrated pressure at outlets · {number(data.pressure_statistics.mean)} Pa·s</p>
          )}
        </>
      )}
      {tracks.length > 1 && (
        <label className="cadField">
          Trajectory
          <select
            aria-label="Trajectory"
            value={particle}
            onChange={(e) => {
              const next = Number(e.target.value)
              pick(next)
              select(0)
              if (path) preview?.({ run, particle: next, points: tracks[next].position_m, sample: 0 })
            }}
          >
            {tracks.map((p, i) => (
              <option key={i} value={i}>
                {i + 1} · released at {number(p.time_s[0])} s
              </option>
            ))}
          </select>
        </label>
      )}
      <h4>
        Particle {particle + 1} · {track.summary.termination_status}
      </h4>
      <p>Tracked time {track.summary.residence_time.toPrecision(6)} s
        {track.summary.termination_boundary != null && ' · Boundary ' + track.summary.termination_boundary}</p>
      {preview && (
        <button type="button" aria-pressed={!!path}
          onClick={() => preview(path ? undefined : { run, particle, points: track.position_m, sample: n })}>
          {path ? 'Hide trajectory' : 'Show trajectory in graphics'}
        </button>
      )}
      {values.length > 1 && track.time_s[values.length - 1] > track.time_s[0] && <>
        <label>Particle velocity
          <select value={axis} onChange={e => setAxis(e.target.value)}>
            <option>Speed</option>
            {['X', 'Y', 'Z'].map(a => <option key={a} value={a}>{a} component</option>)}
          </select>
        </label>
        <XYChart key={particle + axis} argument="Time" argumentUnit="s" unit={unit} active={n}
          select={inspect} logarithmic={false} markSamples label="Particle velocity history"
          series={[{ label: axis === 'Speed' ? axis : 'Velocity ' + axis,
            samples: values.map((v, i) => ({ coordinate: track.time_s[i], value: v * factor })) }]} />
        <output>{axis} · {number(values[n] * factor)} {unit}</output>
      </>}
      <label>
        History · {track.time_s[n].toPrecision(6)} s
        <input
          type="range"
          min="0"
          max={track.time_s.length - 1}
          value={n}
          onChange={e => inspect(Number(e.target.value))}
        />
      </label>
      <p>XYZ (m) · {track.position_m[n].map(number).join(', ')}</p>
      {track.velocity_m_s && <p>Velocity (m/s) · {track.velocity_m_s[n].map(number).join(', ')}</p>}
      {track.pressure_integral_Pa_s && (
        <p>Integrated pressure · {number(track.pressure_integral_Pa_s[n])} Pa·s</p>
      )}
      <button
        onClick={() =>
          csv(
            'particle',
            'time_s,x_m,y_m,z_m' + (track.velocity_m_s ? ',vx_m_s,vy_m_s,vz_m_s' : ''),
            track.time_s.map((t, i) => [t, ...track.position_m[i], ...(track.velocity_m_s?.[i] ?? [])]),
          )
        }
      >
        Export trajectory
      </button>
      {'tracks' in data && (
        <button
          onClick={() =>
            csv(
              'paths',
              'particle,weight,status,termination_boundary,time_s,x_m,y_m,z_m,vx_m_s,vy_m_s,vz_m_s,pressure_integral_Pa_s',
              tracks.flatMap((p, id) =>
                p.time_s.map((t, i) => [
                  id + 1,
                  p.summary.statistical_weight,
                  p.summary.termination_status,
                  p.summary.termination_boundary ?? '',
                  t,
                  ...p.position_m[i],
                  ...p.velocity_m_s![i],
                  p.pressure_integral_Pa_s?.[i] ?? '',
                ]),
              ),
            )
          }
        >
          Export all histories
        </button>
      )}
    </section>
  )
}
