import type { FieldSource } from './scene'
import { useState } from 'react'
import type { Change, ParticleRelease } from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'

export function ParticleSetup({
  start,
  release,
  commit,
  locked,
}: {
  start?: number
  release?: ParticleRelease | null
  commit: (change: Change) => Promise<void>
  locked: boolean
}) {
  const [error, setError] = useState('')
  return (
    <details>
      <summary>Passive particle · {release ? 'enabled' : 'off'}</summary>
      <p>
        Choose a point inside the fluid. Recheck after geometry changes.{' '}
        {start === undefined
          ? 'One-way tracing uses the stationary velocity field.'
          : 'Injection starts at the first saved velocity frame (' +
            start +
            ' s). Tracing ends no later than the last saved frame.'}
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const data = new FormData(e.currentTarget)
          const value = (name: string) => Number(data.get(name))
          if (value('duration') / value('step') > 2000) return setError('Use at most 2000 nominal steps.')
          setError('')
          void commit({
            op: 'configure-trace',
            release: {
              x: value('x'),
              y: value('y'),
              z: value('z'),
              duration: value('duration'),
              step: value('step'),
            },
          })
        }}
      >
        {(['x', 'y', 'z', 'duration', 'step'] as const).map((k) => (
          <label className="cadField" key={k}>
            {k} ({k.length === 1 ? 'm' : 's'})
            <input required type="number" name={k} step="any" defaultValue={release?.[k]} />
          </label>
        ))}
        {error && <p role="alert">{error}</p>}
        <button disabled={locked}>Save release</button>
        {release && (
          <button
            type="button"
            disabled={locked}
            onClick={() => commit({ op: 'configure-trace', release: null })}
          >
            Disable tracking
          </button>
        )}
      </form>
    </details>
  )
}
type Range = { minimum: number; maximum: number; min_node: number; max_node: number }
export type Dataset = {
  fields?: {
    hash: string
    mesh: string
    frame: number
    axes?: { time_s?: number; mode?: number; frequency_Hz?: number; load_factor?: number }
    name: string
    unit: string
    association: string
    components: string[]
  }[]
  statistics?: Record<string, Record<string, Range>>
  trajectory?: {
    summary: { termination_status: string; residence_time: number }
    time_s: number[]
    position_m: number[][]
  }
}
type Field = NonNullable<Dataset['fields']>[number]
type Address = { client: Client; run: string; artifact: string; revision: number }
type Extremum = { node: number; value: number; xyz_m: number[] }
type Measure = { source: FieldSource; derived: boolean; minimum: Extremum; maximum: Extremum }
type Plot = { plot: (source: FieldSource) => void }
function Locations({ field, client, run, artifact, revision, plot }: Address & Plot & { field: Field }) {
  const [statistics, report] = useState<Record<string, Measure>>()
  const [selected, select] = useState('')
  const [busy, wait] = useState(false)
  const [failure, fail] = useState('')
  async function evaluate() {
    wait(true)
    fail('')
    try {
      const result = await client.query<{ quantities: string[]; statistics: Record<string, Measure> }>({
        op: 'nodal-statistics',
        run,
        artifact,
        revision,
        field: field.name,
        frame: field.axes ? field.frame : undefined,
        checksum: field.hash,
        mesh: field.mesh,
      })
      report(Object.fromEntries(result.quantities.map((name) => [name, result.statistics[name]])))
      select(result.quantities[0])
    } catch (e) {
      fail(explain(e))
    } finally {
      wait(false)
    }
  }
  const metric = statistics?.[selected]
  const ends = ['minimum', 'maximum'] as const
  function exportTable() {
    if (!statistics) return
    const rows = Object.entries(statistics).flatMap(([quantity, m]) =>
      ends.map((end) =>
        [
          run,
          revision,
          artifact,
          field.mesh,
          field.hash,
          field.name,
          quantity,
          m.derived,
          field.unit,
          end,
          m[end].value,
          m[end].node,
          ...m[end].xyz_m,
          field.frame,
          field.axes?.time_s ?? '',
          field.axes?.mode ?? '',
          field.axes?.frequency_Hz ?? '',
          field.axes?.load_factor ?? '',
        ].join(','),
      ),
    )
    download(
      new Blob(
        [
          [
            'run,revision,artifact,mesh,field_checksum,field,quantity,derived,unit,extremum,value,node,x_m,y_m,z_m,frame,time_s,mode,frequency_Hz,load_factor',
            ...rows,
          ].join('\n'),
        ],
        { type: 'text/csv' },
      ),
      run + '-' + field.name + '-extrema.csv',
    )
  }
  return (
    <section aria-label={field.name + ' extrema'}>
      {!statistics && (
        <button disabled={busy} onClick={evaluate}>
          {busy ? 'Evaluating…' : 'Locate extrema'}
        </button>
      )}
      {failure && <p role="alert">{failure}</p>}
      {statistics && metric && (
        <>
          <label style={{ display: 'grid', gap: 4 }}>
            Quantity
            <select value={selected} onChange={(e) => select(e.target.value)}>
              {Object.keys(statistics).map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
          </label>
          <small>
            {metric.derived ? 'Derived at native nodes' : 'Native nodal values'} · first node on ties
          </small>
          {ends.map((end) => (
            <p key={end}>
              {end === 'minimum' ? 'Minimum' : 'Maximum'} ·{' '}
              <b>
                {metric[end].value.toPrecision(7)} {field.unit}
              </b>
              <br />
              Node {metric[end].node} · XYZ (m){' '}
              {metric[end].xyz_m.map((x) => Number(x.toPrecision(7))).join(', ')}
            </p>
          ))}
          <button onClick={() => plot(metric.source)}>Plot quantity</button>
          <button onClick={exportTable}>Export all extrema (CSV)</button>
        </>
      )}
    </section>
  )
}

function Probe({ field, client, run, artifact, revision }: Address & { field: Field }) {
  const [output, set] = useState('')
  const [loading, read] = useState(false)
  return (
    <form
      className="scienceFields"
      onSubmit={async (e) => {
        e.preventDefault()
        const start = Number(new FormData(e.currentTarget).get('node'))
        read(true)
        try {
          const row = await client.query<{ binary: string; hash: string; columns: string[] }>({
            op: 'native-samples',
            run,
            revision,
            artifact,
            mesh: field.mesh,
            field: field.name,
            frame: field.axes ? field.frame : undefined,
            checksum: field.hash,
            start,
            count: 1,
          })
          const bytes = Uint8Array.from(atob(row.binary), (s) => s.charCodeAt(0))
          const checksum = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
            v.toString(16).padStart(2, '0'),
          ).join('')
          if (checksum !== row.hash || bytes.length !== 8 * row.columns.length)
            throw Error('Sample integrity check failed')
          const values = new DataView(bytes.buffer)
          set(
            'Node ' +
              start +
              ' · ' +
              row.columns
                .map((c, i) => c + ' ' + values.getFloat64(i * 8, true).toPrecision(7))
                .join(' · '),
          )
        } catch (e) {
          set(explain(e))
        } finally {
          read(false)
        }
      }}
    >
      <div className="row">
        <input
          style={{ width: '7em' }}
          name="node"
          type="number"
          min="0"
          defaultValue="0"
          required
          aria-label={'Native node · ' + field.name}
        />
        <button disabled={loading}>Probe node</button>
      </div>
      {output && <output>{output}</output>}
    </form>
  )
}
export function DatasetView({
  data,
  run,
  client,
  artifact,
  revision,
  plot,
}: Address & Plot & { data: Dataset }) {
  const track = data.trajectory
  const [index, select] = useState(0)
  const n = Math.min(index, (track?.time_s.length || 1) - 1)
  if (!data.statistics) return null
  return (
    <>
      <h4>Native fields</h4>
      {data.fields?.map((field) => (
        <details key={field.name} open>
          <summary>
            {field.name === 'displacement_phasor' ? 'Displacement phasor' : field.name} · {field.unit} ·{' '}
            {field.association}
          </summary>
          {Object.entries(data.statistics![field.name]).map(([component, r]) => (
            <div
              className="inputRow"
              key={component}
              title={'Native node indices · ' + r.min_node + ' / ' + r.max_node}
            >
              {component}{' '}
              <b>
                {r.minimum.toPrecision(5)} … {r.maximum.toPrecision(5)}
              </b>
            </div>
          ))}
          <Probe {...{ client, run, artifact, revision, field }} />
          <Locations {...{ client, run, artifact, revision, field, plot }} />
        </details>
      ))}
      {track && (
        <section>
          <h4>Particle 1 · {track.summary.termination_status}</h4>
          <p>Tracked time {track.summary.residence_time.toPrecision(6)} s</p>
          <label>
            History · {track.time_s[n].toPrecision(6)} s
            <input
              type="range"
              min="0"
              max={track.time_s.length - 1}
              value={n}
              onChange={(e) => select(Number(e.target.value))}
            />
          </label>
          <p>XYZ (m) · {track.position_m[n].map((x) => x.toPrecision(5)).join(', ')}</p>
          <button
            onClick={() =>
              download(
                new Blob(
                  [
                    [
                      'time_s,x_m,y_m,z_m',
                      ...track.time_s.map((t, i) => [t, ...track.position_m[i]].join(',')),
                    ].join('\n'),
                  ],
                  { type: 'text/csv' },
                ),
                run + '-particle.csv',
              )
            }
          >
            Export trajectory
          </button>
        </section>
      )}
      <button
        onClick={() =>
          download(new Blob([JSON.stringify(data)], { type: 'application/json' }), run + '-dataset.json')
        }
      >
        Export result metadata
      </button>
    </>
  )
}
