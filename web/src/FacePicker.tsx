import { useEffect, useMemo, useRef, useState } from 'react'
import { initialPose, projectFaces, type FaceMesh, type Pose } from './faceMap'

const width = 720, height = 304

export function FacePicker({ mesh, selected, focus, highlight, toggle }: {
  mesh: FaceMesh
  selected: number[]
  focus?: number
  highlight: (id?: number) => void
  toggle: (id: number) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [pose, orient] = useState(initialPose)
  const drag = useRef<{ x: number; y: number; pose: Pose; moved: boolean } | null>(null)
  const { ids, shade } = useMemo(() => projectFaces(mesh, pose, width, height), [mesh, pose])
  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    if (!context) return
    const image = context.createImageData(width, height)
    const marked = new Set(selected)
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i]
      if (!id) continue
      const edge = id !== ids[i-1] || id !== ids[i+1] || id !== ids[i-width] || id !== ids[i+width]
      const l = edge ? 0 : 40 + shade[i]
      const p = i*4
      if (id === focus) {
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
  }, [ids, shade, selected, focus])
  function hit(e: React.PointerEvent<HTMLCanvasElement>) {
    const box = e.currentTarget.getBoundingClientRect()
    const x = Math.floor((e.clientX-box.left)*width/box.width)
    const y = Math.floor((e.clientY-box.top)*height/box.height)
    return x >= 0 && x < width && y >= 0 && y < height ? ids[y*width+x] || undefined : undefined
  }
  return <div className="integration-map">
    <canvas ref={canvas} width={width} height={height} aria-label="Archived boundary faces"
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
        orient({ azimuth: start.pose.azimuth - dx*.016,
          elevation: Math.min(Math.PI/2, Math.max(-Math.PI/2, start.pose.elevation + dy*.016)) })
      }}
      onPointerUp={e => {
        if (!e.isPrimary) return
        const id = hit(e)
        if (id && drag.current && !drag.current.moved) toggle(id)
        drag.current = null
        highlight(id)
      }}
      onLostPointerCapture={() => { drag.current = null }}
      onPointerLeave={() => highlight()} />
    <div className="engineering-actions">
      <small>{focus ? 'Boundary ' + focus + (selected.includes(focus) ? ' · selected' : '') :
        'Click to select · Drag to rotate'}</small>
      <button type="button" onClick={() => orient(initialPose)}>Reset view</button>
      <button type="button" onClick={() => orient({ azimuth: pose.azimuth + Math.PI, elevation: -pose.elevation })}>
        Opposite
      </button>
    </div>
  </div>
}
