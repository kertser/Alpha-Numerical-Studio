import { useState } from 'react'
import { ToolOptions } from './EngineeringForm'
import type { VolumeCropBounds, VolumeGrid } from './scene'
import { overlapsVolume, validVolumeCrop, volumeBounds } from './volumeCropBounds'

export function VolumeCrop({ grid, crop, apply }: {
  grid: VolumeGrid; crop?: VolumeCropBounds | null; apply: (bounds?: VolumeCropBounds) => void
}) {
  const [draft, setDraft] = useState<string[]>()
  const [error, setError] = useState('')
  const bounds = volumeBounds(grid)
  const defaults = bounds.map((value, i) => {
    const tolerance = 64*Number.EPSILON*Math.max(Math.abs(value), Math.abs(bounds[i ^ 1]))
    return Math.abs(value) <= tolerance ? '0' : String(Number(value.toPrecision(12)))
  })
  const values = draft ?? crop?.map(String) ?? defaults
  return <ToolOptions label="Crop volume">
    <form className="volume-crop" aria-label="Volume crop bounds" onSubmit={event => {
      event.preventDefault()
      const entered = values.map(n => n.trim() ? Number(n) : NaN)
      if (!validVolumeCrop(entered)) {
        setError('Enter finite coordinates with a lower and upper bound on each axis.')
        return
      }
      if (!overlapsVolume(entered, grid)) {
        setError('The crop must intersect the archived volume on all three axes.')
        return
      }
      apply(entered)
      setDraft(undefined)
      setError('')
    }}>
      <p>Global coordinates in metres. Statistics use the native field.</p>
      <div className="volume-crop-bounds">
        <span /><span>Lower (m)</span><span>Upper (m)</span>
        {['X', 'Y', 'Z'].map((axis, i) => <div className="volume-crop-axis" key={axis}>
          <span aria-hidden="true">{axis}</span>
          {[2*i, 2*i+1].map((index, side) => <input key={index} type="number" step="any" required
            aria-label={`${axis} ${side === 0 ? 'lower' : 'upper'} (m)`} value={values[index]}
            onChange={event => {
              setError('')
              setDraft(values.map((value, at) => at === index ? event.target.value : value))
            }} />)}
        </div>)}
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="row">
        <button type="submit">Apply crop</button>
        <button type="button" disabled={!crop && !draft} onClick={() => {
          apply(undefined)
          setDraft(undefined)
          setError('')
        }}>Show full volume</button>
        {crop && <small role="status">Crop active</small>}
      </div>
    </form>
  </ToolOptions>
}
