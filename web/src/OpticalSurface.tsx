import { restoreAppearance } from './resultView'
import { useMemo, useRef, useState } from 'react'
import { download, type Client } from './api'
import { sameMap, type Camera, type Manifest, type OpticalMap, type Style } from './scene'
import { combine } from './selection'
import { initialStyle, Viewport } from './Viewport'
import type { OpticalView } from './opticalGrid'
import type { TraceReport } from './OpticalStudy'
import type { Job } from './Science'

const fmt = (n: number) => Number(n.toPrecision(6))

export function OpticalSurface({ client, current, job, artifact, view, update, report }: {
  client: Client; current: number; job: Job; artifact: string; view: OpticalView; update: (view: OpticalView) => void; report: TraceReport
}) {
  const [initial] = useState(() => restoreAppearance(view.appearance ?? {}))
  const [style, setStyle] = useState<Style>({ ...initialStyle, mode: 'Temperature', edges: false, ...initial.style })
  const [selected, choose] = useState<number[]>([])
  const [manifest, setManifest] = useState<Manifest>()
  const epoch = useRef(0)
  const camera = useRef<Camera | undefined>(initial.camera)
  const rayBand = manifest?.opticalTotal?.rayBand ?? Math.max(0, report.emitted_W.findIndex(w => w > 0))
  const canTrace = view.band === null || view.band === rayBand
  const history = canTrace ? view.history ?? null : null
  const optical: OpticalMap = { quantity: view.surface ?? 'incident', band: view.band, history }
  const scene = sameMap(manifest?.optical, optical) ? manifest : undefined
  const totals = scene?.opticalTotal
  const ray = scene?.ray
  const sample = Math.min(Math.max(0, view.sample ?? 0), (ray?.length || 1) - 1)
  const path = useMemo(() => ray && history !== null ? {
    run: job.run, particle: history, points: ray.map(p => p.slice(0, 3)), sample,
  } : undefined, [ray, history, job.run, sample])
  function saveRay() {
    if (!ray || history === null) return
    const rows = ray.map((p, i) => [job.run, artifact, report.wavelengths_nm[rayBand], history + 1, i + 1, ...p].join(','))
    download(new Blob(['run,artifact,display_band_nm,history,sample,x_m,y_m,z_m,batch_packet_W\n', rows.join('\n')],
      { type: 'text/csv' }), job.run + '-history-' + (history + 1) + '.csv')
  }
  return <section aria-label="Optical surface">
    <div className="report-tools">
      <label>Exterior tally{' '}
        <select value={optical.quantity} onChange={e => {
          setStyle(s => ({ ...s, limits: undefined, centerK: undefined, mode: 'Temperature' }))
          update({ ...view, surface: e.target.value as OpticalMap['quantity'] })
        }}>
          <option value="incident">Incident irradiance</option>
          <option value="absorbed">Absorbed flux</option>
          <option value="escaped">Escaping flux</option>
        </select>
      </label>
      <label>Spectrum{' '}
        <select value={view.band ?? ''} onChange={e => update({ ...view,
          band: e.target.value === '' ? null : Number(e.target.value) })}>
          <option value="">All bands</option>
          {report.wavelengths_nm.map((w, i) => <option key={i} value={i}>
            {report.edges_nm ? fmt(report.edges_nm[i]) + '–' + fmt(report.edges_nm[i+1]) : fmt(w)} nm
          </option>)}
        </select>
      </label>
      <label>Saved ray{' '}
        <select value={history ?? ''} disabled={!canTrace || (!manifest?.opticalTotal?.histories && history === null)}
          onChange={e => update({ ...view, history: e.target.value === '' ? null : Number(e.target.value), sample: 0 })}>
          <option value="">None</option>
          {Array.from({ length: manifest?.opticalTotal?.histories ?? 0 }, (_, i) =>
            <option key={i} value={i}>Ray {i + 1}</option>)}
        </select>
      </label>
    </div>
    <div className="optical-scene view">
      <Viewport client={client} layer={{ project: client.project, revision: job.revision, run: job.run, artifact,
        source: null, optical }} current={current} reviewedPick epoch={epoch} camera={camera}
        setCamera={value => {
          camera.current = value
          const { axes, edges, palette, centerK, limits } = style
          const appearance = { camera: value, style: { axes, edges, palette, centerK, limits } }
          if (JSON.stringify(appearance) !== JSON.stringify(view.appearance)) update({ ...view, appearance })
        }} onScene={setManifest} selected={selected}
        onPick={(_, hits, intent) => choose(combine(selected, hits, intent))}
        inspectOwner={owner => choose(Object.keys(scene?.owners ?? {}).filter(id => scene?.owners[Number(id)] === owner).map(Number))}
        describeOwner={owner => 'Same feature · ' + owner.slice(0, 8)}
        style={{ ...style, particlePath: path }} setStyle={setStyle} record
        geometry={() => update({ ...view, surface: undefined })} />
    </div>
    {totals && <p aria-live="polite">
      Exterior integral <strong>{fmt(totals.power)} W</strong> · Batch standard error {fmt(totals.error)} W
      {' · '}{scene.triangles} triangles · {fmt(totals.area)} m²
    </p>}
    {scene?.radiantBoundaries && <details>
      <summary>Power by boundary · {scene.radiantBoundaries.length} exterior boundaries</summary>
      <div className="report-scroll voxel-table">
        <table>
          <thead><tr><th>Boundary</th><th>Area (m²)</th><th>Mean flux (W/m²)</th><th>Power (W)</th></tr></thead>
          <tbody>{scene.radiantBoundaries.map(row =>
            <tr key={row.id} aria-current={selected.includes(row.id)}>
              <td><button type="button" aria-pressed={selected.includes(row.id)}
                onClick={() => choose(combine(selected, [row.id], 'toggle'))}>{row.id}</button></td>
              <td>{fmt(row.area)}</td><td>{fmt(row.power / row.area)}</td><td>{fmt(row.power)}</td>
            </tr>)}</tbody>
        </table>
      </div>
    </details>}
    <small>Values are constant on each native triangle. Incident power counts repeated reflections.
      Stored rays are sampled in the first active band ({fmt(report.wavelengths_nm[rayBand])} nm), drawn through surfaces for inspection.</small>
    {ray && <div className="report-tools">
      <label>Ray sample{' '}
        <input type="range" min={1} max={ray.length} value={sample + 1}
          onChange={e => update({ ...view, sample: e.target.valueAsNumber - 1 })} />
        {sample + 1} / {ray.length}
      </label>
      <span>({ray[sample].slice(0, 3).map(fmt).join(', ')}) m · Batch packet {fmt(ray[sample][3])} W</span>
      <button type="button" onClick={saveRay}>Export ray CSV</button>
    </div>}
  </section>
}
