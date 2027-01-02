import type { PowerPoint, PowerSchedule } from '../../experiments/p2/contracts'
import { useState } from 'react'
import { XYChart } from './ScientificChart'
import { download } from './api'
import { X } from 'lucide-react'

export type PowerRow = { time: string; percent: string }
export const ramp: PowerRow[] = [
  { time: '0', percent: '0' },
  { time: '10', percent: '100' },
]
export function parsePower(rows: PowerRow[]): { error?: string; schedule?: PowerSchedule } {
  const points: PowerPoint[] = []
  for (const { time, percent } of rows) {
    const time_s = Number(time),
      fraction = Number(percent) / 100
    if (
      !time.trim() ||
      !Number.isFinite(time_s) ||
      time_s < 0 ||
      time_s > 1e12 ||
      (points.length ? time_s <= points.at(-1)!.time_s : time_s !== 0)
    )
      return { error: 'Start at 0 s and use increasing times up to 10¹² s.' }
    if (!percent.trim() || !Number.isFinite(fraction) || fraction < 0 || fraction > 1)
      return { error: 'Enter power from 0 to 100% of the archived source.' }
    points.push({ time_s, fraction })
  }
  if (points.length < 2 || points.length > 128) return { error: 'Enter 2 to 128 points.' }
  const [first, second, ...rest] = points
  return { schedule: [first, second, ...rest] }
}

export function PowerTable({ rows, change, band }: { rows: PowerRow[]; change: (rows: PowerRow[]) => void; band?: string }) {
  const edit = (i: number, value: Partial<PowerRow>) =>
    change(rows.map((row, j) => (j === i ? { ...row, ...value } : row)))
  const result = parsePower(rows)
  return (
    <section aria-label="Optical power schedule">
      <p>
        Use the flow clock for all releases. Power varies linearly between points and holds the last value.
        {band ? ' The archived spatial pattern for this band stays fixed.' : ' The spectrum and spatial pattern stay fixed.'}
      </p>
      <div className="power-points">
        <b>Time (s)</b>
        <b>Power (%)</b>
        <span />
        {rows.map((r, i) => (
          <div key={i} className="power-point">
            <input
              aria-label={'Time in seconds ' + (i + 1)}
              type="number"
              min="0"
              max="1e12"
              step="any"
              readOnly={!i}
              value={r.time}
              onChange={(e) => edit(i, { time: e.target.value })}
            />
            <input
              aria-label={'Power percent ' + (i + 1)}
              type="number"
              min="0"
              max="100"
              step="any"
              value={r.percent}
              onChange={(e) => edit(i, { percent: e.target.value })}
            />
            <button
              type="button"
              aria-label={'Remove point ' + (i + 1)}
              disabled={!i || rows.length === 2}
              onClick={() => change(rows.filter((_, j) => i !== j))}
            >
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
      <button
        type="button"
        disabled={rows.length >= 128}
        onClick={() => change([...rows, { time: '', percent: rows.at(-1)!.percent }])}
      >
        Add point
      </button>
      {result.error ? (
        <p role="alert">{result.error}</p>
      ) : (
        result.schedule && <PowerGraph points={result.schedule} band={band}/>
      )}
    </section>
  )
}

export function PowerGraph({ points, run, band, bandIndex }: { points: PowerPoint[]; run?: string; band?: string; bandIndex?: number }) {
  const [index, select] = useState(0)
  const active = Math.min(index, points.length - 1)
  const samples = points.map((p) => ({
    coordinate: p.time_s,
    value: Number((p.fraction * 100).toPrecision(10)),
  }))
  return (
    <section aria-label="Source power history">
      <XYChart
        series={[{ label: 'Relative power', samples }]}
        active={active}
        select={select}
        unit="%"
        argument="Flow time"
        argumentUnit="s"
        label={band ? `Source power · ${band}` : 'Source power'}
        logarithmic={false}
        markSamples
      />
      <output>
        {samples[active].coordinate} s · {samples[active].value}%
      </output>
      {run && (
        <>
          <p>
            Linear between points, then held constant. This factor scales {band || 'all bands'} of the archived optical field.
          </p>
          <button
            type="button"
            onClick={() =>
              download(
                new Blob(
                  bandIndex === undefined
                    ? ['time_s,power_fraction\n', points.map(p => `${p.time_s},${p.fraction}`).join('\n')]
                    : ['band_index,band,time_s,power_fraction\n', points.map(p => `${bandIndex},${band},${p.time_s},${p.fraction}`).join('\n')],
                  { type: 'text/csv' },
                ),
                run + (bandIndex === undefined ? '-source-power.csv' : `-source-power-band-${bandIndex + 1}.csv`),
              )
            }
          >
            Export power CSV
          </button>
        </>
      )}
    </section>
  )
}
