import type { OpticalLoss, SpectralCoefficientTable } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'
import { SpectrumChart } from './OpticalSamples'
import { parseLossRows } from './materials'

type LossKind = OpticalLoss['quantity']
type Draft = { citation: string; text: string }
type MediumLossDraft = {
  mode: 'constant' | LossKind
  tables: Partial<Record<LossKind, Draft>>
}

export function initialMediumLoss(saved?: OpticalLoss | null): MediumLossDraft {
  return saved ? {
    mode: saved.quantity,
    tables: { [saved.quantity]: { citation: saved.citation, text: saved.samples_nm.map(row => row.join('\t')).join('\n') } },
  } : { mode: 'constant', tables: {} }
}

export function mediumLossInput(value: MediumLossDraft): OpticalLoss | undefined {
  if (value.mode === 'constant') return
  const table = value.tables[value.mode]
  if (!table?.citation.trim()) throw Error('Add a data source for the optical loss table.')
  return { quantity: value.mode, citation: table.citation.trim(), samples_nm: parseLossRows(table.text) }
}

function preview(text: string, property?: string) {
  if (!text.trim()) return {}
  try { return { rows: parseLossRows(text, property) } }
  catch (error) { return { issue: (error as Error).message } }
}

type ScatteringDraft = Draft & { tabulated: boolean }

export function initialScattering(saved?: SpectralCoefficientTable | null): ScatteringDraft {
  return {
    tabulated: !!saved,
    citation: saved?.citation ?? '',
    text: saved?.samples_nm.map(row => row.join('\t')).join('\n') ?? '',
  }
}

export function scatteringInput(value: ScatteringDraft): SpectralCoefficientTable | null {
  if (!value.tabulated) return null
  const citation = value.citation.trim()
  if (!citation) throw Error('Add a data source for the scattering coefficient.')
  return { citation, samples_nm: parseLossRows(value.text, 'scattering coefficient') }
}

export function MediumScatteringField({ value, change, library = false }: {
  value: ScatteringDraft
  change: (value: ScatteringDraft) => void
  library?: boolean
}) {
  const { rows, issue } = value.tabulated ? preview(value.text, 'scattering coefficient') : {}
  return <>
    <EngineeringField label="Scattering coefficient">
      <select value={value.tabulated ? 'spectrum' : 'constant'}
        onChange={event => change({ ...value, tabulated: event.target.value === 'spectrum' })}>
        <option value="constant">{library ? 'Omit scattering table' : 'Constant μₛ'}</option>
        <option value="spectrum">Spectrum μₛ(λ)</option>
      </select>
    </EngineeringField>
    {value.tabulated && <>
      <EngineeringField label="Scattering data source" stacked>
        <input value={value.citation} maxLength={480}
          onChange={event => change({ ...value, citation: event.target.value })} />
      </EngineeringField>
      <EngineeringField label="Wavelength (nm), μₛ (1/m)" stacked
        hint="Use increasing wavelengths and nonnegative coefficients across the study spectrum.">
        <textarea rows={4} wrap="off" spellCheck={false} value={value.text} maxLength={262144}
          onChange={event => change({ ...value, text: event.target.value })} />
      </EngineeringField>
      {issue && <p role="status">{issue}</p>}
      {rows && <SpectrumChart samples={{ columns: ['scattering'], rows }} unit="nm"
        property={{ label: 'Scattering μₛ', unit: '1/m' }} ariaLabel="Scattering coefficient spectrum"
        fileName="scattering-coefficient.csv" sampleLabel="Linear between samples" />}
    </>}
  </>
}

export function MediumLossField({ value, change, library = false }: {
  value: MediumLossDraft; change: (value: MediumLossDraft) => void; library?: boolean
}) {
  const mode = value.mode
  const draft = mode !== 'constant' ? value.tables[mode] ?? { citation: '', text: '' } : undefined
  const { rows, issue } = preview(draft?.text ?? '')
  const kappa = mode === 'kappa'
  function edit(next: Draft) {
    change({ ...value, tables: { ...value.tables, [mode]: next } })
  }
  return <>
    <EngineeringField label="Bulk attenuation">
      <select value={mode} onChange={event => change({ ...value, mode: event.target.value as MediumLossDraft['mode'] })}>
        <option value="constant">{library ? 'Omit absorption table' : 'Constant absorption'}</option>
        <option value="absorption_per_m">Absorption spectrum · μₐ</option>
        <option value="kappa">Extinction spectrum · κ</option>
      </select>
    </EngineeringField>
    {draft && <>
      <EngineeringField label="Loss data source" stacked>
        <input value={draft.citation} maxLength={480}
          onChange={event => edit({ ...draft, citation: event.target.value })} />
      </EngineeringField>
      <EngineeringField label={kappa ? 'Wavelength (nm), κ (1)' : 'Wavelength (nm), μₐ (1/m)'} stacked
        hint={kappa ? 'κ is dimensionless. μₐ = 4πκ/λ with λ in metres.' : 'Use increasing wavelengths and nonnegative coefficients.'}>
        <textarea rows={4} wrap="off" spellCheck={false} value={draft.text} maxLength={262144}
          onChange={event => edit({ ...draft, text: event.target.value })} />
      </EngineeringField>
      {issue && <p role="status">{issue}</p>}
      {rows && <SpectrumChart key={mode} samples={{ columns: [mode], rows }} unit="nm"
        property={kappa ? { label: 'Extinction κ', unit: '1' } : { label: 'Absorption μₐ', unit: '1/m' }}
        ariaLabel="Domain loss spectrum" fileName="domain-loss-spectrum.csv" sampleLabel="Linear between samples" />}
    </>}
  </>
}
