import { useState } from 'react'
import type { Change, ParticleRelease } from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'

export function ParticleSetup({
  release,
  commit,
  locked,
}: {
  release?: ParticleRelease | null
  commit: (change: Change) => Promise<void>
  locked: boolean
}) {
  const [error, setError] = useState('')
  return (
    <details>
      <summary>Passive particle · {release ? 'enabled' : 'off'}</summary>
      <p>
        Choose a point inside the fluid. Recheck after geometry changes. One-way tracing uses the stationary
        velocity field.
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
export function DatasetView({ data, run, client, artifact, revision }: Address & { data: Dataset }) {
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
            {field.name} · {field.unit} · {field.association}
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
