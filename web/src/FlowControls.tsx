import { sectionBasis, initialFlow, type FlowStyle } from './flowLines'

export function FlowControls({
  flow,
  setFlow, normal, meridian, flux, seedAxis,
}: {
  seedAxis?: 0 | 1
  flux?: boolean
  normal?: number[]
  meridian?: boolean
  flow?: FlowStyle
  setFlow: (options?: FlowStyle) => void
}) {
  // Most meridional passages run along Y. Seed across the radius at midspan.
  const seeds: FlowStyle = {
    ...initialFlow, axis: seedAxis ?? (meridian ? 1 : 0), station: meridian || flux ? 50 : initialFlow.station,
  }
  const axes = normal && sectionBasis(normal)
  const describe = (a: number[]) => '(' + a.map(x => Number(x.toFixed(3))).join(', ') + ')'
  return (
    <>
      <label>
        {flux ? normal ? 'In-plane vectors' : 'Vectors' : normal ? 'In-plane velocity' : 'Velocity'}
        <select
          aria-label={flux ? 'Vector overlay' : 'Velocity overlay'}
          value={flow?.mode ?? ''}
          onChange={(event) =>
            setFlow(
              event.target.value
                ? { ...(flow || seeds), mode: event.target.value as FlowStyle['mode'] }
                : undefined,
            )
          }
        >
          <option value="">Off</option>
          <option value="streamlines">{flux ? 'Field lines' : 'Streamlines'}</option>
          <option value="arrows">Arrows</option>
        </select>
      </label>
      {flow && (
        <label>
          {flow.mode === 'arrows' ? 'Density' : 'Seeds'}
          <select
            aria-label="Flow sampling"
            value={flow.density}
            onChange={(event) => setFlow({ ...flow, density: Number(event.target.value) })}
          >
            {[6, 12, 24].map((n, i) => (
              <option key={n} value={n}>
                {flow.mode === 'arrows' ? ['Low', 'Medium', 'High'][i] : n}
              </option>
            ))}
          </select>
        </label>
      )}
      {flow?.mode === 'streamlines' && (
        <label title="Distribute seeds over the domain at this fraction of the model span">
          Seed at
          <select
            aria-label="Seed axis"
            value={flow.axis}
            onChange={(event) => setFlow({ ...flow, axis: event.target.value === '0' ? 0 : 1 })}
          >
            <option value={0}>{normal ? 'U' : meridian ? 'Radius X' : 'X'}</option>
            <option value={1}>{normal ? 'V' : meridian ? 'Axial Y' : 'Y'}</option>
          </select>
          <input
            aria-label="Seed position"
            type="range"
            min="1"
            max="99"
            style={{ width: 84 }}
            value={flow.station}
            onChange={(event) => setFlow({ ...flow, station: Number(event.target.value) })}
          />
          {flow.station}%
        </label>
      )}
      {flow && axes && <small>Projected onto the cut · U {describe(axes.u)} · V {describe(axes.v)}</small>}
    </>
  )
}
