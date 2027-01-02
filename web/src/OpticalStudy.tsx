import { DesignForm, readDesign, type DesignOptions, type DesignResult } from './OpticalDesign'
import { useEffect, useState, useMemo } from 'react'
import { SpectrumChart } from './OpticalSamples'
import { EmitterPowers, type SourcePowers } from './EmitterSpectrum'
import { EngineeringField } from './EngineeringForm'
import { DomainAbsorption, type AbsorbedSpectrum } from './DomainAbsorption'
import type { DomainOpticalView } from './opticalGrid'
import { download, explain, type Client } from './api'
import { csvCell } from './analysisReport'
import { describe, XYChart } from './ScientificChart'
import { parseLossRows } from './materials'
import type { OpticalLoss, OpticalSettings } from '../../experiments/p2/contracts'

export type TraceSettings = Omit<OpticalSettings, 'op' | 'study'>
export type TraceReport = {
  search?: DesignResult
  emitters?: { label: string; domain: number; boundaries: number[] }[]
  sources?: SourcePowers[]
  loss?: Pick<OpticalLoss, 'quantity' | 'citation'> & { absorption_per_m: number[] }
  exposure?: {
    label: string
    duration_s: number
    file: string
    quantity: string
    unit: string
    weighting: string
    mean: number
    mean_optical_se: number
    minimum: number
    maximum: number
    percentiles: Record<string, number>
    bin_edges: number[]
    frequency: number[]
  }[]
  balance: {
    emitted_W: number
    escaped_W: number
    volume_absorbed_W: number
    surface_absorbed_W: number
    closure_W: number
    event_limited_W: number
    numerically_lost_W: number
  }
  detectors: {
    label: string
    measurement: string
    power: number
    area_m2: number
    standard_error: number
  }[]
  wavelengths_nm: number[]
  edges_nm?: number[] | null
  emitted_W: number[]
  fluence_W_m2: { minimum: number; maximum: number; max_standard_error: number }
}

export function OpticalStudy({
  settings,
  design,
  study,
  locked,
  dirty,
  commit,
}: {
  design?: DesignOptions
  settings: TraceSettings
  study: string
  locked: boolean
  dirty: (v: boolean) => void
  commit: (change: OpticalSettings) => Promise<void>
}) {
  const [scoring, setScoring] = useState(settings.exposure?.scoring || '')
  const [automatic, setAutomatic] = useState(!!settings.interval)
  const [rows, setRows] = useState(settings.lines.map((line) => ({ ...line })))
  const [mode, setMode] = useState<OpticalLoss['quantity'] | 'lines'>(settings.loss?.quantity ?? 'lines')
  const [drafts, setDrafts] = useState(() => {
    const saved = settings.loss
    const blank = { citation: '', text: '' }
    return {
      absorption_per_m: blank,
      kappa: blank,
      ...(saved && {
        [saved.quantity]: {
          citation: saved.citation,
          text: saved.samples_nm.map((row) => row.join('\t')).join('\n'),
        },
      }),
    }
  })
  const draft = mode === 'lines' ? undefined : drafts[mode]
  const table = useMemo(() => {
    if (!draft?.text.trim()) return {}
    try {
      return { rows: parseLossRows(draft.text) }
    } catch (e) {
      return { error: (e as Error).message }
    }
  }, [draft?.text])
  const [issue, setIssue] = useState('')
  const controls = [
    ['packets', 'Packets', 100, 1000000],
    ['batches', 'Independent batches', 2, 64],
    ['threads', 'CPU threads', 1, 2],
    ['seed', 'Random seed', 1, 2147483647],
    ['mesh_size', 'Mesh size (1 fine to 9 coarse)', 1, 9],
  ] as const
  return (
    <form
      className="scienceFields"
      onChange={(e) => {
        if (!(e.target as HTMLElement).closest('.mlSpectrum')) {
          dirty(true)
          setIssue('')
        }
      }}
      onSubmit={(event) => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        const read = (key: string) => Number(data.get(key))
        const lines = rows.map((_, i) => ({
          wavelength_nm: read('wave' + i),
          weight: read('weight' + i),
          absorption_per_m: mode === 'lines' ? read('abs' + i) : 0,
        }))
        if (lines.some((line, i) => i > 0 && line.wavelength_nm <= lines[i - 1].wavelength_nm))
          return setIssue('Enter increasing wavelengths without duplicates.')
        if (read('packets') % read('batches'))
          return setIssue('Choose a packet count divisible by the number of batches.')
        let loss: OpticalLoss | null = null
        if (mode !== 'lines') {
          const citation = drafts[mode].citation.trim()
          if (!citation) return setIssue('Add a source for the loss data.')
          if (!table.rows) return setIssue(table.error || 'Paste the loss table.')
          const lo = automatic ? read('minimum_nm') : lines[0].wavelength_nm
          const hi = automatic ? read('maximum_nm') : lines.at(-1)!.wavelength_nm
          if (lo < table.rows[0][0] || hi > table.rows.at(-1)![0])
            return setIssue(
              'The loss table must cover ' + lo + '–' + hi + ' nm. Extend it or adjust the spectrum.',
            )
          loss = { quantity: mode, citation, samples_nm: table.rows }
        }
        const grid: TraceSettings['grid'] = [read('x'), read('y'), read('z')]
        if (grid[0] * grid[1] * grid[2] > 65536) return setIssue('Use at most 65,536 fluence cells.')
        const search = readDesign(data, design)
        if (typeof search === 'string') return setIssue(search)
        setIssue('')
        void commit({
          search,
          op: 'configure-optics',
          study,
          loss,
          exposure: scoring
            ? {
                duration_s: read('duration_s'),
                scoring: scoring === 'detectors' ? 'detectors' : scoring === 'cells' ? 'cells' : 'voxels',
                quantity:
                  scoring === 'detectors'
                    ? data.get('dose_quantity') === 'incident'
                      ? 'incident'
                      : 'absorbed_surface'
                    : data.get('dose_quantity') === 'fluence'
                      ? 'fluence'
                      : 'absorbed_volume',
              }
            : null,
          interval: automatic
            ? {
                minimum_nm: read('minimum_nm'),
                maximum_nm: read('maximum_nm'),
                width_nm: read('width_nm'),
                interpretation: data.get('interpretation') === 'lines' ? 'lines' : 'density',
                reference: data.get('reference') === 'interval' ? 'interval' : 'full',
              }
            : null,
          lines: [lines[0], ...lines.slice(1)],
          grid,
          packets: read('packets'),
          batches: read('batches'),
          seed: read('seed'),
          threads: read('threads') === 1 ? 1 : 2,
          path_depth: read('path_depth'),
          mesh_size: read('mesh_size'),
        })
      }}
    >
      <fieldset className="engineering-form property-series" disabled={locked}>
        <legend>Source spectrum</legend>
        <label>
          <input type="checkbox" checked={automatic} onChange={(e) => setAutomatic(e.target.checked)} />
          Automatic wavelength bands
        </label>
        {automatic && (
          <fieldset>
            <legend>Study interval</legend>
            <label>
              Source samples
              <select name="interpretation" defaultValue={settings.interval?.interpretation ?? 'density'}>
                <option value="density">Piecewise linear density</option>
                <option value="lines">Discrete lines</option>
              </select>
            </label>
            <label>
              Specified power applies to
              <select name="reference" defaultValue={settings.interval?.reference ?? 'full'}>
                <option value="full">Full spectrum</option>
                <option value="interval">Selected interval</option>
              </select>
            </label>
            {(
              [
                ['minimum_nm', 'Minimum wavelength'],
                ['maximum_nm', 'Maximum wavelength'],
                ['width_nm', 'Maximum band width'],
              ] as const
            ).map(([key, label]) => (
              <label key={key}>
                {label} (nm)
                <input
                  required
                  type="number"
                  min="0.000001"
                  max="100000"
                  step="any"
                  name={key}
                  defaultValue={settings.interval?.[key]}
                />
              </label>
            ))}
            <p>
              Use up to 16 bands within the sample range. Material properties are evaluated at each band
              centre. Measured ray tables require discrete wavelengths.
            </p>
          </fieldset>
        )}
        <p>Surface and region sources use this spectrum by default. An individual source can define its own spectrum on the same study bands.</p>
        <label>
          Background absorption
          <select value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
            <option value="lines">Absorption per source sample</option>
            <option value="absorption_per_m">Absorption μₐ (1/m) from table</option>
            <option value="kappa">Extinction κ (1) from table</option>
          </select>
        </label>
        {rows.map((row, i) => (
          <fieldset key={i} className="series-entry">
            <legend>
              {automatic ? 'Sample' : 'Line'} {i + 1}
            </legend>
            <label>
              Wavelength (nm)
              <input
                name={'wave' + i}
                type="number"
                required
                min="0.000001"
                max="100000"
                step="any"
                defaultValue={row.wavelength_nm}
              />
            </label>
            <label>
              {automatic ? 'Relative sample weight' : 'Relative power'}
              <input
                name={'weight' + i}
                type="number"
                required
                min={automatic ? '0' : '1e-12'}
                max="1e9"
                step="any"
                defaultValue={row.weight}
              />
            </label>
            <label style={mode === 'lines' ? undefined : { display: 'none' }}>
              Absorption (1/m)
              <input
                disabled={mode !== 'lines'}
                name={'abs' + i}
                type="number"
                required
                min="0"
                max="1e9"
                step="any"
                defaultValue={row.absorption_per_m}
              />
            </label>
          </fieldset>
        ))}
        {rows.length < 16 && (
          <button
            type="button"
            onClick={event => {
              const last = event.currentTarget.form?.elements.namedItem('wave' + (rows.length - 1))
              const wavelength = last instanceof HTMLInputElement && last.valueAsNumber > 0
                ? last.valueAsNumber : rows[rows.length - 1].wavelength_nm
              setRows([
                ...rows,
                {
                  wavelength_nm: wavelength + 100,
                  weight: 1,
                  absorption_per_m: 0,
                },
              ])
              dirty(true)
            }}
          >
            {automatic ? 'Add sample' : 'Add spectral line'}
          </button>
        )}
        {rows.length > 1 && (
          <button
            type="button"
            onClick={() => {
              setRows(rows.slice(0, -1))
              dirty(true)
            }}
          >
            {automatic ? 'Remove last sample' : 'Remove last line'}
          </button>
        )}
        {mode !== 'lines' && draft && (
          <fieldset>
            <legend>Bulk optical loss</legend>
            <label>
              Data source
              <input
                required
                maxLength={480}
                value={draft.citation}
                onChange={(e) => setDrafts({ ...drafts, [mode]: { ...draft, citation: e.target.value } })}
              />
            </label>
            <label>
              {mode === 'kappa' ? 'Wavelength (nm), κ (1)' : 'Wavelength (nm), μₐ (1/m)'}
              <textarea
                required
                rows={4}
                spellCheck={false}
                value={draft.text}
                onChange={(e) => setDrafts({ ...drafts, [mode]: { ...draft, text: e.target.value } })}
              />
            </label>
            <small>
              Paste two columns without headers in increasing wavelength order. Linear interpolation only.
              {mode === 'kappa' && ' μₐ = 4πκ/λ with λ in metres. Interfaces still use real n.'}
            </small>
            {table.error && <p role="alert">{table.error}</p>}
            {table.rows && (
              <SpectrumChart
                key={mode}
                samples={{ columns: [mode], rows: table.rows }}
                unit="nm"
                property={
                  mode === 'kappa'
                    ? { label: 'Extinction κ', unit: '1' }
                    : { label: 'Absorption μₐ', unit: '1/m' }
                }
                ariaLabel="Bulk loss spectrum"
                fileName={mode}
                sampleLabel="Input samples"
              />
            )}
          </fieldset>
        )}
        <fieldset>
          <legend>Static optical dose</legend>
          <label>
            Exposure scoring
            <select value={scoring} onChange={(e) => setScoring(e.target.value)}>
              <option value="">Off</option>
              <option value="cells">Optical tetrahedra</option>
              <option value="voxels">Measurement voxels</option>
              <option value="detectors">Detector faces</option>
            </select>
          </label>
          {scoring && (
            <>
              <label>
                Irradiation duration (s)
                <input
                  type="number"
                  name="duration_s"
                  min="1e-12"
                  max="1e12"
                  required
                  step="any"
                  defaultValue={settings.exposure?.duration_s ?? 1}
                />
              </label>
              <label>
                Exposure quantity
                <select key={scoring} name="dose_quantity" defaultValue={settings.exposure?.quantity}>
                  {scoring === 'detectors' ? (
                    <>
                      <option value="incident">Incident radiant exposure</option>
                      <option value="absorbed_surface">Absorbed energy per area</option>
                    </>
                  ) : (
                    <>
                      <option value="fluence">Radiant exposure</option>
                      <option value="absorbed_volume">Absorbed energy per volume</option>
                    </>
                  )}
                </select>
              </label>
              <p>
                {scoring === 'detectors'
                  ? 'Each detector defines a separate face selection. Exposure includes both sides and repeated crossings.'
                  : scoring === 'voxels'
                    ? 'Includes the full volume of each voxel, even outside the material.'
                    : 'Average over the optical domain.'}
              </p>
            </>
          )}
        </fieldset>
        {design && <DesignForm options={design} saved={settings.search} />}
        <h4>Sampling and optical mesh</h4>
        {controls.map(([key, label, min, max]) => (
          <label key={key}>
            {label}
            <input name={key} type="number" required min={min} max={max} defaultValue={settings[key]} />
          </label>
        ))}
        <EngineeringField label="Path sorting depth" hint="Maximum recorded events per sequence. Enter 0 to disable path tallies.">
          <input name="path_depth" type="number" required min={0} max={256} defaultValue={settings.path_depth ?? 16} />
        </EngineeringField>
        <h4>Independent fluence grid</h4>
        {['x', 'y', 'z'].map((axis, i) => (
          <label key={axis}>
            Cells along {axis}
            <input type="number" required name={axis} min={1} max={128} defaultValue={settings.grid[i]} />
          </label>
        ))}
        {issue && <p role="alert">{issue}</p>}
        <button type="submit" className="primary">Apply ray settings</button>
      </fieldset>
    </form>
  )
}

type MaterialSpectrum = {
  domain: number
  label: string
  provenance: string
  loss?: Pick<OpticalLoss, 'quantity' | 'citation'> | null
  scattering_source?: string
  coefficients: [number, number, number, number][]
  absorbed?: AbsorbedSpectrum
}
type MediumReport = { media: MaterialSpectrum[]; emitted_band_W: number[]; result_identity: string; batches: number }

function OpticalCoefficients({ domain, run, artifact, identity, wavelength, edges, band, select }: {
  domain: MaterialSpectrum
  run: string
  artifact: string
  identity: string
  wavelength: number[]
  edges?: number[] | null
  band: number
  select: (band: number) => void
}) {
  const rows = domain.coefficients.map(([index, absorption, scattering, asymmetry]) => {
    const extinction = absorption + scattering
    return { index, absorption, scattering, asymmetry, extinction, albedo: extinction > 0 ? scattering / extinction : null }
  })
  const selected = rows[band] ? band : 0
  const coefficients = [['absorption', 'Absorption μₐ'], ['scattering', 'Scattering μₛ'], ['extinction', 'Extinction μₜ']] as const
  function exportCSV() {
    const lines = rows.map((row, i) => [run, artifact, identity, domain.domain,
      wavelength[i], edges?.[i], edges?.[i + 1], row.index, row.absorption, row.scattering,
      row.extinction, row.albedo, row.asymmetry, domain.provenance, domain.loss?.citation, domain.scattering_source]
      .map(value => csvCell(value ?? null)).join(','))
    download(new Blob([
      'run,artifact,result,domain,wavelength_nm,lower_nm,upper_nm,n,absorption_per_m,scattering_per_m,extinction_per_m,single_scattering_albedo,g,index_source,loss_source,scattering_source\n',
      lines.join('\n'),
    ], { type: 'text/csv' }), run + '-domain-' + domain.domain + '-optical-coefficients.csv')
  }
  return <>
    <div className="report-tools">
      <h4>Optical coefficients in domain {domain.domain}</h4>
      <button type="button" onClick={exportCSV}>Export optical coefficients CSV</button>
    </div>
    <XYChart series={coefficients.map(([key, label]) => ({
      label, samples: rows.map((row, i) => ({ coordinate: wavelength[i], value: row[key] })),
    }))} logarithmic={false} markSamples active={selected} select={select}
      argument={edges ? 'Band centre' : 'Wavelength'} argumentUnit="nm" unit="1/m"
      ordinate="Optical coefficients" label="Domain optical coefficients" />
    <div className="scientificTable" role="region" aria-label="Domain optical spectrum" tabIndex={0}>
      <table>
        <thead><tr>
          <th scope="col">{edges ? 'Band' : 'λ'} (nm)</th><th scope="col">Index n</th>
          <th scope="col">Abs. μₐ (1/m)</th><th scope="col">Scat. μₛ (1/m)</th>
          <th scope="col">Ext. μₜ (1/m)</th><th scope="col">Albedo</th><th scope="col">g</th>
        </tr></thead>
        <tbody>{rows.map((row, i) => <tr key={wavelength[i]}>
          <th scope="row"><button type="button" aria-pressed={selected === i} onClick={() => select(i)}>
            {edges ? describe(edges[i]) + '–' + describe(edges[i + 1]) : describe(wavelength[i])}
          </button></th>
          <td>{describe(row.index)}</td><td>{describe(row.absorption)}</td><td>{describe(row.scattering)}</td>
          <td>{describe(row.extinction)}</td><td>{row.albedo === null ? '—' : describe(row.albedo)}</td><td>{describe(row.asymmetry)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    {domain.provenance && <p>Refractive index source · {domain.provenance}</p>}
    {domain.loss && <p>{domain.loss.quantity === 'kappa' ? 'Imaginary index κ' : 'Absorption'} source · {domain.loss.citation}</p>}
    {domain.scattering_source && <p>Scattering source · {domain.scattering_source}</p>}
    <small>μₜ = μₐ + μₛ. Single-scattering albedo is μₛ / μₜ where μₜ is positive.</small>
  </>
}

export function DomainOpticalProperties({ client, run, artifact, wavelength, edges, view, update, preferredMedium }: {
  client: Client
  run: string
  artifact: string
  wavelength: number[]
  edges?: number[] | null
  view?: DomainOpticalView
  update?: (value: DomainOpticalView) => void
  preferredMedium?: string
}) {
  const [local, setLocal] = useState<DomainOpticalView>({})
  const settings = view ?? local
  const open = !!settings.open
  const [report, setReport] = useState<MediumReport>()
  const [issue, setIssue] = useState('')
  const [retry, retryLoad] = useState(0)
  function patch(change: DomainOpticalView) {
    if (update) update({ ...settings, ...change })
    else setLocal({ ...settings, ...change })
  }
  useEffect(() => {
    if (!open || report) return
    const request = new AbortController()
    setIssue('')
    client.query<MediumReport>({ op: 'optical-media', run, artifact }, request.signal)
      .then(result => { if (!request.signal.aborted) setReport(result) })
      .catch(reason => { if (!request.signal.aborted) setIssue(explain(reason)) })
    return () => request.abort()
  }, [artifact, client, run, open, report, retry])
  const domain = report?.media.find(medium => medium.domain === settings.domain)
    ?? report?.media.find(medium => medium.label === preferredMedium) ?? report?.media[0]
  return <details open={open} onToggle={event => {
    if (open !== event.currentTarget.open) patch({ open: event.currentTarget.open })
  }}>
    <summary>Domain optical properties</summary>
    {issue && <p role="alert">{issue} <button type="button" onClick={() => retryLoad(retry + 1)}>Retry</button></p>}
    {open && !report && !issue && <p role="status">Reading archived material properties…</p>}
    {domain && report && <><EngineeringField label="Optical domain">
      <select value={domain.domain} onChange={event => patch({ domain: Number(event.target.value) })}>
        {report.media.map(medium => <option key={medium.domain} value={medium.domain}>
          {medium.label} · Domain {medium.domain}
        </option>)}
      </select>
    </EngineeringField>
    {domain.absorbed && <EngineeringField label="Domain report">
      <select value={settings.absorption ? 'absorption' : 'properties'}
        onChange={event => patch({ absorption: event.target.value === 'absorption' })}>
        <option value="properties">Optical coefficients</option>
        <option value="absorption">Volume absorption</option>
      </select>
    </EngineeringField>}
    {settings.absorption && domain.absorbed ?
      <DomainAbsorption key={domain.domain} run={run} artifact={artifact} identity={report.result_identity} domain={domain.domain}
        absorbed={domain.absorbed} emitted={report.emitted_band_W} wavelength={wavelength} edges={edges} batches={report.batches}
        band={settings.band ?? 0} select={band => patch({ band })} /> :
      <OpticalCoefficients key={domain.domain} domain={domain} run={run} artifact={artifact}
        identity={report.result_identity} wavelength={wavelength} edges={edges} band={settings.band ?? 0}
        select={band => patch({ band })} />}
    </>}
  </details>
}

export function OpticalReport({ report, source }: {
  report: TraceReport
  source?: { client: Client; run: string; artifact: string }
}) {
  const b = report.balance
  const grid = report.fluence_W_m2
  return (
    <section aria-label="Optical power balance">
      <h4>Detector measurements</h4>
      {report.detectors.length === 0 && <p>No detectors assigned.</p>}
      {report.detectors.map((d, i) => (
        <div key={i}>
          <p>
            {d.label} · {d.measurement} · {d.power.toPrecision(8)} W
          </p>
          <small>
            Standard error {d.standard_error.toExponential(3)} W · area {d.area_m2.toPrecision(6)} m²
          </small>
        </div>
      ))}
      {report.exposure?.map((d) => (
        <section key={d.file} aria-label="Optical dose">
          <h4>
            {d.quantity} · {d.duration_s} s
          </h4>
          <p>
            {d.label} · weighted by {d.weighting}
          </p>
          <p>
            Mean {d.mean.toPrecision(7)} {d.unit}
          </p>
          <p>
            Optical standard error {d.mean_optical_se.toExponential(3)} {d.unit}
          </p>
          <small>
            Includes batch uncertainty across all bands. Excludes spatial and spectral discretization
            errors.
          </small>
          <p>
            Range {d.minimum.toPrecision(5)}–{d.maximum.toPrecision(5)} {d.unit}
          </p>
          <details>
            <summary>Weighted distribution</summary>
            {Object.entries(d.percentiles).map(([name, v]) => (
              <p key={name}>
                {name} · {v.toPrecision(6)} {d.unit}
              </p>
            ))}
            <table>
              <thead>
                <tr>
                  <th>Interval ({d.unit})</th>
                  <th>Weight</th>
                </tr>
              </thead>
              <tbody>
                {d.frequency.map((v, i) => (
                  <tr key={i}>
                    <td>
                      {d.bin_edges[i].toPrecision(6)}–{d.bin_edges[i + 1].toPrecision(6)}
                    </td>
                    <td>{(v * 100).toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </section>
      ))}
      {source && <DomainOpticalProperties key={source.artifact} {...source} wavelength={report.wavelengths_nm} edges={report.edges_nm} />}
      <h4>Ray power balance</h4>
      {!!report.sources?.length && <EmitterPowers key={source?.artifact} sources={report.sources}
        wavelengths={report.wavelengths_nm} edges={report.edges_nm} address={source} />}
      {report.emitters?.map((emitter, index) => <p key={index}>
        {emitter.label} · Emits into domain {emitter.domain} · Faces {emitter.boundaries.join(', ')}
      </p>)}
      {report.loss && (
        <p>
          Background bulk loss from {report.loss.quantity === 'kappa' ? 'κ' : 'μₐ'} · {report.loss.citation}
        </p>
      )}
      {report.wavelengths_nm.map((w, i) => (
        <p key={i}>
          {report.edges_nm && (
            <>
              {report.edges_nm[i]}–{report.edges_nm[i + 1]} nm · centre{' '}
            </>
          )}
          {w} nm · {report.emitted_W[i].toPrecision(7)} W emitted
          {report.loss && <> · μₐ {report.loss.absorption_per_m[i].toPrecision(6)} 1/m</>}
        </p>
      ))}
      <p>Emitted · {b.emitted_W.toPrecision(8)} W</p>
      <p>Absorbed in medium · {b.volume_absorbed_W.toPrecision(8)} W</p>
      <p>Absorbed at surfaces · {b.surface_absorbed_W.toPrecision(8)} W</p>
      <p>Escaped · {b.escaped_W.toPrecision(8)} W</p>
      <p>Event limit · {b.event_limited_W.toExponential(3)} W</p>
      <p>Numerical loss · {b.numerically_lost_W.toExponential(3)} W</p>
      <p>Closure residual · {b.closure_W.toExponential(3)} W</p>
      <h4>Grid fluence rate</h4>
      <p>
        {grid.minimum.toPrecision(7)} to {grid.maximum.toPrecision(7)} W/m²
      </p>
      <p>Maximum standard error · {grid.max_standard_error.toExponential(3)} W/m²</p>
    </section>
  )
}
