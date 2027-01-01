import { useId, useRef, useEffect, useState } from 'react'
import { X } from 'lucide-react'
import { EngineeringDialog, EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import { describe } from './ScientificChart'
import './mesh-face-inspector.css'

export type FacePoint = [number, number, number]
type Point = FacePoint
export type FaceGeometry = {
  planar: boolean
  face_m: Point[]
  centre_m: Point
  unit_normal: Point
  cells: { cell: number; centre_m: Point; vertices_m: Point[] }[]
  intersection_m: Point | null
  offset_m: number | null
  reference_m: number | null
}
export type FaceView = 'iso' | 'xy' | 'xz' | 'yz'
type View = FaceView
const orthographic: Record<Exclude<View, 'iso'>, [number, number]> = { xy: [0, 1], xz: [0, 2], yz: [1, 2] }
const tetrahedron = [[0,1],[0,2],[0,3],[1,2],[1,3],[2,3]] as const
const hexahedron = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]] as const
const planarOutline = [[0,1],[1,2],[2,3],[3,0]] as const
const width = 640, height = 320

export function projectFacePoint(point: Point, view: View): Point {
  const [x, y, z] = point
  if (view === 'iso') return [(x+y)/Math.SQRT2, (x-y+2*z)/Math.sqrt(6), (x-y-z)/Math.sqrt(3)]
  const [a,b] = orthographic[view]
  return [point[a], point[b], point[3-a-b] * (view === 'xz' ? -1 : 1)]
}

export function FaceProjection({ view, choose }: { view: View; choose: (view: View) => void }) {
  return <EngineeringField label="Projection">
    <select value={view} onChange={event => choose(event.target.value as View)}>
      <option value="iso">Isometric</option><option value="xy">XY</option>
      <option value="xz">XZ</option><option value="yz">YZ</option>
    </select>
  </EngineeringField>
}

function drawing(geometry: FaceGeometry, view: View) {
  const vertices = geometry.cells.flatMap(cell => cell.vertices_m)
  const diagonal = Math.hypot(...vertices[0].slice(0, geometry.planar ? 2 : 3).map((_, axis) => {
    const positions = vertices.map(point => point[axis])
    return Math.max(...positions) - Math.min(...positions)
  }))
  const tip = geometry.centre_m.map((value, axis) => value + .23 * diagonal * geometry.unit_normal[axis]) as Point
  const project = (point: Point) => projectFacePoint(point, view)
  const outline = [...vertices, tip, ...(geometry.intersection_m ? [geometry.intersection_m] : [])].map(project)
  const xs = outline.map(p => p[0]), ys = outline.map(p => p[1])
  const lowX = Math.min(...xs), lowY = Math.min(...ys), highX = Math.max(...xs), highY = Math.max(...ys)
  const extent = Math.max(highX - lowX, highY - lowY)
  const scale = Math.min((width - 100) / (highX - lowX), (height - 90) / (highY - lowY))
  function draw(point: Point) {
    const [x,y] = project(point)
    return [(x - (lowX + highX) / 2) * scale + width / 2, height / 2 - (y - (lowY + highY) / 2) * scale]
  }
  const bar = Math.min(110 / scale, extent * .25)
  const base = 10 ** Math.floor(Math.log10(bar))
  const step = base * Math.max(1, Math.floor(bar / base))
  const [label, factor] = chartScale('m', step)
  return { draw, tip, length: step * scale, label: describe(step * factor) + ' ' + label }
}

export function MeshFaceInspector({ geometry, name, value, unit, run, revision, face, close }: {
  geometry: FaceGeometry
  name: string
  value: string
  unit: string
  run: string
  revision: number
  face?: number
  close: () => void
}) {
  const id = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const [view, choose] = useState<View>(geometry.planar ? 'xy' : 'iso')
  useEffect(() => { dialog.current?.showModal() }, [])
  function dismiss() {
    dialog.current?.close()
    close()
  }
  const { draw, tip, length, label } = drawing(geometry, view)
  function line(a: Point, b: Point) {
    const [x1,y1] = draw(a), [x2,y2] = draw(b)
    return { x1, y1, x2, y2 }
  }
  const origin = geometry.cells[0].centre_m
  const target = geometry.cells[1]?.centre_m ?? geometry.centre_m
  const point = (coords: Point, className: string) => {
    const [cx,cy] = draw(coords)
    return <circle className={className} cx={cx} cy={cy} r="3.8" />
  }
  const vectors = [
    ['face-normal', 'Face normal'],
    ['face-centres', geometry.cells.length === 2 ? 'Cell centreline' : 'Cell to face centre'],
    ...(geometry.intersection_m && geometry.offset_m ? [['face-offset', 'Skew offset']] : []),
  ]
  return <EngineeringDialog ref={dialog} aria-labelledby={id} className="mesh-face-inspector"
    onCancel={event => { event.preventDefault(); dismiss() }}>
    <header className="property-header">
      <h2 id={id}>{face === undefined ? 'Worst face' : 'Recovered face ' + (face+1)} · {name}</h2>
      <button type="button" aria-label="Close face inspector" onClick={dismiss}><X /></button>
    </header>
    <div className="engineering-form">
      <PropertyFacts rows={[
        [name, value + unit],
        ['Adjacent cells', geometry.cells.map(cell => cell.cell).join(' · ')],
        ['Face centre (m)', geometry.centre_m.slice(0, geometry.planar ? 2 : 3).map(describe).join(', ')],
        ['Source', 'Mesh r' + revision + ' · ' + run.slice(0, 8)],
        ...(geometry.offset_m != null && geometry.reference_m != null
          ? [['Skew offset / reference (m)', describe(geometry.offset_m) + ' / ' + describe(geometry.reference_m)] as [string, string]] : []),
      ]} />
      {!geometry.planar && <FaceProjection view={view} choose={choose} />}
      <figure className="face-diagram">
        <svg viewBox={`0 0 ${width} ${height}`} role="img"
          aria-label={`Projected ${name.toLowerCase()} face, normal and adjacent cells ${geometry.cells.map(cell => cell.cell).join(' and ')}`}>
          <defs>
            <marker id={id + '-arrow'} markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0 0 L8 4 L0 8 Z" className="face-arrow" />
            </marker>
          </defs>
          {geometry.cells.map(cell => <g key={cell.cell} className="face-neighbourhood">
            {(geometry.planar ? planarOutline : cell.vertices_m.length === 8 ? hexahedron : tetrahedron).map(([i,j]) =>
              <line key={`${i}-${j}`} {...line(cell.vertices_m[i], cell.vertices_m[j])} />)}
          </g>)}
          <polygon className="observed-face" points={geometry.face_m.map(p => draw(p).join(',')).join(' ')} />
          <line className="face-centres" {...line(origin,target)} />
          {geometry.intersection_m && !!geometry.offset_m && <>
            <line className="face-offset" {...line(geometry.intersection_m, geometry.centre_m)} />
            {point(geometry.intersection_m, 'face-offset-point')}
          </>}
          <line className="face-normal" markerEnd={`url(#${id}-arrow)`} {...line(geometry.centre_m,tip)} />
          {geometry.cells.map(cell => <g key={cell.cell}>{point(cell.centre_m, 'face-cell-centre')}</g>)}
          {point(geometry.centre_m, 'face-centre-point')}
          <path className="face-scale" d={`M26 279 V273 H${26+length} V279`} />
          <text x="26" y="298">{label}</text>
        </svg>
        <figcaption>
          {vectors.map(([className, legend]) => <span key={className} className={className}>{legend}</span>)}
        </figcaption>
      </figure>
    </div>
  </EngineeringDialog>
}
