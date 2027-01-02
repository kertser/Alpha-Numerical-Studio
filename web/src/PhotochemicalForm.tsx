import type { PhotochemicalAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

export function PhotochemicalForm({
  spec,
  change,
}: {
  spec: PhotochemicalAnalysis
  change: (spec: PhotochemicalAnalysis) => void
}) {
  return (
    <>
      {spec.boundaries ? <>
        <p>Use energy absorbed at the selected surfaces across all bands. The material and light field remain fixed.</p>
        <EngineeringField label="Exterior boundary IDs" stacked hint="Enter up to 128 IDs separated by spaces.">
          <input required pattern="[1-9][0-9]*( +[1-9][0-9]*)*" maxLength={1407}
            defaultValue={spec.boundaries.join(' ')}
            onChange={e => {
              const ids = e.target.value.trim().split(/ +/).map(Number)
              change({ ...spec, boundaries: [ids[0], ...ids.slice(1)] })
            }} />
        </EngineeringField>
      </> : <p>Use the absorbed energy in the entire measurement grid. The material and light field remain fixed
        during exposure.</p>}
      <EngineeringField label="Absorbing species">
        <input
          required
          maxLength={100}
          value={spec.species}
          onChange={(e) => change({ ...spec, species: e.target.value })}
        />
      </EngineeringField>
      <EngineeringField label="Reaction or counted event">
        <input
          required
          maxLength={150}
          value={spec.reaction}
          onChange={(e) => change({ ...spec, reaction: e.target.value })}
        />
      </EngineeringField>
      <EngineeringField label="Duration (s)">
        <input
          type="number"
          step="any"
          min="0" max="1000000000000"
          required
          defaultValue={spec.duration_s}
          onChange={(e) => change({ ...spec, duration_s: e.target.valueAsNumber })}
        />
      </EngineeringField>
      <EngineeringField
        label="Wavelength (nm), quantum yield, absorption share"
        stacked
        hint="Enter at least two rows in increasing wavelength order. Separate columns with spaces or commas. Yield in mol per mol of absorbed photons. Share from 0 to 1. Linear interpolation within the table only."
      >
        <textarea
          required
          rows={4}
          maxLength={8192}
          spellCheck={false}
          value={spec.spectrum}
          onChange={(e) => change({ ...spec, spectrum: e.target.value })}
        />
      </EngineeringField>
      <EngineeringField label="Sources for both profiles" stacked>
        <input
          required
          maxLength={512}
          value={spec.profile_source}
          onChange={(e) => change({ ...spec, profile_source: e.target.value })}
        />
      </EngineeringField>
      <EngineeringField label="Conditions and spatial applicability" stacked>
        <textarea
          rows={2}
          required
          maxLength={512}
          value={spec.conditions}
          onChange={(e) => change({ ...spec, conditions: e.target.value })}
        />
      </EngineeringField>
      <label>
        <input
          type="checkbox"
          required
          checked={spec.physical_spectrum}
          onChange={(e) => change({ ...spec, physical_spectrum: e.target.checked })}
        />{' '}
        The incident spectrum represents physical radiation without response weighting.
      </label>
      <label>
        <input
          type="checkbox"
          checked={spec.use_band_centres}
          onChange={(e) => change({ ...spec, use_band_centres: e.target.checked })}
        />{' '}
        For integrated bands, approximate the response at band centres.
      </label>
    </>
  )
}
