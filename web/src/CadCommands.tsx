import { useEffect, useRef, useState } from 'react'
import {
  FlaskConical,
  FilePlus,
  Save,
  SaveAll,
  FilePen,
  Folders,
  Waves,
  Anchor,
  ArrowRightToLine,
  ArrowLeftFromLine,
  MoveRight,
  Flame,
  ThermometerSnowflake,
  Shield,
  Gauge,
  Plug,
  Earth,
  SlidersHorizontal,
  ScanLine,
  Cable,
  Cuboid,
  ChartLine,
  Settings,
  Network,
  Eye,
  EyeOff,
  GripVertical,
  Thermometer,
  Zap,
  Play,
  Layers,
  AlertTriangle,
  Clock3,
  LoaderCircle,
  CircleDashed,
  Box,
  Boxes,
  Square,
  Circle,
  Triangle,
  Folder,
  SquareFunction,
  FolderOpen,
  Scan,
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
  Spline,
  FileInput,
  ChevronRight,
  ChevronDown,
  Search,
  type LucideIcon,
} from 'lucide-react'
import { physicsIcons } from './PhysicsIcons'
import { cadIcons } from './CadIcons'
import { composition } from './composition'
import type { CadNode, CadKind } from '../../experiments/p2/contracts'

const art: Record<string, LucideIcon> = {
  ...cadIcons,
  ...physicsIcons,
  'acpr.efc': Scan,
  'acpr.imp': Shield,
  'acpr.pwr': Zap,
  'acpr.soft': Waves,
  'acpr.src': Zap,
  'acpr.pulse': Zap,
  'acpr.swr': Orbit,
  'cd.init': Clock3,
  'cd.source': Zap,
  'cd.sym': FlipHorizontal,
  'dg.pnmv': MoveRight,
  'es.infinity': Orbit,
  'mf.pmc': Shield,
  'mf.pot': Gauge,
  'mp.nitf': Thermometer,
  'mp.te': Thermometer,
  'optics.detector': ScanLine,
  'optics.finish': Shield,
  'optics.medium': Cuboid,
  'optics.raysrc': FileInput,
  'optics.regsrc': Box,
  'pde.init': Clock3,
  'plate.simple': Anchor,
  'solid.damp': SlidersHorizontal,
  'solid.maxwell': SlidersHorizontal,
  'solid.plastic': SlidersHorizontal,
  'solid.stop': SlidersHorizontal,
  'tds.esc': Zap,
  'tds.init': Clock3,
  'tds.sym': FlipHorizontal,
  'mesh.distribution': Grid3X3,
  'mesh.bl': Layers,
  'mesh.mapped': Grid3X3,
  'optics.surfsrc': ArrowRightToLine,
  'physics.cir': Zap,
  'cir.vsource': Zap,
  'cir.isource': ArrowRightToLine,
  'cir.resistor': Waves,
  'mf.al': Waves,
  'mf.mi': Shield,
  'mf.coil': Waves,
  'mf.ecd': ArrowRightToLine,
  'physics.plate': Layers,
  'plate.lemm': Layers,
  'plate.clamped': Shield,
  'plate.load': ArrowRightToLine,
  'plate.disp': SlidersHorizontal,
  'beam.section': Layers,
  'beam.fixed': Shield,
  'beam.tip': MoveRight,
  'beam.line_load': ArrowRightToLine,
  'shell.section': Layers,
  'shell.symmetry': Shield,
  'shell.diaphragm': Shield,
  'shell.clamped': Shield,
  'shell.pressure': ArrowRightToLine,
  'shell.edge_load': ArrowRightToLine,
  'acpr.pam': Waves,
  'acpr.init': Clock3,
  'mf.init': Clock3,
  'plate.free': Move3d,
  'acpr.pressure': Gauge,
  'acpr.hard': Shield,
  'acpr.nacc': ArrowRightToLine,
  'physics.cd': FlaskConical,
  'cd.elyte': FlaskConical,
  'cd.electrode': Plug,
  'cd.ies': Layers,
  'cd.egnd': Earth,
  'cd.encd': ArrowRightToLine,
  'cd.epot': Gauge,
  'cd.es': Gauge,
  'cd.er': FlaskConical,
  'cd.pot': Gauge,
  'cd.ncd': ArrowRightToLine,
  'cd.ins': Shield,
  'physics.pde': SlidersHorizontal,
  'pde.cfeq': SlidersHorizontal,
  'pde.dir': Gauge,
  'pde.flux': ArrowRightToLine,
  'pde.zf': Shield,
  'tds.tp': SlidersHorizontal,
  'tds.reac': FlaskConical,
  'tds.conc': Gauge,
  'tds.flux': ArrowRightToLine,
  'tds.nf': Shield,
  'tds.outflow': ArrowLeftFromLine,
  'physics.solid': Cuboid,
  'solid.lemm': Layers,
  'solid.free': Shield,
  'solid.init': Clock3,
  'spf.fp': Waves,
  'spf.wall': Shield,
  'spf.init': Clock3,
  'spf.gravity': Earth,
  'spf.vf': MoveRight,
  'spf.symmetry': FlipHorizontal,
  'spf.open': ArrowLeftFromLine,
  'spf.inlet': ArrowRightToLine,
  'spf.outlet': ArrowLeftFromLine,
  'solid.disp': Move3d,
  'solid.roller': ArrowRightToLine,
  'solid.symmetry': FlipHorizontal,
  'solid.spring': Scaling,
  'solid.bodyload': MoveRight,
  'solid.gravity': Earth,
  'solid.rotframe': RotateCw,
  'ht.fluid': MoveRight,
  'ht.source': Flame,
  'ht.symmetry': FlipHorizontal,
  'ht.radiation': Orbit,
  'solid.fixed': Anchor,
  'solid.bload': MoveRight,
  'ht.temperature': ThermometerSnowflake,
  'ht.heatflux': Flame,
  'ht.insulation': Shield,
  'ht.init': Clock3,
  'ht.solid': Cuboid,
  'es.ccm': Layers,
  'es.zc': Shield,
  'es.init': Gauge,
  'es.pot': Plug,
  'es.ground': Earth,
  'es.terminal': Plug,
  'es.scd': Cable,
  'es.scharge': Cuboid,
  'ec.ncd': ArrowRightToLine,
  'ec.init': Gauge,
  'ec.pot': Plug,
  'ec.ground': Earth,
  'ec.ins': Shield,
  'ec.cc': Cable,
  'local.size': ScanLine,
  'mesh.ftet': Network,
  'study.time': Clock3,
  'study.stationary': Clock3,
  solver: Settings,
  results: ChartLine,
  chamfer2d: cadIcons.chamfer3d,
  geometry: Boxes,
  'physics.ht': Thermometer,
  'mp.ech': FlaskConical,
  'mp.jh': Cable,
  'mp.ih': Cable,
  global: SquareFunction,
  definitions: SquareFunction,
  multiphysics: Network,
  materials: Layers,
  material: Layers,
  mesh: Grid3X3,
  'mesh.size': SlidersHorizontal,
  study: Play,

  variables: SquareFunction,
  'func.analytic': SquareFunction,
  'func.interp': SquareFunction,
  params: SquareFunction,
  root: FolderOpen,
  component: Folder,
  block: Box,
  cylinder: Cylinder,
  torus: Torus,
  cone: Cone,
  ellipsoid: Orbit,
  rectangle: RectangleHorizontal,
  circle: Circle,
  ellipse: Circle,
  polygon: Triangle,
  paramcurve: Spline,
  copy: Copy,
  move: Move3d,
  rotate: RotateCw,
  mirror: FlipHorizontal,
  scale: Scaling,
  array: Grid3X3,
  partition: ScanLine,
  import: FileInput,
  boxsel: Scan,
  ballsel: Circle,
  cylsel: Cylinder,
  setsel: Layers,
}
export function symbol(kind: string) {
  const key = kind.replace(/^geom\./, '')
  return art[key] || (/fillet|chamfer/.test(key) ? Radius : Square)
}
function family(kind: string) {
  const k = kind.split('.')[1]
  if (/^(difference|intersection|partition|union)$/.test(k)) return 'Boolean operations'
  if (/^(move|copy|mirror|rotate|scale|array)$/.test(k)) return 'Transform'
  if (/^(extrude|revolve|workplane|tosolid)$/.test(k)) return 'Planes & profiles'
  if (/fillet|chamfer/.test(k)) return 'Finish'
  if (/^(import|boxsel|ballsel|cylsel|setsel)$/.test(k)) return 'Import & selection'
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
export function ActionButton({ action: a, iconOnly = false }: { action: Action; iconOnly?: boolean }) {
  return (
    <button
      type="button"
      data-command={a.id}
      aria-label={a.title}
      title={a.title + (a.hint ? ' · ' + a.hint : '')}
      disabled={a.off}
      onClick={a.run}
    >
      <a.Icon aria-hidden="true" />
      {!iconOnly && <span className="command-label">{a.title}</span>}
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
  summary?: string
  viewport?: boolean
  title: string
  x: number
  y: number
  search?: boolean
  context?: string
  group?: string
}
export const projectCommands = (off: boolean, select: (command: string) => void): Action[] =>
  document.documentElement.dataset.manager === 'true'
    ? Object.entries({
        new: 'New project',
        open: 'Open project',
        save: 'Save project',
        saveAs: 'Save as…',
        rename: 'Rename project',
        projects: 'Manage projects',
      }).map(([key, title]) => ({
        id: 'project-' + key,
        title,
        group: 'Project',
        Icon: (
          {
            new: FilePlus,
            open: FolderOpen,
            save: Save,
            saveAs: SaveAll,
            rename: FilePen,
            projects: Folders,
          } as Record<string, typeof Boxes>
        )[key],
        off,
        run: () => select(key),
      }))
    : []

export function MainMenus({
  popup,
  menu,
  title,
  status,
}: {
  popup?: Popup
  menu: (popup?: Popup) => void
  title: string
  status: string
}) {
  const trigger = (group: string) => ({
    'data-main': group,
    'aria-expanded': popup?.group === group,
    'aria-haspopup': 'dialog' as const,
    onClick: (e: React.MouseEvent<HTMLButtonElement>) => {
      if (popup?.group === group) return
      const button = e.currentTarget
      button.focus()
      const r = button.getBoundingClientRect()
      menu({
        group,
        title: group === 'Identity' ? title : group,
        x: r.left,
        y: r.bottom + 5,
        summary:
          group === 'Identity'
            ? status + ' · ' + (document.documentElement.dataset.connection || 'Current workspace')
            : undefined,
      })
    },
    onPointerEnter: (e: React.PointerEvent<HTMLButtonElement>) => {
      if (
        e.pointerType === 'mouse' &&
        popup?.group &&
        popup.group !== group &&
        !e.buttons &&
        group !== 'Identity'
      )
        e.currentTarget.click()
    },
    onKeyDown: (e: React.KeyboardEvent<HTMLButtonElement>) => {
      if (e.key === 'ArrowDown') {
        e.preventDefault()
        e.currentTarget.click()
      }
    },
  })
  return (
    <>
      <button className="file" title="Project actions" {...trigger('Identity')}>
        <b title={title}>{title}</b> <span>{status}</span>
      </button>
      <nav className="mainCommands" aria-label="Main menu">
        {[
          'Project',
          'Edit',
          'Definitions',
          'Geometry',
          'Materials',
          'Physics',
          'Mesh',
          'Study',
          'Results',
          'View',
          'Help',
        ].map((g) => (
          <button key={g} {...trigger(g)}>
            {g}
          </button>
        ))}
      </nav>
    </>
  )
}

export function identityAction(a: Action) {
  return ['properties', 'project-rename', 'project-projects'].includes(a.id)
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
    ref.current?.querySelector<HTMLElement>('input,button:not(:disabled)')?.focus()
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
          if (popup.group && !text && ['ArrowLeft', 'ArrowRight'].includes(e.key)) {
            e.preventDefault()
            const buttons = Array.from(
              document.querySelectorAll<HTMLButtonElement>('.mainCommands [data-main]'),
            )
            const i = buttons.findIndex((b) => b.dataset.main === popup.group)
            buttons[(i + (e.key === 'ArrowRight' ? 1 : -1) + buttons.length) % buttons.length]?.click()
            return
          }
          if (e.key === 'Tab') {
            close()
            return
          }
          if (e.key === 'Escape') {
            e.stopPropagation()
            close()
          }
          if (e.key === 'Enter' || (!popup.search && !split && e.key === ' ')) {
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
        {(popup.summary || popup.search || split) && (
          <header>
            <Search />
            {popup.summary ? (
              <small>{popup.summary}</small>
            ) : (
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
            )}
          </header>
        )}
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

// Group the presentation only. Native feature order and the CAD sequence
// remain unchanged. A filtered tree shows the original paths.
const physicsSections = new Map<string, string>()
for (const [title, kinds] of Object.entries({
  'Constitutive law · domains': 'solid.lemm plate.lemm beam.section shell.section ec.cc es.ccm mf.al',
  'Fluid properties · domains': 'spf.fp',
  'Heat transport · domains': 'ht.solid',
  'Domain equations': 'ht.fluid pde.cfeq acpr.pam tds.tp cd.elyte cd.electrode',
  'Initial conditions': 'solid.init spf.init es.init ec.init ht.init mf.init cd.init pde.init tds.init',
  'Frequency domain': 'acpr.init',
  'Domain sources': 'acpr.src acpr.pulse ht.source es.scharge spf.gravity spf.vf solid.bodyload solid.gravity solid.rotframe plate.load beam.tip beam.line_load shell.pressure cd.source tds.reac mf.ecd mf.coil',
  'Damping': 'solid.damp',
  'Boundary conditions': [
    'solid.free solid.fixed solid.disp solid.roller solid.symmetry solid.spring solid.bload',
    'plate.free plate.clamped plate.simple plate.disp beam.fixed shell.symmetry shell.clamped shell.diaphragm shell.edge_load ht.temperature ht.heatflux ht.insulation ht.symmetry ht.radiation',
    'ec.ins ec.ground ec.pot ec.ncd es.zc es.pot es.ground es.terminal es.scd es.infinity mf.mi mf.pot mf.pmc',
    'spf.wall spf.symmetry spf.open spf.inlet spf.outlet acpr.hard acpr.pressure acpr.soft acpr.nacc acpr.imp acpr.pwr acpr.swr',
    'cd.ins cd.pot cd.ncd cd.sym cd.es cd.epot cd.egnd cd.encd pde.dir pde.flux pde.zf tds.nf tds.conc tds.flux tds.outflow tds.sym tds.esc',
  ].join(' '),
  'Internal interfaces': 'cd.ies',
  'Exterior evaluation': 'acpr.efc',
  'Circuit elements': 'cir.vsource cir.isource cir.resistor',
  'Optical medium': 'optics.medium',
  'Light sources': 'optics.regsrc optics.raysrc optics.surfsrc',
  'Surface properties': 'optics.finish',
  'Detectors': 'optics.detector',
})) for (const kind of kinds.split(' ')) physicsSections.set(kind, title)
const section = (kind: string) => physicsSections.get(kind)

export function ModelTree({
  logical,
  chosen,
  query,
  search,
  nodes,
  focus,
  folded,
  fold,
  choose,
  menu,
  marks,
  command,
  removable,
  locked,
  moveNode,
  states,
  linked,
  visibility,
}: {
  logical: boolean
  chosen: string[]
  query: string
  search: (value: string) => void
  nodes: CadNode[]
  focus: string
  folded: string[]
  fold: (n: CadNode, collapse: boolean) => void
  choose: (id: string, toggle: boolean, range: boolean, visible: string[]) => void
  menu: (id: string, x: number, y: number) => void
  command: (id: string, action: string) => void
  removable: (id: string) => boolean
  moveNode: (node: string, anchor: string, side: 'before' | 'after') => void
  states: Map<string, string>
  visibility: Map<string, boolean>
  linked: Set<string>
  locked: boolean
  marks: Map<string, string>
}) {
  const [drag, start] = useState<CadNode>()
  const [drop, indicate] = useState<{ anchor: string; side: 'before' | 'after'; error: string }>()
  const tree = useRef<HTMLDivElement>(null)
  const filter = query.trim().toLowerCase()
  const match = new Set(
    nodes
      .filter((n) => (n.label + ' ' + n.tag + ' ' + n.kind).toLowerCase().includes(filter))
      .map((n) => n.node),
  )
  for (const n of [...nodes].reverse()) if (n.parent && match.has(n.node)) match.add(n.parent)
  // Empty Materials, Definitions and Mesh are creation contexts. Keep the native Results root.
  const eligible = nodes.filter((n) => !n.kind.startsWith('results.'))
  const visible = eligible.filter((n) => match.has(n.node))
  function destination(n: CadNode, e: React.DragEvent) {
    const b = e.currentTarget.getBoundingClientRect()
    const side = e.clientY < b.top + b.height / 2 ? ('before' as const) : ('after' as const)
    let error = ''
    if (graph && graph.parent.get(n.node) !== n.parent) error = 'Use Build sequence for nested inputs'
    else if (!drag || drag.parent !== n.parent || !n.editable)
      error = 'Choose a feature in the same sequence'
    else if (drag === n) error = 'Choose another position'
    else {
      const original = nodes.filter((f) => f.parent === n.parent)
      const order = original.filter((f) => f !== drag)
      order.splice(order.indexOf(n) + Number(side === 'after'), 0, drag)
      if (order.indexOf(drag) === original.indexOf(drag)) error = 'Already in this position'
      for (const [i, f] of order.entries()) {
        if (f.support && (i !== original.indexOf(f) || original.slice(0, i).some((x, j) => order[j] !== x)))
          error = 'Bound input of ' + f.label
        if (f.uses.some((id) => order.findIndex((x) => x.node === id) > i))
          error = 'Keep inputs before ' + f.label
      }
    }
    return { anchor: n.node, side, error }
  }
  function finish() {
    start(undefined)
    indicate(undefined)
  }
  useEffect(() => {
    if (!filter) tree.current?.querySelector('[data-active=true]')?.scrollIntoView({ block: 'nearest' })
  }, [focus, filter])
  const graph = logical && !filter ? composition(nodes) : null
  const children = (id: string | null) => [
    ...visible.filter((n) => (graph ? graph.parent.get(n.node) : n.parent) === id),
    ...(id && graph ? graph.refs.get(id) || [] : []),
  ]
  function selectRow(id: string, e: React.MouseEvent | React.KeyboardEvent) {
    const visible = Array.from(
      tree.current!.querySelectorAll<HTMLElement>('[data-id]'),
      (item) => item.dataset.id!,
    )
    choose(id, e.ctrlKey || e.metaKey, e.shiftKey, visible)
  }
  function branch(parent: string | null, level: number): React.ReactNode {
    const list = children(parent)
    if (!filter && list.some((n) => section(n.kind))) {
      const order = [...new Set(list.map((n) => section(n.kind)))]
      list.sort((a, b) => order.indexOf(section(a.kind)) - order.indexOf(section(b.kind)))
    }
    return list.map((n, index) => {
      const heading =
        !filter && section(n.kind) && section(n.kind) !== section(list[index - 1]?.kind) && section(n.kind)
      const state = states.get(n.node)
      const id = n.node,
        reference = !!graph && graph.parent.get(id) !== parent,
        movable =
          n.editable && !filter && !reference && (!logical || parent === n.parent) && chosen.length <= 1,
        relation = parent && graph?.roles.get(parent + id),
        selected = chosen.length ? chosen.includes(id) : focus === id,
        has = !reference && children(id).length > 0,
        expanded = !!filter || !folded.includes(id),
        Icon = symbol(n.kind),
        Toggle = expanded ? ChevronDown : ChevronRight
      return (
        <div key={id} role="none">
          {heading && (
            <div className="treeSection" style={{ paddingLeft: level * 14 + 8 }}>
              {heading}
            </div>
          )}
          <div
            className={'modelRow ' + (marks.get(id) || '')}
            style={{ paddingLeft: level * 14, '--indent': level * 10 + 'px' } as React.CSSProperties}
            data-active={selected}
            data-linked={linked.has(id)}
            data-drop={drop?.anchor === id ? (drop.error ? 'invalid' : drop.side) : undefined}
            onDragOver={(e) => {
              if (!drag) return
              e.preventDefault()
              const d = destination(n, e)
              e.dataTransfer.dropEffect = d.error ? 'none' : 'move'
              indicate(d)
            }}
            onDrop={(e) => {
              if (!drag) return
              e.preventDefault()
              const d = destination(n, e)
              if (!d.error && !locked) moveNode(drag.node, id, d.side)
              finish()
            }}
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
              draggable={movable && !locked}
              title={
                n.label +
                ' · ' +
                n.tag +
                (states.get(id) ? ' · ' + states.get(id) : '') +
                (logical && n.editable && parent !== n.parent
                  ? ' · Linked definition · Reorder in Build sequence'
                  : n.editable
                    ? ' · Drag to reorder construction only · Alt ↑ ↓ · F2 rename · Del delete'
                    : '')
              }
              onDragStart={(e) => {
                if (!movable || locked) {
                  e.preventDefault()
                  return
                }
                e.dataTransfer.effectAllowed = 'move'
                e.dataTransfer.setData('application/x-studio-feature', 'move')
                start(n)
              }}
              onDragEnd={finish}
              onDoubleClick={() => command(id, 'edit')}
              data-id={id}
              data-tag={n.tag}
              aria-expanded={has ? expanded : undefined}
              aria-level={level + 1}
              aria-selected={selected}
              aria-pressed={selected}
              onClick={(e) => selectRow(id, e)}
              onKeyDown={(e) => {
                if ((e.ctrlKey || e.metaKey || e.shiftKey) && (e.key === ' ' || e.key === 'Enter')) {
                  e.preventDefault()
                  selectRow(id, e)
                  return
                }
                if (
                  (removable(id) || n.kind === 'component' ||
                    (n.kind === 'mesh.size' && states.has(id)) ||
                    n.kind === 'local.size') &&
                  e.key === 'Delete'
                ) {
                  e.preventDefault()
                  if (!e.repeat) command(id, 'delete')
                  return
                }
                if (n.editable) {
                  const action = e.altKey
                    ? e.key === 'ArrowUp'
                      ? 'earlier'
                      : e.key === 'ArrowDown'
                        ? 'later'
                        : ''
                    : e.key === 'Delete'
                      ? 'delete'
                      : e.key === 'F2'
                        ? 'rename'
                        : e.key === ' '
                          ? 'visibility'
                          : ''
                  if (action) {
                    e.preventDefault()
                    e.stopPropagation()
                    if (!e.repeat) command(id, action)
                    return
                  }
                }
                const b = e.currentTarget,
                  items = [...b.closest('[role=tree]')!.querySelectorAll<HTMLButtonElement>('[data-tag]')]
                const i = items.indexOf(b)
                if (e.shiftKey && !e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
                  e.preventDefault()
                  const next = items[i + (e.key === 'ArrowUp' ? -1 : 1)]
                  if (next) {
                    next.focus()
                    selectRow(next.dataset.id!, e)
                  }
                  return
                }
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
                {n.kind === 'mesh.size'
                  ? states.get(id) === 'Local size'
                    ? 'Local size'
                    : 'Global size'
                  : n.label}
                {n.kind === 'component' ? ' · ' + n.dimension : ''}
                {!n.enabled ? ' (off)' : ''}
              </span>
              {states.get(id) === 'Not built' ? (
                <CircleDashed aria-label="Not built" />
              ) : states.get(id) === 'Building' ? (
                <LoaderCircle aria-label="Building" />
              ) : states.get(id) === 'Outdated' ? (
                <Clock3 aria-label="Outdated" />
              ) : states.get(id) === 'Build failed' ? (
                <AlertTriangle aria-label="Build failed" className="failedIcon" />
              ) : states.get(id) === 'Built' ? (
                <Grid3X3 aria-label="Built" className="builtIcon" />
              ) : state ? (
                <span className="scientificState" aria-label={state} title={state + ' · model state only'}>
                  {state === 'Configured'
                    ? '◆'
                    : state === 'Running'
                      ? '◷'
                      : state === 'Solved'
                        ? '▥'
                        : '◇'}
                </span>
              ) : (
                movable && <GripVertical className="gripIcon" />
              )}
              <small data-operand={relation || marks.get(id) || undefined}>
                {reference ? '↗ ' : ''}
                {marks.get(id) || relation}
              </small>
            </button>
            {visibility.has(id) && (
              <button
                className="treeEye"
                title={(visibility.get(id) ? 'Show ' : 'Hide ') + n.label + ' · Space'}
                onClick={() => command(id, 'visibility')}
              >
                {visibility.get(id) ? <EyeOff /> : <Eye />}
              </button>
            )}
          </div>
          {has && expanded && branch(id, level + 1)}
        </div>
      )
    })
  }
  return (
    <div className="treeShell">
      <label className="treeSearch">
        <Search />
        <input
          type="search"
          value={query}
          aria-label="Find model node"
          placeholder="Find name or tag"
          onChange={(e) => search(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Escape') search('')
          }}
        />
      </label>
      <div
        ref={tree}
        className="cadTree"
        role="tree"
        aria-multiselectable="true"
        aria-label="Model structure"
      >
        {branch(null, 0)}
        {!visible.length && <p>No matching model nodes</p>}
      </div>
      {drag && (
        <div className="dropHint" role="status">
          {drop?.error ||
            'Move ' +
              drag.label +
              ' ' +
              (drop
                ? drop.side + ' ' + nodes.find((n) => n.node === drop.anchor)?.label + ' in build order'
                : 'within the sequence')}
        </div>
      )}
    </div>
  )
}
