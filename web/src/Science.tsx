import { Monitor, SolverPanel, type Settings, type Progress } from './SolverPanel'
import { useEffect, useRef, useState } from 'react'

import { personal, type Reference } from './optical'
import { Expression, type SymbolRow } from './Expressions'
import { literal } from './completion'
import { ActionButton, type Action } from './CadCommands'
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

type Target = NonNullable<Assignment['target_level']>
const targetLabels: Record<Target, string> = {
  domain: 'Domains',
  boundary: 'Faces',
  edge: 'Edges',
  point: 'Vertices',
}
type Spec = {
  kind: Assignment['kind']
  title: string
  level?: Target
  fields: {
    key: string
    label: string
    unit: string
    initial: string
    units: string[]
    dimension: string
  }[]
}
type Input = {
  node: string
  label: string
  kind: string
  default: boolean
  effective?: number[]
  removable: boolean
  selection?: { level: Target; entities: number[]; all: boolean }
  source?: { library: string; digest: string; overrides: string[] }
  assignment?: { named?: string }
  review?: { entities: number[] }
  fields: Record<string, string>
  evaluated?: Record<string, unknown>
}
export type Info = {
  symbols: SymbolRow[]
  required: string[]
  catalogue: {
    name: string
    category: string
    note: string
    properties: Record<string, string>
    optical?: string
    dispersion?: string
    wavelength?: number[]
    assignable: boolean
  }[]
  physics: {
    kind: string
    category: string
    title: string
    dimensions: string[]
    description: string
    admitted: boolean
  }[]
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
  settings?: Settings[]
  algorithm: NonNullable<Assignment['algorithm']>
  extent: number
  targets: Record<Target, number[]>
  domains: number[]
  exterior: number[]
  named: Record<string, { level: string; numbers: number[] }>
  materials: Record<string, Record<string, string>>
  build: string
  rows: Input[]
  capabilities: unknown
}
export type Job = {
  run: string
  revision: number
  status: string
  progress?: Progress
  failure?: unknown
  intent: { op: string }
  result?: {
    monitor?: Progress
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
  info: Info
  dimensions: (string | undefined | null)[]
  context: Context
  parameters: SymbolRow[]
  actions: Action[]
  navigate: (id: string) => void
  pick: (level: Target, ids: number[]) => void
  reviewed: boolean
  prior?: Job
  compare: (job: Job) => void
  run: string
  select: (run: string) => void
  problem: string
  cancel: () => void
  dirty: (value: boolean) => void
  show: (layer?: Layer) => void
  level: string
  picked: number[]
  format: (n: number) => string
  build: () => void
}
export type Context = { area: string; input?: string; family?: string; node?: string }
export function areaOf(kind: string) {
  if (/^(materials?)(\.|$)/.test(kind)) return 'Materials'
  if (/^(physics|ec|ht|mp|multiphysics)(\.|$)/.test(kind)) return 'Physics'
  if (/^(mesh|local)(\.|$)/.test(kind)) return 'Mesh'
  if (/^(studies|study|solver)(\.|$)/.test(kind)) return 'Study'
  if (/^(results?|dataset|plot)(\.|$)/.test(kind)) return 'Results'
  if (/^(variables|definitions|global|globaldefs|func)(\.|$)/.test(kind)) return 'Definitions'
  return ''
}
function Browser({ info, choose }: { info: Info; choose: (name: string) => void }) {
  const [q, search] = useState('')
  const [only, restrict] = useState(false)
  type Card = Info['catalogue'][number] & Partial<Omit<Reference, 'assignable'>>
  const [item, inspect] = useState<Card>()
  const [records, load] = useState<Reference[]>([])
  const [mine, preview] = useState<Reference[]>([])
  const [failure, report] = useState('')
  const cards: Card[] = [...info.catalogue, ...records, ...mine]
  const [favorites, star] = useState<string[]>(() => {
    try {
      const saved: unknown = JSON.parse(localStorage.getItem('studio.favoriteCards') || '[]')
      return Array.isArray(saved) ? saved.filter((s) => typeof s === 'string') : []
    } catch {
      return []
    }
  })
  const [starred, showFavorites] = useState(false)
  const list = cards.filter(
    (m) =>
      (!starred || favorites.includes(m.name)) &&
      (!only || m.assignable) &&
      [
        m.name,
        m.category,
        m.note,
        ...(m.aliases || []),
        ...Object.keys(m.properties),
        m.optical ? 'optics' : '',
        m.assignable ? 'heat' : '',
        m.assignable && 'sigma' in m.properties ? 'currents' : '',
      ]
        .join(' ')
        .toLowerCase()
        .includes(q.toLowerCase()),
  )
  return (
    <details
      className="library"
      onToggle={async (e) => {
        if (!e.currentTarget.open || records.length) return
        try {
          const data = await import('./optical.json')
          load(
            data.default.map((r) => ({
              ...r,
              properties: Object.fromEntries(Object.entries(r.properties).map(([k, v]) => [k, String(v)])),
              assignable: false,
            })),
          )
        } catch {
          report('Optical shelf unavailable. Check the installed build.')
        }
      }}
    >
      <summary>Browse material library · {cards.length} cards</summary>
      <input
        type="search"
        placeholder="Grade, family or property"
        aria-label="Search materials"
        value={q}
        onChange={(e) => search(e.target.value)}
      />
      <label>
        <input type="checkbox" checked={only} onChange={(e) => restrict(e.target.checked)} /> Reviewed
        solids only
      </label>
      <label>
        <input type="checkbox" checked={starred} onChange={(e) => showFavorites(e.target.checked)} />{' '}
        Favorites on this device
      </label>
      <details>
        <summary>Preview personal optical library</summary>
        <p>Choose optical_materials.json. Read only on this device until this editor closes.</p>
        <input
          aria-label="Personal optical JSON"
          type="file"
          accept=".json"
          onChange={async (e) => {
            const file = e.target.files?.[0]
            if (!file) return
            inspect(undefined)
            preview([])
            try {
              preview(await personal(file))
              report('')
            } catch {
              report('Expected a Studio optical JSON library, 1–500 entries, up to 2 MB.')
            }
          }}
        />
      </details>
      {failure && <p role="alert">{failure}</p>}
      <small>
        {list.length} matches · {info.required.join(', ')} required for this route
      </small>
      <div className="cards">
        {[...new Set(list.map((m) => m.category))].sort().map((group) => (
          <details key={group} open={!!q}>
            <summary>{group}</summary>
            {list
              .filter((m) => m.category === group)
              .map((m) => (
                <button key={m.name} onClick={() => inspect(m)} aria-pressed={item === m}>
                  {m.name}
                </button>
              ))}
          </details>
        ))}
      </div>
      {!list.length && <p>No matching cards</p>}
      {item && list.some((c) => c.name === item.name) && (
        <section>
          {item.category !== 'User materials' && (
            <button
              aria-pressed={favorites.includes(item.name)}
              onClick={() => {
                const next = favorites.includes(item.name)
                  ? favorites.filter((name) => name !== item.name)
                  : [...favorites, item.name]
                star(next)
                try {
                  localStorage.setItem('studio.favoriteCards', JSON.stringify(next))
                } catch {
                  /* session only */
                }
              }}
            >
              {favorites.includes(item.name) ? 'Remove favorite' : 'Add favorite'}
            </button>
          )}
          <b>{item.name}</b>
          <p>
            {item.path
              ? 'RefractiveIndex.INFO · CC0 · e6d15e3 · '
              : item.aliases
                ? ''
                : 'Studio built-in · '}
            {item.note}
          </p>
          {item.conditions && <p>{item.conditions}</p>}
          {item.metadata && item.metadata !== '{}' && <pre>{item.metadata}</pre>}
          {item.path && (
            <details>
              <summary>Record and SHA-256</summary>
              <pre>
                {item.path} · {item.digest}
              </pre>
            </details>
          )}
          <p>
            Required by this route ·{' '}
            {info.required.map((k) => (k in item.properties ? k : k + ' (missing)')).join(', ')}
          </p>
          {Object.entries(item.properties).map(([k, v]) =>
            item.aliases ? (
              <details key={k}>
                <summary>{k}</summary>
                <pre>{v}</pre>
              </details>
            ) : (
              <div className="inputRow" key={k}>
                {k}
                <span>{v}</span>
              </div>
            ),
          )}
          {item.dispersion && (
            <details>
              <summary>Native refractive index</summary>
              <pre>{item.dispersion}</pre>
            </details>
          )}
          {item.optical && (
            <p>
              {item.optical} {item.wavelength && item.wavelength.join('–') + ' nm'}
            </p>
          )}
          {item.assignable ? (
            <button onClick={() => choose(item.name)}>Use {item.name}</button>
          ) : (
            <p>Reference only · outside stationary solid admission</p>
          )}
        </section>
      )}
    </details>
  )
}
const active = (state: string) => ['running', 'queued', 'stopping', 'unknown'].includes(state)

export function Science({
  client,
  base,
  scene,
  locked,
  commit,
  show,
  info,
  dimensions,
  context,
  parameters,
  actions,
  navigate,
  pick,
  reviewed,
  prior,
  compare,
  run,
  select,
  dirty,
  cancel,
  problem,
  level,
  picked,
  format,
  build,
}: Props) {
  const [converting, convert] = useState(false)
  const [preset, setup] = useState<'heat' | 'joule'>('heat')
  const [study, stationary] = useState(true)
  const [display, units] = useState<Record<string, string>>({})
  const [error, fail] = useState('')

  const [job, setJob] = useState<Job>()

  const [form, edit] = useState<{ spec: Spec; node?: string }>()
  const [algorithm, setAlgorithm] = useState(info.algorithm)
  const allowedIds = (spec: Spec) =>
    spec.kind === 'local.size'
      ? info.targets[spec.level!] || []
      : spec.level === 'domain'
        ? info.domains
        : info.exterior
  const [inputs, type] = useState<Record<string, string>>({})
  const [lib, source] = useState('')
  const [named, name] = useState('')
  const [numbers, write] = useState('')
  const [def, define] = useState<Definition>()
  const [table, rows] = useState('')
  const [plot, draw] = useState<Plot>()
  const [range, bounds] = useState(['0', '1'])
  const area = context.area
  const saved = info.rows?.find((r) => r.node === context.node)
  const live = scene?.final && scene.revision === base
  const relevant = (kind: string) =>
    areaOf(kind) === area &&
    (!context.family || kind.startsWith(context.family + '.') || kind === 'physics.' + context.family)
  const visibleActions = actions.filter(
    (a) =>
      a.group === area &&
      (!context.family || a.id === 'add-mp.jh' || (a.id.startsWith('input-') && relevant(a.id.slice(6)))),
  )
  const symbols = [...parameters, ...info.symbols]
  const local = (info.rows || [])
    .filter((r) => r.kind === 'variables')
    .map((r) => ({
      name: r.label,
      descr: 'Component variable',
      unit: String(r.evaluated?.unit),
      si: Number(r.evaluated?.si),
    }))
  function applyLibrary(value: string) {
    if (Object.values(inputs).some(Boolean) && !window.confirm('Replace current material overrides?'))
      return
    dirty(true)
    source(value)
    type({})
    units({})
  }
  function issue(e: unknown) {
    fail(explain(e))
  }
  function start(spec: Spec, row?: Input) {
    if (spec.kind === 'local.size')
      spec = {
        ...spec,
        level:
          row?.selection?.level ||
          (reviewed && picked.length && level in info.targets ? (level as Target) : 'domain'),
      }
    edit({ spec, node: row?.node })
    define(undefined)
    type(row?.fields ?? Object.fromEntries(spec.fields.map((p) => [p.key, p.initial])))
    source(row?.source?.library || '')
    const bound = row?.assignment?.named
    name(bound && info?.named[bound]?.numbers.join(',') === row?.selection?.entities.join(',') ? bound : '')
    const ids = row?.selection?.entities ?? (reviewed && spec.level === level ? picked : [])
    write(ids.join(', '))
    if (spec.level && reviewed) pick(spec.level, ids)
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

    fail('')
  }
  useEffect(() => {
    if (!info.ready || area === 'Model Wizard') return
    const spec = info.assignments.find((s) => s.kind === (context.input || saved?.kind))
    if (spec) start(spec, saved)
    else if (context.input === 'define' || saved?.kind.startsWith('func.') || saved?.kind === 'variables')
      definition(saved)
  }, [])
  const lastPick = useRef(picked)
  const previousBuild = useRef(scene?.build)
  useEffect(() => {
    if (!reviewed || !form?.spec.level || previousBuild.current === scene?.build) return
    previousBuild.current = scene?.build
    lastPick.current = picked
    const allowed = allowedIds(form.spec)
    try {
      pick(form.spec.level, named ? info.named[named].numbers : numbers ? parseIds(numbers, allowed) : [])
    } catch (e) {
      issue(e)
    }
  }, [reviewed, scene?.build])
  useEffect(() => {
    if (lastPick.current === picked) return
    lastPick.current = picked
    if (!reviewed || form?.spec.level !== level || named) return
    if (
      form.spec.kind !== 'local.size' &&
      level === 'boundary' &&
      picked.some((i) => !info.exterior.includes(i))
    ) {
      fail('Only exterior faces can receive this condition.')
      return
    }
    fail('')
    if (numbers !== picked.join(', ')) {
      write(picked.join(', '))
      dirty(true)
    }
  }, [picked])
  const running = info.runs.find((r) => active(r.status))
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
      } catch (e) {
        if (live) issue(e)
      }
    }
    void poll()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [run, running?.run])
  function save() {
    if (!info) return
    fail('')
    try {
      if (form) {
        const { spec, node } = form
        const ids = spec.level && !named ? parseIds(numbers, allowedIds(spec)) : []
        const fields = Object.fromEntries(
          Object.entries(inputs)
            .filter(([, v]) => v.trim())
            .map(([k, v]) => [
              k,
              display[k] && literal.test(v.trim()) ? v.trim() + '[' + display[k] + ']' : v,
            ]),
        )
        void commit({
          op: 'assign',
          kind: spec.kind,
          ...(spec.kind === 'local.size' ? { target_level: spec.level } : {}),
          ...((spec.kind === 'mesh.size' && algorithm !== '1') ||
          (spec.kind === 'mesh.size' && info.algorithm !== '1')
            ? { algorithm }
            : {}),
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
  const incompatiblePick =
    reviewed &&
    !named &&
    spec?.kind !== 'local.size' &&
    spec?.level === 'boundary' &&
    level === 'boundary' &&
    picked.some((i) => !info.exterior.includes(i))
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
    <div
      className="cadForm scientificInputs"
      onKeyDown={(e) => {
        if (
          e.key === 'Escape' &&
          !e.defaultPrevented &&
          (def || form) &&
          !(e.target as HTMLElement).closest('dialog')
        ) {
          e.preventDefault()
          e.stopPropagation()
          cancel()
        }
      }}
    >
      <div className="cadTitle">
        <strong>{saved?.label || area}</strong>
        <small>r{base}</small>
      </div>
      <div
        className="pad"
        onChangeCapture={(e) => {
          if ((form || def) && !(e.target as HTMLElement).closest('.library')) dirty(true)
        }}
      >
        {area === 'Project' && (
          <>
            <p>{client.prefs.forwarded ? 'Remote via SSH' : 'Local'} · cad-v1</p>
            <pre>{client.project}</pre>
            <p>Committed revision {base}. Apply saves a revision. Drafts stay in this session.</p>
            <p>
              {running ? 'Active attempt ' + running.run : 'No active attempt'} · {info.runs.length}{' '}
              attempts
            </p>
            <ActionButton action={actions.find((a) => a.id === 'history')!} />
          </>
        )}
        {area === 'Model Wizard' && (
          <>
            <h3>Stationary solid model</h3>
            <p>
              Start with one Cartesian 3D component. Build its geometry and review the domain and face
              inventory before creating physical interfaces.
            </p>
            <label className="cadField">
              Physics
              <select
                aria-label="Physics route"
                value={preset}
                onChange={(e) => setup(e.target.value as 'heat' | 'joule')}
              >
                <option value="heat">Heat Transfer in Solids</option>
                <option value="joule">Electric Currents + Heat Transfer</option>
              </select>
            </label>
            <label>
              <input type="checkbox" checked={study} onChange={(e) => stationary(e.target.checked)} />{' '}
              Include stationary study
            </label>
            <p>
              Review ·{' '}
              {preset === 'joule' ? 'Currents, heat and Joule heating coupling' : 'Heat conduction'}
              {study ? ' · Stationary Elmer' : ''}. Materials, constraints and mesh remain to be assigned.
            </p>
            {!dimensions.length ? (
              <button disabled={locked} onClick={() => commit({ op: 'component', dimension: '3D' })}>
                Add 3D component
              </button>
            ) : dimensions.length !== 1 || dimensions[0] !== '3D' ? (
              <p className="warning">This route requires exactly one 3D component.</p>
            ) : live ? (
              <button
                className="primary"
                disabled={locked}
                onClick={() =>
                  commit({ op: 'wizard', physics: preset, stationary: study, build: scene.build })
                }
              >
                Create model settings
              </button>
            ) : (
              <button disabled={locked} onClick={build}>
                Build final geometry
              </button>
            )}
          </>
        )}
        {area === 'Physics' && (
          <details open={!info.ready}>
            <summary>Physics catalogue · native registry</summary>
            {info.physics.map((p) => (
              <details key={p.kind}>
                <summary>
                  {p.category} · {p.title}
                </summary>
                <p>
                  {p.admitted
                    ? 'Stationary solid route · ' +
                      (p.kind === 'ec' ? 'requires coupled Joule heating' : 'conduction or Joule heating')
                    : 'Native only · no unified authoring admission'}{' '}
                  · {p.dimensions.join(', ')}
                </p>
                <p>{p.description}</p>
              </details>
            ))}
          </details>
        )}
        {problem && (
          <p className="warning" role="alert">
            {problem}
          </p>
        )}
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {!info.ready && area !== 'Project' && area !== 'Model Wizard' && area !== 'Results' && (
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
        {info.ready && !['Study', 'Results', 'Model Wizard', 'Project'].includes(area) && (
          <>
            <small>
              {info.domains.length} {info.domains.length === 1 ? 'domain' : 'domains'} ·{' '}
              {info.exterior.length} exterior faces · r{base}
            </small>
            {live && !form && !def && scene.build !== info.build && (
              <button disabled={locked} onClick={() => commit({ op: 'prepare', build: scene.build })}>
                Review latest geometry and sets
              </button>
            )}
            {form || def ? (
              <>
                <div className="row">
                  <h3>{spec?.title || 'Definition'}</h3>
                  <button style={{ marginLeft: 'auto' }} aria-label="Close editor" onClick={cancel}>
                    ×
                  </button>
                </div>
                {spec?.kind.endsWith('.init') && <p>All domains · stationary initial guess</p>}
                {spec && (
                  <>
                    {spec.kind === 'material' && (
                      <>
                        <label className="cadField">
                          Source
                          <select
                            aria-label="Material source"
                            value={lib}
                            onChange={(e) => applyLibrary(e.target.value)}
                          >
                            <option value="">Custom solid</option>
                            {Object.keys(info.materials).map((k) => (
                              <option key={k}>{k}</option>
                            ))}
                          </select>
                        </label>
                        <Browser info={info} choose={applyLibrary} />
                        <small>
                          Required · {info.required.join(', ')}. Enter a value to override a snapshot.
                        </small>
                      </>
                    )}
                    {spec.kind === 'local.size' && (
                      <>
                        <label className="cadField">
                          Refine on
                          <select
                            aria-label="Refinement level"
                            value={spec.level}
                            onChange={(e) => {
                              const level = e.target.value as Target
                              edit({ ...form!, spec: { ...spec, level } })
                              name('')
                              write('')
                              fail('')
                              pick(level, [])
                            }}
                          >
                            {(Object.keys(targetLabels) as Target[])
                              .filter((l) => info.targets[l]?.length)
                              .map((l) => (
                                <option key={l} value={l}>
                                  {targetLabels[l]}
                                </option>
                              ))}
                          </select>
                        </label>
                        <small>
                          Smallest requested size wins. Global minimum and maximum still apply. Rebuild to
                          see changes.
                        </small>
                      </>
                    )}
                    {spec.kind === 'mesh.size' && (
                      <>
                        <label className="cadField">
                          Gmsh · quadratic tetrahedra
                          <select
                            aria-label="3D algorithm"
                            value={algorithm}
                            onChange={(e) => setAlgorithm(e.target.value as typeof algorithm)}
                          >
                            <option value="1">Delaunay</option>
                            <option value="4">Frontal (Netgen)</option>
                            <option value="10">HXT</option>
                          </select>
                        </label>
                        <div className="row">
                          {['Coarse', 'Normal', 'Fine', 'Halve sizes'].map((label, i) => (
                            <button
                              key={label}
                              disabled={!info.extent}
                              onClick={() => {
                                const h = info.extent * [0.15, 0.1, 0.08][i]
                                const half = (k: string) =>
                                  '(' +
                                  inputs[k] +
                                  (literal.test(inputs[k]) ? '[' + (display[k] || 'm') + ']' : '') +
                                  ')/2'
                                units({})
                                dirty(true)
                                type(
                                  i === 3
                                    ? { ...inputs, hmax: half('hmax'), hmin: half('hmin') }
                                    : {
                                        hmax: h.toPrecision(8) + '[m]',
                                        hmin: (info.extent * [0.03, 0.018, 0.01][i]).toPrecision(8) + '[m]',
                                        hgrad: ['1.6', '1.5', '1.45'][i],
                                        hcurve: ['.7', '.6', '.5'][i],
                                      },
                                )
                              }}
                            >
                              {label}
                            </button>
                          ))}
                        </div>
                        <small>
                          Presets scale with the longest side. Growth (1.01–10) controls transition from
                          local sizes. Rebuild after applying.
                        </small>
                      </>
                    )}
                    {spec.level && (
                      <>
                        <label className="cadField">
                          Selection
                          <select
                            aria-label="Assignment source"
                            value={named}
                            onChange={(e) => {
                              const key = e.target.value
                              name(key)
                              const ids = info.named[key]?.numbers || []
                              write(ids.join(', '))
                              if (reviewed) pick(spec.level!, ids)
                            }}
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
                          {spec.kind === 'local.size'
                            ? targetLabels[spec.level]
                            : spec.level === 'domain'
                              ? 'Domains'
                              : 'Exterior faces'}
                          <input
                            aria-label="Native targets"
                            disabled={!!named}
                            value={named ? info.named[named]?.numbers.join(', ') : numbers}
                            placeholder="1, 3-5"
                            onChange={(e) => write(e.target.value)}
                            onBlur={(e) => {
                              // Apply parses the draft itself. Updating highlights during pointer-down
                              // can move the button before pointer-up and swallow the first click.
                              if (!reviewed || named || e.relatedTarget?.closest('[data-apply-input]'))
                                return
                              try {
                                const ids = numbers ? parseIds(numbers, allowedIds(spec)) : []
                                if (ids.join() !== picked.join() || spec.level !== level)
                                  pick(spec.level!, ids)
                              } catch (e) {
                                issue(e)
                              }
                            }}
                          />
                        </label>
                        {!named && (
                          <div className="row">
                            <button
                              onClick={() => {
                                const ids = allowedIds(spec)
                                write(ids.join(', '))
                                dirty(true)
                                if (reviewed) pick(spec.level!, ids)
                              }}
                            >
                              All{' '}
                              {spec.kind === 'local.size'
                                ? targetLabels[spec.level].toLowerCase()
                                : spec.level === 'domain'
                                  ? 'domains'
                                  : 'exterior'}
                            </button>
                            {reviewed ? (
                              <>
                                <button
                                  onClick={() => {
                                    write('')
                                    dirty(true)
                                    pick(spec.level!, [])
                                  }}
                                >
                                  Clear
                                </button>
                                <button
                                  onClick={() => {
                                    try {
                                      pick(spec.level!, numbers ? parseIds(numbers, allowedIds(spec)) : [])
                                    } catch (e) {
                                      issue(e)
                                    }
                                  }}
                                >
                                  Pick {spec.level}
                                </button>
                                <small>
                                  {level === spec.level ? picked.length : 0} highlighted · Ctrl toggles,
                                  Shift adds
                                </small>
                              </>
                            ) : (
                              <button disabled={locked} onClick={build}>
                                Build for picking
                              </button>
                            )}
                          </div>
                        )}
                        <small>
                          Applied · {row?.selection?.entities.join(', ') || 'none'} · draft above
                        </small>
                        {reviewed &&
                          level === spec.level &&
                          picked.length > 0 &&
                          info.rows
                            .filter((r) =>
                              (
                                (level === 'boundary' && r.effective) ||
                                (r.assignment && r.selection?.level === level ? r.selection?.entities : [])
                              )?.some((i) => picked.includes(i)),
                            )
                            .map((r) => (
                              <p key={r.node}>
                                {r.effective ? 'Default' : 'Explicit'} · {r.label} ·{' '}
                                {(r.effective || r.selection?.entities || [])
                                  .filter((i) => picked.includes(i))
                                  .join(', ')}
                              </p>
                            ))}
                        {row?.review && (
                          <p className="warning">Review previous IDs {row.review.entities.join(', ')}</p>
                        )}
                      </>
                    )}
                    <fieldset className="scienceFields" disabled={converting}>
                      {spec.fields.map((p) => (
                        <div key={p.key} className="cadField">
                          <label htmlFor={'input-' + p.key}>
                            {p.label} {!p.units.length && <small>{p.unit}</small>}
                          </label>
                          <Expression
                            id={'input-' + p.key}
                            label={'Value ' + p.key}
                            value={inputs[p.key] || ''}
                            symbols={spec.kind.endsWith('size') ? symbols : [...symbols, ...local]}
                            expected={p.dimension}
                            change={(v) => {
                              dirty(true)
                              type({ ...inputs, [p.key]: v })
                            }}
                          />
                          {!!p.units.length && (
                            <select
                              aria-label={'Unit ' + p.key}
                              value={display[p.key] || p.unit}
                              onChange={async (e) => {
                                const target_unit = e.target.value
                                convert(true)
                                try {
                                  const result = await client.query<{ expression: string }>({
                                    op: 'display-value',
                                    base,
                                    source_unit: display[p.key] || p.unit,
                                    target_unit,
                                    expression: inputs[p.key] || '',
                                  })
                                  type((old) => ({ ...old, [p.key]: result.expression }))
                                  units((old) => ({ ...old, [p.key]: target_unit }))
                                } catch (e) {
                                  issue(e)
                                } finally {
                                  convert(false)
                                }
                              }}
                            >
                              {p.units.map((u) => (
                                <option key={u}>{u}</option>
                              ))}
                            </select>
                          )}
                          {spec.kind === 'material' && (
                            <small>
                              {info.materials[lib]?.[p.key]
                                ? 'Snapshot · ' + info.materials[lib][p.key] + ' ' + p.unit
                                : info.required.includes(p.key)
                                  ? inputs[p.key]
                                    ? 'Required'
                                    : 'Missing · required'
                                  : 'Optional'}
                            </small>
                          )}
                        </div>
                      ))}
                    </fieldset>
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
                        <Expression
                          id="definition"
                          label="Expression"
                          value={def.expression || ''}
                          symbols={
                            def.kind === 'func.analytic'
                              ? [{ name: 'x', descr: 'Argument' }, ...symbols]
                              : symbols
                          }
                          change={(expression) => {
                            dirty(true)
                            define({ ...def, expression })
                          }}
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
                  <button
                    disabled={locked || converting || incompatiblePick}
                    className="primary"
                    data-apply-input=""
                    onClick={save}
                  >
                    Apply input
                  </button>
                  <button disabled={locked} onClick={cancel}>
                    Cancel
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
                  {visibleActions
                    .filter((a) => a.id.startsWith('input-') || a.id.startsWith('add-'))
                    .map((a) => (
                      <ActionButton action={a} key={a.id} />
                    ))}
                </div>

                {info.rows
                  .filter((r) => relevant(r.kind))
                  .map((r) => {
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
                      <button key={r.node} className="inputRow" onClick={() => navigate(r.node)}>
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
        {(['Study', 'Results'].includes(area) || (area === 'Mesh' && !form)) && (
          <>
            {info.ready && area !== 'Results' && (
              <>
                <h3>{area === 'Mesh' ? 'Gmsh · quadratic tetrahedra' : 'Stationary · Elmer'}</h3>
                <p>
                  {info.mesh_issue ||
                    (info.mesh
                      ? 'Compatible mesh available'
                      : 'No matching mesh · check geometry and size')}
                </p>
                {area === 'Study' && (
                  <>
                    <small>
                      {info.solver
                        ? info.solver.profile + ' · serial · ' + info.solver.openmp_threads + ' threads'
                        : 'Solver unavailable'}
                    </small>
                    {info.study && (
                      <details
                        open={
                          context.input === 'solver' ||
                          info.settings?.some((s) => !!s.node && s.node === context.node)
                        }
                      >
                        <summary>Solver configuration</summary>
                        <small>
                          Quadratic solids · Elmer · {info.settings?.map((s) => s.title).join(' + ')}
                        </small>
                        {info.settings?.map((s) => (
                          <details
                            key={s.interface}
                            open={info.settings?.length === 1 || (!!s.node && s.node === context.node)}
                          >
                            <summary>
                              {s.title} · {s.linear}
                            </summary>
                            <SolverPanel
                              settings={s}
                              study={info.study!}
                              apply={commit}
                              cancel={cancel}
                              dirty={dirty}
                              locked={locked || !!running}
                            />
                          </details>
                        ))}
                      </details>
                    )}
                    <h4>Preflight</h4>
                    {!info.study && (
                      <ActionButton action={actions.find((a) => a.id === 'add-stationary')!} />
                    )}
                    {info.diagnostics
                      .filter((v) => v !== 'Create a stationary study')
                      .map((v, i) => {
                        const target = info.rows.find((r) => r.review && v.includes(r.label))
                        const action = actions.find(
                          (a) =>
                            a.id ===
                            (v.startsWith('Domain')
                              ? 'library'
                              : v.includes('stationary')
                                ? 'add-stationary'
                                : 'physics'),
                        )
                        return (
                          <p className="warning" key={i}>
                            {v}{' '}
                            {target ? (
                              <button onClick={() => navigate(target.node)}>Review {target.label}</button>
                            ) : (
                              action && <ActionButton action={action} />
                            )}
                          </p>
                        )
                      })}
                    {!info.mesh && <ActionButton action={actions.find((a) => a.id === 'mesh')!} />}
                    {!info.diagnostics.length && info.mesh && info.solver && <p>Ready for submission</p>}
                  </>
                )}
                <div className="row">
                  {visibleActions
                    .filter((a) => ['generate', 'solve', 'view-mesh'].includes(a.id))
                    .map((a) => (
                      <ActionButton key={a.id} action={a} />
                    ))}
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
                      {r.op} · r{r.rev} · {r.status}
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
                {active(job.status) && <ActionButton action={actions.find((a) => a.id === 'stop')!} />}
                {job.intent.op === 'solve' && (
                  <Monitor job={job} live={active(job.status)} expanded={context.input === 'monitor'} />
                )}
                {job.failure != null && (
                  <div role="alert">
                    {Object.entries(job.failure).map(([k, v]) => (
                      <p key={k}>
                        {k} · {String(v)}
                      </p>
                    ))}
                  </div>
                )}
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

import { PlotControls } from './PlotControls'
import type { Manifest } from './scene'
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
  const [display, project] = useState(layer)
  const [manifest, report] = useState<Manifest>()
  return (
    <>
      <PlotControls
        client={client}
        layer={display}
        manifest={manifest}
        update={(options) => {
          project({ ...layer, ...options })
          report(undefined)
          choose([])
          epoch.current++
          setStyle({
            ...initialStyle,
            mode: layer.source || options.metric ? 'Temperature' : 'Mesh',
            edges: !!(options.cut?.contours || options.cut?.outline) || (!layer.source && !options.metric),
          })
        }}
      />
      <Viewport
        client={client}
        current={base}
        layer={display}
        epoch={epoch}
        camera={camera}
        selected={ids}
        onScene={report}
        onPick={(_, hits, intent) => choose(combine(ids, hits, intent))}
        inspectOwner={owner}
        describeOwner={(id) => id.slice(0, 8)}
        setCamera={(c) => (camera.current = c)}
        style={style}
        setStyle={setStyle}
        record={!!layer.source || !!display.metric}
        geometry={close}
      />
    </>
  )
}
