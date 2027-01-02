import { displayLiteral } from './numbers.ts'

type Vector = number[]
const norm = (v: Vector) => Math.hypot(...v)
const dot = (u: Vector, v: Vector) => u.reduce((a,x,i) => a+x*v[i],0)
const cross = (u: Vector, v: Vector) => u.map((_,i) => u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3])
const unit = (v: Vector) => v.map(x => x/norm(v))
const lengths = new Map([['m',1], ['cm',.01], ['mm',.001], ['um',1e-6], ['µm',1e-6], ['nm',1e-9]])

export function emitter(draft: Record<string, string>, units: Record<string, string>, directional: boolean,
  saved?: { fields: Record<string, string>; evaluated?: Record<string, unknown> }) {
  function vector(key: string) {
    return ['x','y','z'].map(axis => {
      const id = key + '_' + axis
      const text = draft[id] ?? ''
      const cached = saved?.evaluated?.[id] as { si?: number } | undefined
      if (saved?.fields[id] === text && !units[id] && typeof cached?.si === 'number') return cached.si
      const direction = key === 'direction'
      const value = displayLiteral(text, units[id] || (direction ? '1' : 'm'), direction ? ['1'] : [...lengths.keys()])
      if (!value) return NaN
      return Number(value.expression)*(direction ? 1 : lengths.get(value.source_unit) ?? NaN)
    })
  }
  const origin = vector('position')
  const all = ['edge_u','edge_v','edge_w'].map(vector)
  const axis = directional ? vector('direction') : undefined
  if (![origin,...all,axis ?? []].flat().every(Number.isFinite)) return
  const edges = all.filter(edge => norm(edge) > 0)
  const [u,v,w] = edges
  const area = v && cross(u,v)
  const volume = w && Math.abs(dot(area,w))
  const dependent = !!v && (w ? Math.abs(dot(cross(unit(u),unit(v)),unit(w))) :
    norm(cross(unit(u),unit(v)))) < 1e-10
  const centre = origin.map((x,i) => edges.reduce((a,b) => a+b[i]/2,x))
  const corners = [origin]
  for (const edge of edges) corners.push(...corners.map(p => p.map((x,i) => x+edge[i])))
  const measure = w ? volume : v ? norm(area) : u ? norm(u) : 0
  if (![measure,...centre,...corners.flat()].every(Number.isFinite)) return
  return { origin, edges, centre, corners, dependent, measure, axis: axis && norm(axis) ? unit(axis) : undefined }
}

export function regionView(region: NonNullable<ReturnType<typeof emitter>>, plane: string) {
  const { corners, centre, axis } = region
  const normal = plane === 'XY' ? [0,0,1] : plane === 'YZ' ? [1,0,0] : plane === 'XZ' ? [0,-1,0] : unit([1,-2,1.5])
  const right = plane === 'XY' ? [1,0,0] : unit(cross([0,0,1],normal))
  const up = cross(normal,right)
  const project = (p: Vector) => [dot(p,right),-dot(p,up)]
  const radius = Math.max(...corners.map(p => norm(p.map((x,i) => x-centre[i])))) || 1
  const points = corners.map(p => project(p.map((x,i) => (x-centre[i])/radius)))
  const end = axis && project(axis).map(v => v*1.35)
  const all = [...points, end ?? [0,0]]
  const scale = 1 / Math.max(.01,...all.map(([x,y]) => Math.max(Math.abs(x)/109,Math.abs(y)/55)))
  const screen = ([x,y]: Vector) => [132 + x*scale, 68 + y*scale]
  return { points: points.map(screen), tip: end && norm(end) > 1e-8 ? screen(end) : undefined,
    direction: axis ? dot(normal,axis) : undefined }
}
