import { download } from './api'
import { coverage, type OpticalView, type Volume } from './opticalGrid'

const fmt = (v: number) => Number(v.toPrecision(6)).toString()

export function ExposureDistribution({ data, view, update, unit, run, artifact, wavelength, bandEdges }: {
  data: Volume; view: OpticalView; update: (next: OpticalView) => void
  unit: string; run: string; artifact: string; wavelength?: number; bandEdges?: number[] | null
}) {
  const stats = data.distribution
  if (!stats) return null
  const { bin_edges: edges, frequency, histogram_cdf: cdf } = stats
  const peak = Math.max(...frequency)
  const threshold = view.threshold
  const fraction = threshold === undefined ? undefined : coverage(data, view, threshold)
  const pct = (x: number) => fmt(x * 100) + '%'
  function csv() {
    const header = 'run,artifact,quantity,unit,band_index,centre_nm,lower_nm,upper_nm,duration_s,lower,upper,volume_fraction,cumulative_fraction'
    const rows = frequency.map((y, i) => [run, artifact, data.quantity === 'fluence_rate' ? 'fluence' : 'absorbed_energy_density',
      unit, data.band, wavelength, data.band === null ? null : bandEdges?.[data.band],
      data.band === null ? null : bandEdges?.[data.band + 1], data.duration_s, edges[i], edges[i+1], y, cdf[i]].join(','))
    download(new Blob([[header, ...rows].join('\n')], { type: 'text/csv' }), run + '-exposure-distribution.csv')
  }
  return <section aria-label="Exposure distribution">
    <div className="report-tools">
      <h4>Exposure distribution · {fmt(data.duration_s!)} s</h4>
      <button onClick={csv}>Export distribution CSV</button>
    </div>
    <p>Mean {fmt(stats.mean)} {unit} · Optical SE {fmt(stats.mean_optical_se)} {unit} · Median {fmt(stats.median)} {unit}</p>
    <div className="exposure-bars" role="group" aria-label="Grid volume fraction by interval">
      {frequency.map((value, i) => {
        const label = fmt(edges[i]) + ' – ' + fmt(edges[i+1]) + ' ' + unit + ' · ' + pct(value) +
          ' of grid · ' + pct(cdf[i]) + ' cumulative'
        return <button key={i} aria-label={label} title={label} aria-pressed={threshold === edges[i]}
          onClick={() => update({ ...view, threshold: edges[i] })}>
          <span style={{ height: (100 * value / peak) + '%' }} />
        </button>
      })}
    </div>
    <div className="report-tools">
      <small>{fmt(edges[0])} {unit}</small><small>Peak bin · {pct(peak)}</small><small>{fmt(edges.at(-1)!)} {unit}</small>
    </div>
    <form className="report-tools" key={String(threshold)} onSubmit={e => {
      e.preventDefault()
      update({ ...view, threshold: (e.currentTarget.elements.namedItem('cutoff') as HTMLInputElement).valueAsNumber })
    }}>
      <label>Threshold ({unit}) <input type="number" name="cutoff" step="any" required min="0"
        placeholder="Enter a value" defaultValue={threshold} /></label>
      <button type="submit">Apply threshold</button>
      {fraction && <button type="button" onClick={() => update({ ...view, threshold: undefined })}>Clear threshold</button>}
    </form>
    {fraction && <p role="status">At or above {fmt(threshold!)} {unit} · <strong>{pct(fraction.total)} of grid</strong> · {pct(fraction.slice)} of slice</p>}
    <small>Choose a bin to use its lower edge. Grey marks voxel means below the threshold. The grid includes void space.
      Fractions use the estimated means and exclude uncertainty in the threshold crossing.</small>
  </section>
}
