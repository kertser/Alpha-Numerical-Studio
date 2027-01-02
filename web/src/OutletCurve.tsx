import { useMemo, useState } from 'react'
import { download } from './api'
import { EngineeringField } from './EngineeringForm'
import { outletCurve, type Observation } from './particleDistribution'

const format = (x: number) => Number(x.toPrecision(5)).toString()
const percent = (x: number) => format(100*x) + '%'

export function OutletCurve({ tracks, outlet, time, cutoff, setCutoff, inspect, run, band }: {
  tracks: Observation[]; outlet?: number; time: boolean; cutoff?: number; setCutoff: (x:number) => void
  inspect?: (id:number) => void; run: string; band: string
}) {
  const curve = useMemo(() => outletCurve(tracks, outlet, time), [tracks, outlet, time])
  const [invalid, setInvalid] = useState(false)
  if (!curve) return <p>No outlet arrivals with positive weight.</p>
  const unit = time ? 's' : 'J/m²'
  const maximum = curve.steps.at(-1)!.x
  const limit = cutoff ?? Number((maximum/2).toPrecision(4))
  const end = Math.max(maximum, limit) || 1
  const { minimum, maximum: possible } = curve.below(limit)
  const fraction = minimum === possible ? percent(minimum) : percent(minimum) + ' – ' + percent(possible)
  const x = (v:number) => v/end*1000
  const y = (v:number) => 200*(1-v)
  const line = (key: 'minimum'|'maximum') => 'M0,200' +
    curve.steps.map(step => 'H' + x(step.x) + 'V' + y(step[key])).join('') + 'H1000'
  const label = time ? 'Residence time' : 'Radiant exposure'
  function save() {
    if (!curve) return
    const rows = curve.steps.map(s => [run, time ? '' : band, outlet ?? 'all', curve.total, s.x,
      s.minimum, s.maximum, limit, minimum, possible].join(','))
    const suffix = time ? 's' : 'J_m2'
    const header = 'run,band_index,outlet,total_weight,x_' + suffix +
      ',fraction_le_min,fraction_le_max,threshold_' + suffix + ',fraction_lt_min,fraction_lt_max'
    download(new Blob([[header,...rows].join('\n')], {type:'text/csv'}), run + '-' +
      (time ? 'residence' : 'exposure-' + band) + '-outlet-' + (outlet ?? 'all') + '-cdf.csv')
  }
  return <section className="outlet-curve" aria-label={label + ' cumulative distribution'}>
    <div className="row wrap">
      <EngineeringField label={'Threshold (' + unit + ')'}>
        <input type="number" min="0" step="any" required key={limit} defaultValue={limit}
          onBlur={e => {
            const valid = e.currentTarget.validity.valid && Number.isFinite(e.currentTarget.valueAsNumber)
            setInvalid(!valid)
            if (valid) setCutoff(e.currentTarget.valueAsNumber)
          }}
          onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); e.currentTarget.blur() } }} />
      </EngineeringField>
      <button type="button" disabled={invalid} onClick={save}>Export CDF CSV</button>
    </div>
    {cutoff === undefined && <small>Initial threshold at half the largest plotted value. Set your own comparison level.</small>}
    {invalid && <p role="alert">Enter a finite, nonnegative threshold. The last valid value is still shown.</p>}
    <p aria-live="polite"><strong>{fraction}</strong> of selected outlet weight below {format(limit)} {unit}
      {' · '}{curve.events.length} arrivals</p>
    <div className="outlet-step">
      {[0,.25,.5,.75,1].map(v => <span key={v} style={{bottom:percent(v)}}>{percent(v)}</span>)}
      <svg viewBox="0 0 1000 200" preserveAspectRatio="none" role="img"
        aria-label={label + ' · cumulative outlet weight at or below each observation'}>
        {[0,50,100,150,200].map(v => <path key={v} d={'M0,'+v+'H1000'} stroke="var(--line)" />)}
        {curve.coverage < 1 && <path d={line('maximum')} stroke="var(--color-info)" strokeDasharray="5 4" />}
        <path d={line('minimum')} stroke="var(--teal)" />
        <path d={'M'+x(limit)+',0V200'} stroke="var(--heading)" strokeDasharray="3 3" />
      </svg>
      <i style={{left:percent(limit/end), bottom:percent(minimum)}} />
      {minimum !== possible && <i style={{left:percent(limit/end), bottom:percent(possible)}} />}
      <aside><span>0</span><span>{format(end/2)}</span><span>{format(end)} {unit}</span></aside>
    </div>
    <input type="range" aria-label="Adjust threshold" min="0" max={end} step="any" value={limit}
      aria-valuetext={format(limit)+' '+unit} onChange={e => { setInvalid(false); setCutoff(e.target.valueAsNumber) }} />
    <p>Steps include equal values. The threshold excludes ties. Only particles reaching the selected outlets count.</p>
    {curve.coverage < 1 && <p>Complete coverage {percent(curve.coverage)}. The solid and dashed lines bound the fraction
      using partial exposure as a lower limit. These bounds describe missing coverage only.</p>}
    <details><summary>Classify arrivals</summary>
      <div className="outlet-records"><table>
        <thead><tr><th>Particle</th><th>{unit}</th><th>Weight</th><th>Threshold</th></tr></thead>
        <tbody>{curve.events.map(p => <tr key={p.id}>
          <td>{inspect ? <button type="button" onClick={() => inspect(p.id)}>{p.id+1}</button> : p.id+1}</td>
          <td>{!p.known && '≥ '}{format(p.x)}</td><td>{format(p.weight)}</td>
          <td>{p.x >= limit ? 'At or above' : p.known ? 'Below' : 'Unknown'}</td>
        </tr>)}</tbody>
      </table></div>
    </details>
  </section>
}
