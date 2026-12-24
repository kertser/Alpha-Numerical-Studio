import type { CadBuild, CadEntity } from '../../experiments/p2/contracts'
import { clearMask, solid, type Appearance, type Mask } from './visibility.ts'

type Level = 'domain' | 'boundary' | 'object'
type Reference = [Level, number, string, number]
export type Preferences = {
  component: string
  project: string
  topology: string
  unit: string
  isolation?: Level
  references: Reference[]
}

export function frameKey(b: CadBuild) {
  return b.component + (b.local ? '/local/' + b.target : b.final ? '' : '/prefix/' + b.target)
}

// Only accept unique, zero-distance relative signature matches within stable
// ownership, unchanged dimensionality and incidence. A split is not a resize.
function identity(level: Level, e: CadEntity) {
  if (level === 'object') return JSON.stringify(e.owners)
  const sig = e.signature
  return JSON.stringify([
    e.owners,
    sig.length === 14 && sig[7] ? sig.slice(7) : sig,
    sig.slice(3, 6).map((x) => x === 0),
    e.up.length,
    e.down.length,
  ])
}
function index(b: CadBuild, level: Level) {
  const ids = new Map<string, number>()
  for (const e of b.entities[level]) {
    const key = identity(level, e)
    ids.set(key, ids.has(key) ? 0 : e.number)
  }
  return ids
}

export function capture(b: CadBuild, mask: Mask, appearance: Appearance): Preferences {
  const references: Reference[] = []
  for (const level of ['object', 'domain', 'boundary'] as const) {
    const all = b.entities[level],
      unique = index(b, level)
    const off = new Set(mask[level])
    for (const e of all) {
      const id = e.number
      const hide = mask.isolation === level ? !off.has(id) : off.has(id)
      const alpha =
        level === 'domain'
          ? appearance.body[id]
          : level === 'boundary'
            ? appearance.face[id]
            : appearance.object?.[id]
      if (!hide && !alpha) continue
      const key = identity(level, e)
      const ref = unique.get(key) ? key : ''
      if (hide) references.push([level, id, ref, 0])
      if (alpha) references.push([level, id, ref, alpha])
    }
  }
  return {
    component: b.component,
    project: b.project,
    topology: b.topology,
    unit: b.unit,
    isolation: mask.isolation,
    references,
  }
}

export function reapply(b: CadBuild, saved?: Preferences) {
  const mask = clearMask(),
    appearance = solid(),
    unresolved: string[] = []
  const result = { mask, appearance, unresolved }
  if (!saved || b.project !== saved.project || b.component !== saved.component) return result
  const levels: Level[] = ['object', 'boundary', 'domain']
  const same = saved.topology === b.topology && saved.unit === b.unit
  const isolation = saved.isolation
  const lookup = new Map<Level, Map<string, number>>()
  const retained = new Set<number>()
  let lost = false
  if (!Array.isArray(saved.references) || (isolation && !levels.includes(isolation))) return result
  for (const entry of saved.references) {
    if (!Array.isArray(entry)) continue
    const [level, old, key, opacity] = entry
    if (
      !levels.includes(level) ||
      !Number.isSafeInteger(old) ||
      old < 1 ||
      ![0, 20, 40, 60, 80].includes(opacity)
    )
      continue
    if (!lookup.has(level)) lookup.set(level, index(b, level))
    const map = lookup.get(level)!
    const previous = b.entities[level][old - 1]
    const id =
      same && previous && (!key || identity(level, previous) === key)
        ? old
        : (level === 'object' || saved.unit === b.unit) && key && map.get(key)
    if (!id) {
      const purpose = opacity ? 'opacity' : isolation === level ? 'isolation' : 'hidden'
      unresolved.push(
        purpose +
          ' ' +
          level +
          ' #' +
          old +
          ' (' +
          (key && !map.has(key) ? 'unavailable' : 'ambiguous') +
          ')',
      )
      if (!opacity && isolation === level) lost = true
    } else if (opacity) {
      if (level === 'object') (appearance.object ??= {})[id] = opacity
      else appearance[level === 'domain' ? 'body' : 'face'][id] = opacity
    } else if (isolation === level) retained.add(id)
    else mask[level].push(id)
  }
  if (isolation && !lost && retained.size) {
    mask.isolation = isolation
    mask[isolation] = b.entities[isolation].map((e) => e.number).filter((n) => !retained.has(n))
  }
  return result
}
