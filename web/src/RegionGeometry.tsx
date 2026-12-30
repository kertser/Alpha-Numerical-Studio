import type { Frame } from './scene'
import { projectPoints } from './selection'
export type Emission = NonNullable<ReturnType<typeof emitter>>
import { useEffect, useId, useMemo, useState } from 'react'
import { emitter, regionView } from './emitter'
import { describe } from './ScientificChart'
import './region-geometry.css'

export function RegionGeometry({ inputs, units, law, saved, preview }: {
  preview?: (value?: Emission) => void
  inputs: Record<string,string>; units: Record<string,string>; law?: string
  saved?: Parameters<typeof emitter>[3]
}) {
  const [plane, orient] = useState('Iso')
  const marker = useId()
  const source = useMemo(() => emitter(inputs, units, law !== 'isotropic', saved), [inputs, units, law, saved])
  useEffect(() => {
    preview?.(source)
    return () => preview?.()
  }, [preview,source])
  if (!source) return <small>Use numeric coordinates for a live preview. Parameter expressions are resolved on Apply.</small>
  const { points, tip, direction } = regionView(source, plane)
  const count = source.edges.length
  const title = ['Point','Line','Area','Volume'][count]
  return <div className="region-geometry">
    <div className="engineering-actions">
      <strong>{title} source</strong>
      {['Iso','XY','XZ','YZ'].map(view =>
        <button key={view} type="button" aria-pressed={plane === view} onClick={() => orient(view)}>{view}</button>)}
    </div>
    <svg viewBox="0 0 264 136" role="img" aria-label={title + ' emitter · ' + plane}>
      <defs><marker id={marker} orient="auto" markerWidth="6" markerHeight="6" refX="5" refY="3">
        <path d="M0,0 L6,3 L0,6 Z" fill="#ab5006" />
      </marker></defs>
      {count === 2 && <polygon points={[0,1,3,2].map(i => points[i].join(',')).join(' ')} fill="var(--tint)" />}
      {points.map(([x,y],i) => source.edges.map((_,j) => {
        const other = i | (1 << j)
        return i === other ? null : <line key={i+'-'+j} x1={x} y1={y} x2={points[other][0]} y2={points[other][1]}
          stroke="var(--teal)" strokeWidth={i ? 1.4 : 2.4} />
      }))}
      <circle cx={points[0][0]} cy={points[0][1]} r={4} fill="var(--heading)" />
      {tip && <line x1={132} y1={68} x2={tip[0]} y2={tip[1]} stroke="#ab5006" strokeWidth="2.5"
        markerEnd={'url(#'+marker+')'} />}
      {!tip && direction !== undefined && <text x="144" y="70" fill="#ab5006">{direction > 0 ? '⊙' : '⊗'}</text>}
    </svg>
    <small>Dot · origin{source.axis && (law === 'Lambertian' ? '  /  Orange · emission axis' : '  /  Orange · ray direction')}</small>
    {source.dependent ? <p className="warning">The edges are nearly dependent. Sampling can collapse onto a line or plane.</p> :
      count > 0 && <b>{title} · {describe(source.measure)} {['','m','m²','m³'][count]}</b>}
    {law !== 'isotropic' && !source.axis && <p role="alert">Enter a nonzero direction vector.</p>}
    <small>Centre (m) · {source.centre.map(x => describe(x)).join(', ')}</small>
  </div>
}

export function EmitterOverlay({ source, frame }: {source: Emission; frame: Frame}) {
  const marker = useId()
  const [width,height] = frame.pixels
  const { corners, edges, centre, axis } = source
  const length = .26*frame.camera.scale
  const xyz = [...corners, centre, ...(axis ? [axis.map((v,i) => centre[i]+v*length)] : [])]
  let uv: Float64Array
  try {
    uv = projectPoints(new Float64Array(xyz.flat()), frame.camera, width/height)
  } catch {
    return null
  }
  if (!uv.every(v => Number.isFinite(v) && Math.abs(v)<1e5)) return null
  const x = (i: number) => width*uv[2*i]
  const y = (i: number) => height*uv[2*i+1]
  const centreIndex = corners.length
  const lines = corners.flatMap((_,i) => edges.map((_,j) => {
    const k = i | (1<<j)
    return k === i ? '' : 'M' + x(i) + ',' + y(i) + 'L' + x(k) + ',' + y(k)
  })).join('')
  return <svg className="emitter-overlay" role="img" aria-label="Emitter through geometry"
      viewBox={'0 0 ' + width + ' ' + height} preserveAspectRatio="none">
    <defs><marker id={marker} orient="auto" markerWidth="6" markerHeight="6" refX="5" refY="3">
      <path d="M0,0 L6,3 L0,6 Z" fill="#c54d00" stroke="#fff" strokeWidth=".4" />
    </marker></defs>
    {edges.length === 2 && <polygon points={[0,1,3,2].map(i => x(i)+','+y(i)).join(' ')} fill="#32d8c4" opacity=".55" />}
    {lines && <>
      <path d={lines} stroke="white" strokeWidth={4} fill="none" vectorEffect="non-scaling-stroke" />
      <path d={lines} stroke="#006963" strokeWidth={2} fill="none" vectorEffect="non-scaling-stroke" />
    </>}
    <circle cx={x(0)} cy={y(0)} r={5} fill="#006963" stroke="white" strokeWidth={2} />
    {axis && Math.hypot(x(centreIndex)-x(centreIndex+1), y(centreIndex)-y(centreIndex+1)) > 4 &&
      <line x1={x(centreIndex)} y1={y(centreIndex)} x2={x(centreIndex+1)} y2={y(centreIndex+1)}
        markerEnd={'url(#'+marker+')'} stroke="#c54d00" strokeWidth={3} vectorEffect="non-scaling-stroke" />}
  </svg>
}
