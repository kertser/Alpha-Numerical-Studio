import type { DetectorAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

export function DetectorForm({ spec, change }: {
  spec: DetectorAnalysis
  change: (spec: DetectorAnalysis) => void
}) {
  const current = spec.response !== 'transmission'
  return <>
    <p>Detector {spec.detector + 1} · Replace the original weighting on archived crossings.
      Use a physical incident spectrum{current ? ' and a linear sensor' : ''}.</p>
    <EngineeringField label="Calibration" stacked>
      <select value={spec.response}
        onChange={e => change({ ...spec, response: e.target.value as DetectorAnalysis['response'] })}>
        <option value="responsivity">Responsivity (A/W)</option>
        <option value="quantum_efficiency">External quantum efficiency</option>
        <option value="transmission">Power transmission</option>
      </select>
    </EngineeringField>
    <EngineeringField label={spec.response === 'responsivity' ? 'Wavelength (nm) and A/W' : 'Wavelength (nm) and fraction'}
      stacked hint={'One pair per row in increasing order. Cover the full wavelength range.' +
        (spec.response === 'quantum_efficiency' ? ' Use electrons per incident photon from 0 to 1. Conversion uses qλ/(hc).' :
          spec.response === 'transmission' ? ' Use values from 0 to 1.' : '')}>
      <textarea required rows={5} maxLength={8192} spellCheck={false} value={spec.spectrum}
        onChange={e => change({ ...spec, spectrum: e.target.value })} />
    </EngineeringField>
    <EngineeringField label="Source and operating conditions" stacked>
      <textarea required rows={2} maxLength={512} value={spec.profile_source}
        onChange={e => change({ ...spec, profile_source: e.target.value })} />
    </EngineeringField>
    <label>
      <input type="checkbox" checked={spec.use_band_centres}
        onChange={e => change({ ...spec, use_band_centres: e.target.checked })} />
      {' '}For integrated bands, approximate the response at band centres.
    </label>
  </>
}
