import { EngineeringField } from './EngineeringForm'
import { SpectrumChart } from './OpticalSamples'
import { angularDensity, type PhaseDraft } from './volumePhase'

function inspect(draft: PhaseDraft) {
  try {
    if (draft.law === 'tabulated') return angularDensity(draft.text)
    if (draft.law === 'auto') return undefined
    const rows = Array.from({ length: 101 }, (_, i) => {
      const x = (i - 50) / 50
      return [x, draft.law === 'Rayleigh' ? (3 / (16 * Math.PI)) * (1 + x*x) : 1 / (4 * Math.PI)]
    })
    return { rows, total: 1, mean: 0, normalized: true }
  } catch (error) {
    return (error as Error).message
  }
}

export function VolumePhaseField({ value, change }: { value: PhaseDraft; change: (draft: PhaseDraft) => void }) {
  const density = inspect(value)
  const table = value.law === 'tabulated'
  return <>
    <EngineeringField label="Volume scattering" stacked>
      <select value={value.law} aria-label="Volume scattering"
        onChange={event => change({ ...value, law: event.target.value as PhaseDraft['law'] })}>
        <option value="auto">Henyey–Greenstein · isotropic at g = 0</option>
        <option value="isotropic">Isotropic</option>
        <option value="Rayleigh">Rayleigh · unpolarized</option>
        <option value="tabulated">Tabulated angular density</option>
      </select>
    </EngineeringField>
    {table && <EngineeringField label="cos θ, phase density (sr⁻¹)" stacked
      detail={<small>Paste two columns, −1 to +1. Use the same phase function for all wavelengths.</small>}>
      <textarea rows={5} spellCheck={false} maxLength={262144} aria-label="Angular density"
        value={value.text} onChange={event => change({ ...value, text: event.target.value })} />
    </EngineeringField>}
    {typeof density === 'string' ? <p role="status">{density}</p> : density && <>
      {table && <p role="status">Solid angle integral {Number(density.total.toPrecision(8))}
        {density.normalized ? ' · Mean cosine ' + Number(density.mean.toPrecision(6)) : ' · Expected 1'}</p>}
      <SpectrumChart key={value.law} samples={{ columns: ['p'], rows: density.rows }} unit="1"
        property={{ label: 'Phase density', unit: 'sr⁻¹' }} ariaLabel="Scattering phase function"
        fileName="scattering-phase.csv" sampleLabel={table ? 'Linear between samples' : 'Analytical phase function'} />
    </>}
  </>
}
