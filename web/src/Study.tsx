import { JobControls, jobStatus } from './JobControls'
import { useDisplay } from './Display'
import { rawValue, contextLabel } from './numbers'
import { Play, Square, Hexagon, Download, ChevronRight, FlaskConical } from 'lucide-react'
import { useState, useRef } from 'react'
import {
  download,
  explain,
  type Client,
  type Evidence,
  type Preflight,
  type Row,
  type Run,
  type Snapshot,
} from './api'

export const live = (r: Row) => ['queued', 'running', 'unknown', 'stopping'].includes(r.status)
type Props = {
  client: Client
  snap: Snapshot
  pre?: Preflight
  active?: Run
  launch: (op: Exclude<Row['op'], 'dose'>) => void
  stop: () => void
  open: (row: Row) => void
  reason: string
  busy: boolean
  offline: boolean
  retry: () => void
  check: (r: Row) => void
}
export function Studies({
  client,
  snap,
  pre,
  active,
  launch,
  stop,
  open,
  reason,
  busy,
  offline,
  retry,
  check,
}: Props) {
  const run = snap.runs.find(live),
    p = active?.progress
  return (
    <>
      <div className="studyrow">
        <FlaskConical />
        <div>
          <strong>Stationary · Joule heating</strong>
          <small>
            {pre?.available
              ? 'Elmer · ' + pre.solver?.profile + ' · ' + pre.solver?.openmp_threads + ' threads'
              : pre
                ? 'Elmer unavailable'
                : 'Preflight pending'}{' '}
            · r{snap.revision}
          </small>
        </div>
        <div className="row">
          {run ? (
            <button className="stop" disabled={busy || offline || active?.stop_requested} onClick={stop}>
              <Square />
              {active?.stop_requested ? 'Stop requested' : 'Stop job'}
            </button>
          ) : (
            <>
              <button onClick={retry} disabled={busy || offline}>
                Preflight
              </button>
              <button title={reason} disabled={!!reason} onClick={() => launch('mesh')}>
                <Hexagon /> Build mesh
              </button>
              <button
                title={reason}
                className="primary"
                disabled={!!reason}
                onClick={() => launch('solve')}
              >
                <Play /> Solve
              </button>
            </>
          )}
        </div>
      </div>
      {run ? (
        <div className="live" role="status">
          {run.op} · {jobStatus(active?.supervision?.state ?? run.status)} · r{run.rev} · {p?.phase} {p?.equation}{' '}
          {p?.iteration && ' · iteration ' + p.iteration}{' '}
          {run.status === 'unknown' && ' · Reconcile before retry'}
        </div>
      ) : (
        reason && <div className="notice">{reason}</div>
      )}
      {run && <JobControls key={run.run} client={client} project={snap.nodes[0]?.label || 'Studio project'}
        run={run.run} attempt={run.attempt} stage={p?.phase || run.op} supervision={active?.supervision}
        disabled={busy || offline} />}
      {!snap.runs.length ? (
        <div className="no-runs">
          Build a quadratic inspection mesh or solve with a fresh mesh. Each run pins its input revision.
        </div>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Operation</th>
              <th>Revision</th>
              <th>Run</th>
              <th>Status</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {[...snap.runs].reverse().map((r) => (
              <tr key={r.run}>
                <td>{r.op === 'mesh' ? 'Mesh' : 'Elmer'}</td>
                <td>{contextLabel(r.rev, snap.revision, r.op === 'solve' ? 'result' : 'mesh')}</td>
                <td>
                  <button className="link" title="Run details" onClick={() => check(r)}>
                    {r.run.slice(0, 8)}
                  </button>
                </td>
                <td>
                  <span className={r.status}>{r.status}</span>
                </td>
                <td>
                  {r.status === 'completed' && (
                    <button className="link" onClick={() => open(r)}>
                      Open {r.op === 'solve' ? 'result' : 'mesh'}
                      <ChevronRight />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}

const stats = {
  minimum: 'Minimum',
  volume_mean: 'Volume mean',
  nodal_mean: 'Nodal mean',
  maximum: 'Maximum',
}
type Method = keyof typeof stats
export function Results({
  records,
  client,
  current,
  focus,
  select,
  notify,
}: {
  records: Evidence[]
  client: Client
  current: number
  focus?: Evidence
  select: (e: Evidence) => void
  notify: (s: string) => void
}) {
  const { unit, temperature, number } = useDisplay()
  const [value, setValue] = useState<{ run: string; method: Method; raw: number }>()
  const evaluationSeq = useRef(0)
  const record = focus || records.at(-1)
  if (!record) return <p>Open a completed Elmer solve in Studies to inspect the stationary point field.</p>
  const { source: s } = record,
    methods = Object.keys(stats) as Method[]
  function csv() {
    const rows = [
      [
        'project',
        'revision',
        'run',
        'attempt',
        'artifact',
        'field',
        'frame',
        'width_mm',
        ...methods.map((k) => k + '_K'),
        'convergence',
        'verification',
        'physical_validation',
      ],
      ...records.map(({ source: a, values: b, ...r }) => [
        a.project,
        a.revision,
        a.run,
        a.attempt,
        a.artifact,
        a.quantity.field,
        a.quantity.frame,
        b.width_mm,
        ...methods.map((k) => b[k]),
        r.convergence,
        r.verification,
        r.physical_validation,
      ]),
    ]
    download(new Blob([rows.map((r) => r.join(',')).join('\n')], { type: 'text/csv' }), 'stationary.csv')
  }
  async function evaluate(method: Method) {
    const id = ++evaluationSeq.current
    try {
      const result = await client.query<{ value: number; unit: string }>({
        op: 'evaluate',
        method,
        run: s.run,
        artifact: s.artifact,
        field: 'T',
        association: 'point',
        frame: 0,
      })
      if (result.unit !== 'K') throw Error('Unexpected result unit')
      if (id === evaluationSeq.current)
        setValue({
          run: s.run,
          method,
          raw: result.value,
        })
    } catch (e) {
      notify(explain(e))
    }
  }
  const lo = Math.min(...records.map((r) => r.values.minimum)),
    hi = Math.max(...records.map((r) => r.values.maximum))
  return (
    <div className="results">
      <div className="resulthead">
        <b>Temperature · {unit}</b>{' '}
        <span>
          {contextLabel(s.revision, current, 'result')} · {s.run.slice(0, 8)} · point · frame 0
        </span>
        <button onClick={csv}>
          <Download /> CSV
        </button>
        <button
          title="Linked draft block and evidence"
          onClick={() =>
            download(
              new Blob([JSON.stringify(record, null, 2)], { type: 'application/json' }),
              'evidence-' + s.run + '.json',
            )
          }
        >
          Evidence
        </button>
      </div>
      <div className="science">
        {[
          ['Execution', record.execution],
          ['Convergence', record.convergence],
          ['Verification', record.verification],
          ['Physical validation', record.physical_validation],
        ].map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <b>{v}</b>
          </div>
        ))}
      </div>
      <div className="notice">
        {record.claim.scope} · {record.claim.limits}
      </div>
      <table>
        <thead>
          <tr>
            <th>Revision / mm</th>
            {methods.map((k) => (
              <th key={k}>{stats[k]}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {records.map((r) => (
            <tr key={r.source.run} className={r === record ? 'chosen' : ''}>
              <td>
                <button className="link" title={r.source.run} onClick={() => select(r)}>
                  r{r.source.revision} / {number(r.values.width_mm)}
                </button>
              </td>
              {methods.map((k) => (
                <td key={k} title={rawValue(r.values[k]) + ' K'}>
                  {temperature(r.values[k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="pad">
        <b>Temperature range · {unit}</b>{' '}
        <small>
          {temperature(lo)} to {temperature(hi)} · dot marks volume mean
        </small>
        {records.map((r) => {
          const at = (v: number) => (100 * (v - lo)) / (hi - lo || 1)
          return (
            <div key={r.source.run} className="range">
              <code>{r.source.run.slice(0, 8)}</code>
              <div>
                <div
                  style={{
                    left: at(r.values.minimum) + '%',
                    width: at(r.values.maximum) - at(r.values.minimum) + '%',
                  }}
                />
                <i style={{ left: at(r.values.volume_mean) + '%' }} />
              </div>
            </div>
          )
        })}
        <div className="row wrap">
          Evaluate{' '}
          {methods.map((k) => (
            <button key={k} onClick={() => evaluate(k)}>
              {stats[k]}
            </button>
          ))}
        </div>
        {value?.run === s.run && (
          <>
            <p>
              <b>
                {stats[value.method]} ={' '}
                <output data-raw={rawValue(value.raw)}>
                  {temperature(value.raw)} {unit}
                </output>
              </b>{' '}
              · Uncertainty {record.uncertainty}
            </p>
            <details>
              <summary>Raw evaluation · {s.run.slice(0, 8)}</summary>
              <code>{rawValue(value.raw)} K</code>
            </details>
          </>
        )}
        <details>
          <summary>Advanced details · verification record</summary>
          <pre>{JSON.stringify(record, null, 2)}</pre>
        </details>
        <button
          onClick={() =>
            client
              .original(s.run, s.artifact)
              .then((blob) => download(blob, s.run + '.esm'))
              .catch((e) => notify(explain(e)))
          }
        >
          <Download /> Native solved .esm
        </button>
      </div>
    </div>
  )
}
