import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { CellView } from '../../experiments/p2/contracts'
import { cellWindowProvenance, type CellReport } from './analysisReport'
import { colorLimits, rgba, transfer } from './colors'
import { displayUnit } from './fieldCatalogue'
import { download } from './api'

type Section = NonNullable<CellReport['section']>
const fmt = (n: number) => Number(n.toPrecision(5)).toString()
const initial: CellView = { index: 0, normal: 2, percent: 50, edges: false, palette: 'Viridis' }
const coordinates = 'XYZ'

function samples(section: Section) {
  if (!section.rectangles) return section.polygons
  return section.rectangles.map(([value, x, y, x1, y1], i) =>
    [i, value, x, y, x1, y, x1, y1, x, y1])
}

function exportSection(report: CellReport, section: Section, cells: number[][]) {
  const [a, b] = section.axes
  const row = report.rows[section.index]
  const origin = cellWindowProvenance(report.window)
  const rows = [['run,cell_hash,quantity_index,expression,unit,cell,value,corner,x_m,y_m,z_m', ...origin.headers].join(',')]
  const quote = (s: string) => '"' + (/^[=+@-]/.test(s.trimStart()) ? "'" : '') + s.replaceAll('"','""') + '"'
  const prefix = [report.source.run, report.cell_hash, section.index, quote(row.expression), quote(row.unit || '')]
  const suffix = origin.values.map(value => typeof value === 'string' ? quote(value) : value)
  for (const [id, value, ...polygon] of cells) {
    for (let i = 0; i < polygon.length; i += 2) {
      const xyz = Array(3).fill(section.offset ?? 0)
      xyz[a] = polygon[i]
      xyz[b] = polygon[i+1]
      rows.push([...prefix, id, value, i/2, ...xyz, ...suffix].join(','))
    }
  }
  download(new Blob([rows.join('\n')], { type: 'text/csv' }), 'cell-section-' + report.source.run + '.csv')
}

export function CellMap({ report, view, update, busy }: {
  report: CellReport; view?: CellView | null; update: (view?: CellView) => void; busy: boolean
}) {
  const section = report.section
  const first = report.rows.findIndex(r => !r.error)
  if (first < 0) return null
  if (!view) return <button type="button" disabled={busy}
    onClick={() => update({ ...initial, index: first })}>Map native cells</button>
  const next = (values: Partial<CellView>) => update({ ...view, ...values })
  return <>
    <div className="analysis-chart-tools">
      {!report.window && <label>Cell quantity
        <select disabled={busy} value={view.index} onChange={e => next({ index: Number(e.target.value) })}>
          {!report.rows[view.index] && <option value={view.index}>Choose expression</option>}
          {report.rows.map((row, index) => <option key={index} value={index} disabled={!!row.error}>
            {row.expression} {row.unit && '(' + displayUnit(row.unit) + ')'}
          </option>)}
        </select>
      </label>}
      {!report.planar && <>
        <label>Plane
          <select aria-label="Section plane" disabled={busy} value={view.normal}
            onChange={e => next({ normal: Number(e.target.value) as CellView['normal'] })}>
            {['YZ', 'XZ', 'XY'].map((plane, i) => <option key={plane} value={i}>{plane}</option>)}
          </select>
        </label>
        {view.through_cell != null ?
          <button type="button" disabled={busy} onClick={() => next({ through_cell: undefined })}>
            Return to {view.percent}% of span
          </button> :
        <label>{coordinates[view.normal]} (% of span)
          <input key={view.percent} type="number" disabled={busy} min={1} max={99}
            defaultValue={view.percent} style={{width:'5em'}}
            onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); e.currentTarget.blur() } }}
            onBlur={e => {
              const value = e.target.valueAsNumber
              if (!Number.isInteger(value) || value < 1 || value > 99) e.target.value = String(view.percent)
              else if (value !== view.percent) next({ percent: value })
            }} />
        </label>}
      </>}
      <label>Palette
        <select value={view.palette} disabled={busy}
          onChange={e => next({ palette: e.target.value as CellView['palette'] })}>
          <option>Viridis</option><option>Cividis</option><option value="Blue–red">Blue–red · zero</option>
        </select>
      </label>
      <label><input type="checkbox" disabled={busy} checked={view.edges}
        onChange={e => next({ edges: e.target.checked })} /> Cell edges</label>
      <button type="button" disabled={busy} onClick={() => update()}>Hide map</button>
    </div>
    {section && <Drawing report={report} section={section} view={view} />}
    <div className="analysis-chart-tools">
      {(['minimum','maximum'] as const).map(key => {
        const peak = report.rows[view.index]?.[key]
        return peak && <button type="button" key={key} disabled={busy} aria-pressed={view.through_cell === peak.cell}
          onClick={() => next({ through_cell: peak.cell })}>Locate {key} · Cell {peak.cell}</button>
      })}
      {section?.planar && view.through_cell != null &&
        <button type="button" disabled={busy} onClick={() => next({ through_cell: undefined })}>Clear locator</button>}
    </div>
  </>
}

function Drawing({ report, section, view }: { report: CellReport; section: Section; view: CellView }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const cells = useMemo(() => samples(section), [section])
  const pick = useRef<(x:number, y:number) => number[] | undefined>(() => undefined)
  const [picked, select] = useState<number[]>()
  const selected = picked && cells.includes(picked) ? picked : cells.find(c => c[0] === view.through_cell)
  const row = report.rows[section.index]
  const unit = displayUnit(row.unit || '')
  const [a, b] = section.axes
  const statistic = report.window ? report.window.statistic === 'mean' ? 'Time mean · ' : 'RMS fluctuation · ' : ''
  const title = statistic + row.expression + ' (' + unit + ')'
  const plane = section.planar ? 'XY' : coordinates[a] + coordinates[b] + ' · ' +
    coordinates[view.normal] + ' = ' + fmt(section.offset!*1000) + ' mm'
  useLayoutEffect(() => {
    const node = canvas.current
    if (!node || !cells.length) return
    const { minimum: lo, maximum: hi } = colorLimits(row.minimum!.value, row.maximum!.value,
      view.palette === 'Blue–red' ? 'symmetric' : undefined)
    const { stops } = transfer(view.palette, 0, lo, hi)
    const colors = rgba(stops)
    const ramp = Array.from({ length: 1024 }, (_, i) =>
      'rgb(' + colors.slice(4*i, 4*i+3).join(',') + ')')
    const [[x0,y0],[x1,y1]] = section.bounds
    function draw(node: HTMLCanvasElement) {
      const w = Math.max(320, node.clientWidth)
      const h = Math.min(500, Math.max(215, 114 + (w-90)*(y1-y0)/(x1-x0)))
      const scale = Math.min((w-90)/(x1-x0), (h-114)/(y1-y0))
      const left = 54 + (w-90-(x1-x0)*scale)/2, bottom = 31 + (h-114+(y1-y0)*scale)/2
      const right = left + (x1-x0)*scale, top = bottom - (y1-y0)*scale
      const dpr = Math.min(3, Math.max(2, window.devicePixelRatio))
      node.width = Math.ceil(w*dpr)
      node.height = Math.ceil(h*dpr)
      const g = node.getContext('2d')!
      g.scale(dpr, dpr)
      g.fillStyle = '#f5f8fb'
      g.fillRect(0, 0, w, h)
      const paths: Path2D[] = []
      for (const cell of cells) {
        const p = new Path2D()
        for (let k = 2; k < cell.length; k+=2) {
          const x = left+(cell[k]-x0)*scale, y = bottom-(cell[k+1]-y0)*scale
          if (k === 2) p.moveTo(x,y)
          else p.lineTo(x,y)
        }
        p.closePath()
        paths.push(p)
        g.fillStyle = ramp[Math.max(0, Math.min(1023, Math.round((cell[1]-lo)/(hi-lo)*1023)))]
        g.fill(p)
        g.strokeStyle = view.edges ? '#1021329c' : g.fillStyle
        g.lineWidth = view.edges ? .65 : .38
        g.stroke(p)
      }
      if (selected) {
        const path = paths[cells.indexOf(selected)]
        g.lineWidth = 4
        g.strokeStyle = '#fff'
        g.stroke(path)
        g.lineWidth = 2
        g.strokeStyle = '#121f30'
        g.stroke(path)
      }
      pick.current = (x, y) => {
        const rect = node.getBoundingClientRect()
        const px = (x-rect.left)*node.width/rect.width, py = (y-rect.top)*node.height/rect.height
        const i = paths.findIndex(p => g.isPointInPath(p, px, py))
        return cells[i]
      }
      g.font = '12px system-ui'
      g.fillStyle = '#19374c'
      g.fillText(plane, 10, 17)
      g.textAlign = 'right'
      g.fillText(title, w-10, 17, w-185)
      g.fillText(fmt(y1*1000), left-5, top+4, 49)
      g.fillText(fmt(y0*1000), left-5, bottom, 49)
      if (bottom-top > 42) g.fillText(coordinates[b]+' mm', left-5, (bottom+top)/2+4)
      g.textAlign = 'center'
      if (right-left < 104) g.textAlign = 'right'
      g.fillText(fmt(x0*1000), left, bottom+16)
      if (right-left < 104) g.textAlign = 'left'
      g.fillText(fmt(x1*1000), right, bottom+16)
      g.textAlign = 'center'
      if (right-left > 104) g.fillText(coordinates[a]+' mm', (left+right)/2, bottom+16)
      const strip = g.createLinearGradient(42, 0, w-42, 0)
      for (const { t, color } of stops) strip.addColorStop(t, color)
      g.fillStyle = strip
      g.fillRect(42,h-40,w-84,11)
      g.fillStyle = '#19374c'
      const ticks = w < 470 ? 2 : 4
      for (let k = 0; k <= ticks; k++)
        g.fillText(fmt(lo+(hi-lo)*k/ticks), 42+(w-84)*k/ticks, h-11, Math.min(80, (w-84)/ticks-5))
    }
    draw(node)
    const observer = new ResizeObserver(() => draw(node))
    observer.observe(node)
    return () => observer.disconnect()
  }, [cells, row, view, section, a, b, title, plane, selected])
  if (!cells.length) return <p>No cells on this plane. Change the position or plane.</p>
  return <>
    <canvas aria-label={'Native cell field · '+title} aria-keyshortcuts="ArrowLeft ArrowRight Home End" tabIndex={0}
      ref={canvas} style={{ width:'100%', display:'block', cursor:'crosshair' }}
      onKeyDown={event => {
        if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
        const current = selected ? cells.indexOf(selected) : -1
        const target = { ArrowLeft: current < 0 ? cells.length-1 : current-1,
          ArrowRight: current+1, Home: 0, End: cells.length-1 }
        if (!Object.hasOwn(target, event.key)) return
        event.preventDefault()
        select(cells[Math.min(cells.length-1, Math.max(0, target[event.key as keyof typeof target]))])
      }}
      onClick={e => select(pick.current(e.clientX, e.clientY))} />
    <div className="analysis-chart-tools">
      <output>{selected
        ? 'Cell '+selected[0]+' · '+Number(selected[1].toPrecision(8))+' '+unit
        : 'Click a cell or use the arrow keys to inspect its value.'}</output>
      <button type="button" onClick={() => exportSection(report, section, cells)}>Cell map CSV</button>
    </div>
    <small>{cells.length.toLocaleString()} cells on plane · Constant within each cell · Range and statistics use all cells</small>
  </>
}
