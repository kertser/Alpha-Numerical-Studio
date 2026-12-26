import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, Boxes, Grid3X3, Play, Square, SquareFunction, Thermometer, Zap } from 'lucide-react'
import type {
  Assignment,
  CadBuild,
  Change,
  Definition,
  Interface,
  Source,
} from '../../experiments/p2/contracts'
import { type Client, download, explain, type Row } from './api'
import { type Camera, type Layer, type Style } from './scene'
import { combine, parseIds } from './selection'
import { initialStyle, Viewport } from './Viewport'

type Spec = {
  kind: Assignment['kind']
  title: string
  level?: string
  fields: { key: string; label: string; unit: string; initial: string }[]
}
type Input = {
  node: string
  label: string
  kind: string
  default: boolean
  effective?: number[]
  removable: boolean
  selection?: { entities: number[]; all: boolean }
  source?: { library: string; digest: string; overrides: string[] }
  assignment?: { named?: string }
  review?: { entities: number[] }
  fields: Record<string, string>
  evaluated?: Record<string, unknown>
}
type Info = {
  ready: boolean
  topology: string
  runs: Row[]
  diagnostics: string[]
  mesh?: string
  mesh_issue?: string
  solver?: { profile: string; binary: string; openmp_threads: number }
  component: string
  study?: string
  assignments: Spec[]
  interfaces: { kind: Interface['kind']; title: string }[]
  domains: number[]
  exterior: number[]
  named: Record<string, { level: string; numbers: number[] }>
  materials: Record<string, Record<string, string>>
  build: string
  rows: Input[]
  capabilities: unknown
}
type Job = {
  run: string
  revision: number
  status: string
  progress?: { phase: string; iteration?: number }
  failure?: unknown
  intent: { op: string }
  result?: {
    source?: Source
    artifact?: string
    mesh: { nodes: number; elements: number; order: number }
    values?: Record<string, number>
    deck?: string
    convergence?: string
    verification: string
    physical_validation: string
    worst?: { cell: number; region: number; quality: number }[]
  }
}
type Plot = { x: number[]; y: number[]; x_unit: string; y_unit: string }
type Props = {
  client: Client
  base: number
  scene?: CadBuild
  locked: boolean
  commit: (c: Change) => Promise<void>
  close: () => void
  show: (layer?: Layer) => void
  level: string
  picked: number[]
  focus: string
  format: (n: number) => string
  build: () => void
}
const uid = () => crypto.randomUUID().replaceAll('-', '')
const active = (state: string) => ['running', 'queued', 'stopping', 'unknown'].includes(state)

export function Science({
  client,
  base,
  scene,
  locked,
  commit,
  show,
  close,
  level,
  picked,
  focus,
  format,
  build,
}: Props) {
  const [info, update] = useState<Info>()
  const [error, fail] = useState('')
  const [busy, pending] = useState(false)
  const [job, setJob] = useState<Job>()
  const [run, select] = useState('')
  const [form, edit] = useState<{ spec: Spec; node?: string }>()
  const [inputs, type] = useState<Record<string, string>>({})
  const [lib, source] = useState('')
  const [named, name] = useState('')
  const [numbers, write] = useState('')
  const [def, define] = useState<Definition>()
  const [table, rows] = useState('')
  const [plot, draw] = useState<Plot>()
  const [range, bounds] = useState(['0', '1'])
  const [prior, compare] = useState<Job>()
  const [refresh, reload] = useState(0)
  const [tab, open] = useState('Model')
  const live = scene?.final && scene.revision === base
  function issue(e: unknown) {
    fail(explain(e))
  }
  function start(spec: Spec, row?: Input) {
    edit({ spec, node: row?.node })
    define(undefined)
    type(row?.fields ?? Object.fromEntries(spec.fields.map((p) => [p.key, p.initial])))
    source(row?.source?.library || '')
    const bound = row?.assignment?.named
    name(bound && info?.named[bound]?.numbers.join(',') === row?.selection?.entities.join(',') ? bound : '')
    write(row?.selection?.entities.join(', ') || '')
    open('Model')
    fail('')
  }
  function definition(row?: Input) {
    edit(undefined)
    define({
      op: 'define',
      kind: (row?.kind as Definition['kind']) || 'variables',
      name: String(row?.evaluated?.name || ''),
      node: row?.node,
      expression: String(row?.evaluated?.expression || ''),
    })
    rows((row?.evaluated?.table as Definition['table'])?.map((p) => [p.x, p.y].join(', ')).join('\n') || '')
    draw(undefined)
    open('Model')
    fail('')
  }
  useEffect(() => {
    let live = true
    client
      .query<Info>({ op: 'science', base })
      .then((v) => {
        if (!live) return
        update(v)
        if (!run && v.runs[0]) select(v.runs[0].run)
        if (!v.ready) return
        const row = v.rows.find((r) => r.node === focus)
        if (row && !refresh) {
          const spec = v.assignments.find((s) => s.kind === row.kind)
          if (spec) start(spec, row)
          if (row.kind.startsWith('func.') || row.kind === 'variables') definition(row)
        }
      })
      .catch(issue)
    return () => {
      live = false
    }
  }, [base, focus, refresh])
  const running = info?.runs.find((r) => active(r.status))
  useEffect(() => {
    if (!run) return
    let live = true,
      timer = 0
    const poll = async () => {
      try {
        const j = await client.query<Job>({ op: 'run', run })
        if (!live) return
        setJob(j)
        if (active(j.status)) timer = window.setTimeout(poll, 850)
        else if (running?.run === run || !info?.runs.some((r) => r.run === run)) reload((v) => v + 1)
      } catch (e) {
        if (live) issue(e)
      }
    }
    void poll()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [run, refresh])
  async function submit(op: 'compute' | 'generate-mesh' | 'stop') {
    if (!info || busy) return
    pending(true)
    fail('')
    try {
      const key = uid()
      const result = await client.query<{ run: string }>(
        op === 'stop'
          ? { op, run, key }
          : op === 'compute'
            ? { op, base, key, study: info.study!, mesh: info.mesh! }
            : { op, base, key, component: info.component },
      )
      select(result.run)
      reload((v) => v + 1)
      open('Study')
    } catch (e) {
      issue(e)
    } finally {
      pending(false)
    }
  }
  function save() {
    if (!info) return
    fail('')
    try {
      if (form) {
        const { spec, node } = form
        const ids =
          spec.level && !named
            ? parseIds(numbers, spec.level === 'domain' ? info.domains : info.exterior)
            : []
        const fields = Object.fromEntries(Object.entries(inputs).filter(([, v]) => v.trim()))
        void commit({
          op: 'assign',
          kind: spec.kind,
          build: info.build,
          node,
          fields,
          library: lib || null,
          named: named || null,
          numbers: ids,
        })
      } else if (def) {
        const tableRows =
          def.kind === 'func.interp'
            ? table
                .trim()
                .split('\n')
                .map((line) => {
                  const pair = line.split(',').map((s) => s.trim())
                  if (pair.length !== 2) throw Error('Enter one x, y pair per line')
                  return { x: pair[0], y: pair[1] }
                })
            : []
        void commit({ ...def, expression: tableRows.length ? '' : def.expression, table: tableRows })
      }
    } catch (e) {
      issue(e)
    }
  }
  const spec = form?.spec
  const row = info?.rows?.find((r) => r.node === (form?.node || def?.node))
  const result = job?.run === run ? job.result : undefined
  const layer = (worst?: number) => {
    if (!result || !job) return
    show({
      project: client.project,
      revision: job.revision,
      run,
      artifact: result.source?.artifact || result.artifact!,
      source: result.source || null,
      worst,
    })
  }
  return (
    <div className="cadForm scientificInputs">
      <div className="cadTitle">
        <strong>Scientific model</strong>
        <button title="Geometry properties" onClick={close}>
          <ArrowLeft /> CAD
        </button>
      </div>
      <div className="pad">
        <div className="row">
          {['Model', 'Study'].map((k) => (
            <button key={k} disabled={!info} aria-pressed={tab === k} onClick={() => open(k)}>
              {k}
            </button>
          ))}
          <button
            onClick={() => {
              reload((n) => n + 1)
              fail('')
            }}
          >
            Refresh
          </button>
        </div>
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {!info?.ready && info && (
          <>
            <p>{info.diagnostics.join(' · ')}</p>
            <p>
              Build one 3D solid component. Review the native domains and exterior boundaries. Changed
              topology requires new assignments.
            </p>
            {live ? (
              <button
                className="primary"
                disabled={locked}
                onClick={() => commit({ op: 'prepare', build: scene.build })}
              >
                Use final geometry
              </button>
            ) : (
              <button disabled={locked} onClick={build}>
                Build final geometry
              </button>
            )}
          </>
        )}
        {info?.ready && tab === 'Model' && (
          <>
            <small>
              {info.domains.length} {info.domains.length === 1 ? 'domain' : 'domains'} ·{' '}
              {info.exterior.length} exterior faces · r{base}
            </small>
            {live && !form && !def && (
              <button disabled={locked} onClick={() => commit({ op: 'prepare', build: scene.build })}>
                Review latest geometry and sets
              </button>
            )}
            {form || def ? (
              <>
                <h3>{spec?.title || 'Definition'}</h3>
                {spec && (
                  <>
                    {spec.kind === 'material' && (
                      <>
                        <label className="cadField">
                          Source
                          <select
                            aria-label="Material source"
                            value={lib}
                            onChange={(e) => {
                              source(e.target.value)
                              type({})
                            }}
                          >
                            <option value="">Custom solid</option>
                            {Object.keys(info.materials).map((k) => (
                              <option key={k}>{k}</option>
                            ))}
                          </select>
                        </label>
                        {lib && <small>Library values appear in grey. Enter a quantity to override.</small>}
                      </>
                    )}
                    {spec.level && (
                      <>
                        <label className="cadField">
                          Selection
                          <select
                            aria-label="Assignment source"
                            value={named}
                            onChange={(e) => name(e.target.value)}
                          >
                            <option value="">Explicit IDs</option>
                            {Object.entries(info.named)
                              .filter(([, g]) => g.level === spec.level)
                              .map(([n]) => (
                                <option key={n}>{n}</option>
                              ))}
                          </select>
                        </label>
                        <label className="cadField">
                          {spec.level === 'domain' ? 'Domains' : 'Exterior faces'}
                          <input
                            aria-label="Native targets"
                            disabled={!!named}
                            value={named ? info.named[named]?.numbers.join(', ') : numbers}
                            placeholder="1, 3-5"
                            onChange={(e) => write(e.target.value)}
                          />
                        </label>
                        {!named && (
                          <div className="row">
                            <button
                              onClick={() =>
                                write((spec.level === 'domain' ? info.domains : info.exterior).join(', '))
                              }
                            >
                              All {spec.level === 'domain' ? 'domains' : 'exterior'}
                            </button>
                            {level === spec.level &&
                              picked.length > 0 &&
                              live &&
                              scene.topology === info.topology && (
                                <button onClick={() => write(picked.join(', '))}>Use picked IDs</button>
                              )}
                          </div>
                        )}
                        {row?.review && (
                          <p className="warning">Review previous IDs {row.review.entities.join(', ')}</p>
                        )}
                      </>
                    )}
                    {spec.fields.map((p) => (
                      <label key={p.key} className="cadField">
                        <span>
                          {p.label} <small>{p.unit}</small>
                        </span>
                        <input
                          aria-label={'Value ' + p.key}
                          value={inputs[p.key] || ''}
                          placeholder={info.materials[lib]?.[p.key] || p.initial}
                          onChange={(e) => type({ ...inputs, [p.key]: e.target.value })}
                        />
                      </label>
                    ))}
                  </>
                )}
                {def && (
                  <>
                    {!def.node && (
                      <select
                        aria-label="Definition type"
                        value={def.kind}
                        onChange={(e) => define({ ...def, kind: e.target.value as Definition['kind'] })}
                      >
                        <option value="variables">Component variable</option>
                        <option value="func.analytic">Analytic · dimensionless x</option>
                        <option value="func.interp">Linear interpolation</option>
                      </select>
                    )}
                    <label className="cadField">
                      Name
                      <input value={def.name} onChange={(e) => define({ ...def, name: e.target.value })} />
                    </label>
                    {def.kind === 'func.interp' ? (
                      <textarea
                        aria-label="Data pairs"
                        placeholder={'0[s], 300[K]\n1[s], 310[K]'}
                        rows={4}
                        value={table}
                        onChange={(e) => rows(e.target.value)}
                      />
                    ) : (
                      <label className="cadField">
                        Expression
                        <input
                          value={def.expression}
                          onChange={(e) => define({ ...def, expression: e.target.value })}
                        />
                      </label>
                    )}
                    {def.node && def.kind !== 'variables' && (
                      <>
                        <h4>Evaluate saved function</h4>
                        {range.map((v, i) => (
                          <label key={i} className="cadField">
                            {i ? 'End' : 'Start'}
                            <input
                              value={v}
                              onChange={(e) => bounds(range.map((x, j) => (i === j ? e.target.value : x)))}
                            />
                          </label>
                        ))}
                        <button
                          onClick={() => {
                            draw(undefined)
                            client
                              .query<Plot>({
                                op: 'sample',
                                node: def.node!,
                                base,
                                start: range[0],
                                end: range[1],
                                count: 65,
                              })
                              .then(draw)
                              .catch(issue)
                          }}
                        >
                          Plot values
                        </button>
                        {plot && <Graph plot={plot} format={format} />}
                      </>
                    )}
                  </>
                )}
                <div className="row">
                  <button disabled={locked} className="primary" onClick={save}>
                    Apply input
                  </button>
                  <button
                    onClick={() => {
                      edit(undefined)
                      define(undefined)
                      fail('')
                    }}
                  >
                    Back
                  </button>
                  {row?.removable && (
                    <button
                      disabled={locked}
                      onClick={() => commit({ op: 'remove-input', node: row.node })}
                    >
                      Remove
                    </button>
                  )}
                </div>
                {row && (
                  <details>
                    <summary>Saved values and source</summary>
                    <pre>{JSON.stringify(row, null, 2)}</pre>
                  </details>
                )}
              </>
            ) : (
              <>
                <div className="cadPalette">
                  {info.interfaces.map((i) => (
                    <button
                      disabled={locked}
                      key={i.kind}
                      data-interface={i.kind}
                      onClick={() => commit({ op: 'interface', kind: i.kind })}
                    >
                      {i.kind === 'ec' ? <Zap /> : i.kind === 'stationary' ? <Play /> : <Thermometer />}
                      {i.title}
                    </button>
                  ))}
                  {info.assignments.map((s) => (
                    <button key={s.kind} data-input={s.kind} onClick={() => start(s)}>
                      {s.kind === 'material' ? (
                        <Boxes />
                      ) : s.kind.startsWith('ec') ? (
                        <Zap />
                      ) : s.kind.endsWith('size') ? (
                        <Grid3X3 />
                      ) : (
                        <Thermometer />
                      )}
                      {s.title}
                    </button>
                  ))}
                  <button onClick={() => definition()}>
                    <SquareFunction />
                    Definition
                  </button>
                </div>
                <h4>Assignments and defaults</h4>
                {info.rows.map((r) => {
                  const s = info.assignments.find((s) => s.kind === r.kind)
                  const d = r.kind.startsWith('func.') || r.kind === 'variables'
                  const text = (
                    <>
                      <span>
                        {r.label}
                        {r.source?.overrides.length && r.source.library ? (
                          <small> · overrides {r.source.overrides.join(', ')}</small>
                        ) : null}
                      </span>
                      <small>
                        {r.review
                          ? 'Reassign'
                          : r.effective
                            ? r.effective.length
                              ? 'Default · ' + r.effective.length + ' exterior'
                              : 'Overridden'
                            : r.default
                              ? 'Default'
                              : r.selection?.all
                                ? 'All domains'
                                : r.selection?.entities.join(', ')}
                      </small>
                    </>
                  )
                  return s || d ? (
                    <button
                      key={r.node}
                      className="inputRow"
                      onClick={() => (s ? start(s, r) : definition(r))}
                    >
                      {text}
                    </button>
                  ) : (
                    <div key={r.node} className="inputRow">
                      {text}
                      {r.removable && (
                        <button
                          disabled={locked}
                          onClick={() => commit({ op: 'remove-input', node: r.node })}
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  )
                })}
              </>
            )}
          </>
        )}
        {info && tab === 'Study' && (
          <>
            {info.ready && (
              <>
                <h3>Gmsh · quadratic tetrahedra</h3>
                <p>
                  {info.mesh_issue ||
                    (info.mesh
                      ? 'Compatible mesh ' + info.mesh.slice(0, 8)
                      : 'Generate a computational mesh')}
                </p>
                <button
                  disabled={busy || !!running || !!info.mesh_issue || locked}
                  onClick={() => submit('generate-mesh')}
                >
                  <Grid3X3 />
                  Generate mesh
                </button>
                <h3>Stationary · Elmer</h3>
                {info.solver ? (
                  <small title={info.solver.binary}>
                    {info.solver.profile} · serial · {info.solver.openmp_threads} threads
                  </small>
                ) : (
                  <p>Solver unavailable</p>
                )}
                {info.diagnostics.map((v, i) => (
                  <p className="warning" key={i}>
                    {v}
                  </p>
                ))}
                <div className="row">
                  {!info.study && (
                    <button
                      disabled={locked}
                      onClick={() => commit({ op: 'interface', kind: 'stationary' })}
                    >
                      Create stationary study
                    </button>
                  )}
                  <button
                    className="primary"
                    disabled={
                      busy || !!running || locked || !info.mesh || !info.solver || !!info.diagnostics.length
                    }
                    onClick={() => submit('compute')}
                  >
                    <Play />
                    Solve
                  </button>
                </div>
              </>
            )}
            {!!info.runs.length && (
              <>
                <h4>Attempts · original revisions</h4>
                <select
                  aria-label="Attempt"
                  value={run}
                  disabled={!!running}
                  onChange={(e) => select(e.target.value)}
                >
                  {info.runs.map((r) => (
                    <option value={r.run} key={r.run}>
                      {r.op} · r{r.rev} · {r.status} · {r.run.slice(0, 8)}
                    </option>
                  ))}
                </select>
              </>
            )}
            {job && job.run === run && (
              <>
                <p>
                  {job.revision !== base ? 'Historical · ' : ''}
                  {job.status} {active(job.status) && job.progress?.phase}{' '}
                  {active(job.status) && job.progress?.iteration}
                </p>
                {active(job.status) && (
                  <button disabled={busy || job.status === 'stopping'} onClick={() => submit('stop')}>
                    <Square />
                    Request stop
                  </button>
                )}
                {job.failure != null && <pre>{JSON.stringify(job.failure, null, 2)}</pre>}
                {result && (
                  <>
                    <p>
                      {result.mesh.nodes} nodes · {result.mesh.elements} elements
                    </p>
                    {result.values && (
                      <>
                        <b>{result.convergence}</b>
                        <p>
                          Verification {result.verification} · physical validation{' '}
                          {result.physical_validation}
                        </p>
                        {Object.entries(result.values).map(([k, v]) => (
                          <div key={k} className="inputRow" title={String(v)}>
                            {k.replace('_', ' ')} <b>{format(v)} K</b>
                          </div>
                        ))}
                        {prior?.result?.values && (
                          <p>
                            Δ volume mean from r{prior.revision} ·{' '}
                            {format(result.values.volume_mean - prior.result.values.volume_mean)} K
                          </p>
                        )}
                        <button onClick={() => compare(job)}>Pin for comparison</button>
                      </>
                    )}
                    <button className="primary" onClick={() => layer()}>
                      {result.source ? 'View temperature' : 'Inspect mesh'}
                    </button>
                    {result.worst && (
                      <details>
                        <summary>Lowest minSICN · {format(result.worst[0].quality)}</summary>
                        {result.worst.map((cell, i) => (
                          <button key={i} onClick={() => layer(i)}>
                            D{cell.region} · cell {cell.cell} · {format(cell.quality)}
                          </button>
                        ))}
                      </details>
                    )}
                    {result.deck && (
                      <details>
                        <summary>Native solver input</summary>
                        <pre>{result.deck}</pre>
                      </details>
                    )}
                    <button
                      onClick={() =>
                        client
                          .original(run, result.source?.artifact || result.artifact!)
                          .then((blob) =>
                            download(blob, run + (result.source ? '.esm' : '-' + result.artifact + '.npz')),
                          )
                          .catch(issue)
                      }
                    >
                      Download native artifact
                    </button>
                    <details>
                      <summary>Full precision and provenance</summary>
                      <pre>{JSON.stringify(job, null, 2)}</pre>
                    </details>
                  </>
                )}
              </>
            )}
            <details>
              <summary>Backend qualification</summary>
              <pre>{JSON.stringify(info.capabilities, null, 2)}</pre>
            </details>
          </>
        )}
      </div>
    </div>
  )
}

function Graph({ plot, format }: { plot: Plot; format: Props['format'] }) {
  const lo = Math.min(...plot.y),
    hi = Math.max(...plot.y)
  return (
    <figure>
      <figcaption>
        {format(hi)} {plot.y_unit}
      </figcaption>
      <svg viewBox="0 0 240 100">
        <polyline
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          points={plot.y
            .map((y, i) =>
              [2 + (236 * i) / (plot.y.length - 1), hi === lo ? 50 : 98 - (96 * (y - lo)) / (hi - lo)].join(
                ',',
              ),
            )
            .join(' ')}
        />
      </svg>
      <figcaption>
        {format(lo)} {plot.y_unit} · x {format(plot.x[0])} – {format(plot.x.at(-1)!)} {plot.x_unit}
      </figcaption>
      <details>
        <summary>Samples</summary>
        <pre>{plot.x.map((x, i) => x + '   ' + plot.y[i]).join('\n')}</pre>
      </details>
    </figure>
  )
}

export function AssetView({
  client,
  base,
  layer,
  close,
  owner,
}: {
  client: Client
  base: number
  layer: Layer
  owner: (id: string) => void
  close: () => void
}) {
  const camera = useRef<Camera | undefined>(undefined),
    epoch = useRef(0)
  const [style, setStyle] = useState<Style>({
    ...initialStyle,
    mode: layer.source ? 'Temperature' : 'Mesh',
    edges: !layer.source,
  })
  const [ids, choose] = useState<number[]>([])
  return (
    <Viewport
      client={client}
      current={base}
      layer={layer}
      epoch={epoch}
      camera={camera}
      selected={ids}
      onScene={() => {}}
      onPick={(_, hits, intent) => choose(combine(ids, hits, intent))}
      inspectOwner={owner}
      describeOwner={(id) => id.slice(0, 8)}
      setCamera={(c) => (camera.current = c)}
      style={style}
      setStyle={setStyle}
      record={!!layer.source}
      geometry={close}
    />
  )
}
