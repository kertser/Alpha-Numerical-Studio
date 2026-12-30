import { useEffect, useRef, useState } from 'react'
import { download, explain, type Client } from './api'
import type { TraceReport } from './OpticalStudy'
import { XYChart } from './ScientificChart'
import { gridSlice, initialOpticalView, sectionView, type SectionView, integrateVoxels, opticalProfile, type ChemicalVolume, type OpticalView, type Volume } from './opticalGrid'
import { ExposureDistribution } from './ExposureDistribution'
import { EngineeringField } from './EngineeringForm'

const axes = 'XYZ'
const fmt = (v: number) => Number(v.toPrecision(6)).toString()
const palette = [
  [68, 1, 84],
  [59, 82, 139],
  [33, 145, 140],
  [94, 201, 98],
  [253, 231, 37],
]
const rgb = (color: number[]) => 'rgb(' + color.join(',') + ')'
const ramp = 'linear-gradient(to right,' + palette.map(rgb).join(',') + ')'
function color(value: number) {
  const t = value * (palette.length - 1)
  const i = Math.min(palette.length - 2, Math.floor(t))
  return rgb(palette[i].map((a, j) => Math.round(a + (t - i) * (palette[i + 1][j] - a))))
}

type Controls = { view: OpticalView; update: (next: OpticalView) => void }

function Plane({
  data,
  view,
  update,
  run,
  artifact,
  report,
}: Controls & {
  data: Volume | ChemicalVolume
  run: string
  artifact: string
  report: Pick<TraceReport, 'wavelengths_nm' | 'edges_nm'>
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const s = gridSlice(data, view)
  const { n, u, v, point, cols, rows } = s
  const chemical = data.quantity === 'photochemical_amount_density'
  const exposure = !chemical && data.duration_s !== undefined
  const threshold = exposure ? view.threshold : undefined
  const fluence = data.quantity === 'fluence_rate'
  const unit = chemical ? 'mol/m³' : exposure ? (fluence ? 'J/m²' : 'J/m³') : fluence ? 'W/m²' : 'W/m³'
  const integralUnit = chemical ? 'mol' : exposure ? 'J' : 'W'
  const integralTitle = chemical ? 'Predicted amount' : exposure ? 'Absorbed energy' : 'Absorbed power'
  const label = chemical ? 'Predicted amount density' : exposure ? (fluence ? 'Fluence' : 'Absorbed energy density')
    : fluence ? 'Fluence rate' : 'Absorbed power density'
  const quantity = exposure ? (fluence ? 'fluence' : 'absorbed_energy_density') : data.quantity
  const context = chemical ? [data.duration_s, data.yield_hash, data.share_hash] : exposure ? [data.duration_s, threshold] : []
  const fields = chemical ? ',duration_s,yield_sha256,share_sha256' : exposure ? ',duration_s,threshold' : ''
  const low = data.mean.reduce((a, b) => Math.min(a, b))
  const high = data.mean.reduce((a, b) => Math.max(a, b))
  const integral = integrateVoxels(data, view)
  const line = opticalProfile(data, view)
  const selected = s.index(point)
  const xyz = s.centre(point)
  const layer = point[n]
  useEffect(() => {
    const ctx = canvas.current?.getContext('2d')
    if (!ctx) return
    const slice = gridSlice(data, { ...view, voxel: point })
    for (let y = 0; y < rows; y++)
      for (let x = 0; x < cols; x++) {
        const value = data.mean[slice.index(slice.locate(x, y))]
        ctx.fillStyle = threshold !== undefined && value < threshold ? '#bcc3ca' : color(high === low ? 0.5 : (value - low) / (high - low))
        ctx.fillRect(x, y, 1, 1)
      }
  }, [data, n, layer, cols, rows, low, high, threshold])

  function csv() {
    const lines = [
      'run,artifact,quantity,unit,centre_nm,lower_nm,upper_nm,x_m,y_m,z_m,dx_m,dy_m,dz_m,mean,standard_error' + fields,
    ]
    const i = data.band
    const spectral =
      i === null ? ['', '', ''] : [report.wavelengths_nm[i], report.edges_nm?.[i], report.edges_nm?.[i + 1]]
    for (let x = 0; x < data.shape[0]; x++)
      for (let y = 0; y < data.shape[1]; y++)
        for (let z = 0; z < data.shape[2]; z++) {
          const index = s.index([x, y, z])
          lines.push(
            [
              run,
              artifact,
              quantity,
              unit,
              ...spectral,
              ...s.centre([x, y, z]),
              ...data.spacing_m,
              data.mean[index],
              data.standard_error[index], ...context,
            ].join(','),
          )
        }
    download(
      new Blob([lines.join('\n')], { type: 'text/csv' }),
      run + '-' + quantity + '-' + (i ?? 'integrated') + '.csv',
    )
  }
  function move(axis: number, value: number) {
    const next = [...point]
    next[axis] = Math.max(0, Math.min(data.shape[axis] - 1, value))
    update({ ...view, voxel: next })
  }
  function profileCsv() {
    if (!line) return
    const band = data.band
    const rows = line.samples.map(sample => [
      run, artifact, quantity, unit, band === null ? '' : report.wavelengths_nm[band],
      band === null ? '' : report.edges_nm?.[band], band === null ? '' : report.edges_nm?.[band + 1],
      axes[line.axis], ...sample.xyz, ...data.spacing_m, sample.value, sample.error, ...context,
    ].join(','))
    download(new Blob(['run,artifact,quantity,unit,centre_nm,lower_nm,upper_nm,axis,x_m,y_m,z_m,dx_m,dy_m,dz_m,mean,standard_error' + fields + '\n',
      rows.join('\n')], { type: 'text/csv' }), run + '-' + quantity + '-' + (band ?? 'all') + '-' + axes[line.axis] + '.csv')
  }
  const ratio = s.width / s.height
  return (
    <>
      <div className="report-tools">
        <label>
          Plane{' '}
          <select aria-label="Plane"
            value={n}
            onChange={(e) => update({ ...view, normal: Number(e.target.value), voxel: point })}
          >
            <option value="2">XY</option>
            <option value="1">XZ</option>
            <option value="0">YZ</option>
          </select>
        </label>
        <label>
          Slice{' '}
          <input
            type="range"
            min="1"
            max={data.shape[n]}
            value={layer + 1}
            disabled={data.shape[n] === 1}
            onChange={(e) => move(n, e.target.valueAsNumber - 1)}
          />{' '}
          {layer + 1} / {data.shape[n]}
        </label>
        <button type="button" onClick={csv}>
          Export volume CSV
        </button>
      </div>
      {exposure && <ExposureDistribution data={data} view={view} update={update} unit={unit} run={run}
        artifact={artifact} bandEdges={report.edges_nm} wavelength={data.band === null ? undefined : report.wavelengths_nm[data.band]} />}
      <div className="grid-figure">
        <div
          style={{ width: 'min(100%, ' + ratio * 325 + 'px)', aspectRatio: ratio, position: 'relative' }}
        >
          <canvas
            width={cols}
            height={rows}
            ref={canvas}
            role="img"
            tabIndex={0}
            aria-label={axes[u] + axes[v] + ' optical section. Click or use arrow keys to inspect a voxel.'}
            onClick={(e) => {
              const rect = e.currentTarget.getBoundingClientRect()
              const x = Math.min(cols - 1, Math.floor(((e.clientX - rect.left) * cols) / rect.width))
              const y = Math.min(rows - 1, Math.floor(((e.clientY - rect.top) * rows) / rect.height))
              update({ ...view, voxel: s.locate(x, y) })
            }}
            onKeyDown={(e) => {
              const keys: Record<string, number[]> = {
                ArrowLeft: [u, -1],
                ArrowRight: [u, 1],
                ArrowDown: [v, -1],
                ArrowUp: [v, 1],
              }
              if (!Object.hasOwn(keys, e.key)) return
              e.preventDefault()
              const [axis, delta] = keys[e.key]
              move(axis, point[axis] + delta)
            }}
          />
          <span
            className="voxel-marker"
            style={{
              left: (100 * (point[u] + 0.5)) / cols + '%',
              top: 100 * (1 - (point[v] + 0.5) / rows) + '%',
            }}
          />
        </div>
      </div>
      <div className="report-tools">
        <span>
          {axes[u]} → {fmt(s.width)} m · {axes[v]} ↑ {fmt(s.height)} m
        </span>
        <span>
          {cols} × {rows} voxels · {axes[n]} = {fmt(xyz[n])} m
        </span>
      </div>
      <div className="volume-scale">
        {fmt(low)}
        <span style={{ background: high === low ? color(0.5) : ramp }} />
        {fmt(high)} {unit}
      </div>
      <p aria-live="polite">
        ({xyz.map(fmt).join(', ')}) m ·{' '}
        <strong>
          {fmt(data.mean[selected])} {unit}
        </strong>
        {' · '}Standard error {fmt(data.standard_error[selected])} {unit}
      </p>
      <small>
        Click the section or use arrow keys. Each value averages a full voxel, including void space. The
        scale spans all slices in this volume.
      </small>
      {integral && <section aria-label={integralTitle}>
        <h4>{integralTitle} · {chemical ? 'all bands' : 'selected spectrum'}</h4>
        <div className="report-scroll">
          <table>
            <thead><tr><th>Estimate</th><th>Voxel ({integralUnit})</th><th>Slice · {fmt(integral.thickness)} m thick ({integralUnit})</th><th>Volume ({integralUnit})</th></tr></thead>
            <tbody>
              <tr><th>Mean</th><td>{fmt(integral.voxel)}</td><td>{fmt(integral.slab)}</td><td>{fmt(integral.total)}</td></tr>
              {integral.error && <tr><th>Std. error</th><td>{fmt(integral.error.voxel)}</td>
                <td>{fmt(integral.error.slab)}</td><td>{fmt(integral.error.total)}</td></tr>}
            </tbody>
          </table>
        </div>
        <small>Sum of density × voxel volume. Excludes surface absorption. Standard errors use optical batch integrals.</small>
      </section>}
      {line && <section aria-label="Voxel profile">
        <div className="report-tools">
          <h4>Voxel profile</h4>
          <label>Through selected point along{' '}
            <select value={line.axis} onChange={e => update({ ...view, profileAxis: Number(e.target.value) })}>
              {data.shape.map((count, i) => count > 1 && <option key={i} value={i}>{axes[i]}</option>)}
            </select>
          </label>
          <button type="button" onClick={profileCsv}>Export profile CSV</button>
        </div>
        <XYChart key={line.axis} series={[{ label,
          samples: line.samples }]} active={line.active} select={i => move(line.axis, i)} unit={unit}
          logarithmic={false} argument={axes[line.axis]} argumentUnit="m" label="Voxel profile" markSamples separateMarkers />
        <details>
          <summary>{line.samples.length} voxel centres · {axes[line.axis]} = {fmt(xyz[line.axis])} m · {fmt(data.mean[selected])} {unit}</summary>
          <div className="report-scroll voxel-table">
            <table>
              <thead><tr><th>{axes[line.axis]} (m)</th><th>Mean ({unit})</th><th>Std. error ({unit})</th></tr></thead>
              <tbody>{line.samples.map((sample, i) => <tr key={i} aria-current={i === line.active}>
                <td><button onClick={() => move(line.axis, i)} type="button">{fmt(sample.coordinate)}</button></td>
                <td>{fmt(sample.value)}</td><td>{fmt(sample.error)}</td>
              </tr>)}</tbody>
            </table>
          </div>
        </details>
      </section>}
    </>
  )
}

export function PhotochemicalVolume({ data, run, artifact, wavelengths_nm, section, select }: {
  section?: SectionView; select: (section?: SectionView) => void
  data: ChemicalVolume; run: string; artifact: string; wavelengths_nm: number[]
}) {
  const view = { ...initialOpticalView, ...sectionView(section) }
  const update = (next: OpticalView) => select(sectionView(next))
  return <section className="chemical-volume" aria-label="Photochemical volume">
    <h4>Predicted amount density · {fmt(data.duration_s)} s</h4>
    <Plane data={data} view={view} update={update} run={run} artifact={artifact} report={{ wavelengths_nm }} />
  </section>
}

export function OpticalVolume({
  client,
  run,
  artifact,
  report,
  view,
  update,
}: Controls & {
  client: Client
  run: string
  artifact: string
  report: TraceReport
}) {
  const [data, receive] = useState<Volume>()
  const [issue, fail] = useState('')
  const [attempt, retry] = useState(0)
  const { quantity, band, duration_s } = view
  useEffect(() => {
    const abort = new AbortController()
    fail('')
    client
      .query<Volume>({ op: 'optical-volume', run, artifact, quantity, band, duration_s }, abort.signal)
      .then((value) => {
        if (!abort.signal.aborted) receive(value)
      })
      .catch((error) => {
        if (!abort.signal.aborted) fail(explain(error))
      })
    return () => abort.abort()
  }, [client, run, artifact, quantity, band, duration_s, attempt])
  return (
    <section aria-label="Optical volume">
      <h3>Optical volume</h3>
      <EngineeringField label="Grid quantity">
        <select
          value={(duration_s ? 'exposure-' : '') + quantity}
          onChange={(e) => {
            const choice = e.target.value
            update({ ...view, quantity: choice.endsWith('fluence_rate') ? 'fluence_rate' : 'absorbed_power_density',
              duration_s: choice.startsWith('exposure-') ? duration_s ?? 1 : undefined, threshold: undefined })
          }}
        >
          <option value="fluence_rate">Fluence rate (W/m²)</option>
          <option value="absorbed_power_density">Absorbed power density (W/m³)</option>
          <option value="exposure-fluence_rate">Fluence (J/m²)</option>
          <option value="exposure-absorbed_power_density">Absorbed energy density (J/m³)</option>
        </select>
      </EngineeringField>
      {duration_s !== undefined && <form className="report-tools" key={duration_s} onSubmit={e => {
        e.preventDefault()
        update({ ...view, duration_s: (e.currentTarget.elements.namedItem('seconds') as HTMLInputElement).valueAsNumber })
      }}>
        <label>Exposure time (s) <input type="number" name="seconds" required min={Number.MIN_VALUE} max="1e12"
          step="any" defaultValue={duration_s} /></label>
        <button type="submit">Apply time</button>
        <small>Constant field from the archived trace</small>
      </form>}
      <EngineeringField label="Spectral selection">
        <select
          value={band ?? ''}
          onChange={(e) => update({ ...view, band: e.target.value === '' ? null : Number(e.target.value) })}
        >
          <option value="">All bands</option>
          {report.wavelengths_nm.map((w, i) => (
            <option key={i} value={i}>
              {report.edges_nm ? fmt(report.edges_nm[i]) + '–' + fmt(report.edges_nm[i + 1]) : fmt(w)} nm
            </option>
          ))}
        </select>
      </EngineeringField>
      {issue ? (
        <p role="alert">
          {issue} <button onClick={() => retry(attempt + 1)}>Retry</button>
        </p>
      ) : data?.quantity === quantity && data.band === band && data.duration_s === duration_s ? (
        <Plane data={data} view={view} update={update} run={run} artifact={artifact} report={report} />
      ) : (
        <p role="status">Reading archived voxel tallies…</p>
      )}
    </section>
  )
}
