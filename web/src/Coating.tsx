import type { OpticalCoating, OpticalLayer, AngularScatter } from '../../experiments/p2/contracts'

type Draft<T> = { [K in keyof T]: string | number }
export type FinishDraft = {
  layers: Draft<OpticalLayer>[]
  brdf?: Draft<AngularScatter> | null
  btdf?: Draft<AngularScatter> | null
}

function numeric(value: number | string) {
  if (value === '' || !Number.isFinite(Number(value)))
    throw new Error('Enter a number for each film and scattering property.')
  return Number(value)
}

export function coatingInput(draft: FinishDraft): OpticalCoating {
  function scatter(law?: Draft<AngularScatter> | null) {
    return law && { A: numeric(law.A), B: numeric(law.B), g: numeric(law.g) }
  }
  return {
    layers: draft.layers.map((row) => ({
      n: numeric(row.n),
      k: numeric(row.k),
      thickness_nm: numeric(row.thickness_nm),
    })),
    brdf: scatter(draft.brdf),
    btdf: scatter(draft.btdf),
  }
}

export function Coating({ value, change }: { value: FinishDraft; change: (draft: FinishDraft) => void }) {
  const { layers } = value
  return (
    <fieldset className="engineering-form property-series">
      <legend>Thin films and angular scattering</legend>
      <p>List layers from the exterior toward the substrate. Indices are constant across spectral lines.</p>
      {layers.map((row, i) => (
        <fieldset key={i} className="series-entry">
          <legend>Layer {i + 1}</legend>
          {(['n', 'k', 'thickness_nm'] as const).map((key) => (
            <label key={key}>
              {key === 'n'
                ? 'Refractive index n'
                : key === 'k'
                  ? 'Extinction coefficient k'
                  : 'Thickness (nm)'}
              <input
                type="number"
                step="any"
                value={row[key]}
                onChange={(e) =>
                  change({
                    ...value,
                    layers: layers.map((item, j) => (i === j ? { ...item, [key]: e.target.value } : item)),
                  })
                }
              />
            </label>
          ))}
          <button
            type="button"
            onClick={() => change({ ...value, layers: layers.filter((_, j) => j !== i) })}
          >
            Remove layer {i + 1}
          </button>
        </fieldset>
      ))}
      {layers.length < 12 ? (
        <button
          type="button"
          onClick={() => change({ ...value, layers: [...layers, { n: '', k: 0, thickness_nm: '' }] })}
        >
          Add film layer
        </button>
      ) : (
        <p>Maximum of 12 layers reached.</p>
      )}
      {(['brdf', 'btdf'] as const).map((key) => {
        const law = value[key]
        return (
          <div key={key}>
            <label>
              <input
                type="checkbox"
                checked={!!law}
                onChange={(e) =>
                  change({ ...value, [key]: e.target.checked ? { A: '', B: 0, g: 0 } : null })
                }
              />
              {key === 'brdf' ? 'ABg reflection (BRDF)' : 'ABg transmission (BTDF)'}
            </label>
            {law &&
              (['A', 'B', 'g'] as const).map((k) => (
                <label key={k}>
                  {key.toUpperCase()} {k}
                  <input
                    type="number"
                    step="any"
                    value={law[k]}
                    onChange={(e) => change({ ...value, [key]: { ...law, [k]: e.target.value } })}
                  />
                </label>
              ))}
          </div>
        )
      })}
    </fieldset>
  )
}
