import { download } from './api'
import { chartScale, displayUnit } from './fieldCatalogue'
import { PropertyFacts } from './EngineeringForm'
import { relativePower } from './opticalGrid'
import { describe, XYChart } from './ScientificChart'

export type AbsorbedSpectrum = {
  volume_m3: number
  mean_W: number
  se_W: number | null
  band_W: number[]
  band_se_W: number[] | null
}

export function DomainAbsorption({ absorbed, run, artifact, identity, domain, wavelength, edges, emitted, batches, band, select }: {
  absorbed: AbsorbedSpectrum
  run: string
  artifact: string
  identity: string
  domain: number
  wavelength: number[]
  edges?: number[] | null
  emitted: number[]
  batches: number
  band: number
  select: (index: number) => void
}) {
  const displayBand = Number.isInteger(band) && band >= 0 && band < wavelength.length ? band : 0
  const [powerUnit, scale] = chartScale('W', Math.max(absorbed.mean_W, ...absorbed.band_W))
  const power = (value: number | null) => value == null ? '—' : describe(value * scale)
  const volume = absorbed.volume_m3
  const fraction = (value: number, reference: number) => {
    const f = relativePower(value, reference)
    return f === null ? '—' : describe(f * 100) + '%'
  }
  function csv() {
    const rows = wavelength.map((centre, i) => [run, artifact, identity, domain, volume, batches,
      centre, edges?.[i], edges?.[i + 1], emitted[i], absorbed.band_W[i], absorbed.band_se_W?.[i],
      relativePower(absorbed.band_W[i], emitted[i]), absorbed.mean_W, absorbed.se_W])
    download(new Blob([
      'run,artifact,result,domain,volume_m3,batch_count,centre_nm,lower_nm,upper_nm,emitted_W,absorbed_W,standard_error_W,absorbed_over_emitted,all_bands_absorbed_W,all_bands_standard_error_W\n',
      rows.map(row => row.join(',')).join('\n'),
    ], { type: 'text/csv' }), run + '-domain-' + domain + '-absorption.csv')
  }
  return <section aria-label="Volume absorption">
    <div className="report-tools">
      <h4>Absorption in domain {domain}</h4>
      <button type="button" onClick={csv}>Export domain absorption CSV</button>
    </div>
    <PropertyFacts rows={[
      ['Absorbed power', power(absorbed.mean_W) + ' ' + powerUnit],
      ['Standard error', absorbed.se_W == null ? '—' : power(absorbed.se_W) + ' ' + powerUnit],
      ['Share of emitted power', fraction(absorbed.mean_W, emitted.reduce((total, value) => total + value, 0))],
      ['Optical mesh volume', describe(volume) + ' ' + displayUnit('m^3')],
      ['Mean absorbed power density', describe(absorbed.mean_W / volume) + ' ' + displayUnit('W/m^3')],
    ]}/>
    <XYChart series={[{ label: 'Domain absorption', samples: wavelength.map((coordinate, i) =>
      ({ coordinate, value: absorbed.band_W[i] * scale })) }]}
      active={displayBand} select={select} ordinate="Absorbed power" unit={powerUnit} argument="Wavelength"
      argumentUnit="nm" label="Domain absorption spectrum" logarithmic={false} markSamples stems />
    <div className="scientificTable" tabIndex={0} role="region" aria-label="Domain absorption by wavelength">
      <table>
        <thead><tr>
          <th scope="col">{edges ? 'Band' : 'Line'} (nm)</th>
          <th scope="col">Absorbed ({powerUnit})</th><th scope="col">Std. error ({powerUnit})</th>
          <th scope="col">Share of band input</th>
        </tr></thead>
        <tbody>{wavelength.map((w, i) => <tr key={w}>
          <th scope="row"><button type="button" aria-pressed={displayBand === i}
            onClick={() => select(i)}>{edges ? describe(edges[i]) + '–' + describe(edges[i+1]) : describe(w)}</button></th>
          <td>{power(absorbed.band_W[i])}</td><td>{power(absorbed.band_se_W?.[i] ?? null)}</td>
          <td>{fraction(absorbed.band_W[i], emitted[i])}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <small>Volume absorption only. Standard errors use {batches} native batches. All-band totals sum bands within each batch.</small>
  </section>
}
