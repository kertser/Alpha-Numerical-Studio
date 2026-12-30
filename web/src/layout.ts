import type { Display } from './numbers'
export const labels = {
  tree: 'Model Builder',
  view: '3D View',
  inspect: 'Properties',
  jobs: 'Studies',
  data: 'Results',
  history: 'Revisions',
  messages: 'Diagnostics',
  help: 'Reference',
}
export type Panel = keyof typeof labels
export const panels = Object.keys(labels) as Panel[]
export type Rect = { left: number; top: number; width: number; height: number }
type Tabs = { tabs: Panel[]; active: Panel }
type Split = { axis: 'width' | 'height'; ratio: number; first: Node; second: Node }
type Node = Tabs | Split
type Float = Rect & { panel: Panel; home?: true }
export type Layout = { root: Node; floats: Float[]; hidden: Panel[]; max?: Panel }
export type Book = { display?: Display; version: 1; current: string; layouts: Record<string, Layout> }

const tabs = (active: Panel, ...others: Panel[]): Tabs => ({ active, tabs: [active, ...others] })
export function initial(): Layout {
  return {
    root: {
      axis: 'width',
      ratio: 0.205,
      first: tabs('tree'),
      second: {
        axis: 'width',
        ratio: 0.685,
        first: {
          axis: 'height',
          ratio: 0.72,
          first: tabs('view'),
          second: tabs('jobs', 'data', 'messages'),
        },
        second: tabs('inspect', 'history', 'help'),
      },
    },
    floats: [],
    hidden: [],
  }
}
export function restore(raw: string | null): Book {
  const fallback: Book = { version: 1, current: 'Engineering', layouts: { Engineering: initial() } }
  if (!raw) return fallback
  try {
    const book: Book = JSON.parse(raw)
    if (
      book.version !== 1 ||
      !Object.hasOwn(book.layouts, book.current) ||
      Object.keys(book.layouts).length > 12
    )
      return fallback
    for (const [name, l] of Object.entries(book.layouts)) {
      if (!validName(name)) return fallback
      const used: Panel[] = []
      function check(n: Node, depth = 0): boolean {
        if (!n || depth > panels.length) return false
        if ('tabs' in n) {
          if (!Array.isArray(n.tabs) || !n.tabs.includes(n.active)) return false
          used.push(...n.tabs)
          return true
        }
        return (
          (n.axis === 'width' || n.axis === 'height') &&
          Number.isFinite(n.ratio) &&
          n.ratio >= 0.1 &&
          n.ratio <= 0.9 &&
          check(n.first, depth + 1) &&
          check(n.second, depth + 1)
        )
      }
      if (
        !check(l.root) ||
        !Array.isArray(l.floats) ||
        !Array.isArray(l.hidden) ||
        l.hidden.some((p) => !panels.includes(p)) ||
        (l.max && !panels.includes(l.max))
      )
        return fallback
      for (const f of l.floats) {
        if (![f.width, f.height, f.top, f.left].every(Number.isFinite)) return fallback
        if (l.floats.filter((x) => x.panel === f.panel).length !== 1) return fallback
        if (f.home === true) {
          if (!group(l.root, f.panel)) return fallback
        } else used.push(f.panel)
      }
      if (used.length !== panels.length || panels.some((p) => !used.includes(p))) return fallback
    }
    return book
  } catch {
    return fallback
  }
}
export const validName = (s: string) =>
  /^[A-Za-z0-9][A-Za-z0-9 _-]{0,29}$/.test(s) && !Object.hasOwn(Object.prototype, s)
export function group(n: Node, p: Panel): Tabs | undefined {
  return 'tabs' in n ? (n.tabs.includes(p) ? n : undefined) : group(n.first, p) || group(n.second, p)
}
function remove(n: Node, p: Panel): Node | null {
  if ('tabs' in n) {
    n.tabs = n.tabs.filter((x) => x !== p)
    if (n.active === p) n.active = n.tabs[0]
    return n.tabs.length ? n : null
  }
  const first = remove(n.first, p),
    second = remove(n.second, p)
  return first && second ? { ...n, first, second } : first || second
}
// The last focused pane can be behind a sibling tab, e.g. after loading
// a workspace. Resizing must keep the currently exposed tab of that group.
export function compactPane(l: Layout, last: Panel): Panel {
  if (l.max) return l.max
  const floating = (p: Panel) => l.floats.some(f => f.panel === p)
  if (floating(last) && !l.hidden.includes(last)) return last
  const tabs = group(l.root, last)
  const open = (p: Panel) => !l.hidden.includes(p) && !floating(p)
  if (tabs && open(tabs.active)) return tabs.active
  return tabs?.tabs.find(open) ?? panels.find(p => !l.hidden.includes(p)) ?? 'view'
}

export function show(l: Layout, p: Panel) {
  l.hidden = l.hidden.filter((x) => x !== p)
  delete l.max
  const g = group(l.root, p)
  if (g && !l.floats.some((f) => f.panel === p)) g.active = p
}
export function move(l: Layout, p: Panel, dest: Panel | null, edge = 'tab') {
  if (dest === p || (dest && !group(l.root, dest))) return
  if (!dest) {
    if (l.floats.some((f) => f.panel === p)) return
    const offset = l.floats.length * 25
    l.floats.push({
      panel: p,
      home: true,
      top: 32 + offset,
      left: 74 + offset,
      width: p === 'view' ? 680 : 460,
      height: p === 'view' ? 460 : 400,
    })
    show(l, p)
    return
  }
  if (l.floats.some((f) => f.panel === dest)) return
  l.root = remove(l.root, p)!
  l.floats = l.floats.filter((f) => f.panel !== p)
  show(l, p)
  function insert(n: Node): Node {
    if ('tabs' in n) {
      if (!n.tabs.includes(dest!)) return n
      if (edge === 'tab') return tabs(p, ...n.tabs)
      return { axis: edge === 'right' ? 'width' : 'height', ratio: 0.55, first: n, second: tabs(p) }
    }
    return { ...n, first: insert(n.first), second: insert(n.second) }
  }
  l.root = insert(l.root)
}
export function clamp(f: Rect, r: Rect) {
  const width = Math.min(Math.max(230, f.width), r.width),
    height = Math.min(Math.max(135, f.height), r.height)
  return {
    width,
    height,
    left: Math.max(0, Math.min(f.left, r.width - width)),
    top: Math.max(0, Math.min(f.top, r.height - height)),
  }
}
export function arrange(l: Layout, r: Rect, compact?: Panel) {
  const slots: { rect: Rect; active: Panel; tabs: Panel[]; floating: boolean }[] = []
  const splits: { rect: Rect; path: string; length: number; axis: Split['axis']; ratio: number }[] = []
  const visible = (p: Panel) => !l.hidden.includes(p) && !l.floats.some((f) => f.panel === p)
  const has = (n: Node): boolean => ('tabs' in n ? n.tabs.some(visible) : has(n.first) || has(n.second))
  function place(n: Node, rect: Rect, path: string) {
    if ('tabs' in n) {
      const open = n.tabs.filter(visible)
      if (open.length)
        slots.push({ rect, active: visible(n.active) ? n.active : open[0], tabs: open, floating: false })
      return
    }
    if (!has(n.first) || !has(n.second))
      return place(has(n.first) ? n.first : n.second, rect, path + (has(n.first) ? 'a' : 'b'))
    const { axis, ratio } = n,
      pos = axis === 'width' ? 'left' : 'top',
      length = rect[axis] - 6
    const min = Math.min(length / 2, axis === 'width' ? 195 : 110)
    const size = Math.max(min, Math.min(length - min, Math.round(length * ratio)))
    splits.push({ rect: { ...rect, [pos]: rect[pos] + size, [axis]: 6 }, path, length, axis, ratio })
    place(n.first, { ...rect, [axis]: size }, path + 'a')
    place(n.second, { ...rect, [pos]: rect[pos] + size + 6, [axis]: length - size }, path + 'b')
  }
  const full = compact || l.max
  if (full) {
    slots.push({ rect: r, active: full, tabs: compact ? panels : [full], floating: false })
  } else {
    place(l.root, r, '')
    for (const f of l.floats)
      if (!l.hidden.includes(f.panel))
        slots.push({ rect: clamp(f, r), active: f.panel, tabs: [f.panel], floating: true })
  }
  return { slots, splits }
}
export function resize(l: Layout, path: string, ratio: number) {
  let n = l.root
  for (const k of path) if (!('tabs' in n)) n = k === 'a' ? n.first : n.second
  if (!('tabs' in n)) n.ratio = Math.min(0.9, Math.max(0.1, ratio))
}

// A floating panel keeps its tab in the split tree. Older arrangements lack
// this slot, so they still offer explicit docking targets.
export function redock(l: Layout, p: Panel) {
  if (!group(l.root, p)) return
  l.floats = l.floats.filter((f) => f.panel !== p)
  show(l, p)
}

export type Journal = { book: Book; past: Book[]; future: Book[]; gesture?: symbol }
export function editLayout(state: Journal, book: Book, gesture?: symbol | false): Journal {
  if (JSON.stringify(state.book) === JSON.stringify(book)) return state
  if (gesture === false) return { ...state, book }
  const same = gesture && gesture === state.gesture
  return { book, past: same ? state.past : [...state.past.slice(-29), state.book], future: [], gesture }
}
export function travel(state: Journal, redo = false): Journal {
  const { past, future, book } = state
  const next = (redo ? future : past).at(-1)
  if (!next) return state
  return redo
    ? { book: next, past: [...past, book], future: future.slice(0, -1) }
    : { book: next, past: past.slice(0, -1), future: [...future, book] }
}

// A chart needs more height than the job log in the default lower tab group.
// Derive a display layout so leaving analysis restores the original split.
export function analysisLayout(layout: Layout): Layout {
  if (layout.hidden.includes('data') || layout.floats.some(f => f.panel === 'data')) return layout
  function expand(node: Node): Node {
    if ('tabs' in node) return node
    if (node.axis === 'height' && node.ratio === 0.72 &&
        'tabs' in node.first && node.first.active === 'view' &&
        'tabs' in node.second && node.second.active === 'data') return { ...node, ratio: .60 }
    const first = expand(node.first), second = expand(node.second)
    return first === node.first && second === node.second ? node : { ...node, first, second }
  }
  const root = expand(layout.root)
  return root === layout.root ? layout : { ...layout, root }
}
