import { useEffect, useMemo, useRef, useState } from 'react'
import { initialPose, projectFaces, type FaceMesh, type Pose } from './faceMap'

import { rgba, transfer } from './colors'
import { describe } from './ScientificChart'

const palette = rgba(transfer('Viridis', undefined, 0, 1).stops)
const width = 720, height = 304

export function FacePicker({ mesh, selected, focus, highlight, toggle, density, initial, orientTo, remember }: {
  initial?: Pose
  orientTo?: Pose
  remember?: (pose: Pose) => void
  density?: { values: number[]; unit: string; label: string }
  mesh: FaceMesh
  selected: number[]
  focus?: number
  highlight: (id?: number) => void
  toggle: (id: number) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [pose, setPose] = useState(initial || initialPose)
  useEffect(() => { if (orientTo) setPose(orientTo) }, [orientTo])
  function orient(next: Pose) {
    setPose(next)
    remember?.(next)
  }
  const drag = useRef<{ x: number; y: number; pose: Pose; moved: boolean } | null>(null)
  const { ids, shade } = useMemo(() => projectFaces(mesh, pose, width, height), [mesh, pose])
  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    if (!context) return
    const image = context.createImageData(width, height)
    const marked = new Set(selected)
    const limit = density ? Math.max(...density.values) : 0
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i]
      if (!id) continue
      const edge = id !== ids[i-1] || id !== ids[i+1] || id !== ids[i-width] || id !== ids[i+width]
      const l = edge ? 0 : 40 + shade[i]
      const p = i*4
      if (density) {
        const k = 4 * Math.round(1023 * (limit ? density.values[id-1] / limit : 0))
        const activeEdge = id === focus && edge
        image.data[p] = activeEdge ? 255 : palette[k]
        image.data[p+1] = activeEdge ? 255 : palette[k+1]
        image.data[p+2] = activeEdge ? 255 : palette[k+2]
      } else if (id === focus) {
        image.data[p] = 138+l
        image.data[p+1] = 56+l
        image.data[p+2] = 12
      } else if (marked.has(id)) {
        image.data[p+1] = 61+l
        image.data[p+2] = 57+l
      } else {
        image.data[p] = 50+l
        image.data[p+1] = 78+l
        image.data[p+2] = 100+l
      }
      image.data[p+3] = 255
    }
    context.putImageData(image, 0, 0)
    if (density) {
      context.fillStyle = '#fff'
      context.fillRect(0, height, width, 40)
      context.font = '15px system-ui'
      context.fillStyle = '#233447'
      context.fillText('0', 14, height + 24)
      const x0 = 38, length = width - 448
      for (let i = 0; i < length; i++) {
        const k = limit ? 4 * Math.round(1023 * i / (length-1)) : 0
        context.fillStyle = 'rgb(' + palette[k] + ',' + palette[k+1] + ',' + palette[k+2] + ')'
        context.fillRect(x0+i, height+10, 1, 16)
      }
      context.fillStyle = '#233447'
      context.fillText(describe(limit) + ' ' + density.unit, x0+length+12, height+24, 180)
      context.fillText(density.label, x0+length+208, height+24, 192)
    }
  }, [ids, shade, selected, focus, density])
  function hit(e: React.PointerEvent<HTMLCanvasElement>) {
    const box = e.currentTarget.getBoundingClientRect()
    const x = Math.floor((e.clientX-box.left)*width/box.width)
    const y = Math.floor((e.clientY-box.top)*e.currentTarget.height/box.height)
    return x >= 0 && x < width && y >= 0 && y < height ? ids[y*width+x] || undefined : undefined
  }
  return <div className="integration-map">
    <canvas ref={canvas} width={width} height={density ? height+40 : height} aria-label={density?.label ?? "Archived boundary faces"}
      onPointerDown={e => {
        if (!e.isPrimary || e.button !== 0) return
        drag.current = { x: e.clientX, y: e.clientY, pose, moved: false }
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={e => {
        if (!e.isPrimary) return
        const start = drag.current
        if (!start) return highlight(hit(e))
        const dx = e.clientX-start.x, dy = e.clientY-start.y
        if (!start.moved && Math.hypot(dx, dy) < 4) return
        start.moved = true
        highlight()
        setPose({ azimuth: start.pose.azimuth - dx*.016,
          elevation: Math.min(Math.PI/2, Math.max(-Math.PI/2, start.pose.elevation + dy*.016)) })
      }}
      onPointerUp={e => {
        if (!e.isPrimary) return
        const id = hit(e)
        if (drag.current?.moved) remember?.(pose)
        if (id && drag.current && !drag.current.moved) toggle(id)
        drag.current = null
        highlight(id)
      }}
      onLostPointerCapture={() => { drag.current = null }}
      onPointerLeave={() => highlight()} />
    <div className="engineering-actions">
      <small>{density ? 'Click to inspect · Drag to rotate' : focus ? 'Boundary ' + focus + (selected.includes(focus) ? ' · selected' : '') :
        'Click to select · Drag to rotate'}</small>
      <button type="button" onClick={() => orient(initialPose)}>Reset view</button>
      <button type="button" onClick={() => orient({ azimuth: pose.azimuth + Math.PI, elevation: -pose.elevation })}>
        Opposite
      </button>
    </div>
  </div>
}
