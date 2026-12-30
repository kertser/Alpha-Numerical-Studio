import { useEffect, useState, type RefObject } from 'react'
import { restoreParticleView, type ParticleView } from './particleView'
import { download, explain, type Client } from './api'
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

export type ParticleControls = {
  visibleRun?: string
  particleView?: ParticleView
  saveParticleView: (value: ParticleView) => void
  passiveCache: RefObject<{run: string; artifact: string; data: Tracking} | undefined>
}

function PathComparison({ original, reference, sample, plane, project }: {
  original: Track; reference: Track; sample: number; plane: string; project: (plane: string) => void
}) {
  const u = 'XYZ'.indexOf(plane[0])
  const v = 'XYZ'.indexOf(plane[1])
  const points = original.position_m.concat(reference.position_m)
  const xs = points.map(p => p[u]), ys = points.map(p => p[v])
  const left = Math.min(...xs), top = Math.max(...ys)
  const dx = Math.max(...xs) - left, dy = top - Math.min(...ys)
  const scale = Math.max(dx / 290, dy / 128)
  const pixel = (p: number[]) => [(p[u] - left) / scale + (310 - dx / scale) / 2,
                                  (top - p[v]) / scale + (148 - dy / scale) / 2]
  const line = (track: Track) => track.position_m.map(p => pixel(p).join(',')).join(' ')
  const [unit, factor] = chartScale('m', Math.max(dx, dy))
  const status = (p: Track) => p.summary.termination_status.replaceAll('_', ' ') + ' · ' +
    Number(p.summary.residence_time.toPrecision(6)) + ' s'
  return <figure className="particle-comparison">
    <figcaption>Path projection
      <select aria-label="Path projection" value={plane} onChange={e => project(e.target.value)}>
        {['XY', 'XZ', 'YZ'].map(p => <option key={p}>{p}</option>)}
      </select>
    </figcaption>
    {scale > 0 ? <>
      <svg viewBox="0 0 310 148" role="img" aria-label="Inertial and passive trajectories from the same release">
        <polyline points={line(reference)} stroke="var(--color-info)" strokeDasharray="5 3" />
        <polyline points={line(original)} stroke="var(--teal)" />
        <circle cx={pixel(original.position_m[sample])[0]} cy={pixel(original.position_m[sample])[1]} r="4"
          fill="var(--paper)" stroke="var(--teal)" />
      </svg>
      <small>{plane[0]} span {Number((dx * factor).toPrecision(5))} {unit} · {plane[1]} span {Number((dy * factor).toPrecision(5))} {unit}</small>
    </> : <p>No motion in this projection.</p>}
    <div>Inertial · {status(original)}</div>
    <div>Passive · {status(reference)}</div>
  </figure>
}

export function ParticleResults({ data, run, path, preview, client, artifact, revision, controls: preferences }: {
  controls?: ParticleControls
  client: Client
  artifact: string
  revision: number
  data: Tracking
  run: string
  path?: ParticlePath
  preview?: (path?: ParticlePath) => void
}) {
  const tracks = 'tracks' in data ? data.tracks : [data]
  const [saved] = useState(() => restoreParticleView(preferences?.particleView, run, artifact, tracks.map(p => p.time_s.length)))
  const [particle, pick] = useState(path?.particle ?? saved?.particle ?? 0)
  const [index, select] = useState(path?.sample ?? saved?.sample ?? 0)
  const [plane, project] = useState(saved?.plane ?? 'XY')
  const track = tracks[particle] || tracks[0]
  const n = Math.min(index, track.time_s.length - 1)
  const stats = data.rtd
  const inertia = data.release?.inertia
  const [reference, compare] = useState<Tracking | undefined>(() => {
    const cache = preferences?.passiveCache.current
    return cache?.run === run && cache.artifact === artifact ? cache.data : undefined
  })
  const [busy, wait] = useState(false)
  const [issue, fail] = useState('')
  const controls = reference && ('tracks' in reference ? reference.tracks : [reference])
  async function passive() {
    wait(true)
    fail('')
    try {
      const data = await client.query<Tracking>({ op: 'passive-reference', run, artifact, revision })
      if (preferences) preferences.passiveCache.current = { run, artifact, data }
      compare(data)
    } catch (error) {
      fail(explain(error))
    } finally {
      wait(false)
    }
  }
  const [axis, setAxis] = useState(saved?.axis ?? 'Speed')
  const remember = preferences?.saveParticleView
  useEffect(() => {
    if (!path && saved?.shown && preferences?.visibleRun === run)
      preview?.({ run, particle, sample: n, points: track.position_m })
  }, [])
  useEffect(() => {
    remember?.({ run, artifact, axis, plane, particle, sample: n, shown: !!path })
  }, [remember, run, artifact, axis, plane, particle, n, !!path])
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
      {inertia && !reference && <>
        <button disabled={busy} onClick={passive}>{busy ? 'Tracing on saved flow…' : 'Compare passive tracers'}</button>
        {issue && <p role="alert">{issue}</p>}
      </>}
      {controls && reference?.rtd && <>
        <h4>Same releases · saved velocity field</h4>
        <p>Passive outlet recovery {number(reference.rtd.outlet_recovery_fraction * 100)}%
          {reference.rtd.mean != null && ' · Mean ' + number(reference.rtd.mean) + ' s'}</p>
        <button onClick={() => csv('particle-comparison',
          'particle,model,weight,status,boundary,release_s,tracked_s,end_x_m,end_y_m,end_z_m',
          tracks.flatMap((p, i) => [p, controls[i]].map((row, j) => [
            i + 1, j ? 'passive' : 'linear drag', row.summary.statistical_weight,
            row.summary.termination_status, row.summary.termination_boundary ?? '', row.time_s[0],
            row.summary.residence_time, ...row.position_m[row.position_m.length - 1],
          ])))}>Export comparison</button>
      </>}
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
                {i + 1} · {p.summary.termination_status.replaceAll('_', ' ')} · released at {number(p.time_s[0])} s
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
      {controls && <PathComparison plane={plane} project={project} original={track} reference={controls[particle]} sample={n} />}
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
