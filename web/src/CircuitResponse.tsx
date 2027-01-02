import { useRef, useState } from 'react'
import { download } from './api'
import { EngineeringDialog, EngineeringField } from './EngineeringForm'
import { XYChart, reading } from './ScientificChart'
import { circuitSeries, type CircuitFrame, type CircuitView } from './circuitSeries'
import './circuit-response.css'

export function CircuitResponse({frames, frame, show, saved, save}: {
  saved?: CircuitView
  save: (view: CircuitView) => void
  frames: CircuitFrame[]
  frame: number
  show: (index: number) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const branches = frames[0].circuit!
  const {run, artifact, revision} = frames[0].source
  const restored = saved?.run === run && saved.artifact === artifact ? saved : undefined
  const tag = branches.find(b => b.tag === restored?.branch)?.tag ?? branches[0].tag
  const [index, select] = useState(frame)
  const result = circuitSeries(frames, tag)
  if (!result) return null
  const {argument, unit, metrics, samples} = result
  const metric = Math.max(0, metrics.findIndex(([key]) => key === restored?.metric))
  const [key, label, ordinate] = metrics[metric]
  const ms = unit === 's' && samples.at(-1)!.coordinate < 1
  const axisUnit = ms ? 'ms' : unit
  const sample = samples[index]
  const values = samples.map(s => ({ coordinate: ms ? s.coordinate * 1000 : s.coordinate, value: s[key] }))
  function exportCSV() {
    const header = ['run', 'artifact', 'revision', 'branch', argument + '_' + unit,
      ...metrics.map(([id,,u]) => id + '_' + u)]
    const rows = samples.map(s => [run, artifact, revision, tag, s.coordinate, ...metrics.map(([id]) => s[id])].join(','))
    download(new Blob([[header.join(','), ...rows].join('\n')], {type:'text/csv;charset=utf-8'}), run + '-' + tag + '.csv')
  }
  return <>
    <button type="button" onClick={() => { select(frame); dialog.current?.showModal() }}>Circuit response</button>
    <EngineeringDialog ref={dialog} aria-label="Circuit response" className="circuit-response">
      <header>
        <h3>Circuit response</h3>
        <button type="button" onClick={() => dialog.current?.close()}>Close</button>
      </header>
      <div className="circuit-selectors">
        <EngineeringField label="Branch" stacked>
          <select value={tag} onChange={e => save({run, artifact, branch: e.target.value, metric: key})}>
            {branches.map((b,i) => <option key={b.tag} value={b.tag}>{i === 0 ? 'Loop · ' : ''}{b.label}</option>)}
          </select>
        </EngineeringField>
        <EngineeringField label="Quantity" stacked>
          <select value={metric} onChange={e => save({run, artifact, branch: tag, metric: metrics[Number(e.target.value)][0]})}>
            {metrics.map(([id, text], i) => <option key={id} value={i}>{text}</option>)}
          </select>
        </EngineeringField>
      </div>
      {values.some(s => s.value !== null)
        ? <XYChart series={[{label, samples: values}]} markSamples separateMarkers={key === 'phase'}
            argument={argument} argumentUnit={axisUnit} label="Circuit samples" active={index} select={select}
            unit={ordinate} logarithmic={false} />
        : <p>This ratio is undefined for every saved sample.</p>}
      <label className="analysis-cursor">Sample
        <input type="range" min={0} max={samples.length-1} value={index} onChange={e => select(e.target.valueAsNumber)} />
      </label>
      <output aria-live="polite">{reading(values[index].coordinate, axisUnit)} · {label} {sample[key] === null ? 'undefined' : reading(sample[key], ordinate)}</output>
      <p>Planar loop · 1 m depth · revision {frames[0].source.revision}.
        {unit === 'Hz' && ' Impedance uses the selected voltage phasor divided by loop current. The source gives total loop impedance.'}</p>
      <div className="engineering-actions">
        <button type="button" className="primary" onClick={() => { dialog.current?.close(); show(index) }}>Show field</button>
        <button type="button" onClick={exportCSV}>Export branch CSV</button>
      </div>
    </EngineeringDialog>
  </>
}
