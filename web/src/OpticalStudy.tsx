import { useState } from 'react'
import type { OpticalSettings } from '../../experiments/p2/contracts'

export type TraceSettings = Omit<OpticalSettings, 'op' | 'study'>
export type TraceReport = {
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
  study,
  locked,
  dirty,
  commit,
}: {
  settings: TraceSettings
  study: string
  locked: boolean
  dirty: (v: boolean) => void
  commit: (change: OpticalSettings) => Promise<void>
}) {
  const [scoring, setScoring] = useState(settings.exposure?.scoring || '')
  const [automatic, setAutomatic] = useState(!!settings.interval)
  const [rows, setRows] = useState(settings.lines.map((line) => ({ ...line })))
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
      onChange={() => dirty(true)}
      onSubmit={(event) => {
        event.preventDefault()
        const data = new FormData(event.currentTarget)
        const read = (key: string) => Number(data.get(key))
        const lines = rows.map((_, i) => ({
          wavelength_nm: read('wave' + i),
          weight: read('weight' + i),
          absorption_per_m: read('abs' + i),
        }))
        if (lines.some((line, i) => i > 0 && line.wavelength_nm <= lines[i - 1].wavelength_nm))
          return setIssue('Enter increasing wavelengths without duplicates.')
        if (read('packets') % read('batches'))
          return setIssue('Choose a packet count divisible by the number of batches.')
        const grid: TraceSettings['grid'] = [read('x'), read('y'), read('z')]
        if (grid[0] * grid[1] * grid[2] > 65536) return setIssue('Use at most 65,536 fluence cells.')
        setIssue('')
        void commit({
          op: 'configure-optics',
          study,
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
          mesh_size: read('mesh_size'),
        })
      }}
    >
      <fieldset disabled={locked}>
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
              Use up to 16 bands within the sample range. Absorption is interpolated at each band centre.
              Measured ray tables require discrete wavelengths.
            </p>
          </fieldset>
        )}
        <p>Surface and region sources share the spectrum. Absorption applies throughout the medium.</p>
        {rows.map((row, i) => (
          <fieldset key={i}>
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
            <label>
              Absorption (1/m)
              <input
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
            onClick={() => {
              setRows([
                ...rows,
                {
                  wavelength_nm: rows[rows.length - 1].wavelength_nm + 100,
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
        <h4>Sampling and optical mesh</h4>
        {controls.map(([key, label, min, max]) => (
          <label key={key}>
            {label}
            <input name={key} type="number" required min={min} max={max} defaultValue={settings[key]} />
          </label>
        ))}
        <h4>Independent fluence grid</h4>
        {['x', 'y', 'z'].map((axis, i) => (
          <label key={axis}>
            Cells along {axis}
            <input type="number" required name={axis} min={1} max={128} defaultValue={settings.grid[i]} />
          </label>
        ))}
        {issue && <p role="alert">{issue}</p>}
        <button type="submit">Apply ray settings</button>
      </fieldset>
    </form>
  )
}

export function OpticalReport({ report }: { report: TraceReport }) {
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
      <h4>Ray power balance</h4>
      {report.wavelengths_nm.map((w, i) => (
        <p key={i}>
          {report.edges_nm && (
            <>
              {report.edges_nm[i]}–{report.edges_nm[i + 1]} nm · centre{' '}
            </>
          )}
          {w} nm · {report.emitted_W[i].toPrecision(7)} W emitted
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
