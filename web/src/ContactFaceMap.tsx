import { useEffect, useRef, useState } from 'react'
import { csvCell } from './analysisReport'
import { download, explain, type Client } from './api'
import { colorLimits, maps, rgba, transfer } from './colors'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import type { MechanicalContactReport } from './MechanicalContact'
import { describe } from './ScientificChart'
import type { FieldSource } from './scene'

type ContactFace = {
  face: number
  pair: string
  axes: [string, string]
  inputs: MechanicalContactReport['inputs']
  mesh_hash: string
  cells: [number, number, number, number][]
  gap_tolerance_m: number
  samples: {
    index: number
    uv_m: [number, number]
    xyz_m: [number, number, number]
    pressure_Pa: number
    shear_Pa?: number
    stick?: number
    gap_m: number
    weight_m2: number
    active: number
  }[]
}
type Quantity = 'pressure_Pa' | 'gap_m' | 'shear_Pa'

function draw(canvas: HTMLCanvasElement, data: ContactFace, quantity: Quantity,
              low: number, high: number, uniform: boolean, active: number | undefined) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const ranges = data.samples.reduce(([u, v], row) => [Math.max(u, row.uv_m[0]), Math.max(v, row.uv_m[1])], [0, 0])
  const unit = chartScale('m', Math.max(...ranges))
  const scale = Math.min((canvas.width - 90)/ranges[0], (canvas.height - 65)/ranges[1])
  const x = (u: number) => 53 + u*scale
  const y = (v: number) => canvas.height - 43 - v*scale
  const { minimum, maximum } = colorLimits(low, high)
  const palette = rgba(transfer('Viridis', undefined, minimum, maximum).stops)
  const subdivisions = uniform ? 1 : Math.max(1, Math.min(8, Math.floor(Math.sqrt(70000/data.cells.length))))
  ctx.clearRect(0, 0, canvas.width, canvas.height)
  for (const ids of data.cells) {
    const nodes = ids.map(i => data.samples[i])
    const us = nodes.map(point => point.uv_m[0])
    const vs = nodes.map(point => point.uv_m[1])
    const u = Math.min(...us), v = Math.min(...vs)
    const width = Math.max(...us) - u, height = Math.max(...vs) - v
    const corners = new Array<number>(4)
    for (const point of nodes) {
      const column = Number(point.uv_m[0] > u + width/2)
      const row = Number(point.uv_m[1] > v + height/2)
      corners[2*row + column] = point[quantity]!
    }
    const [a, b, c, d] = corners
    const tileWidth = scale*width/subdivisions, tileHeight = scale*height/subdivisions
    for (let row=0; row<subdivisions; row++) {
      const s = (row + .5)/subdivisions
      for (let column=0; column<subdivisions; column++) {
        const t = (column + .5)/subdivisions
        const value = (1-s)*((1-t)*a + t*b) + s*((1-t)*c + t*d)
        const i = uniform ? 2048 : 4*Math.max(0, Math.min(1023, Math.round(1023*(value-minimum)/(maximum-minimum))))
        ctx.fillStyle = `rgb(${palette[i]} ${palette[i+1]} ${palette[i+2]})`
        ctx.fillRect(x(u) + column*tileWidth, y(v) - (row + 1)*tileHeight, tileWidth + .5, tileHeight + .5)
      }
    }
    ctx.strokeStyle = 'rgba(255, 255, 255, .26)'
    ctx.strokeRect(x(u), y(v + height), scale*width, scale*height)
  }
  ctx.fillStyle = '#203a50'
  ctx.font = '15px system-ui'
  ctx.textAlign = 'center'
  ctx.fillText('+' + data.axes[0].toUpperCase() + ' (' + unit[0] + ')', x(ranges[0]/2), y(0)+35)
  ctx.fillText('0', x(0), y(0)+17)
  ctx.fillText(describe(ranges[0]*unit[1]), x(ranges[0]), y(0)+17)
  ctx.textAlign = 'right'
  ctx.fillText(describe(ranges[1]*unit[1]), x(0)-6, y(ranges[1])+5)
  ctx.textAlign = 'center'
  ctx.save()
  ctx.translate(15, y(ranges[1]/2))
  ctx.rotate(-Math.PI/2)
  ctx.fillText('+' + data.axes[1].toUpperCase() + ' (' + unit[0] + ')', 0, 0)
  ctx.restore()
  if (active !== undefined) {
    const [u, v] = data.samples[active].uv_m
    ctx.beginPath()
    ctx.arc(x(u), y(v), 5, 0, Math.PI*2)
    ctx.lineWidth = 2
    ctx.strokeStyle = '#fff'
    ctx.stroke()
    ctx.lineWidth = 1
    ctx.strokeStyle = '#203a50'
    ctx.stroke()
  }
}

export function ContactFaceMap({ report, source, client }: {
  report: MechanicalContactReport
  source: FieldSource
  client: Client
}) {
  const [requested, request] = useState(0)
  const [face, load] = useState<ContactFace>()
  const [error, fail] = useState('')
  const [quantity, choose] = useState<Quantity>('pressure_Pa')
  const [active, select] = useState<number>()
  const canvas = useRef<HTMLCanvasElement>(null)
  const { run, revision, artifact, mesh_hash: meshHash } = source
  const { pair } = report
  const shear = !!report.inputs.shear
  const stick = !!report.inputs.stick
  const shearLabel = stick ? 'Tangential traction' : 'Sliding shear'

  useEffect(() => {
    if (!requested || face) return
    const abort = new AbortController()
    client.query<ContactFace>({ op: 'mechanical-contact-profile', run, revision, artifact, pair }, abort.signal)
      .then(data => {
        if (data.mesh_hash !== meshHash || data.pair !== pair || data.face !== report.source[0] ||
          Object.entries(report.inputs).some(([key, hash]) => data.inputs[key as keyof ContactFace['inputs']] !== hash) ||
          (shear && data.samples.some(sample => !Number.isFinite(sample.shear_Pa))) ||
          (stick && data.samples.some(sample => !Number.isInteger(sample.stick)))) {
          throw new Error('The contact face does not match the selected archive.')
        }
        load(data)
      }).catch(issue => {
        if (!abort.signal.aborted) fail(explain(issue))
      })
    return () => abort.abort()
  }, [artifact, client, face, meshHash, pair, report.inputs, report.source, requested, revision, run, shear, stick])

  const values = face?.samples.map(row => row[quantity]!) ?? []
  const low = values.length ? Math.min(...values) : 0
  const high = values.length ? Math.max(...values) : 0
  const stress = quantity !== 'gap_m'
  const label = quantity === 'shear_Pa' ? shearLabel : stress ? 'Normal pressure' : 'Normal gap'
  const [unit, scale] = chartScale(stress ? 'Pa' : 'm', Math.max(Math.abs(low), Math.abs(high)))
  const nearlyUniform = high - low <= (stress ? Math.max(Math.abs(low), Math.abs(high))*1e-5 : face?.gap_tolerance_m ?? 0)
  useEffect(() => {
    if (canvas.current && face) draw(canvas.current, face, quantity, low, high, nearlyUniform, active)
  }, [active, face, high, low, nearlyUniform, quantity])

  if (!face) return <div className="engineering-actions">
    <button type="button" disabled={requested > 0 && !error} onClick={() => {
      fail('')
      request(attempt => attempt + 1)
    }}>{requested && !error ? 'Loading contact face…' : 'Inspect contact face'}</button>
    {error && <p role="alert">{error}</p>}
  </div>

  function exportFace(data: ContactFace) {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'pair', 'source_face',
      'node_index', 'u_m', 'v_m', 'x_m', 'y_m', 'z_m', 'pressure_Pa', 'gap_m', 'weight_m2', 'active',
      'pressure_sha256', 'gap_sha256', 'weight_sha256', 'active_sha256',
      ...(shear ? [stick ? 'tangential_traction_Pa' : 'sliding_shear_Pa', 'shear_sha256'] : []),
      ...(stick ? ['stick', 'stick_sha256'] : [])]
    const rows = data.samples.map(point => [run, revision, artifact, meshHash, pair, data.face, point.index,
      ...point.uv_m, ...point.xyz_m, point.pressure_Pa, point.gap_m, point.weight_m2, point.active,
      data.inputs.pressure, data.inputs.gap, data.inputs.weight, data.inputs.active,
      ...(shear ? [point.shear_Pa, data.inputs.shear] : []), ...(stick ? [point.stick, data.inputs.stick] : [])])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), run + '-' + pair + '-contact-face.csv')
  }
  const sample = active === undefined ? undefined : face.samples[active]
  const legend = nearlyUniform ? maps.Viridis[8] : `linear-gradient(90deg, ${maps.Viridis.join(', ')})`
  return <div className="definition-plot">
    <EngineeringField label="Contact face quantity">
      <select aria-label="Contact face quantity" value={quantity} onChange={event => choose(event.target.value as Quantity)}>
        <option value="pressure_Pa">Normal pressure</option>
        <option value="gap_m">Normal gap</option>
        {shear && <option value="shear_Pa">{shearLabel}</option>}
      </select>
    </EngineeringField>
    <canvas ref={canvas} width={612} height={360} role="img" aria-label={label + ' on source face ' + face.face}
      style={{ width: '100%', maxWidth: 612, display: 'block' }} />
    <div style={{ maxWidth: 520, height: 8, background: legend }} />
    <PropertyFacts rows={[[label, describe(low*scale) + (nearlyUniform ? ' ' : ' … ' + describe(high*scale) + ' ') + unit]]} />
    <EngineeringField label="Source node">
      <input type="number" min={1} max={face.samples.length} placeholder="Index in face table" aria-label="Source node"
        value={active === undefined ? '' : active + 1}
        onChange={event => {
          const i = Number(event.target.value) - 1
          select(Number.isInteger(i) && i >= 0 && i < face.samples.length ? i : undefined)
        }} />
    </EngineeringField>
    {sample && <output>Node {sample.index} · {label} {describe(sample[quantity]!*scale)} {unit}
      {sample.stick !== undefined && (sample.stick === 1 ? ' · Sticking' : ' · Free tangentially')}
    </output>}
    <div className="engineering-actions">
      <button type="button" onClick={() => exportFace(face)}>Export contact face (CSV)</button>
    </div>
  </div>
}
