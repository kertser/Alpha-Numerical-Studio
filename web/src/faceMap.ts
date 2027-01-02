// Orthographic preview of the archived mesh. Render and pick from the same
// depth buffer so a hidden surface can never take a click from a visible one.
export type FaceMesh = {
  points: [number, number, number][]
  faces: [number, number, number, number][]
}
export type Pose = { azimuth: number; elevation: number }
export const initialPose = { azimuth: .66, elevation: .65 }

export function facePose(mesh: FaceMesh, id: number): Pose {
  const triangle = mesh.faces.find(face => face[0] === id)
  if (!triangle) return initialPose
  const [, i, j, k] = triangle
  const a = mesh.points[i], b = mesh.points[j], c = mesh.points[k]
  const u = b.map((value, axis) => value - a[axis])
  const v = c.map((value, axis) => value - a[axis])
  const x = u[1]*v[2] - u[2]*v[1], y = u[2]*v[0] - u[0]*v[2], z = u[0]*v[1] - u[1]*v[0]
  return Math.hypot(x,y,z) > 0 ? { azimuth: Math.atan2(x, -y), elevation: Math.atan2(z, Math.hypot(x,y)) } : initialPose
}

export function projectFaces(mesh: FaceMesh, pose: Pose, width: number, height: number) {
  const ids = new Int32Array(width * height)
  const shade = new Uint8Array(ids.length)
  const depth = new Float64Array(ids.length).fill(-Infinity)
  const sa = Math.sin(pose.azimuth), ca = Math.cos(pose.azimuth)
  const se = Math.sin(pose.elevation), ce = Math.cos(pose.elevation)
  const points = mesh.points.map(([x, y, z]) => {
    const h = sa*x - ca*y
    return [ca*x + sa*y, se*h - ce*z, ce*h + se*z]
  })
  const xs = points.map(p => p[0]), ys = points.map(p => p[1])
  const x0 = Math.min(...xs), y0 = Math.min(...ys)
  const dx = Math.max(...xs)-x0, dy = Math.max(...ys)-y0
  const scale = .92 * Math.min(width/dx, height/dy)
  if (!Number.isFinite(scale)) return { ids, shade }
  for (const p of points) {
    p[0] = (p[0]-x0-dx/2)*scale + width/2
    p[1] = (p[1]-y0-dy/2)*scale + height/2
    p[2] *= scale
  }
  for (const [id, i, j, k] of mesh.faces) {
    const [x, y, z] = points[i], b = points[j], c = points[k]
    const u = b[0]-x, v = b[1]-y, w = b[2]-z
    const r = c[0]-x, s = c[1]-y, t = c[2]-z
    const det = u*s-v*r
    if (Math.abs(det) < 1e-10) continue
    const light = Math.round(90 * Math.abs(det)/Math.hypot(det, v*t-w*s, w*r-u*t))
    const left = Math.ceil(Math.min(x,b[0],c[0])-1e-8), right = Math.max(x,b[0],c[0])+1e-8
    const top = Math.ceil(Math.min(y,b[1],c[1])-1e-8), bottom = Math.max(y,b[1],c[1])+1e-8
    for (let py = top; py <= bottom; py++) {
      for (let px = left; px <= right; px++) {
        const a = ((px-x)*s-(py-y)*r)/det, d = ((py-y)*u-(px-x)*v)/det
        if (a < -1e-9 || d < -1e-9 || a+d > 1+1e-9) continue
        const offset = py*width + px, h = z + w*a + t*d
        if (h > depth[offset]) {
          depth[offset] = h
          ids[offset] = id
          shade[offset] = light
        }
      }
    }
  }
  return { ids, shade }
}
