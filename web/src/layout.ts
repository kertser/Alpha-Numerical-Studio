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
type Float = Rect & { panel: Panel }
export type Layout = { root: Node; floats: Float[]; hidden: Panel[]; max?: Panel }
export type Book = { version: 1; current: string; layouts: Record<string, Layout> }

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
        used.push(f.panel)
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
export function show(l: Layout, p: Panel) {
  l.hidden = l.hidden.filter((x) => x !== p)
  delete l.max
  const g = group(l.root, p)
  if (g) g.active = p
}
export function move(l: Layout, p: Panel, dest: Panel | null, edge = 'tab') {
  if (dest === p || (dest && !group(l.root, dest))) return
  const next = remove(l.root, p)
  if (!next) {
    l.root = tabs(p)
    return
  }
  l.root = next
  l.floats = l.floats.filter((f) => f.panel !== p)
  show(l, p)
  if (!dest) {
    const offset = l.floats.length * 25
    l.floats.push({ panel: p, top: 32 + offset, left: 74 + offset, width: 460, height: 400 })
    return
  }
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
  const visible = (p: Panel) => !l.hidden.includes(p)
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
  const full = l.max || compact
  if (full) {
    slots.push({ rect: r, active: full, tabs: compact ? panels : [full], floating: false })
  } else {
    place(l.root, r, '')
    for (const f of l.floats)
      if (visible(f.panel))
        slots.push({ rect: clamp(f, r), active: f.panel, tabs: [f.panel], floating: true })
  }
  return { slots, splits }
}
export function resize(l: Layout, path: string, ratio: number) {
  let n = l.root
  for (const k of path) if (!('tabs' in n)) n = k === 'a' ? n.first : n.second
  if (!('tabs' in n)) n.ratio = Math.min(0.9, Math.max(0.1, ratio))
}
