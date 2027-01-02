import { useState } from 'react'
import type { SourceSpectrum } from '../../experiments/p2/contracts'
import { download } from './api'
import { csvCell } from './analysisReport'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import { spectralRows } from './materials'
import { BinnedChart, describe, XYChart } from './ScientificChart'

type Mode = SourceSpectrum['interpretation']
type Draft = { reference: SourceSpectrum['reference']; citation: string; text: string }
type SourceDraft = { mode: 'study' | Mode; tables: Partial<Record<Mode, Draft>> }
const blank: Draft = { reference: 'full', citation: '', text: '' }

export function emitterDraft(saved?: SourceSpectrum | null): SourceDraft {
  if (!saved) return { mode: 'study', tables: {} }
  return { mode: saved.interpretation, tables: { [saved.interpretation]: {
    reference: saved.reference, citation: saved.citation, text: saved.samples_nm.map(row => row.join('\t')).join('\n'),
  } } }
}

function parseSourceRows(text: string, mode: Mode) {
  const samples = spectralRows(text)
  const minimum = mode === 'density' ? 2 : 1
  if (samples.length < minimum || samples.length > 4096) throw Error('Enter '+minimum+'–4096 wavelength and value pairs.')
  for (const [i, row] of samples.entries()) {
    if (row.length !== 2 || row.some(x => !Number.isFinite(x) || x < 0 || x > 1e9) || row[0] <= 0) {
      throw Error('Row '+(i+1)+' needs a positive wavelength and a nonnegative value, both at most 1e9.')
    }
    if (i && row[0] <= samples[i-1][0]) throw Error('Wavelengths must increase at row '+(i+1)+'.')
  }
  if (!samples.some(([,value]) => value > 0)) throw Error('At least one spectral value must be positive.')
  return samples as SourceSpectrum['samples_nm']
}

export function emitterSpectrum(value: SourceDraft): SourceSpectrum | null {
  if (value.mode === 'study') return null
  const draft = value.tables[value.mode] ?? blank
  if (!draft.citation.trim()) throw Error('Identify the data source for this emission spectrum.')
  return { interpretation: value.mode, reference: draft.reference, citation: draft.citation.trim(),
    samples_nm: parseSourceRows(draft.text, value.mode) }
}

export function EmitterSpectrum({ value, change, automatic }: {
  value: SourceDraft; change: (value: SourceDraft) => void; automatic: boolean
}) {
  const [cursor, select] = useState(0)
  const mode = value.mode
  const saved = mode === 'study' ? undefined : value.tables[mode] ?? blank
  function edit(next: Draft) {
    change({ ...value, tables: { ...value.tables, [mode]: next } })
  }
  let parsed: number[][] | undefined
  let issue = ''
  if (saved?.text.trim() && mode !== 'study') {
    try { parsed = parseSourceRows(saved.text, mode) }
    catch (error) { issue = (error as Error).message }
  }
  const density = mode === 'density'
  return <>
    <EngineeringField label="Emission spectrum" stacked>
      <select value={mode} onChange={event => {
        select(0)
        change({ ...value, mode: event.target.value as SourceDraft['mode'] })
      }}>
        <option value="study">Study spectrum</option>
        <option value="lines">Discrete source lines</option>
        <option value="density">Source spectral density</option>
      </select>
    </EngineeringField>
    {saved && <>
      <EngineeringField label="Spectrum data source" stacked>
        <input value={saved.citation} maxLength={480} onChange={event => edit({ ...saved, citation: event.target.value })} />
      </EngineeringField>
      <EngineeringField label="Power refers to" stacked hint={automatic ? 'Use the full spectrum to retain the physical fraction inside the study bands.' : 'Discrete study wavelengths must include every nonzero source line.'}>
        <select value={saved.reference} onChange={event => edit({ ...saved, reference: event.target.value as Draft['reference'] })}>
          <option value="full">Full source spectrum</option>
          <option value="interval">Selected study interval</option>
        </select>
      </EngineeringField>
      {!automatic && (density || saved.reference === 'interval') &&
        <p>Enable automatic spectral bands in Ray Tracing to use this setting.</p>}
      <EngineeringField label={density ? 'Wavelength (nm), relative density (1/nm)' : 'Wavelength (nm), relative line power'}
        hint="Enter one pair per row from a physical radiant spectrum." stacked>
        <textarea rows={4} wrap="off" spellCheck={false} maxLength={262144} value={saved.text}
          onChange={event => { select(0); edit({ ...saved, text: event.target.value }) }} />
      </EngineeringField>
      {issue && <p role="status">{issue}</p>}
      {parsed && <XYChart series={[{ label: 'Source spectrum', samples: parsed.map(([coordinate, value]) => ({coordinate, value})) }]}
        active={Math.min(cursor, parsed.length-1)} select={select}
        ordinate={density ? 'Relative spectral density' : 'Relative line power'} unit={density ? '1/nm' : '1'}
        argument="Wavelength" argumentUnit="nm" label="Authored source spectrum" logarithmic={false} markSamples stems={!density} />}
    </>}
  </>
}

export type SourcePowers = {
  source: string; label: string; kind: string; power_W: number[]; launched_power_W: number
  power_reference: string; representation?: Mode; citation?: string; source_range_nm?: [number, number] | null
  retained_fraction?: number | null; specified_power_W?: number | null; excluded_power_W?: number | null
}

export function EmitterPowers({ sources, wavelengths, edges, address }: {
  sources: SourcePowers[]; wavelengths: number[]; edges?: number[] | null
  address?: { run: string; artifact: string }
}) {
  const [selected, choose] = useState(sources[0].source)
  const [band, selectBand] = useState(0)
  const source = sources.find(row => row.source === selected) ?? sources[0]
  const [unit, scale] = chartScale('W', Math.max(source.launched_power_W, source.specified_power_W ?? 0))
  const power = (v: number) => describe(v*scale)+' '+unit
  const values = source.power_W.map(v => v*scale)
  function exportPower() {
    const header = 'run,artifact,source,label,representation,reference,citation,centre_nm,lower_nm,upper_nm,emitted_W,specified_W,excluded_W,retained_fraction\r\n'
    const rows = wavelengths.map((centre,i) => [address?.run, address?.artifact, source.source, source.label,
      source.representation, source.power_reference, source.citation, centre, edges?.[i], edges?.[i+1], source.power_W[i],
      source.specified_power_W, source.excluded_power_W, source.retained_fraction].map(csvCell).join(','))
    download(new Blob([header,rows.join('\r\n'),'\r\n'], {type:'text/csv'}),
      source.source+'-emitted-spectrum.csv')
  }
  return <details>
    <summary>Emitted power by source</summary>
    <section aria-label="Archived source spectrum">
      <div className="report-tools">
        <EngineeringField label="Source">
          <select value={source.source} onChange={event => { choose(event.target.value); selectBand(0) }}>
            {sources.map(row => <option value={row.source} key={row.source}>{row.label}</option>)}
          </select>
        </EngineeringField>
        <button type="button" onClick={exportPower}>Export source spectrum CSV</button>
      </div>
      <PropertyFacts rows={[
        ['Power convention', source.power_reference],
        ['Launched', power(source.launched_power_W)],
        ...(source.specified_power_W != null ? [['Specified power', power(source.specified_power_W)] as [string,string]] : []),
        ...(source.excluded_power_W != null ? [['Power outside study', power(source.excluded_power_W)] as [string,string]] : []),
        ...(source.citation ? [['Data source', source.citation] as [string,string]] : []),
      ]} />
      {edges ? <BinnedChart edges={edges} heights={values} ordinate={'Emitted power ('+unit+')'}
        quantity="Wavelength band" edgeUnit="nm" caption="Power integrated in each study band"
        formatEdge={value => describe(value)+' nm'} formatHeight={value => describe(value)+' '+unit} />
      : <XYChart series={[{ label: source.label, samples: wavelengths.map((coordinate,i) => ({coordinate,value:values[i]})) }]}
        active={band} select={selectBand} ordinate="Emitted power" unit={unit} argument="Wavelength" argumentUnit="nm"
        label="Emitted source spectrum" logarithmic={false} markSamples stems />}
    </section>
  </details>
}
