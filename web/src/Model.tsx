import { displayLiteral } from './numbers'
import { useDisplay } from './Display'
import { useState, useEffect, useRef, type ReactNode } from 'react'
import {
  ChevronRight,
  ChevronDown,
  Box,
  Boxes,
  Globe2,
  Zap,
  Thermometer,
  ChartNoAxesCombined,
  CircleDot,
  Layers3,
  Settings2,
  Search,
  Target,
  UnfoldVertical,
  FoldVertical,
  Workflow,
  Shapes,
  Hexagon,
  TriangleAlert,
  ArrowLeft,
  ArrowRight,
  LockKeyhole,
  BookOpen,
  FlaskConical,
  SquareFunction,
  Focus,
  Undo2,
  Copy,
  Trash2,
} from 'lucide-react'
import {
  explain,
  type TreeNode,
  type Descriptor,
  type Snapshot,
  type Changes,
  type Preview,
  type Client,
  type Revision,
} from './api'
import type { Geometry } from './scene'

const icons: Record<string, typeof Box> = {
  component: Box,
  global: Globe2,
  params: SquareFunction,
  root: Boxes,
  geometry: Shapes,
  materials: Layers3,
  physics: Zap,
  ec: Zap,
  ht: Thermometer,
  multiphysics: Workflow,
  mesh: Hexagon,
  study: FlaskConical,
  results: ChartNoAxesCombined,
  definitions: Settings2,
}
export function NodeIcon({ kind }: { kind: string }) {
  const k = kind === 'physics.ht' ? 'ht' : kind.split('.')[0],
    Icon = icons[k] || CircleDot
  return <Icon className={'node-icon ' + k} />
}
type TreeProps = {
  context: (node: TreeNode, x: number, y: number) => void
  snap: Snapshot
  current: string
  choose: (n: TreeNode) => void
  drafts: Draft[]
  expand: string[]
  setExpand: (s: string[]) => void
  nav: (n: number) => void
  prev: boolean
  next: boolean
}
export function Tree({
  context,
  snap,
  current,
  choose,
  drafts,
  expand,
  setExpand,
  nav,
  prev,
  next,
}: TreeProps) {
  const [filter, setFilter] = useState(''),
    ref = useRef<HTMLDivElement>(null)
  const nodes = snap.nodes,
    term = filter.toLowerCase().trim()
  const children = (id: string | null) => nodes.filter((n) => n.parent === id)
  const matches = (n: TreeNode) =>
    [n.label, n.tag, n.kind, n.kind === 'params' ? Object.keys(snap.inputs || {}).join(' ') : '']
      .join(' ')
      .toLowerCase()
      .includes(term)
  const visible = (n: TreeNode): boolean => matches(n) || children(n.node).some(visible)
  const toggle = (id: string) =>
    setExpand(expand.includes(id) ? expand.filter((x) => x !== id) : [...expand, id])
  function reveal() {
    setFilter('')
    let node = nodes.find((n) => n.node === current)
    const ids = new Set(expand)
    while (node?.parent) {
      ids.add(node.parent)
      node = nodes.find((n) => n.node === node!.parent)
    }
    setExpand([...ids])
    requestAnimationFrame(() =>
      ref.current?.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest' }),
    )
  }
  useEffect(() => {
    if (!filter) reveal()
  }, [current])
  const render = (n: TreeNode, level: number): ReactNode => {
    const list = children(n.node),
      branch = list.length > 0,
      opened = !!term || expand.includes(n.node)
    if (term && !visible(n)) return null
    const own = n.node === current
    return (
      <div key={n.node}>
        <div
          className={'node' + (!n.enabled ? ' disabled' : '')}
          role="treeitem"
          onContextMenu={(e) => {
            e.preventDefault()
            context(n, e.clientX, e.clientY)
          }}
          aria-level={level}
          aria-expanded={branch ? opened : undefined}
          aria-selected={own}
          tabIndex={own || term || level === 1 ? 0 : -1}
          style={{ paddingLeft: 6 + 14 * (level - 1) }}
          title={n.label + ' · ' + n.tag + ' · ' + n.node}
          onClick={(e) => {
            e.currentTarget.focus()
            choose(n)
          }}
          onDoubleClick={() => {
            if (branch) toggle(n.node)
          }}
          onKeyDown={(e) => {
            if (e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey)) {
              e.preventDefault()
              const r = e.currentTarget.getBoundingClientRect()
              context(n, r.left + 24, r.bottom)
              return
            }
            const all = Array.from(ref.current!.querySelectorAll<HTMLElement>('[role=treeitem]'))
            const idx = all.indexOf(e.currentTarget)
            let target
            switch (e.key) {
              case 'ArrowUp':
                target = all[idx - 1]
                break
              case 'ArrowDown':
                target = all[idx + 1]
                break
              case 'ArrowLeft':
                if (branch && opened && !term) toggle(n.node)
                else
                  target = all
                    .slice(0, idx)
                    .reverse()
                    .find((a) => Number(a.ariaLevel) < level)
                break
              case 'ArrowRight':
                if (branch && !opened) toggle(n.node)
                else if (branch) target = all[idx + 1]
                break
              case 'Home':
                target = all[0]
                break
              case 'End':
                target = all.at(-1)
                break
              case 'Enter':
              case ' ':
                choose(n)
                break
              default:
                return
            }
            e.preventDefault()
            target?.focus()
          }}
        >
          <span
            className="twisty"
            onClick={(e) => {
              if (branch) {
                e.stopPropagation()
                toggle(n.node)
              }
            }}
          >
            {branch && (opened ? <ChevronDown /> : <ChevronRight />)}
          </span>
          <NodeIcon kind={n.kind} />
          <span>{n.label}</span>
          {drafts.some((d) => d.node === n.node) && <i title="Draft">●</i>}
          {snap.diagnostics.length > 0 && n.kind === 'root' && <TriangleAlert />}
        </div>
        {opened && list.map((child) => render(child, level + 1))}
      </div>
    )
  }
  return (
    <>
      <div className="search">
        <Search />
        <input
          type="search"
          placeholder="Find node or tag"
          aria-label="Find node"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
      </div>
      <div className="nav">
        <button title="Back" disabled={!prev} onClick={() => nav(-1)}>
          <ArrowLeft />
        </button>
        <button title="Forward" disabled={!next} onClick={() => nav(1)}>
          <ArrowRight />
        </button>
        <button title="Reveal selection" onClick={reveal}>
          <Target />
        </button>
        <button title="Expand all" onClick={() => setExpand(nodes.map((n) => n.node))}>
          <UnfoldVertical />
        </button>
        <button
          title="Collapse branches"
          onClick={() => {
            setFilter('')
            setExpand([nodes[0].node])
          }}
        >
          <FoldVertical />
        </button>
        <small>{nodes.length} nodes</small>
      </div>
      <div className="branches" ref={ref} role="tree" aria-label="Engineering model">
        {render(nodes[0], 1)}
        {term && !visible(nodes[0]) && <p>No matching node</p>}
      </div>
    </>
  )
}

export type Draft = { node: string; field: string; expression: string; unit: string; base: number }
export type Review = { base: number; node: string; diff?: Preview; error?: string }
function PhysicalInput({
  client,
  base,
  field,
  expression,
  unit,
  choices,
  edit,
  preview,
}: {
  client: Client
  base: number
  field: string
  expression: string
  unit: string
  choices: [string, string][]
  edit: (value?: string, unit?: string) => void
  preview: () => void
}) {
  const [view, setView] = useState<{ unit: string; value: string }>()
  const [waiting, wait] = useState(false)
  const [error, fail] = useState('')
  useEffect(() => setView(undefined), [expression, unit])
  const display = view?.unit ?? unit
  const quantity = displayLiteral(
    expression,
    unit || choices[0]?.[1],
    choices.map(([, u]) => u),
  )
  async function change(target: string) {
    if (!quantity && expression.trim()) return
    wait(true)
    try {
      const result = quantity
        ? await client.query<{ expression: string }>({
            op: 'display-value',
            base,
            ...quantity,
            target_unit: target || choices[0][1],
          })
        : { expression: '' }
      setView({ value: result.expression, unit: target })
      fail('')
    } catch {
      fail('Cannot convert this value. Check the units.')
    } finally {
      wait(false)
    }
  }
  return (
    <>
      <input
        id={'field-' + field}
        aria-label={field}
        autoComplete="off"
        spellCheck={false}
        readOnly={waiting}
        value={view?.value ?? expression}
        onChange={(e) => {
          setView(undefined)
          edit(e.target.value, display)
        }}
        onKeyDown={(e) => {
          if (e.key === 'Escape') {
            setView(undefined)
            edit()
          }
          if (e.key === 'Enter') preview()
        }}
      />
      {!!choices.length && (
        <select
          aria-label={field + ' literal unit'}
          value={display}
          disabled={waiting || (!quantity && !!expression.trim())}
          title={quantity ? 'Display unit' : 'Symbolic expressions retain their own units'}
          onChange={(e) => change(e.target.value)}
        >
          <option value="">SI</option>
          {choices.map(([label, u]) => (
            <option key={u} value={u}>
              {label}
            </option>
          ))}
        </select>
      )}
      {error && <small role="alert">{error}</small>}
    </>
  )
}

type InspectorProps = {
  client: Client
  snap: Snapshot
  desc?: Descriptor
  node?: TreeNode
  drafts: Draft[]
  edit: (field: string, value?: string, unit?: string) => void
  geometry?: Geometry
  pick: (ids: number[]) => void
  selected: number[]
  review?: Review
  preview: (changes: Changes) => void
  commit: () => void
  disabled: boolean
  help: () => void
  study: () => void
}
export function Inspector({
  client,
  snap,
  desc,
  node,
  drafts,
  edit,
  geometry,
  pick,
  selected,
  review,
  preview,
  commit,
  disabled,
  help,
  study,
}: InspectorProps) {
  const { number } = useDisplay()
  if (!node)
    return (
      <p>
        The selected UUID is absent in this revision. Choose another node or inspect history. Drafts are
        retained.
      </p>
    )
  if (!desc || desc.node !== node.node || desc.revision !== snap.revision) return <p>Reading settings…</p>
  const terminal = desc.actions.includes('terminal')
  const params = desc.parameters.length > 0
  const table = (desc.fields.find((f) => f.field === 'table')?.value || []) as {
    name: string
    descr: string
  }[]
  const fields = params
    ? desc.parameters.map((p) => ({
        field: p.name,
        label: table.find((r) => r.name === p.name)?.descr || p.name,
        value: p.expression,
        unit: p.unit || '',
        display_units: [] as [string, string][],
        writable: p.writable,
        reason: 'unsupported',
        visible: true,
      }))
    : desc.fields.filter((f) => f.visible)
  const activeDrafts = drafts.filter((d) => d.node === node.node)
  const pending = review?.node === node.node ? review : undefined
  const diff = pending?.diff
  const previewDrafts = () =>
    preview(
      activeDrafts.map((d) => ({
        op: 'set',
        node: d.node,
        field: d.field,
        expression: d.expression,
        display_unit: d.unit || null,
      })) as Changes,
    )
  const stale = activeDrafts.some((d) => d.base !== snap.revision)
  return (
    <>
      <header className="object">
        <NodeIcon kind={node.kind} />
        <div>
          <strong>{node.label}</strong>
          <small>
            {node.tag} · {node.kind} · r{snap.revision}
          </small>
        </div>
        <button title="Local reference (F1)" onClick={help}>
          <BookOpen />
        </button>
      </header>
      <div className="pad">
        {!node.enabled && <p className="warning">Disabled feature</p>}
        {desc.selection && (
          <details open>
            <summary>Selection · {desc.selection.level}</summary>
            <div className="row wrap">
              {desc.selection.all ? 'All entities' : desc.selection.entities?.join(', ') || 'None'}
              {desc.selection.level === 'boundary' && desc.selection.entities?.length > 0 && (
                <button onClick={() => pick(desc.selection!.entities)}>
                  <Focus /> Highlight
                </button>
              )}
            </div>
          </details>
        )}
        {terminal && (
          <details open>
            <summary>Electrical contacts</summary>
            <div className="contacts">
              {geometry?.terminals.map(({ ref }) => (
                <button
                  key={ref.number}
                  aria-pressed={selected.includes(ref.number)}
                  onClick={() => pick([ref.number])}
                >
                  Face {ref.number}
                </button>
              ))}
            </div>
            <small>Assigning one contact grounds the other two.</small>
            {geometry?.terminals
              .filter((t) => selected.length === 1 && selected.includes(t.ref.number))
              .map((t) => (
                <button
                  key={t.ref.number}
                  disabled={disabled}
                  onClick={() => preview([{ op: 'terminal', node: node.node, face: t.ref }])}
                >
                  Preview assignment · {t.ref.number}
                </button>
              ))}
          </details>
        )}
        {fields.some((f) => f.writable) && (
          <details open>
            <summary>{params ? 'Physical parameters' : 'Applied conditions'}</summary>
            {fields
              .filter((f) => f.writable)
              .map((f) => {
                const key = f.field,
                  d = activeDrafts.find((d) => d.field === key),
                  fact = snap.inputs?.[key]
                const units = f.display_units
                return (
                  <div className={'field ' + (d ? 'edited' : '')} key={node.node + key}>
                    <label htmlFor={'field-' + key}>
                      {f.label.replace(/:$/, '')} <code>{key}</code>
                    </label>
                    <div className="entry">
                      <PhysicalInput
                        key={node.node + snap.revision + key}
                        client={client}
                        base={snap.revision}
                        field={key}
                        expression={d?.expression ?? String(f.value)}
                        unit={d?.unit || ''}
                        choices={units}
                        edit={(value, unit) => edit(key, value, unit)}
                        preview={() => {
                          if (d && !stale && !disabled) previewDrafts()
                        }}
                      />
                      {d && (
                        <button title={'Discard ' + key} onClick={() => edit(key)}>
                          <Undo2 />
                        </button>
                      )}
                    </div>
                    <small title={fact && String(fact.si) + ' ' + fact.unit}>
                      {d ? 'Draft · applied ' + String(f.value) + ' · ' : ''}
                      {fact
                        ? number(fact.si) + ' ' + fact.unit + (fact.implicit_si ? ' · implicit SI' : '')
                        : f.unit}
                    </small>
                  </div>
                )
              })}
            {params && <small>Use bracketed units. Width presets are 50 to 100 mm in 10 mm steps.</small>}
            <div className="row wrap">
              {stale ? (
                <button onClick={() => activeDrafts.forEach((d) => edit(d.field, d.expression, d.unit))}>
                  Review against r{snap.revision}
                </button>
              ) : (
                <button
                  className="primary"
                  disabled={!activeDrafts.length || disabled}
                  onClick={previewDrafts}
                >
                  Preview changes
                </button>
              )}
              {activeDrafts.length > 0 && (
                <button onClick={() => activeDrafts.forEach((d) => edit(d.field))}>Discard</button>
              )}
            </div>
            {stale && (
              <p className="warning">
                Draft from another revision. Check applied values before a new preview.
              </p>
            )}
          </details>
        )}
        {pending && (
          <div className="review" role="status">
            {pending.error ? (
              <p className="warning">{pending.error}</p>
            ) : (
              diff && (
                <>
                  <b>Review · r{pending.base}</b>
                  {diff.changes.map((c, i) => (
                    <p key={i}>
                      {c.op === 'set'
                        ? c.field + ' → ' + diff.after[c.field].expression
                        : c.op === 'terminal'
                          ? 'Potential ' + diff.potential_before + ' → ' + diff.potential_after
                          : c.op + ' disabled copy'}
                    </p>
                  ))}
                  {Object.entries(diff.after)
                    .filter(([k, v]) => v.si !== diff.before.inputs?.[k]?.si)
                    .map(([k, v]) => {
                      const before = diff.before.inputs?.[k]?.si
                      const start = number(before ?? NaN),
                        end = number(v.si)
                      const raw = (before ?? '—') + ' → ' + v.si
                      return (
                        <div key={k} title={raw}>
                          {k} · {start === end ? raw : start + ' → ' + end} {v.unit}
                        </div>
                      )
                    })}
                  <p>Invalidates {diff.effects.join(', ')}</p>
                  <button
                    className="primary"
                    disabled={disabled || pending.base !== snap.revision}
                    onClick={commit}
                  >
                    Commit revision
                  </button>
                </>
              )
            )}
          </div>
        )}
        {fields.some((f) => !f.writable) && (
          <details>
            <summary>Advanced details · read-only properties</summary>
            {fields
              .filter((f) => !f.writable)
              .map((f) => (
                <div className="kv" key={f.field} title={f.reason || ''}>
                  <span>{f.label || f.field}</span>
                  <code>
                    {typeof f.value === 'object' ? JSON.stringify(f.value) : String(f.value) || '—'}
                  </code>
                </div>
              ))}
          </details>
        )}
        {desc.actions.includes('duplicate') && (
          <button onClick={() => preview([{ op: 'duplicate', node: node.node }])} disabled={disabled}>
            <Copy /> Preview disabled copy
          </button>
        )}
        {desc.actions.includes('delete') && (
          <button onClick={() => preview([{ op: 'delete', node: node.node }])} disabled={disabled}>
            <Trash2 /> Preview deletion
          </button>
        )}
        {desc.actions.includes('mesh') && <button onClick={study}>Open study controls</button>}
        {desc.actions.length === 0 && !fields.some((f) => f.writable) && (
          <p className="muted">
            <LockKeyhole /> Inspection only. This operation is outside the busbar editing scope.
          </p>
        )}
        <details>
          <summary>Object identity</summary>
          <code>{node.node}</code>
          <p>{desc.help.join('#')}</p>
        </details>
      </div>
    </>
  )
}
export function History({
  snap,
  client,
  undo,
  disabled,
}: {
  snap: Snapshot
  client: Client
  undo: () => void
  disabled: boolean
}) {
  const [number, choose] = useState(0),
    [record, set] = useState<Revision>(),
    [error, fail] = useState('')
  const revision = number || snap.revision
  useEffect(() => {
    let active = true
    fail('')
    client
      .query<Revision>({ op: 'revision', revision })
      .then((r) => {
        if (active) set(r)
      })
      .catch((e) => {
        if (active) fail(explain(e))
      })
    return () => {
      active = false
    }
  }, [revision])
  return (
    <div className="pad">
      <h3>Model history</h3>
      <div className="row">
        <button disabled={revision <= 1} onClick={() => choose(revision - 1)}>
          Previous
        </button>
        r{revision}
        <button disabled={revision >= snap.revision} onClick={() => choose(revision + 1)}>
          Next
        </button>
        <button onClick={() => choose(0)}>Latest</button>
      </div>
      {error ||
        (record && record.revision === revision && (
          <>
            <h4>
              {record.decision.op} · {revision === snap.revision ? 'Current' : 'Historical'}
            </h4>
            {Object.entries(record.inputs || {}).map(([k, v]) => (
              <div key={k} className="kv">
                {k}
                <code>{v.expression}</code>
              </div>
            ))}
            <details>
              <summary>Receipt and model hash</summary>
              <pre>{JSON.stringify(record.decision, null, 2)}</pre>
              <code>{record.model_hash}</code>
            </details>
          </>
        ))}
      <button disabled={disabled || snap.revision === 1} onClick={undo}>
        <Undo2 /> Undo r{snap.revision} as new revision
      </button>
    </div>
  )
}
