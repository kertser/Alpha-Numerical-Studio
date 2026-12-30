import type { CadBuild } from '../../experiments/p2/contracts'

export type Mask = {
  isolation?: 'object' | 'domain' | 'boundary'
  object: number[]
  domain: number[]
  boundary: number[]
}
export const clearMask = (): Mask => ({ object: [], domain: [], boundary: [] })
export type Appearance = {
  object?: Record<number, number>
  body: Record<number, number>
  face: Record<number, number>
}
export const solid = (): Appearance => ({ body: {}, face: {} })

// Form Union can give one volume several contributing objects and one face
// several adjacent volumes. Never expand a hidden contributor to a face mask.
export function visibilityOf(build: CadBuild, mask: Mask, appearance: Appearance) {
  const { domain, object, boundary } = build.entities
  const owners = new Map<number, number[]>()
  for (const o of object)
    for (const id of o.down) {
      const list = owners.get(id) || []
      list.push(o.number)
      owners.set(id, list)
    }
  const absent = new Set(mask.domain),
    off = new Set(mask.object)
  const body = { ...appearance.body }
  for (const [id, objects] of owners) {
    const visible = objects.filter((o) => !off.has(o))
    if (!visible.length) absent.add(id)
    else if (!body[id] && appearance.object)
      body[id] = Math.max(...visible.map((o) => appearance.object?.[o] ?? 100))
  }
  const hidden: number[] = [],
    opacity: Record<number, number> = {}
  const removed = new Set(build.dimension === 3 ? mask.boundary : [])
  for (const f of build.dimension === 3 ? boundary : domain) {
    const neighbors = build.dimension === 3 ? f.up : [f.number]
    const visible = neighbors.filter((id) => !absent.has(id))
    if (removed.has(f.number) || (neighbors.length && !visible.length)) hidden.push(f.number)
    else {
      const value =
        appearance.face[f.number] ??
        (visible.length ? Math.max(...visible.map((d) => body[d] || 100)) : 100)
      if (value < 100) opacity[f.number] = value
    }
  }
  return { hidden, absent, opacity, body }
}

export function changeMask(
  build: CadBuild,
  mask: Mask,
  level: 'object' | 'domain' | 'boundary',
  ids: number[],
  action: 'hide' | 'show' | 'isolate',
) {
  const all = build.entities[level].map((e) => e.number)
  const chosen = new Set(ids)
  if (action === 'isolate')
    return { ...clearMask(), isolation: level, [level]: all.filter((i) => !chosen.has(i)) }
  if (action === 'hide') return { ...mask, [level]: [...new Set([...mask[level], ...ids])] }
  // Restore only this visibility layer if it was explicitly masked. Independent
  // domain and face overrides must survive a contributor hide/show round trip.
  if (level === 'object' && ids.every((i) => mask.object.includes(i)))
    return { ...mask, object: mask.object.filter((i) => !chosen.has(i)) }
  if (level === 'boundary') return { ...mask, boundary: mask.boundary.filter((i) => !chosen.has(i)) }
  const volumes = new Set(
    level === 'domain'
      ? ids
      : build.entities.object.filter((o) => chosen.has(o.number)).flatMap((o) => o.down),
  )
  const faces = new Set(
    build.dimension === 3
      ? build.entities.boundary.filter((f) => f.up.some((i) => volumes.has(i))).map((f) => f.number)
      : volumes,
  )
  // Explicitly restoring one domain must not restore the rest of a hidden object.
  const absent = visibilityOf(build, mask, solid()).absent
  const objects = mask.object.filter((i) =>
    level === 'object' ? !chosen.has(i) : !build.entities.object[i - 1].down.some((d) => volumes.has(d)),
  )
  const inherited = visibilityOf(build, { ...clearMask(), object: objects }, solid()).absent
  return {
    object: objects,
    domain: [...absent].filter((i) => !volumes.has(i) && !inherited.has(i)),
    boundary: mask.boundary.filter((i) => !faces.has(i)),
  }
}

// Project native incidence onto the displayed material envelope. A smooth pair
// only suppresses a line when those exact two patches remain exposed.
export function projection(build: CadBuild, mask: Mask, appearance: Appearance, inspect: boolean) {
  const result = visibilityOf(build, mask, appearance)
  const volume = build.dimension === 3
  const excluded = new Set(result.hidden)
  if (volume && !inspect) {
    for (const face of build.entities.boundary) {
      if (face.up.filter((d) => !result.absent.has(d)).length > 1) {
        excluded.add(face.number)
        delete result.opacity[face.number]
      }
    }
  }
  const curves = new Set<number>(volume ? [] : mask.boundary)
  for (const edge of build.entities[volume ? 'edge' : 'boundary']) {
    const faces = edge.up.filter((id) => !excluded.has(id))
    if (edge.up.length && !faces.length) curves.add(edge.number)
    if (
      volume &&
      !inspect &&
      build.smooth?.[edge.number]?.some(
        (pair) => pair.length === faces.length && pair.every((id) => faces.includes(id)),
      )
    )
      curves.add(edge.number)
  }
  const invisiblePoints = build.entities.point
    .filter((p) => p.up.length && p.up.every((e) => curves.has(e)))
    .map((p) => p.number)
  return { ...result, hidden: [...excluded], invisibleCurves: [...curves], invisiblePoints }
}

// Use only resolved external faces on the reviewed topology. In a pure
// radiation-domain benchmark, hiding the sphere would hide the entire model.
export function radiationFaces(build: CadBuild, rows: {
  kind: string
  review?: unknown
  selection?: { level: string; entities: number[] }
}[]) {
  if (!build.final || build.dimension !== 3) return []
  const ids = new Set<number>()
  for (const row of rows) {
    if (row.kind !== 'acpr.swr') continue
    if (row.review || row.selection?.level !== 'boundary') return []
    for (const id of row.selection.entities) ids.add(id)
  }
  const exterior = build.entities.boundary.filter(face => face.up.length === 1)
  const radiation = exterior.filter(face => ids.has(face.number))
  return radiation.length === ids.size && radiation.length < exterior.length
    ? radiation.map(face => face.number) : []
}
