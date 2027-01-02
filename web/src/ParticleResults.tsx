import { RecoveryChart } from './RecoveryChart'
import type { RecoveryView } from './recovery'
import { useEffect, useState, type RefObject } from 'react'
import { ParticleMotion, readMotion } from './ParticleMotion'
import { PropertyFacts } from './EngineeringForm'
import { pathPosition, restoreParticleView, type ParticleView } from './particleView'
import { download, explain, type Client } from './api'
import { XYChart } from './ScientificChart'
import { chartScale } from './fieldCatalogue'
import type { ParticleInertia, StokesSphere } from '../../experiments/p2/contracts'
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
  wall_rebounds?: {
    sample: number; boundary: number; time_s: number; position_m: number[]; normal: number[]
    incident_m_s: number[]; reflected_m_s: number[]; restitution: number
  }[]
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
  release?: { inertia?: ParticleInertia; step: number; duration: number }
  hydraulic?: { time?: number; outflow?: number; volume?: number } | null
  rtd?: Distribution
  pressure_statistics?: Distribution | null
  stokes?: StokesSphere & {
    fluid_density_kg_m3: number; dynamic_viscosity_Pa_s: number; kinematic_viscosity_m2_s: number
    terminal_slip_m_s: number[]; peak_particle_reynolds: number | null; matched_samples: number; total_samples: number
  }
}

export type ParticleControls = {
  visibleRun?: string
  particleView?: ParticleView
  saveParticleView: (value: ParticleView) => void
  referenceCache: RefObject<{run: string; artifact: string; data: Tracking} | undefined>
}

function motionLabel(motion?: ParticleInertia) {
  return motion ? 'Linear drag · τ = ' + motion.relaxation_s + ' s' : 'Passive'
}

function PathComparison({ original, reference, sample, plane, project, labels }: {
  labels: string[]
  original: Track; reference: Track; sample: number; plane: string; project: (plane: string) => void
}) {
  const u = 'XYZ'.indexOf(plane[0])
  const v = 'XYZ'.indexOf(plane[1])
  const time = original.time_s[sample]
  const other = pathPosition(reference,time)
  const separation = other && Math.hypot(...other.map((v,i) => v - original.position_m[sample][i]))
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
      <svg viewBox="0 0 310 148" role="img" aria-label="Archived and comparison paths from the same release">
        <polyline points={line(reference)} stroke="var(--color-info)" strokeDasharray="5 3" />
        <polyline points={line(original)} stroke="var(--teal)" />
        {other && <rect x={pixel(other)[0]-5} y={pixel(other)[1]-5} width="10" height="10"
          stroke="var(--color-info)" fill="var(--paper)" />}
        <circle cx={pixel(original.position_m[sample])[0]} cy={pixel(original.position_m[sample])[1]} r="4"
          fill="var(--paper)" stroke="var(--teal)" />
      </svg>
      <small>{plane[0]} span {Number((dx * factor).toPrecision(5))} {unit} · {plane[1]} span {Number((dy * factor).toPrecision(5))} {unit}</small>
    </> : <p>No motion in this projection.</p>}
    <p title="The square uses linear interpolation of B in physical time. Distance uses all three coordinates.">
      {Number(time.toPrecision(6))} s · {separation === undefined ? 'B outside tracking interval' :
        '3D separation ' + Number((separation*factor).toPrecision(6)) + ' ' + unit}
    </p>
    <div>A · {labels[0]} · {status(original)}</div>
    <div>B · {labels[1]} · {status(reference)}</div>
  </figure>
}

export function ParticleResults({ data, run, path, preview, client, artifact, revision, controls: preferences }: {
  controls?: ParticleControls
  client?: Client
  artifact: string
  revision: number
  data: Tracking
  run: string
  path?: ParticlePath
  preview?: (path?: ParticlePath) => void
}) {
  const tracks = 'tracks' in data ? data.tracks : [data]
  const [saved] = useState(() => restoreParticleView(preferences?.particleView, run, artifact, tracks.map(p => p.time_s.length)))
  const [recovery, setRecovery] = useState<RecoveryView>(saved?.recovery ?? { open:false, axis:'age' })
  const [particle, pick] = useState(path?.particle ?? saved?.particle ?? 0)
  const [index, select] = useState(path?.sample ?? saved?.sample ?? 0)
  const [plane, project] = useState(saved?.plane ?? 'XY')
  const track = tracks[particle] || tracks[0]
  const n = Math.min(index, track.time_s.length - 1)
  const stats = data.rtd
  const inertia = data.release?.inertia
  const stokes = data.stokes
  const nonlinear = stokes?.drag_model === 'schiller-naumann'
  const sphereDrag = stokes ? (nonlinear ? 'Schiller–Naumann' : 'Stokes') : undefined
  const [reference, compare] = useState<Tracking | undefined>(() => {
    const cache = preferences?.referenceCache.current
    return cache?.run === run && cache.artifact === artifact ? cache.data : undefined
  })
  const [busy, wait] = useState(false)
  const [issue, fail] = useState('')
  const controls = reference && ('tracks' in reference ? reference.tracks : [reference])
  const [draft, setDraft] = useState<Record<string,string>>({})
  const variant = reference?.release?.inertia
  async function replay(motion?: ParticleInertia) {
    if (!client) return
    wait(true)
    fail('')
    try {
      const data = await client.query<Tracking>(motion
        ? { op: 'inertial-reference', run, artifact, revision, inertia: motion }
        : { op: 'passive-reference', run, artifact, revision })
      if (preferences) preferences.referenceCache.current = { run, artifact, data }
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
    remember?.({ run, artifact, recovery, axis, plane, particle, sample: n, shown: !!path })
  }, [remember, run, artifact, recovery, axis, plane, particle, n, !!path])
  const values = track.velocity_m_s?.map(v => axis === 'Speed' ? Math.hypot(...v) : v['XYZ'.indexOf(axis)]) ?? []
  const [unit, factor] = chartScale('m/s', Math.max(0, ...values.map(Math.abs)))
  function inspect(sample: number) {
    select(sample)
    if (path) preview?.({ ...path, sample, reveal: false })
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
        <h4>{sphereDrag ? 'Spherical ' + sphereDrag + ' drag and buoyancy' : 'Inertial particle · linear drag'}</h4>
        <p>{nonlinear ? 'Stokes relaxation time ' : ''}τ = {number(inertia.relaxation_s)} s · Initial slip (m/s) {inertia.initial_slip_m_s.map(number).join(', ')}</p>
        {inertia.acceleration_m_s2 && <p>Acceleration (m/s²) {inertia.acceleration_m_s2.map(number).join(', ')}</p>}
        {inertia.wall_restitution != null && <p>Specular wall rebound · normal restitution {number(inertia.wall_restitution)}</p>}
      </>}
      {stokes && <>
        <PropertyFacts rows={[
          ['Particle diameter', number(stokes.diameter_m*1e6) + ' µm'],
          ['Particle density', number(stokes.density_kg_m3) + ' kg/m³'],
          ['Archived fluid density', number(stokes.fluid_density_kg_m3) + ' kg/m³'],
          ['Archived molecular viscosity', number(stokes.dynamic_viscosity_Pa_s) + ' Pa·s'],
          ['Still-fluid terminal slip (m/s)', stokes.terminal_slip_m_s.map(number).join(', ')],
          ['Peak sampled particle Reynolds number', stokes.peak_particle_reynolds == null ? 'Unavailable'
            : String(number(stokes.peak_particle_reynolds))],
          ['Velocity samples used', stokes.matched_samples + '/' + stokes.total_samples],
        ]} />
        {!nonlinear && stokes.peak_particle_reynolds != null && stokes.peak_particle_reynolds >= .1 && <p>
          The sampled particle Reynolds number reaches 0.1 or more. Review the accuracy of Stokes drag for this release.
        </p>}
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
          <RecoveryChart tracks={tracks} other={controls} view={recovery} change={setRecovery}
            exportRows={(header, rows) => csv('recovery', header +
              ',model,tau_s,slip_x_m_s,slip_y_m_s,slip_z_m_s,ax_m_s2,ay_m_s2,az_m_s2,max_step_s,run,revision,artifact',
              rows.map(row => {
                const release = row[0] === 'A' ? data.release : reference?.release
                const motion = release?.inertia
                return [...row, row[0] === 'A' && sphereDrag ? sphereDrag : motion ? 'linear drag' : 'passive',
                  motion?.relaxation_s ?? '',
                  ...(motion?.initial_slip_m_s ?? [0,0,0]), ...(motion?.acceleration_m_s2 ?? [0,0,0]),
                  release?.step ?? '', run, revision, artifact]
              }))}
            select={i => {
              const sample = tracks[i].time_s.length - 1
              pick(i)
              select(sample)
              preview?.({ run, particle: i, reveal: true, points: tracks[i].position_m, sample })
            }} />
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
      {client && inertia && (!reference || variant) && (
        <button type="button" disabled={busy} onClick={() => replay()}>Compare passive tracers</button>
      )}
      {client && data.release && <details>
        <summary>Compare particle motion</summary>
        <p>Reuse the same release positions, times, weights and archived velocity. The step is limited to
          the smaller of {data.release.step} s and τ/2. The study and its saved tracks stay unchanged.</p>
        <form onSubmit={e => {
          e.preventDefault()
          void replay(readMotion(new FormData(e.currentTarget)))
        }}>
          <fieldset className="engineering-form" disabled={busy}>
            <ParticleMotion original={variant ?? inertia} draft={draft}
              edit={(key,value) => { setDraft(current => ({ ...current, [key]:value })); fail('') }} />
            <button type="submit">Trace on saved flow</button>
          </fieldset>
        </form>
      </details>}
      {busy && <p role="status">Tracing on saved flow…</p>}
      {issue && <p role="alert">{issue}</p>}
      {controls && reference?.rtd && <>
        <h4>Same releases · saved velocity field</h4>
        {variant && <p>Initial slip (m/s) {variant.initial_slip_m_s.map(number).join(', ')}
          {' · '}Acceleration (m/s²) {(variant.acceleration_m_s2 ?? [0,0,0]).map(number).join(', ')}</p>}
        <p>{motionLabel(variant)} outlet recovery {number(reference.rtd.outlet_recovery_fraction * 100)}%
          {reference.rtd.mean != null && ' · Mean ' + number(reference.rtd.mean) + ' s'}</p>
        <button type="button" onClick={() => csv('particle-comparison',
          'particle,model,weight,status,boundary,release_s,tracked_s,end_x_m,end_y_m,end_z_m,series,tau_s,slip_x_m_s,slip_y_m_s,slip_z_m_s,ax_m_s2,ay_m_s2,az_m_s2,max_step_s,run,revision,artifact',
          tracks.flatMap((p, i) => [p, controls[i]].map((row, j) => {
            const release = (j ? reference : data).release
            const motion = release?.inertia
            return [
              i + 1, !j && sphereDrag ? sphereDrag : motion ? 'linear drag' : 'passive', row.summary.statistical_weight,
              row.summary.termination_status, row.summary.termination_boundary ?? '', row.time_s[0],
              row.summary.residence_time, ...row.position_m[row.position_m.length - 1], j ? 'B' : 'A',
              motion?.relaxation_s ?? '', ...(motion?.initial_slip_m_s ?? ['','','']),
              ...(motion?.acceleration_m_s2 ?? (motion ? [0,0,0] : ['','',''])), release?.step ?? '', run, revision, artifact,
            ]
          })))}>Export comparison</button>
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
              if (path) preview?.({ run, particle: next, reveal: true, points: tracks[next].position_m, sample: 0 })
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
          onClick={() => preview(path ? undefined : { run, particle, reveal: true, points: track.position_m, sample: n })}>
          {path ? 'Hide trajectory' : 'Show trajectory in graphics'}
        </button>
      )}
      {!!track.wall_rebounds?.length && <details>
        <summary>Wall rebounds · {track.wall_rebounds.length}</summary>
        <small>The velocity history shows the outgoing value at each impact. CSV includes both sides of the jump.</small>
        <div className="engineering-actions">
          {track.wall_rebounds.map(event => <button key={event.sample} type="button" onClick={() => inspect(event.sample)}>
            Boundary {event.boundary} · {number(event.time_s)} s
          </button>)}
          <button type="button" onClick={() => csv('wall-rebounds',
            'run,revision,artifact,particle,sample_index,boundary,time_s,x_m,y_m,z_m,nx,ny,nz,incident_vx_m_s,incident_vy_m_s,incident_vz_m_s,reflected_vx_m_s,reflected_vy_m_s,reflected_vz_m_s,restitution',
            track.wall_rebounds!.map(event => [run, revision, artifact, particle+1, event.sample, event.boundary, event.time_s,
              ...event.position_m, ...event.normal, ...event.incident_m_s, ...event.reflected_m_s, event.restitution]))}>Export wall rebounds (CSV)</button>
        </div>
      </details>}
      {controls && <PathComparison labels={[sphereDrag ?? motionLabel(inertia),motionLabel(variant)]} plane={plane} project={project} original={track} reference={controls[particle]} sample={n} />}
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
