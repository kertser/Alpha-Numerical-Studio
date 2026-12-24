import { useEffect, useRef, useState } from 'react'
import {
  Box,
  Boxes,
  Layers,
  Plus,
  Undo2,
  Hammer,
  Search,
  RefreshCw,
  Square,
  Folder,
  MousePointer2,
  SquareFunction,
} from 'lucide-react'
import type {
  Change,
  Fields,
  NamedSelection,
  Upload,
  CadSnapshot,
  CadBuild as Build,
  CadLibrary as Library,
} from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'
import { Brand } from './Studio'
import { Dock } from './Dock'
import { initialStyle, Viewport } from './Viewport'
import { editLayout, labels, restore, show, travel, type Layout, type Panel, type Journal } from './layout'
import { combine, parseIds, type Intent } from './selection'
import type { Camera, Style } from './scene'
import './cad.css'

type Level = NamedSelection['level']
export type { CadSnapshot }
const names = { ...labels, jobs: 'Selection', data: 'Measurements', view: 'Geometry view' }
const uid = () => crypto.randomUUID().replaceAll('-', '')
const format = (n: number) => Number(n.toPrecision(8)).toString()
const numbers = (xs: number[]) => xs.map(format).join('  ·  ')
const now = () => new Date().toLocaleTimeString()

async function upload(client: Client, base: number, file: File) {
  const format = file.name.split('.').pop()?.toLowerCase() as Upload['format']
  if (!['step', 'stp', 'igs', 'iges', 'brep'].includes(format) || !file.size || file.size > 2 * 1024 * 1024)
    throw Error('Choose a nonempty STEP, IGES or BREP file up to 2 MiB.')
  const bytes = await file.arrayBuffer()
  const checksum = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
    v.toString(16).padStart(2, '0'),
  ).join('')
  for (let offset = 0; offset < file.size; offset += 32768) {
    const chunk = btoa(String.fromCharCode(...new Uint8Array(bytes.slice(offset, offset + 32768))))
    const response = await client.query<{ name?: string }>({
      op: 'upload',
      base,
      format,
      offset,
      checksum,
      chunk,
      final: offset + 32768 >= file.size,
    })
    if (response.name === checksum + '.' + format) return response.name
  }
  throw Error('Asset integrity check failed')
}

function viewIds(build: Build, level: Level, ids: number[]) {
  if (level !== 'object' && level !== 'domain') return ids
  const domains =
    level === 'domain'
      ? ids
      : build.entities.object.filter((x) => ids.includes(x.number)).flatMap((x) => x.down)
  return build.dimension === 2
    ? domains
    : build.entities.boundary.filter((x) => x.up.some((n) => domains.includes(n))).map((x) => x.number)
}

export function CadStudio({ client, initial }: { client: Client; initial: CadSnapshot }) {
  const [snap, setSnap] = useState(initial),
    [focus, select] = useState(
      initial.nodes.find((x) => x.kind === 'geometry')?.node || initial.nodes[0].node,
    )
  const [journal, update] = useState<Journal>(() => ({
    book: restore(client.prefs.layout),
    past: [],
    future: [],
  }))
  const [active, setActive] = useState<Panel>('inspect')
  const [error, fail] = useState(''),
    [logs, log] = useState<string[]>([]),
    [busy, wait] = useState(false),
    [attempt, working] = useState('')
  const [kind, insert] = useState(''),
    [search, filter] = useState(''),
    [lib, describe] = useState<Library>()
  const [drafts, draft] = useState<Record<string, Fields>>({}),
    [paramText, write] = useState<string>(),
    [name, rename] = useState('')
  const [scene, display] = useState<Build>(),
    [style, setStyle] = useState<Style>(initialStyle),
    [level, setLevel] = useState<Level>('boundary')
  const [picked, pick] = useState<number[]>([]),
    [hidden, hide] = useState<number[]>([]),
    [through, depth] = useState(false)
  const [hits, candidates] = useState<number[]>([]),
    [idsText, typeIds] = useState(''),
    [setName, title] = useState(''),
    [history, review] = useState<CadSnapshot>()
  const epoch = useRef(0),
    camera = useRef<Camera | undefined>(undefined),
    latest = useRef(initial.revision),
    create = useRef<HTMLInputElement>(null)
  const { book } = journal,
    layout = book.layouts[book.current],
    base = snap.revision
  const node = snap.nodes.find((n) => n.node === focus) ?? snap.nodes[0]
  const byId = (id: string) => snap.nodes.find((n) => n.node === id)
  const parent = byId(node.parent || '')
  const geom = snap.nodes.find(
    (n) =>
      n.kind === 'geometry' &&
      n.component === (node.component || snap.nodes.find((x) => x.kind === 'component')?.node),
  )
  const key = node.node + '/' + kind,
    fields = drafts[key] || {}
  const live = scene?.revision === base
  const items = scene?.entities[level] || []
  const surface = scene?.dimension === 2 ? 'domain' : 'boundary'
  const highlight =
    level === 'point'
      ? 'point'
      : level === 'edge' || (scene?.dimension === 2 && level === 'boundary')
        ? 'curve'
        : 'face'
  const visual = scene ? viewIds(scene, level, picked) : []
  function note(text: string) {
    log((a) => [now() + ' · ' + text, ...a.slice(0, 39)])
  }
  function issue(e: unknown) {
    const text = explain(e)
    fail(text)
    note(text)
  }
  function change(fn: (l: Layout) => void, gesture?: symbol | false) {
    update((prev) => {
      const b = structuredClone(prev.book)
      fn(b.layouts[b.current])
      return editLayout(prev, b, gesture)
    })
  }
  function activate(p: Panel) {
    setActive(p)
    if (layout.max !== p) change((l) => show(l, p), false)
  }
  function go(id: string) {
    if (id !== focus || kind) describe(undefined)
    select(id)
    insert('')
    filter('')
    rename('')
    activate('inspect')
  }
  function edit(k: string, value: Fields[string]) {
    draft((prev) => ({ ...prev, [key]: { ...prev[key], [k]: value } }))
  }
  const choices = Object.fromEntries(
    Object.entries(fields).filter(
      ([k, v]) => typeof v === 'string' && lib?.fields.some((p) => p.key === k && p.editor === 'choice'),
    ),
  ) as Record<string, string>
  const choiceKey = JSON.stringify(choices)
  useEffect(() => {
    let live = true
    if (busy) return
    client
      .query<Library>({ op: 'library', base, node: node.node, kind: kind || null, choices })
      .then((l) => {
        if (live) describe(l)
      })
      .catch((e) => {
        if (live) issue(e)
      })
    return () => {
      live = false
    }
  }, [key, base, choiceKey, busy])
  useEffect(() => {
    const id = setTimeout(() => client.save(undefined, JSON.stringify(book)).catch(issue), 400)
    return () => clearTimeout(id)
  }, [book])
  async function refresh(next?: string, committed = false) {
    const s = await client.query<CadSnapshot>({ op: 'snapshot' })
    if (s.revision !== base && !committed && (Object.keys(drafts).length || paramText !== undefined)) {
      if (!window.confirm('Revision changed. Discard unapplied fields and reload the latest revision?'))
        return
      draft({})
      write(undefined)
    }
    latest.current = s.revision
    setSnap(s)
    review(undefined)
    const current = s.nodes.find((n) => n.node === (next || node.node)) || s.nodes[0]
    go(current.node)
    epoch.current++
  }
  async function commit(change?: Change) {
    if (busy) return
    wait(true)
    fail('')
    try {
      const start = performance.now()
      let next: string | undefined
      if (change) {
        const preview = await client.query<{ plan: string }>({ op: 'model-preview', base, change })
        const result = await client.query<{ focus: string }>({
          op: 'model-commit',
          base,
          change,
          key: uid(),
          plan: preview.plan,
        })
        next = result.focus
      } else await client.query({ op: 'undo', base, key: uid() })
      if (change?.op === 'parameters') write(undefined)
      if (change?.op === 'insert' || change?.op === 'configure')
        draft((prev) => {
          const d = { ...prev }
          delete d[key]
          return d
        })
      await refresh(next, true)
      note(
        (change?.op || 'Compensating revision') +
          ' · r' +
          latest.current +
          ' saved · ' +
          Math.round(performance.now() - start) +
          ' ms',
      )
    } catch (e) {
      issue(e)
    } finally {
      wait(false)
    }
  }
  async function build(target?: string) {
    if (!target || attempt || busy) return
    const start = performance.now(),
      id = uid()
    working(id)
    fail('')
    try {
      const b = await client.query<Build>({ op: 'construct', base, target, attempt: id })
      if (latest.current !== b.revision) return
      if (scene?.local !== b.local || scene?.component !== b.component || scene.dimension !== b.dimension)
        camera.current = undefined
      epoch.current++
      pick([])
      hide([])
      candidates([])
      setLevel(b.dimension === 2 ? 'domain' : 'boundary')
      display(b)
      activate('data')
      note(
        'r' +
          base +
          ' · ' +
          (b.final ? 'Final union' : byId(target)?.label) +
          ' · ' +
          Math.round(performance.now() - start) +
          ' ms',
      )
    } catch (e) {
      issue(e)
    } finally {
      working('')
    }
  }
  function set(level: Level, ids: number[] = []) {
    epoch.current++
    setLevel(level)
    pick(ids)
    candidates([])
    typeIds('')
  }
  function resolveHits(ids: number[]) {
    if (!scene || !live) return []
    let matched = ids
    if (highlight === 'face' && level !== surface) {
      // Preserve front-to-back order even when an object spans several picked faces.
      const domains =
        scene.dimension === 2 ? ids : ids.flatMap((id) => scene.entities.boundary[id - 1]?.up ?? [])
      if (level === 'object') {
        const owners = new Map<number, number[]>()
        for (const item of items)
          for (const d of item.down) owners.set(d, [...(owners.get(d) || []), item.number])
        matched = domains.flatMap((id) => owners.get(id) || [])
      } else matched = domains
      matched = [...new Set(matched)]
    }
    return matched
  }
  function hit(ids: number[], intent: Intent, box: boolean) {
    const matched = resolveHits(ids)
    candidates(box ? [] : matched)
    pick((prev) => combine(prev, box ? matched : matched.slice(0, 1), intent))
  }
  function cycle() {
    if (live && hits.length) pick([hits[(hits.indexOf(picked.at(-1)!) + 1) % hits.length]])
  }
  function startInsert(k: string) {
    if (kind !== k) describe(undefined)
    insert(k)
    filter('')
  }
  function find() {
    if (node.kind !== 'geometry' && node.kind !== 'geom.workplane' && geom)
      go(parent?.kind === 'geom.workplane' ? parent.node : geom.node)
    else {
      startInsert('')
      activate('inspect')
    }
    setTimeout(() => create.current?.focus(), 80)
  }
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (e.key === 'F7' || e.key === 'F8') {
        e.preventDefault()
        build(e.key === 'F7' && node.editable ? node.node : geom?.node)
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault()
        find()
      }
      if (
        (e.ctrlKey || e.metaKey) &&
        e.key === 'z' &&
        !(e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement)
      ) {
        e.preventDefault()
        if (base > 1) commit()
      }
    }
    window.addEventListener('keydown', keys)
    return () => window.removeEventListener('keydown', keys)
  })
  const params = paramText ?? snap.parameters.map((p) => p.name + ' = ' + p.expr).join('\n')
  const actual = kind || node.kind
  const needSupport = lib?.fields.some((p) => p.key === 'points' || p.key === 'face' || p.key === 'edges')
  const previous = (kind ? node : parent)?.node
  const siblings = snap.nodes.filter((n) => n.parent === previous && n.enabled && n.editable)
  const prev = kind ? siblings.at(-1) : siblings[siblings.findIndex((n) => n.node === node.node) - 1]
  // Copy native coordinates only inside a common component and coordinate frame.
  const position = ['x', 'y', 'z'].filter((k) => lib?.fields.some((p) => p.key === k && p.unit === 'LEN'))
  const anchor =
    live &&
    level === 'point' &&
    picked.length === 1 &&
    scene &&
    scene.component === geom?.component &&
    position.length === scene.dimension &&
    (scene.local ? previous === byId(scene.target)?.parent : previous === geom?.node)
      ? items.find((i) => i.number === picked[0])
      : undefined
  function saveFeature() {
    if (!lib) return
    const values = Object.fromEntries(lib.fields.map((p) => [p.key, fields[p.key] ?? p.value]))
    const support = needSupport ? scene?.build : null
    commit(
      kind
        ? { op: 'insert', kind, parent: node.node, fields: values, support }
        : { op: 'configure', node: node.node, fields: values, support },
    )
  }
  const label = (id: string) => byId(id)?.label || 'Historical feature'
  const links = (ids: string[]) =>
    ids.map((id) => (
      <button key={id} onClick={() => go(id)}>
        {label(id)}
      </button>
    ))
  const blank = (
    <div className="pad">
      <h3>New model</h3>
      <p>Choose a Cartesian component. You can add more components later.</p>
      <div className="row">
        {(['2D', '3D'] as const).map((d) => (
          <button key={d} className="primary" onClick={() => commit({ op: 'component', dimension: d })}>
            <Plus />
            {d} component
          </button>
        ))}
      </div>
    </div>
  )
  const tree = (
    <div className="cadTree">
      {snap.nodes
        .filter(
          (n) =>
            ![
              'results',
              'results.datasets',
              'results.derived',
              'results.tables',
              'results.export',
              'definitions',
              'materials',
              'mesh',
            ].includes(n.kind),
        )
        .map((n) => {
          let d = 0,
            a = n
          while (a.parent) {
            a = byId(a.parent)!
            d++
          }
          const Icon =
            n.kind === 'geometry'
              ? Boxes
              : n.kind === 'params'
                ? SquareFunction
                : n.kind === 'geom.workplane'
                  ? Layers
                  : n.editable
                    ? Box
                    : Folder
          return (
            <button
              key={n.node}
              data-tag={n.tag}
              aria-pressed={n === node}
              style={{ paddingLeft: 10 + d * 15 }}
              onClick={() => go(n.node)}
            >
              <Icon />
              <span>
                {n.label}
                {n.kind === 'component' ? ' · ' + n.dimension : ''}
                {!n.enabled ? ' (off)' : ''}
              </span>
              <small>{n.tag}</small>
            </button>
          )
        })}
    </div>
  )
  const inspect = (
    <div className="cadForm">
      <div className="cadTitle">
        <strong>
          {kind ? lib?.kinds.find((k) => k.kind === kind)?.title || 'New feature' : node.label}
        </strong>
        <small>
          {kind ? 'Add to ' + node.label : node.tag} {node.dimension} {geom?.unit}{' '}
          {parent?.kind === 'geom.workplane' || (kind && node.kind === 'geom.workplane')
            ? '· local xw, yw'
            : ''}
        </small>
      </div>
      {node.kind === 'root' && blank}
      <div className="pad">
        {!kind && (
          <details>
            <summary>Rename · {node.label}</summary>
            <div className="row">
              <input
                aria-label="Feature name"
                value={name}
                placeholder={node.label}
                onChange={(e) => rename(e.target.value)}
              />
              <button
                disabled={!name || busy}
                onClick={() => commit({ op: 'rename', label: name, node: node.node })}
              >
                Rename
              </button>
            </div>
          </details>
        )}
        {!kind && node.editable && (
          <div className="row wrap cadActions">
            {(
              ['earlier', 'later', 'duplicate', node.enabled ? 'disable' : 'enable', 'delete'] as const
            ).map((op) => (
              <button
                key={op}
                disabled={busy}
                onClick={() => {
                  if (op !== 'delete' || confirm('Delete ' + node.label + ' and its children?'))
                    commit({ op, node: node.node })
                }}
              >
                {op}
              </button>
            ))}
          </div>
        )}
        {node.kind === 'params' && (
          <>
            <label>
              Parameters · one name = expression per line
              <textarea
                rows={9}
                aria-label="Parameters"
                value={params}
                onChange={(e) => write(e.target.value)}
                placeholder={'span = 100[mm]\nwall = span/20'}
              />
            </label>
            <button
              className="primary"
              disabled={busy}
              onClick={() => {
                try {
                  const rows = params
                    .split('\n')
                    .filter((s) => s.trim())
                    .map((s) => {
                      const [name, expr, ...other] = s.split('=')
                      if (!expr || other.length) throw Error('Use name = expression')
                      return { name: name.trim(), expr: expr.trim() }
                    })
                  commit({ op: 'parameters', rows })
                } catch (e) {
                  issue(e)
                }
              }}
            >
              Apply parameters
            </button>
            {snap.parameters.map((p) => (
              <p key={p.name}>
                {p.name} = {format(p.si)} {p.unit} <small>{p.symbols.join(', ')}</small>
              </p>
            ))}
          </>
        )}
        {!kind && !!lib?.kinds.length && (
          <>
            <div className="row">
              <Search />
              <input
                ref={create}
                aria-label="Find feature"
                type="search"
                value={search}
                onChange={(e) => filter(e.target.value)}
                placeholder="Find feature · Ctrl K"
              />
            </div>
            <div className="cadPalette">
              {lib.kinds
                .filter((k) => (k.title + ' ' + k.kind).toLowerCase().includes(search.toLowerCase()))
                .map((k) => (
                  <button key={k.kind} data-kind={k.kind} onClick={() => startInsert(k.kind)}>
                    <Plus />
                    {k.title}
                  </button>
                ))}
            </div>
          </>
        )}
        {kind && <button onClick={() => startInsert('')}>← Back to {node.label}</button>}
        {actual === 'geom.import' && (
          <p>
            STEP / IGES use native unit conversion. BREP coordinates use geometry units. Build to inspect
            repair and body counts.
          </p>
        )}
        {['geom.fillet3d', 'geom.chamfer3d'].includes(actual) && (
          <p>Build the previous step to pick edges. Leave the list blank for all edges.</p>
        )}
        {anchor && (
          <button
            type="button"
            title="Copy coordinates into the draft. This does not create an associative constraint."
            onClick={() =>
              position.forEach((k, i) => edit(k, String((anchor.bounds[i] + anchor.bounds[i + 3]) / 2)))
            }
          >
            Place at vertex {anchor.number} · copy coordinates
          </button>
        )}
        {needSupport && (
          <div className="notice">
            Confirm IDs on the previous step before applying. After upstream edits, rebuild that step and
            reselect.
            <button disabled={!prev || !!attempt} onClick={() => build(prev?.node)}>
              Build previous step
            </button>
          </div>
        )}
        {lib && lib.fields.length > 0 && (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              saveFeature()
            }}
          >
            {lib.fields.map((p, i) => {
              const value = fields[p.key] ?? p.value
              return (
                <div key={p.key} className="cadField" title={p.help}>
                  {lib.fields[i - 1]?.section !== p.section && <h4>{p.section}</h4>}
                  <label htmlFor={'cad-' + p.key}>
                    {p.label}{' '}
                    <small>{p.unit === 'LEN' ? geom?.unit : p.unit === 'deg' ? 'angle' : p.unit}</small>
                  </label>
                  {p.editor === 'objects' ? (
                    <div className="cadObjects">
                      {p.choices.length === 0 && <small>No available inputs in this sequence</small>}
                      {p.choices.map(({ id, label: l }) => (
                        <label key={id}>
                          <input
                            type="checkbox"
                            checked={(value as string[]).includes(id)}
                            onChange={(e) =>
                              edit(
                                p.key,
                                e.target.checked
                                  ? [...(value as string[]), id]
                                  : (value as string[]).filter((t) => t !== id),
                              )
                            }
                          />
                          {l}
                        </label>
                      ))}
                    </div>
                  ) : p.editor === 'choice' ? (
                    <select
                      id={'cad-' + p.key}
                      value={String(value)}
                      onChange={(e) => edit(p.key, e.target.value)}
                    >
                      {p.choices.map(({ id, label: l }) => (
                        <option key={id} value={id}>
                          {l}
                        </option>
                      ))}
                    </select>
                  ) : p.editor === 'bool' ? (
                    <input
                      id={'cad-' + p.key}
                      type="checkbox"
                      checked={!!value}
                      onChange={(e) => edit(p.key, e.target.checked)}
                    />
                  ) : p.editor === 'file' ? (
                    <>
                      <input
                        id={'cad-' + p.key}
                        type="file"
                        accept=".step,.stp,.iges,.igs,.brep"
                        onChange={async (e) => {
                          const f = e.target.files?.[0]
                          if (!f) return
                          wait(true)
                          try {
                            edit(p.key, await upload(client, base, f))
                          } catch (e) {
                            issue(e)
                          } finally {
                            wait(false)
                          }
                        }}
                      />
                      <small>{value}</small>
                      {!kind && node.kind === 'geom.import' && value === p.value && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            client
                              .originalCad(base, node.node)
                              .then((bytes) => download(bytes, String(value)))
                              .catch(issue)
                          }
                        >
                          Download original
                        </button>
                      )}
                    </>
                  ) : (
                    <input
                      id={'cad-' + p.key}
                      type={p.editor === 'int' ? 'number' : 'text'}
                      value={String(value)}
                      onChange={(e) =>
                        edit(p.key, p.editor === 'int' ? Number(e.target.value) : e.target.value)
                      }
                    />
                  )}
                  {(p.key === 'points' || p.key === 'face' || p.key === 'edges') && (
                    <button
                      type="button"
                      disabled={
                        !live ||
                        !picked.length ||
                        (p.key === 'points'
                          ? level !== 'point'
                          : p.key === 'edges'
                            ? level !== 'edge'
                            : level !== 'boundary' || picked.length !== 1)
                      }
                      onClick={() => edit(p.key, p.key !== 'face' ? picked.join(' ') : picked[0])}
                    >
                      Use selected IDs
                    </button>
                  )}
                </div>
              )
            })}
            <div className="row cadApply">
              <button
                className="primary"
                disabled={
                  busy ||
                  (needSupport &&
                    !live &&
                    !lib.fields.some((p) => p.key === 'edges' && !(fields.edges ?? p.value)))
                }
              >
                {kind ? 'Add feature' : 'Apply changes'}
              </button>
              <button type="button" onClick={() => draft((prev) => ({ ...prev, [key]: {} }))}>
                Reset
              </button>
            </div>
          </form>
        )}
        {!kind && (
          <>
            <h4>Dependencies</h4>
            {links(node.uses)}
            {!node.uses.length && <small>No explicit inputs</small>}
            <h4>Used by</h4>
            {links(snap.nodes.filter((n) => n.uses.includes(node.node)).map((n) => n.node))}
            {parent && (
              <p>
                <button onClick={() => go(parent.node)}>↑ {parent.label}</button>
              </p>
            )}
          </>
        )}
      </div>
    </div>
  )
  const selection = (
    <div className="pad">
      {!scene ? (
        'Build geometry to inspect native entities.'
      ) : (
        <>
          <strong>
            {live ? 'Provisional selection' : 'Historical selection'} · {picked.length} / {items.length}
          </strong>
          <fieldset disabled={!live} className="cadSelect">
            <div className="row wrap">
              <select
                aria-label="Entity level"
                value={level}
                onChange={(e) => set(e.target.value as Level)}
              >
                {Object.keys(scene.entities).map((l) => (
                  <option key={l}>{l}</option>
                ))}
              </select>
              <select
                aria-label="Click depth"
                disabled={highlight !== 'face'}
                value={through || highlight !== 'face' ? 'through' : 'visible'}
                onChange={(e) => depth(e.target.value === 'through')}
              >
                <option value="visible">Visible click</option>
                <option value="through">Through click</option>
              </select>
              <button disabled={!hits.length} onClick={cycle}>
                Next hit · N ({hits.length})
              </button>
              <button
                onClick={() =>
                  set(
                    level,
                    items.map((x) => x.number),
                  )
                }
              >
                All
              </button>
              <button
                onClick={() =>
                  set(
                    level,
                    items.filter((x) => !picked.includes(x.number)).map((x) => x.number),
                  )
                }
              >
                Invert
              </button>
              <button onClick={() => set(level)}>Clear</button>
            </div>
            <div className="row wrap">
              <input
                aria-label="Entity IDs"
                placeholder="1, 3-5"
                value={idsText}
                onChange={(e) => typeIds(e.target.value)}
              />
              <button
                onClick={() => {
                  try {
                    set(
                      level,
                      parseIds(
                        idsText,
                        items.map((x) => x.number),
                      ),
                    )
                  } catch (e) {
                    issue(e)
                  }
                }}
              >
                Select IDs
              </button>
              <button
                disabled={highlight !== 'face' || !visual.length}
                onClick={() => {
                  hide([...new Set([...hidden, ...visual])])
                  set(level)
                }}
              >
                Hide
              </button>
              <button
                disabled={highlight !== 'face' || !visual.length}
                onClick={() => {
                  hide(scene.entities[surface].map((x) => x.number).filter((n) => !visual.includes(n)))
                  set(level)
                }}
              >
                Isolate
              </button>
              <button disabled={!hidden.length} onClick={() => hide([])}>
                Show all
              </button>
            </div>
            <small>
              Shift adds · Ctrl toggles · B for through box · Edges and vertices use projected distance
            </small>
            <div className="cadChips">
              {items.map((x) => (
                <button
                  key={x.number}
                  title={x.owners.map(label).join(', ')}
                  aria-pressed={picked.includes(x.number)}
                  onClick={() => set(level, combine(picked, [x.number], 'toggle'))}
                >
                  {x.number}
                </button>
              ))}
            </div>
            {items
              .filter((x) => picked.includes(x.number))
              .map((x) => (
                <div key={x.number} className="cadMeasure">
                  <b>
                    {level} {x.number}
                  </b>{' '}
                  {links(x.owners)}
                  {x.measure !== null && level !== 'point' && (
                    <span>
                      {format(x.measure)}{' '}
                      {level === 'domain' && scene.dimension === 3
                        ? 'm³'
                        : level === 'edge' || (scene.dimension === 2 && level === 'boundary')
                          ? 'm'
                          : 'm²'}
                    </span>
                  )}
                  <small>
                    {numbers(x.bounds.slice(0, 3))}{' '}
                    {level !== 'point' && x.bounds.length > 0 ? ' → ' + numbers(x.bounds.slice(3)) : ''}{' '}
                    {scene.unit} · adjacent ↑ {x.up.join(', ')} ↓ {x.down.join(', ')}
                  </small>
                </div>
              ))}
            <div className="row wrap">
              <input
                aria-label="Selection name"
                value={setName}
                onChange={(e) => title(e.target.value)}
                placeholder="Selection name"
              />
              <button
                disabled={!scene.final || !setName || !picked.length || busy}
                onClick={() =>
                  commit({
                    op: 'selection',
                    name: setName,
                    level,
                    build: scene.build,
                    numbers: picked as [number, ...number[]],
                  })
                }
              >
                {Object.hasOwn(snap.selections, setName) ? 'Replace set' : 'Save set'}
              </button>
            </div>
          </fieldset>
          {Object.entries(snap.selections).map(([name, s]) => {
            const map = scene.mappings[name],
              ids = map?.map((x) => x.number)
            return (
              <div className="row wrap" key={name}>
                <button
                  disabled={!live || !ids || ids.some((id) => id == null)}
                  onClick={() => {
                    title(name)
                    set(s.level, ids as number[])
                  }}
                >
                  {name} · r{s.source.revision}
                </button>
                <small>
                  {map?.map((x) => x.previous + ' → ' + (x.number ?? '?') + ' ' + x.status).join(', ') ||
                    'Build the source component'}
                </small>
                <button disabled={busy} onClick={() => commit({ op: 'forget', name })}>
                  Remove
                </button>
              </div>
            )
          })}
          {Object.entries(scene.named).map(([key, { level: l, numbers: ids }]) => (
            <button key={key} disabled={!live} onClick={() => set(l, ids)}>
              {key} · {ids.length}
            </button>
          ))}
        </>
      )}
    </div>
  )
  const measurements = (
    <div className="pad">
      {scene && (
        <>
          <strong>
            {scene.final ? 'Final union' : scene.local ? 'Local sketch' : 'Through feature'} ·{' '}
            {label(scene.target)} · r{scene.revision}
          </strong>
          <p>
            Gmsh {scene.kernel} · {scene.unit} · {scene.entities.domain.length} domains ·{' '}
            {scene.entities.boundary.length} boundaries · {scene.entities.point.length} vertices
          </p>
          {scene.messages.map((m, i) => (
            <div key={i} className="warning">
              {m}
            </div>
          ))}
          {scene.imports.map((x) => (
            <p key={x.node}>
              {label(x.node)} · {x.bodies} bodies · {format(x.measure)}{' '}
              {scene.dimension === 3 ? 'm³' : 'm²'} · {x.heal ? 'Native repair requested' : 'As read'} ·
              SHA-256 {x.asset}
            </p>
          ))}
          <table>
            <thead>
              <tr>
                <th>Domain</th>
                <th>{scene.dimension === 3 ? 'Volume · m³' : 'Area · m²'}</th>
                <th>Bounds · {scene.unit}</th>
                <th>Boundaries</th>
              </tr>
            </thead>
            <tbody>
              {scene.entities.domain.map((x) => (
                <tr key={x.number}>
                  <td>{x.number}</td>
                  <td>{format(x.measure!)}</td>
                  <td>
                    {numbers(x.bounds.slice(0, 3))} → {numbers(x.bounds.slice(3))}
                  </td>
                  <td>{x.down.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {Object.entries(scene.frames).map(([id, f]) => (
            <p key={id}>
              {label(id)} · origin {numbers(f[0])} · xw {numbers(f[1])} · yw {numbers(f[2])} · normal{' '}
              {numbers(f[3])}
            </p>
          ))}
          <small>Topology {scene.topology}</small>
        </>
      )}
    </div>
  )
  const view = !scene ? (
    <div className="cadStart">
      <Boxes />
      <h2>{geom ? 'Construct geometry' : 'Start a model'}</h2>
      {geom ? (
        <>
          <p>Add features in Properties, then build a step or the complete sequence.</p>
          <button onClick={() => go(geom.node)}>Open {geom.label}</button>
        </>
      ) : (
        blank
      )}
    </div>
  ) : (
    <Viewport
      client={client}
      layer={{
        project: scene.project,
        revision: scene.revision,
        run: null,
        source: null,
        artifact: null,
        build: scene.build,
        component: scene.component,
        topology: scene.topology,
        packet: scene.packet,
      }}
      current={base}
      selected={visual}
      epoch={epoch}
      onScene={() => {}}
      onPick={() => {}}
      inspectOwner={go}
      describeOwner={label}
      camera={camera}
      setCamera={(v) => {
        camera.current = v
      }}
      style={{ ...style, highlight, hidden }}
      setStyle={setStyle}
      geometry={() => build(geom?.node)}
      cad={{
        through,
        ids: items.map((x) => x.number),
        selectedCount: picked.length,
        cycle,
        pick: hit,
        hint: (hits, intent) => {
          const [id] = resolveHits(hits)
          if (!id) return ''
          const action =
            intent === 'toggle'
              ? picked.includes(id)
                ? 'Remove'
                : 'Add'
              : intent === 'add'
                ? 'Add'
                : 'Select'
          return action + ' ' + level + ' ' + id + ' · ' + items[id - 1].owners.map(label).join(', ')
        },
        apply: (ids, intent) => set(level, combine(picked, ids, intent)),
        open: () => activate('jobs'),
        level,
        local: scene.dimension === 2,
      }}
    />
  )
  const help = (
    <div className="pad">
      <h3>Parametric CAD</h3>
      <p>
        Set parameters with bracketed units. Bare lengths use the geometry unit. Bare angles use the angular
        unit. Apply saves a revision. Build evaluates saved values only.
      </p>
      <p>
        Choose Geometry or Work Plane to add features. Select a feature and press F7 for a prefix or F8 for
        final union. Sketch children build in local XY. For face planes and corners, first build the
        preceding step and confirm the native IDs.
      </p>
      <p>
        Through clicks collect candidates. Press N to cycle. Drag a box from left to right for containment
        or from right to left for crossing. Box selection passes through all depths.
      </p>
      <p>
        Save named sets on the final build. Every edit requires rebuilding to inspect the mapping. Lost or
        ambiguous assignments need a new explicit selection.
      </p>
      <p>
        Ctrl Z creates a compensating revision. Repeat to undo that compensation. Reopen this private
        project with the launcher to recover saved definitions and original assets. Drafts are local to this
        tab.
      </p>
    </div>
  )
  return (
    <div className="studio cad">
      <div className="top">
        <Brand />
        <div className="file">
          {snap.nodes[0].label} <span>r{base}</span>
        </div>
        <button className="discover" onClick={find}>
          <Search />
          Find feature <kbd>Ctrl K</kbd>
        </button>
        <select aria-label="Show panel" value="" onChange={(e) => activate(e.target.value as Panel)}>
          <option disabled value="">
            Workspace
          </option>
          {Object.entries(names).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <button onClick={() => update((j) => travel(j))} disabled={!journal.past.length}>
          Undo layout
        </button>
        <button onClick={() => update((j) => travel(j, true))} disabled={!journal.future.length}>
          Redo layout
        </button>
      </div>
      <div className="menu">
        <button onClick={() => refresh().catch(issue)} disabled={busy}>
          <RefreshCw />
          Refresh
        </button>
        <button disabled={base === 1 || busy} onClick={() => commit()}>
          <Undo2 />
          Undo
        </button>
        <i />
        <button onClick={() => go(snap.nodes[0].node)}>
          <Plus />
          Component
        </button>
        <button onClick={() => go(snap.nodes.find((n) => n.kind === 'params')!.node)}>
          <SquareFunction />
          Parameters
        </button>
        <button disabled={!geom} onClick={() => geom && go(geom.node)}>
          <Boxes />
          Geometry
        </button>
        <button
          disabled={!node.editable || !node.enabled || !!attempt || busy}
          onClick={() => build(node.node)}
        >
          <Hammer />
          Build selected · F7
        </button>
        {attempt ? (
          <button
            className="stop"
            onClick={() => client.query({ op: 'cancel-build', attempt }).catch(issue)}
          >
            <Square />
            Cancel build
          </button>
        ) : (
          <button className="primary" disabled={!geom || busy} onClick={() => build(geom?.node)}>
            <Box />
            Build all · F8
          </button>
        )}
        <span className="spacer" />
        <button onClick={() => activate('jobs')}>
          <MousePointer2 />
          Selection · {picked.length}
        </button>
      </div>
      {error && (
        <div role="alert" className="banner">
          {error}
          <button onClick={() => fail('')}>Dismiss</button>
        </div>
      )}
      <Dock
        labels={names}
        layout={layout}
        change={change}
        active={active}
        activate={activate}
        content={{
          tree,
          inspect,
          view,
          jobs: selection,
          data: measurements,
          messages: (
            <div className="pad">
              {logs.map((x, i) => (
                <p key={i}>{x}</p>
              ))}
            </div>
          ),
          help,
          history: (
            <div className="pad">
              <h3>Saved revisions</h3>
              {Array.from({ length: Math.min(base, 100) }, (_, i) => base - i).map((revision) => (
                <button
                  key={revision}
                  onClick={() =>
                    client.query<CadSnapshot>({ op: 'revision', revision }).then(review).catch(issue)
                  }
                >
                  r{revision}
                </button>
              ))}
              {history && (
                <>
                  <h4>Read only · r{history.revision}</h4>
                  {history.nodes.map((n) => (
                    <div key={n.node}>
                      {n.label} · {n.node.slice(0, 8)}
                    </div>
                  ))}
                </>
              )}
            </div>
          ),
        }}
      />
      <footer>
        <span className="connected">
          {client.prefs.forwarded ? 'Remote · SSH' : 'Local'} · r{base} {busy ? 'saving…' : 'saved'}
        </span>
        <span>
          {attempt
            ? 'Building native geometry…'
            : live
              ? 'Viewing r' + base
              : scene
                ? 'Last valid build r' + scene.revision + ' · rebuild required'
                : 'No build'}
        </span>
        <span className="spacer" />
        CAD preview · No physics or verification
      </footer>
    </div>
  )
}
