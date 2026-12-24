import type { CadBuild } from '../../experiments/p2/contracts'

export type Mask = { object: number[]; domain: number[]; boundary: number[] }
export const clearMask = (): Mask => ({ object: [], domain: [], boundary: [] })
export type Appearance = { body: Record<number, number>; face: Record<number, number> }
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
  for (const [id, objects] of owners) if (objects.every((o) => off.has(o))) absent.add(id)
  const hidden: number[] = [],
    opacity: Record<number, number> = {}
  const removed = new Set(mask.boundary)
  for (const f of build.dimension === 3 ? boundary : domain) {
    const neighbors = build.dimension === 3 ? f.up : [f.number]
    const visible = neighbors.filter((id) => !absent.has(id))
    if (removed.has(f.number) || (neighbors.length && !visible.length)) hidden.push(f.number)
    else {
      const value =
        appearance.face[f.number] ??
        (visible.length ? Math.max(...visible.map((d) => appearance.body[d] || 100)) : 100)
      if (value < 100) opacity[f.number] = value
    }
  }
  return { hidden, absent, opacity }
}

export function changeMask(
  build: CadBuild,
  mask: Mask,
  level: keyof Mask,
  ids: number[],
  action: 'hide' | 'show' | 'isolate',
) {
  const all = build.entities[level].map((e) => e.number)
  const chosen = new Set(ids)
  if (action === 'isolate') return { ...clearMask(), [level]: all.filter((i) => !chosen.has(i)) }
  if (action === 'hide') return { ...mask, [level]: [...new Set([...mask[level], ...ids])] }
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
