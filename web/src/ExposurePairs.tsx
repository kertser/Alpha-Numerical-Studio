import { useState } from 'react'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { exposurePairs, type Observation } from './particleDistribution'

const format = (v: number) => Number(v.toPrecision(5)).toString()
const ticks = [0, 0.25, 0.5, 0.75, 1]

export function ExposurePairs({
  tracks,
  outlet,
  inspect,
}: {
  tracks: Observation[]
  outlet?: number
  inspect?: (id: number) => void
}) {
  const [active, select] = useState<number>()
  const points = exposurePairs(tracks, outlet)
  if (!points.length) return <p>No complete exposure pairs for this outlet.</p>
  const current = points.find((p) => p.id === active) ?? points[0]
  const maxX = Math.max(...points.map((p) => p.residence)) || 1
  const maxY = Math.max(...points.map((p) => p.exposure)) || 1
  return (
    <section className="exposure-pairs" aria-label="Radiant exposure versus residence time">
      <p>Each marker is one complete outlet track. Use the list to select overlapping points.</p>
      <strong>Radiant exposure (J/m²)</strong>
      <div className="pair-grid">
        {ticks.map((t) => (
          <div key={t} style={{ bottom: 100 * t + '%' }}>
            <span>{format(t * maxY)}</span>
          </div>
        ))}
        {points.map((p) => (
          <button
            type="button"
            key={p.id}
            aria-label={'Plot particle ' + (p.id + 1)}
            aria-pressed={current.id === p.id}
            title={`Particle ${p.id + 1} · ${format(p.residence)} s · ${format(p.exposure)} J/m²`}
            style={{ left: 100 * (p.residence / maxX) + '%', bottom: 100 * (p.exposure / maxY) + '%' }}
            onClick={() => select(p.id)}
          />
        ))}
        <aside>
          <span>0</span>
          <span>{format(0.5 * maxX)}</span>
          <span>{format(maxX)}</span>
        </aside>
      </div>
      <strong>Residence time (s)</strong>
      <EngineeringField label="Selected track">
        <select value={current.id} onChange={(e) => select(Number(e.target.value))}>
          {points.map((p) => (
            <option value={p.id} key={p.id}>
              Particle {p.id + 1}
            </option>
          ))}
        </select>
      </EngineeringField>
      <PropertyFacts
        rows={[
          ['Outlet boundary', String(current.outlet)],
          ['Residence time', format(current.residence) + ' s'],
          ['Exposure', format(current.exposure) + ' J/m²'],
          [
            'Mean fluence rate along path',
            current.rate === null ? 'Undefined' : format(current.rate) + ' W/m²',
          ],
        ]}
      />
      {inspect && (
        <button type="button" onClick={() => inspect(current.id)}>
          Open track history
        </button>
      )}
    </section>
  )
}
