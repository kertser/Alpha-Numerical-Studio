import { useState } from 'react'
import type { OpticalSettings } from '../../experiments/p2/contracts'

export type TraceSettings = Omit<OpticalSettings, 'op' | 'study'>
export type TraceReport = {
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
        <legend>Discrete spectral lines</legend>
        <p>
          All surface sources share these relative power weights. Absorption applies throughout the medium.
        </p>
        {rows.map((row, i) => (
          <fieldset key={i}>
            <legend>Line {i + 1}</legend>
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
              Relative power
              <input
                name={'weight' + i}
                type="number"
                required
                min="1e-12"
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
            Add spectral line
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
            Remove last line
          </button>
        )}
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
      <h4>Ray power balance</h4>
      {report.wavelengths_nm.map((w, i) => (
        <p key={i}>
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
