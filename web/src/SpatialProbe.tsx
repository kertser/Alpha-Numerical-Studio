import { EngineeringField } from './EngineeringForm'
import { useEffect, useRef, useState } from 'react'
import type { SpatialSamples } from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'
import type { FieldSource } from './scene'
import './spatial-probe.css'

type Sample = { distance_m: number; xyz_m: number[]; value: number | null }
type Profile = { source: FieldSource; samples: Sample[]; method: string }
type Address = Pick<
  SpatialSamples,
  'run' | 'artifact' | 'revision' | 'mesh' | 'frame' | 'field' | 'checksum' | 'name' | 'derived'
>
const describe = (n: number) => Number(n.toPrecision(7)).toString()
const inset = { x: 58, y: 16, right: 12, bottom: 28 }

function ProfileChart({
  samples,
  active,
  select,
  unit,
}: {
  samples: Sample[]
  active: number
  select: (i: number) => void
  unit: string
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const end = samples.at(-1)!.distance_m
  useEffect(() => {
    const element = canvas.current
    const ctx = element?.getContext('2d')
    if (!element || !ctx) return
    const values = samples.flatMap(({ value }) => (value === null ? [] : [value]))
    const lo = Math.min(...values)
    const hi = Math.max(...values)
    const render = () => {
      const { width, height } = element.getBoundingClientRect()
      if (width <= inset.x + inset.right) return
      const scale = window.devicePixelRatio || 1
      element.width = Math.round(width * scale)
      element.height = Math.round(height * scale)
      ctx.setTransform(scale, 0, 0, scale, 0, 0)
      const tokens = getComputedStyle(element)
      const color = (name: string) => tokens.getPropertyValue(name).trim()
      const left = inset.x
      const right = width - inset.right
      const bottom = height - inset.bottom
      const top = inset.y
      const x = (d: number) => left + ((right - left) * d) / end
      const y = (v: number) =>
        hi === lo ? (top + bottom) / 2 : bottom - ((bottom - top) * (v - lo)) / (hi - lo)
      ctx.strokeStyle = color('--stroke')
      ctx.beginPath()
      ctx.moveTo(left, top)
      ctx.lineTo(left, bottom)
      ctx.lineTo(right, bottom)
      ctx.stroke()
      ctx.fillStyle = color('--muted')
      ctx.font = '12px system-ui'
      ctx.fillText('0', left, bottom + 16)
      ctx.textAlign = 'right'
      ctx.fillText(describe(end) + ' m', right, bottom + 16)
      if (!values.length) return
      ctx.fillText(hi.toPrecision(4), left - 4, top + 4, left - 8)
      if (hi !== lo) ctx.fillText(lo.toPrecision(4), left - 4, bottom, left - 8)
      ctx.strokeStyle = color('--chart-ink')
      ctx.lineWidth = 2
      ctx.beginPath()
      let connected = false
      for (const sample of samples) {
        if (sample.value === null) {
          connected = false
          continue
        }
        const px = x(sample.distance_m)
        const py = y(sample.value)
        if (connected) ctx.lineTo(px, py)
        else {
          ctx.moveTo(px - 1, py)
          ctx.lineTo(px, py)
        }
        connected = true
      }
      ctx.stroke()
      const item = samples[active]
      const px = x(item.distance_m)
      ctx.strokeStyle = color('--muted')
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(px, top)
      ctx.lineTo(px, bottom)
      ctx.stroke()
      if (item.value !== null) {
        ctx.fillStyle = color('--chart-ink')
        ctx.beginPath()
        ctx.arc(px, y(item.value), 4, 0, 2 * Math.PI)
        ctx.fill()
      }
    }
    render()
    const observer = new ResizeObserver(render)
    observer.observe(element)
    return () => observer.disconnect()
  }, [active, end, samples])
  return (
    <figure className="profile-chart">
      <figcaption>Value ({unit}) along the line</figcaption>
      <canvas
        ref={canvas}
        role="img"
        aria-label={`Line profile in ${unit} over distance in metres. The samples are available in the table.`}
        onClick={(event) => {
          const rect = event.currentTarget.getBoundingClientRect()
          const relative = event.clientX - rect.left
          const index = Math.round(
            ((relative - inset.x) / (rect.width - inset.x - inset.right)) * (samples.length - 1),
          )
          select(Math.max(0, Math.min(samples.length - 1, index)))
        }}
      />
    </figure>
  )
}

export function SpatialProbe({
  client,
  address,
  unit,
  initial,
}: {
  client: Client
  address: Address
  unit: string
  initial: number[]
}) {
  const [line, setLine] = useState(false)
  const [output, report] = useState<Profile>()
  const [active, select] = useState(0)
  const [failure, fail] = useState('')
  const [busy, wait] = useState(false)
  const running = useRef<AbortController | null>(null)
  useEffect(() => () => running.current?.abort(), [])

  const sample = output?.samples[active]
  const coverage = output?.samples.filter((row) => row.value !== null).length
  function exportProfile() {
    if (!output) return
    const rows = output.samples.map((row) => [row.distance_m, ...row.xyz_m, row.value ?? ''])
    const columns = ['distance_m', 'x_m', 'y_m', 'z_m', `value (${unit})`]
    // Include the exact query so the CSV can be interpreted independently of the displayed plot.
    const context = ['run', 'revision', 'frame', 'artifact', 'quantity', 'method']
    const provenance = [
      output.source.run,
      output.source.revision,
      output.source.quantity.frame,
      output.source.artifact,
      address.name,
      output.method,
    ]
    const csv = [[...context, ...columns], ...rows.map((row) => [...provenance, ...row])]
      .map((row) => row.map((value) => '"' + String(value).replaceAll('"', '""') + '"').join(','))
      .join('\n')
    download(new Blob([csv], { type: 'text/csv' }), address.run + '-spatial-samples.csv')
  }
  return (
    <details className="spatial-probe">
      <summary>Coordinate probe or line profile</summary>
      <form
        onSubmit={async (event) => {
          event.preventDefault()
          if (running.current) return
          const data = new FormData(event.currentTarget)
          const coordinate = (key: string) => Number(data.get(key))
          const point = (prefix: string): [number, number, number] => [
            coordinate(prefix + 'x'),
            coordinate(prefix + 'y'),
            coordinate(prefix + 'z'),
          ]
          const signal = new AbortController()
          running.current = signal
          wait(true)
          fail('')
          try {
            const result = await client.query<Profile>(
              {
                op: 'spatial-samples',
                ...address,
                start_m: point('a'),
                end_m: line ? point('b') : undefined,
                count: line ? Number(data.get('count')) : undefined,
              },
              signal.signal,
            )
            if (!signal.signal.aborted) {
              report(result)
              select(0)
            }
          } catch (e) {
            if (!signal.signal.aborted) fail(explain(e))
          } finally {
            if (!signal.signal.aborted) wait(false)
            running.current = null
          }
        }}
      >
        <fieldset className="engineering-form" disabled={busy}>
          <legend>
            {address.name} ({unit})
          </legend>
          <EngineeringField label="Location">
            <select
              value={line ? 'line' : 'point'}
              onChange={(event) => setLine(event.target.value === 'line')}
            >
              <option value="point">Point</option>
              <option value="line">Straight line</option>
            </select>
          </EngineeringField>
          {(line ? ['a', 'b'] : ['a']).map((prefix) => (
            <fieldset key={prefix} className="profile-coordinates">
              <legend>{line ? (prefix === 'a' ? 'Start' : 'End') : 'Position'} (m)</legend>
              {['x', 'y', 'z'].map((axis, i) => (
                <label key={axis}>
                  {axis.toUpperCase()}
                  <input
                    name={prefix + axis}
                    type="number"
                    required
                    step="any"
                    inputMode="decimal"
                    defaultValue={prefix === 'a' ? initial[i] : 0}
                  />
                </label>
              ))}
            </fieldset>
          ))}
          {line && (
            <EngineeringField label="Samples">
              <input type="number" name="count" required min="2" max="256" defaultValue="65" />
            </EngineeringField>
          )}
          <button type="submit">{busy ? 'Sampling…' : 'Evaluate location'}</button>
        </fieldset>
      </form>
      {failure && <p role="alert">{failure}</p>}
      {output && sample && (
        <>
          <p>
            {output.method} · {coverage}/{output.samples.length} samples inside the field
          </p>
          {output.samples.length > 1 && (
            <>
              <ProfileChart samples={output.samples} active={active} select={select} unit={unit} />
              <label>
                Sample{' '}
                <input
                  type="range"
                  min="0"
                  max={output.samples.length - 1}
                  value={active}
                  aria-valuetext={`${describe(sample.distance_m)} m`}
                  onChange={(e) => select(e.target.valueAsNumber)}
                />
              </label>
            </>
          )}
          <output className="profile-value">
            ({sample.xyz_m.map(describe).join(', ')}) m ·{' '}
            {sample.value === null ? 'Outside the field' : describe(sample.value) + ' ' + unit}
          </output>
          {output.samples.length > 1 && (
            <details>
              <summary>Sample table</summary>
              <div className="profile-table" tabIndex={0} aria-label="Profile samples">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Distance (m)</th>
                      <th scope="col">Value ({unit})</th>
                    </tr>
                  </thead>
                  <tbody>
                    {output.samples.map((row, i) => (
                      <tr key={row.distance_m} aria-current={i === active ? 'true' : undefined}>
                        <th scope="row">
                          <button type="button" onClick={() => select(i)}>
                            {describe(row.distance_m)}
                          </button>
                        </th>
                        <td>{row.value === null ? '—' : describe(row.value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
          <button type="button" onClick={exportProfile}>
            Export samples (CSV)
          </button>
        </>
      )}
    </details>
  )
}
