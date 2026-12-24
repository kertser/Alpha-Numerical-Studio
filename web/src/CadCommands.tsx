import { useEffect, useRef, useState } from 'react'
import {
  Box,
  Boxes,
  Square,
  Circle,
  Triangle,
  Layers,
  Minus,
  Folder,
  SquareFunction,
  FolderOpen,
  Scan,
  Combine,
  Grid3X3,
  Move3d,
  RotateCw,
  FlipHorizontal,
  Scaling,
  Copy,
  Orbit,
  Cone,
  Cylinder,
  Torus,
  RectangleHorizontal,
  Radius,
  Blend,
  Spline,
  ArrowUpFromLine,
  FileInput,
  ChevronRight,
  ChevronDown,
  Search,
  type LucideIcon,
} from 'lucide-react'
import type { CadNode, CadKind } from '../../experiments/p2/contracts'

const art: Record<string, LucideIcon> = {
  geometry: Boxes,
  params: SquareFunction,
  root: FolderOpen,
  component: Folder,
  block: Box,
  cylinder: Cylinder,
  sphere: Orbit,
  torus: Torus,
  cone: Cone,
  ellipsoid: Orbit,
  rectangle: RectangleHorizontal,
  circle: Circle,
  ellipse: Circle,
  polygon: Triangle,
  paramcurve: Spline,
  workplane: Layers,
  extrude: ArrowUpFromLine,
  revolve: RotateCw,
  union: Combine,
  difference: Minus,
  intersection: Blend,
  copy: Copy,
  move: Move3d,
  rotate: RotateCw,
  mirror: FlipHorizontal,
  scale: Scaling,
  array: Grid3X3,
  import: FileInput,
  boxsel: Scan,
}
export function symbol(kind: string) {
  const key = kind.replace(/^geom\./, '')
  return art[key] || (/fillet|chamfer/.test(key) ? Radius : Square)
}
function family(kind: string) {
  const k = kind.split('.')[1]
  if (/^(difference|intersection|union)$/.test(k)) return 'Boolean operations'
  if (/^(move|copy|mirror|rotate|scale|array)$/.test(k)) return 'Transform'
  if (/^(extrude|revolve|workplane|tosolid)$/.test(k)) return 'Planes & profiles'
  if (/fillet|chamfer/.test(k)) return 'Finish'
  if (/import|boxsel/.test(k)) return 'Import & selection'
  return 'Primitives & curves'
}
export type Action = {
  id: string
  title: string
  group: string
  run: () => void
  Icon: LucideIcon
  off?: boolean
  hint?: string
}
export function features(kinds: CadKind[], start: (k: string) => void): Action[] {
  return kinds.map(({ kind, title }) => ({
    id: kind,
    title,
    Icon: symbol(kind),
    group: family(kind),
    run: () => start(kind),
  }))
}
export function ActionButton({ action: a }: { action: Action }) {
  return (
    <button type="button" data-command={a.id} disabled={a.off} onClick={a.run}>
      <a.Icon />
      {a.title}
    </button>
  )
}
export function Palette({ actions, search }: { actions: Action[]; search: string }) {
  const filtered = actions.filter((a) =>
    (a.title + ' ' + a.group + ' ' + a.id).toLowerCase().includes(search.toLowerCase()),
  )
  return (
    <div className="cadPalette">
      {Array.from(new Set(filtered.map((a) => a.group))).map((g) => (
        <section key={g}>
          <h4>{g}</h4>
          <div>
            {filtered
              .filter((a) => a.group === g)
              .map((a) => (
                <button key={a.id} data-kind={a.id} onClick={a.run}>
                  <a.Icon />
                  {a.title}
                </button>
              ))}
          </div>
        </section>
      ))}
      {!filtered.length && <p>No matching features in this sequence.</p>}
    </div>
  )
}
export type Popup = {
  title: string
  x: number
  y: number
  search?: boolean
  context?: string
  group?: string
}
export function CommandMenu({
  popup,
  actions,
  close,
}: {
  popup: Popup
  actions: Action[]
  close: () => void
}) {
  const [text, filter] = useState(''),
    [selected, move] = useState(0)
  const ref = useRef<HTMLDivElement>(null)
  const visible = actions.filter((a) =>
    (a.group + ' ' + a.title + ' ' + a.id).toLowerCase().includes(text.toLowerCase()),
  )
  const groups = Array.from(new Set(visible.map((a) => a.group)))
  const list = groups.flatMap((g) => visible.filter((a) => a.group === g))
  useEffect(() => {
    const last = document.activeElement as HTMLElement
    ref.current?.querySelector('input')?.focus()
    return () => {
      if (last?.isConnected && document.activeElement === document.body) last.focus()
    }
  }, [])
  function invoke(a?: Action) {
    if (!a || a.off) return
    close()
    a.run()
  }
  const split =
    (popup.group === 'Geometry' || !!popup.context) &&
    !text &&
    innerWidth >= 850 &&
    list.some((a) => a.id.startsWith('geom.'))
  const columns = split
    ? [
        groups.filter((g) => !list.find((a) => a.group === g)?.id.startsWith('geom.')),
        groups.filter((g) => list.find((a) => a.group === g)?.id.startsWith('geom.')),
      ]
    : [groups]
  const width = split ? 694 : popup.search ? 490 : 302
  return (
    <div
      className={'commandShade' + (popup.search ? ' dim' : '')}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close()
      }}
    >
      <div
        ref={ref}
        className={'commandMenu' + (split ? ' split' : '')}
        role="dialog"
        aria-label={popup.title}
        style={{
          width,
          left: Math.max(6, Math.min(popup.x, innerWidth - width - 10)),
          top: Math.max(6, Math.min(popup.y, innerHeight - (split ? 598 : 460))),
        }}
        onKeyDown={(e) => {
          if (e.key === 'Tab') {
            close()
            return
          }
          if (e.key === 'Escape') {
            e.stopPropagation()
            close()
          }
          if (e.key === 'Enter') {
            e.preventDefault()
            invoke(list[selected])
          }
          if (list.length && ['ArrowDown', 'ArrowUp'].includes(e.key)) {
            e.preventDefault()
            const i = (selected + (e.key === 'ArrowUp' ? -1 : 1) + list.length) % list.length
            move(i)
            ref.current?.querySelectorAll('button')[i]?.scrollIntoView({ block: 'nearest' })
          }
        }}
      >
        <header>
          <Search />
          <input
            role="combobox"
            aria-label={popup.title}
            aria-expanded
            aria-controls="commandList"
            aria-activedescendant={'action-' + selected}
            placeholder={'Search · ' + popup.title}
            value={text}
            onChange={(e) => {
              filter(e.target.value)
              move(0)
            }}
          />
        </header>
        <div id="commandList" role="listbox">
          {columns.map((groups, i) => (
            <div key={i}>
              {groups.map((g) => (
                <section key={g}>
                  <h4>{g}</h4>
                  {list
                    .filter((a) => a.group === g)
                    .map((a) => {
                      const i = list.indexOf(a)
                      return (
                        <button
                          role="option"
                          id={'action-' + i}
                          key={a.id}
                          tabIndex={-1}
                          disabled={a.off}
                          data-command={a.id}
                          aria-selected={i === selected}
                          onMouseDown={(e) => e.preventDefault()}
                          onMouseMove={() => move(i)}
                          onClick={() => invoke(a)}
                        >
                          <a.Icon />
                          {a.title}
                          {a.hint && <kbd>{a.hint}</kbd>}
                        </button>
                      )
                    })}
                </section>
              ))}
            </div>
          ))}
          {!list.length && <p>No commands available here.</p>}
        </div>
      </div>
    </div>
  )
}

export function ModelTree({
  nodes,
  focus,
  folded,
  fold,
  choose,
  menu,
  marks,
}: {
  nodes: CadNode[]
  focus: string
  folded: string[]
  fold: (n: CadNode, collapse: boolean) => void
  choose: (id: string) => void
  menu: (id: string, x: number, y: number) => void
  marks: Map<string, string>
}) {
  const visible = nodes.filter(
    (n) => !['results', 'definitions', 'materials', 'mesh'].includes(n.kind.split('.')[0]),
  )
  const children = (id: string | null) => visible.filter((n) => n.parent === id)
  function branch(parent: string | null, level: number): React.ReactNode {
    return children(parent).map((n) => {
      const id = n.node,
        has = children(id).length > 0,
        expanded = !folded.includes(id),
        Icon = symbol(n.kind),
        Toggle = expanded ? ChevronDown : ChevronRight
      return (
        <div key={id} role="none">
          <div
            className={'modelRow ' + (marks.get(id) || '')}
            style={{ paddingLeft: level * 14 }}
            data-active={focus === id}
            onContextMenu={(e) => {
              e.preventDefault()
              menu(id, e.clientX, e.clientY)
            }}
          >
            {has ? (
              <button
                tabIndex={-1}
                aria-label={(expanded ? 'Collapse ' : 'Expand ') + n.label}
                onClick={() => fold(n, expanded)}
              >
                <Toggle />
              </button>
            ) : (
              <i />
            )}
            <button
              role="treeitem"
              data-id={id}
              data-tag={n.tag}
              aria-expanded={has ? expanded : undefined}
              aria-level={level + 1}
              aria-selected={focus === id}
              aria-pressed={focus === id}
              onClick={() => choose(id)}
              onKeyDown={(e) => {
                const b = e.currentTarget,
                  items = [...b.closest('[role=tree]')!.querySelectorAll<HTMLButtonElement>('[data-tag]')]
                const i = items.indexOf(b)
                switch (e.key) {
                  case 'ArrowUp':
                    items[i - 1]?.focus()
                    break
                  case 'ArrowDown':
                    items[i + 1]?.focus()
                    break
                  case 'Home':
                    items[0]?.focus()
                    break
                  case 'End':
                    items.at(-1)?.focus()
                    break
                  case 'ArrowRight':
                    if (has) {
                      if (!expanded) fold(n, false)
                      else items[i + 1]?.focus()
                    }
                    break
                  case 'ArrowLeft':
                    if (has && expanded) fold(n, true)
                    else items.find((b) => b.dataset.id === parent)?.focus()
                    break
                  case 'ContextMenu':
                  case 'F10': {
                    if (e.key === 'F10' && !e.shiftKey) return
                    const rect = b.getBoundingClientRect()
                    menu(id, rect.left + 30, rect.bottom)
                    break
                  }
                  default:
                    return
                }
                e.preventDefault()
              }}
            >
              <Icon />
              <span>
                {n.label}
                {n.kind === 'component' ? ' · ' + n.dimension : ''}
                {!n.enabled ? ' (off)' : ''}
              </span>
              <small>{marks.get(id) || n.tag}</small>
            </button>
          </div>
          {has && expanded && branch(id, level + 1)}
        </div>
      )
    })
  }
  return (
    <div className="cadTree" role="tree" aria-label="Model structure">
      {branch(null, 0)}
    </div>
  )
}
