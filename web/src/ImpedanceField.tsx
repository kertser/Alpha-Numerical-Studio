import { useState } from 'react'
import type { AcousticImpedanceTable } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'
import { XYChart } from './ScientificChart'

type ImpedanceDraft = {
  tabulated: boolean
  dataSource: string
  text: string
}

export function impedanceDraft(saved?: AcousticImpedanceTable | null): ImpedanceDraft {
  return {
    tabulated: !!saved,
    dataSource: saved?.citation ?? '',
    text: saved?.samples_hz.map(row => row.join('\t')).join('\n') ?? '',
  }
}

function impedanceRows(text: string) {
  const rows = text.split('\n').map(line => line.trim()).filter(Boolean)
    .map(line => line.split(/[\s,]+/).map(Number))
  if (rows.length < 2 || rows.length > 4096) throw Error('Enter 2–4096 impedance samples.')
  for (const [i, row] of rows.entries()) {
    if (row.length !== 3 || row.some(value => !Number.isFinite(value) || Math.abs(value) > 1e12))
      throw Error('Enter three finite numbers on row ' + (i + 1) + '.')
    const [frequency, resistance, reactance] = row
    if (frequency <= (rows[i - 1]?.[0] ?? 0))
      throw Error('Use increasing positive frequencies. Check row ' + (i + 1) + '.')
    if (resistance < 0 || (resistance === 0 && reactance === 0))
      throw Error('Use a nonzero passive impedance on row ' + (i + 1) + '.')
  }
  return rows as AcousticImpedanceTable['samples_hz']
}

export function impedanceInput(draft: ImpedanceDraft): AcousticImpedanceTable | null {
  if (!draft.tabulated) return null
  const citation = draft.dataSource.trim()
  if (!citation) throw Error('Identify the source for the impedance data.')
  return { citation, samples_hz: impedanceRows(draft.text) }
}

export function ImpedanceField({ draft, change }: {
  draft: ImpedanceDraft
  change: (draft: ImpedanceDraft) => void
}) {
  const [active, select] = useState(0)
  let rows: number[][] = []
  let issue = ''
  if (draft.tabulated && draft.text.trim()) {
    try { rows = impedanceRows(draft.text) }
    catch (error) { issue = (error as Error).message }
  }
  return <>
    <EngineeringField label="Specific impedance" hint="Pressure divided by outward normal velocity, with exp(+iωt).">
      <select value={draft.tabulated ? 'spectrum' : 'constant'}
        onChange={event => change({ ...draft, tabulated: event.target.value === 'spectrum' })}>
        <option value="constant">Constant · R + iX</option>
        <option value="spectrum">Frequency table · R + iX</option>
      </select>
    </EngineeringField>
    {draft.tabulated && <>
      <EngineeringField label="Impedance data source" stacked>
        <input value={draft.dataSource} maxLength={480}
          onChange={event => change({ ...draft, dataSource: event.target.value })} />
      </EngineeringField>
      <EngineeringField label="Frequency (Hz), resistance and reactance (Pa·s/m)" stacked
        hint="Linear interpolation between samples. The table must cover every study frequency.">
        <textarea rows={5} wrap="off" spellCheck={false} value={draft.text} maxLength={262144}
          onChange={event => change({ ...draft, text: event.target.value })} />
      </EngineeringField>
      {issue && <p role="status">{issue}</p>}
      {!!rows.length && <XYChart
        series={['Resistance', 'Reactance'].map((label, index) => ({
          label, samples: rows.map(row => ({ coordinate: row[0], value: row[index + 1] })),
        }))}
        active={Math.min(active, rows.length - 1)} select={select} logarithmic={false} markSamples
        ordinate="Specific impedance" unit="Pa·s/m" argument="Frequency" argumentUnit="Hz"
        label="Impedance data" />}
    </>}
  </>
}
