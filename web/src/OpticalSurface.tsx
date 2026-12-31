import { restoreAppearance } from './resultView'
import { useMemo, useRef, useState } from 'react'
import { download, type Client } from './api'
import { sameMap, type Camera, type Manifest, type OpticalMap, type Style } from './scene'
import { combine } from './selection'
import { initialStyle, Viewport } from './Viewport'
import { XYChart } from './ScientificChart'
import { rayDomainEvent, rayEvents, rayProfile, type OpticalView, type RayInteraction } from './opticalGrid'
import type { TraceReport } from './OpticalStudy'
import type { Job } from './Science'
import { OpticalPaths } from './OpticalPaths'
import { csvCell } from './analysisReport'

const fmt = (n: number) => Number(n.toPrecision(6))

function describeEvent({event, entity}: RayInteraction) {
  return rayEvents[event] + (entity >= 0 ? ' · ' + (rayDomainEvent(event) ? 'Domain ' : 'Boundary ') + entity : '')
}

export function OpticalSurface({ client, current, job, artifact, view, update, report, analyze }: {
  analyze: (ids: number[]) => void
  client: Client; current: number; job: Job; artifact: string; view: OpticalView; update: (view: OpticalView) => void; report: TraceReport
}) {
  const isDetector = view.surface === 'detector'
  const appearanceKey = isDetector ? 'detectorAppearance' : 'appearance'
  const [initial] = useState(() => restoreAppearance(view[appearanceKey] ?? {}))
  const [style, setStyle] = useState<Style>({ ...initialStyle, mode: 'Temperature', edges: false, ...initial.style })
  const [selected, choose] = useState<number[]>([])
  const [manifest, setManifest] = useState<Manifest>()
  const epoch = useRef(0)
  const camera = useRef<Camera | undefined>(initial.camera)
  const rayBand = manifest?.opticalTotal?.rayBand ?? Math.max(0, report.emitted_W.findIndex(w => w > 0))
  const canTrace = !isDetector && (view.band === null || view.band === rayBand)
  const history = canTrace ? view.history ?? null : null
  const optical: OpticalMap = { quantity: view.surface ?? 'incident', band: view.band, history,
    detector: isDetector ? view.detector ?? 0 : null }
  const scene = sameMap(manifest?.optical, optical) ? manifest : undefined
  const totals = scene?.opticalTotal
  const detector = totals?.detector
  const magnitude = detector?.measurement === 'net' ? detector.maxAbs : 0
  const scale: Partial<Style> = magnitude > 0 && !style.limits
    ? { palette: style.palette ?? 'Blue–red', centerK: style.centerK ?? 0, limits: [-magnitude, magnitude] } : {}
  const ray = scene?.ray
  const interactions = scene?.rayInteractions
  const opticalDistance = view.rayDistance === 'optical' && !!interactions
  const sample = Math.min(Math.max(0, view.sample ?? 0), (ray?.length || 1) - 1)
  const path = useMemo(() => ray && history !== null ? {
    run: job.run, particle: history, points: ray.map(p => p.slice(0, 3)), sample,
  } : undefined, [ray, history, job.run, sample])
  const rows = useMemo(() => ray ? rayProfile(ray) : [], [ray])
  const series = useMemo(() => [{ label: 'Packet power', samples: rows.map((r, i) =>
    ({ coordinate: (opticalDistance ? interactions[i].opticalPath : r.distance) * 1000, value: r.power * 1000 })) }],
    [rows, interactions, opticalDistance])
  const [showRows, setShowRows] = useState(false)
  const currentRow = rows[sample]
  const currentInteraction = interactions?.[sample]
  const marks = useMemo(() => interactions ? interactions.flatMap(({event}, i) => event >= 2 ? [i] : []) :
    rows.flatMap((r, i) => r.turn !== null && r.turn >= 1 ? [i] : []), [rows, interactions])
  const previous = marks.findLast(i => i < sample)
  const next = marks.find(i => i > sample)
  const jump = interactions ? 'interaction' : 'turn'
  function selectSample(i: number) { update({ ...view, sample: i }) }
  function resetScale() {
    setStyle(previous => ({...previous, limits: undefined, centerK: undefined, mode: 'Temperature'}))
  }
  function exportDetector() {
    if (!detector || !scene?.radiantBoundaries) return
    const header = ['run','artifact','detector','label','measurement','axis_x','axis_y','axis_z',
      'wavelength_nm','band_min_nm','band_max_nm','boundary','area_m2','integrated_W','mean_W_m2']
    const rows = scene.radiantBoundaries.map(row => [job.run, artifact, optical.detector, detector.label, detector.measurement,
      ...detector.axis, view.band === null ? null : report.wavelengths_nm[view.band],
      view.band === null ? null : report.edges_nm?.[view.band], view.band === null ? null : report.edges_nm?.[view.band+1],
      row.id, row.area, row.power, row.power/row.area])
    const csv = [header, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type:'text/csv'}), `${job.run}-detector-surface.csv`)
  }
  function saveRay() {
    if (!ray || history === null) return
    const csv = ray.map((p, i) => {
      const r = rows[i]
      const interaction = interactions?.[i]
      return [job.run, artifact, report.wavelengths_nm[rayBand], history + 1, i + 1, ...p,
        r.distance, r.length, ...(r.direction ?? [null, null, null]), r.turn, r.ratio,
        ...(interaction ? [interaction.opticalPath, rayEvents[interaction.event], interaction.entity < 0 ? '' :
          rayDomainEvent(interaction.event) ? 'domain' : 'boundary', interaction.entity < 0 ? '' : interaction.entity] : []),
      ].join(',')
    })
    const header = 'run,artifact,display_band_nm,history,sample,x_m,y_m,z_m,batch_packet_W,path_m,segment_m,incoming_x,incoming_y,incoming_z,turn_deg,packet_ratio' +
      (interactions ? ',optical_path_m,interaction,entity_level,entity_id' : '')
    download(new Blob([header, '\n', csv.join('\n')],
      { type: 'text/csv' }), job.run + '-history-' + (history + 1) + '.csv')
  }
  return <section aria-label="Optical surface">
    <div className="report-tools">
      <label>Surface tally{' '}
        <select value={optical.quantity} onChange={e => {
          resetScale()
          choose([])
          update({ ...view, surface: e.target.value as OpticalMap['quantity'] })
        }}>
          <option value="incident">Incident irradiance</option>
          <option value="absorbed">Absorbed flux</option>
          <option value="escaped">Escaping flux</option>
          {!!report.detectors.length && <option value="detector">Archived detector</option>}
        </select>
      </label>
      {isDetector && <label>Detector map{' '}
        <select value={optical.detector ?? 0} onChange={e => {
          resetScale()
          choose([])
          update({...view, detector: Number(e.target.value)})
        }}>
          {report.detectors.map(({label}, index) => <option key={index} value={index}>{label}</option>)}
        </select>
      </label>}
      <label>Spectrum{' '}
        <select value={view.band ?? ''} onChange={e => {
          resetScale()
          update({ ...view, band: e.target.value === '' ? null : Number(e.target.value) })
        }}>
          <option value="">All bands</option>
          {report.wavelengths_nm.map((w, i) => <option key={i} value={i}>
            {report.edges_nm ? fmt(report.edges_nm[i]) + '–' + fmt(report.edges_nm[i+1]) : fmt(w)} nm
          </option>)}
        </select>
      </label>
      {!isDetector && <label>Saved ray{' '}
        <select value={history ?? ''} disabled={!canTrace || (!manifest?.opticalTotal?.histories && history === null)}
          onChange={e => update({ ...view, history: e.target.value === '' ? null : Number(e.target.value), sample: 0 })}>
          <option value="">None</option>
          {Array.from({ length: manifest?.opticalTotal?.histories ?? 0 }, (_, i) =>
            <option key={i} value={i}>Ray {i + 1}</option>)}
        </select>
      </label>}
    </div>
    {!canTrace && !!manifest?.opticalTotal?.histories && <p>
      Saved rays are available at {fmt(report.wavelengths_nm[rayBand])} nm.{' '}
      <button type="button" onClick={() => update({ ...view, band: rayBand, history: view.history ?? 0 })}>Show ray band</button>
    </p>}
    <div className={ray ? "ray-inspection" : undefined}>
    <div className="optical-scene view">
      <Viewport client={client} layer={{ project: client.project, revision: job.revision, run: job.run, artifact,
        source: null, optical }} current={current} reviewedPick epoch={epoch} camera={camera}
        setCamera={value => {
          camera.current = value
          const { axes, edges, palette, centerK, limits } = style
          const appearance = { camera: value, style: { axes, edges, palette, centerK, limits } }
          if (JSON.stringify(appearance) !== JSON.stringify(view[appearanceKey])) update({ ...view, [appearanceKey]: appearance })
        }} onScene={setManifest} selected={selected}
        onPick={(_, hits, intent) => choose(combine(selected, hits, intent))}
        inspectOwner={owner => choose(Object.keys(scene?.owners ?? {}).filter(id => scene?.owners[Number(id)] === owner).map(Number))}
        describeOwner={owner => 'Same feature · ' + owner.slice(0, 8)}
        style={{ ...style, ...scale, particlePath: path }} setStyle={setStyle} record
        geometry={() => update({ ...view, surface: undefined })} />
    </div>
    {ray && currentRow && <section aria-label="Ray profile">
      <div className="report-tools">
        <label>Ray sample{' '}
          <input type="range" min={1} max={ray.length} value={sample + 1}
            onChange={e => selectSample(e.target.valueAsNumber - 1)} />
          {sample + 1} / {ray.length}
        </label>
        {interactions && <label>Distance axis{' '}
          <select value={opticalDistance ? 'optical' : 'geometric'} onChange={e => update({ ...view,
            rayDistance: e.target.value === 'optical' ? 'optical' : undefined })}>
            <option value="geometric">Geometric path</option>
            <option value="optical">Optical path</option>
          </select>
        </label>}
        <button type="button" onClick={saveRay}>Export ray CSV</button>
      </div>
      <XYChart key={history} series={series} active={sample} select={selectSample} unit="mW"
        logarithmic={false} argument={opticalDistance ? 'Optical path' : 'Geometric path'} argumentUnit="mm" label="Ray power" markSamples />
      {marks.length > 0 && <div className="report-tools">
        <span>{interactions ? 'Recorded interactions' : 'Turns ≥ 1°'} · {marks.length}</span>
        <button type="button" disabled={previous === undefined}
          onClick={() => previous !== undefined && selectSample(previous)}>Previous {jump}</button>
        <button type="button" disabled={next === undefined}
          onClick={() => next !== undefined && selectSample(next)}>Next {jump}</button>
      </div>}
      {currentInteraction && <p><strong>{describeEvent(currentInteraction)}</strong>
        {' · '}{fmt(currentInteraction.opticalPath * 1000)} mm optical path</p>}
      <p><strong>{fmt(currentRow.distance * 1000)} mm</strong> of {fmt(rows[rows.length - 1].distance * 1000)} mm
        {' · '}{fmt(currentRow.power * 1000)} mW
        {currentRow.ratio !== null && <> · {fmt(currentRow.ratio * 100)}% of previous</>}</p>
      <p>Position ({ray[sample].slice(0, 3).map(fmt).join(', ')}) m</p>
      {currentRow.direction && <p>Incoming ({currentRow.direction.map(fmt).join(', ')})
        {currentRow.turn !== null && <> · Turn {fmt(currentRow.turn)}°</>}</p>}
      <small>{interactions ? 'Optical path integrates the refractive index along the finite traced segments.' :
        'Batch packet after each event. This archive records position and power. Direction changes alone do not identify the interaction.'}</small>
      <details onToggle={e => setShowRows(e.currentTarget.open)}>
        <summary>Ray samples · {fmt(report.wavelengths_nm[rayBand])} nm</summary>
        <div className="report-scroll profile-table">
          <table><thead><tr><th>Sample</th><th>Path (mm)</th><th>Packet (mW)</th><th>Turn (°)</th>
            {interactions && <><th>Optical path (mm)</th><th>Interaction</th></>}</tr></thead>
            <tbody>{showRows && rows.map((r, i) => <tr key={i} aria-current={sample === i}>
              <td><button type="button" onClick={() => selectSample(i)}>{i+1}</button></td>
              <td>{fmt(r.distance * 1000)}</td><td>{fmt(r.power * 1000)}</td>
              <td>{r.turn === null ? '—' : fmt(r.turn)}</td>
              {interactions && <><td>{fmt(interactions[i].opticalPath * 1000)}</td><td>{describeEvent(interactions[i])}</td></>}
            </tr>)}</tbody>
          </table>
        </div>
      </details>
    </section>}
    </div>
    {totals && <p aria-live="polite">
      {detector ? 'Detector integral' : 'Exterior integral'} <strong>{fmt(totals.power)} W</strong> · Batch standard error {fmt(totals.error)} W
      {' · '}{scene.triangles} triangles · {fmt(totals.area)} m²
    </p>}
    {detector && <div className="report-tools">
      <p>{detector.label}{['forward','backward','net'].includes(detector.measurement) &&
        <> · Reference axis ({detector.axis.map(fmt).join(', ')})</>}</p>
      <button type="button" onClick={exportDetector}>Export detector CSV</button>
    </div>}
    {!isDetector && scene?.radiantBoundaries && <div className="report-tools">
      <button type="button" disabled={!selected.length || selected.length > 128}
        onClick={() => analyze(selected)}>Surface photochemistry…</button>
      {selected.length ? <button onClick={() => choose([])}>Clear selection ({selected.length})</button> :
        <small>Pick surfaces in the view or in the boundary table.</small>}
      {!!selected.length && <small>{selected.length > 128 ? 'Select up to 128 boundaries.' :
        'Uses absorbed energy in all bands on the selected boundaries.'}</small>}
    </div>}
    {scene?.radiantBoundaries && <details>
      <summary>Power by boundary · {scene.radiantBoundaries.length} {isDetector ? 'detector' : 'exterior'}{' '}
        {scene.radiantBoundaries.length === 1 ? 'boundary' : 'boundaries'}</summary>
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
    {!isDetector && <OpticalPaths client={client} run={job.run} artifact={artifact} report={report} view={view.paths}
      update={paths => update({...view, paths})} />}
    <small>{detector ? 'Each triangle shows the detector response applied to its archived ray crossings, divided by its area.' :
      <>Values are constant on each native triangle. Incident power counts repeated reflections.
        Stored rays are sampled in the first active band ({fmt(report.wavelengths_nm[rayBand])} nm), drawn through surfaces for inspection.</>}</small>
  </section>
}
