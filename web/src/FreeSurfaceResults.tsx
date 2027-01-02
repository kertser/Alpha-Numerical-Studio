import { useEffect, useState } from 'react'
import { download } from './api'
import { csvCell } from './analysisReport'
import { PropertyFacts, PropertySection } from './EngineeringForm'
import { describe, XYChart } from './ScientificChart'
import type { FieldSource } from './scene'

type VentFlux = Partial<Record<`${'liquid' | 'gas'}_${'in' | 'out'}_m${2 | 3}_s`, number>>
type PhaseSample = { time_s: number; liquid_area_m2?: number; liquid_volume_m3?: number
  centroid_m: [number, number] | [number, number, number]; native_sha256: string
  column_depths_m?: number[]; vent_flux?: VentFlux; phase_pressure_difference_Pa?: number; peak_cell_speed_m_s?: number }

export type TankReport = {
  liquid_width?: number | null
  liquid_height?: number | null
  initial_drop?: { center_m: [number, number, number]; radius_m: number } | null
  initial_drop_volume_m3?: number
  capillary_reference_Pa?: number
  liquid_density: number
  liquid_viscosity: number
  gas_density: number
  gas_viscosity: number
  gravity: number
  surface_tension: number
  dimension?: 2 | 3
  vent_boundary?: number | null
  vent_pressure_Pa?: number
  vent_source?: { entry: string; checksum: string }
  samples: PhaseSample[]
  column_grid?: { edges_m: number[]; span_m?: number; checksum: string }
  checksum: string
}

export function FreeSurfaceResults({ report, source, anchor, frame, show }: {
  report: TankReport; source: FieldSource; anchor: string; frame: number; show: (frame: number) => void
}) {
  const [selected, select] = useState<number>()
  useEffect(() => select(undefined), [frame])
  const index = selected ?? frame + 1
  const current = report.samples[index]
  const vent = report.vent_boundary != null && report.vent_pressure_Pa !== undefined
  const spatial = report.dimension === 3
  const size = (sample: PhaseSample) => spatial ? sample.liquid_volume_m3! : sample.liquid_area_m2!
  const initial = size(report.samples[0])
  const measureUnit = spatial ? 'm³' : 'm²'
  const rate = (sample: PhaseSample, phase: 'liquid' | 'gas', direction: 'in' | 'out') =>
    sample.vent_flux?.[`${phase}_${direction}_m${spatial ? 3 : 2}_s`]
  const fluxRows = [['Liquid inflow', 'liquid', 'in'], ['Liquid outflow', 'liquid', 'out'],
    ['Gas inflow', 'gas', 'in'], ['Gas outflow', 'gas', 'out']] as const
  const series = (spatial ? ['X', 'Y', 'Z'] : ['X', 'Y']).map((axis, i) => ({
    label: axis, samples: report.samples.map(sample => ({ coordinate: sample.time_s, value: sample.centroid_m[i] ?? null })),
  }))
  function exportHistory() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Mesh SHA-256', 'Time (s)',
      spatial ? 'Liquid volume (m^3)' : 'Liquid area (m^2)', 'Centroid X (m)', 'Centroid Y (m)',
      ...(spatial ? ['Centroid Z (m)'] : []), 'Native phase fraction SHA-256', 'History SHA-256']
    if (report.initial_drop) columns.push('Initial drop radius (m)', 'Initial drop volume (m^3)',
      'Phase pressure difference (Pa)', 'Laplace reference (Pa)', 'Peak cell speed (m/s)')
    if (vent) columns.push(spatial ? 'Top face' : 'Top edge', 'Atmospheric pressure (Pa)',
      ...fluxRows.map(([label]) => label + (spatial ? ' (m^3/s)' : ' (m^2/s)')), 'Vent flux SHA-256')
    const rows = report.samples.map(sample => [source.run, source.revision, source.artifact, source.mesh_hash,
      sample.time_s, size(sample), ...sample.centroid_m, sample.native_sha256, report.checksum,
      ...(report.initial_drop ? [report.initial_drop.radius_m, report.initial_drop_volume_m3,
        sample.phase_pressure_difference_Pa, report.capillary_reference_Pa, sample.peak_cell_speed_m_s] : []),
      ...(vent ? [report.vent_boundary, report.vent_pressure_Pa,
        ...fluxRows.map(([, phase, direction]) => rate(sample, phase, direction)), report.vent_source?.checksum] : [])])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-free-surface.csv')
  }
  return <PropertySection title="Free-surface results" id={anchor}>
    <XYChart series={series} label="Liquid centroid" ordinate="Position" unit="m" argument="Time" argumentUnit="s"
      active={index} select={select} logarithmic={false} table={false} />
    <PropertyFacts rows={[
      ['Time', describe(current.time_s) + ' s'],
      [spatial ? 'Liquid volume' : 'Liquid volume per unit depth', describe(size(current)) + ' ' + measureUnit],
      ['Change from initial fill', describe(100*(size(current)/initial-1)) + '%'],
      ['Liquid centroid', current.centroid_m.map(describe).join(', ') + ' m'],
      ['Initial drop radius', report.initial_drop ? describe(report.initial_drop.radius_m) + ' m' : ''],
      ['Phase pressure difference', current.phase_pressure_difference_Pa === undefined
        ? '' : describe(current.phase_pressure_difference_Pa) + ' Pa'],
      ['Laplace reference', report.capillary_reference_Pa === undefined ? '' : describe(report.capillary_reference_Pa) + ' Pa'],
      ['Peak cell speed', current.peak_cell_speed_m_s === undefined ? '' : describe(current.peak_cell_speed_m_s) + ' m/s'],
    ]} />
    <small>Integrals use the native cell volume fractions. The surface plot uses a bounded nodal average.
      {report.initial_drop && ' Pressure compares volume-weighted means for liquid fraction ≥ 0.95 and ≤ 0.05.'}
      {report.capillary_reference_Pa !== undefined && ' For a static drop, residual cell speed indicates parasitic flow.'}</small>
    <div className="engineering-actions">
      <button type="button" onClick={() => show(index-1)} disabled={index === 0}>Show saved phase field</button>
      <button type="button" onClick={exportHistory}>Export phase history CSV</button>
    </div>
    {report.column_grid && current.column_depths_m &&
      <LiquidDepth profile={{ time: current.time_s, depths: current.column_depths_m, native: current.native_sha256 }}
        grid={report.column_grid} source={source} checksum={report.checksum} />}
    {vent && <details>
      <summary>Atmospheric opening</summary>
      <PropertyFacts rows={[
        [spatial ? 'Top face' : 'Top edge', String(report.vent_boundary)],
        ['Static pressure', describe(report.vent_pressure_Pa!) + ' Pa'],
      ]} />
      {current.vent_flux ? <PropertyFacts rows={fluxRows.map(([label, phase, direction]) =>
        [label, describe(rate(current, phase, direction)!) + ' ' + measureUnit + '/s'])} />
        : <p>Flow rates are available at saved solver outputs.</p>}
      <small>Rates sum native face fluxes separately in each direction{spatial ? '.' : ', per unit tank depth.'}</small>
    </details>}
  </PropertySection>
}

function LiquidDepth({ profile, grid, source, checksum }: {
  profile: { time: number; depths: number[]; native: string }
  grid: NonNullable<TankReport['column_grid']>
  source: FieldSource
  checksum: string
}) {
  const [active, select] = useState(0)
  const { time, depths, native } = profile
  const edges = grid.edges_m
  const span = grid.span_m ?? 1
  const samples = depths.map((value, i) => ({
    coordinate: 500*(edges[i]+edges[i+1]), value: 1000*value,
  }))
  function exportDepth() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Mesh SHA-256', 'Time (s)', 'Left X (m)', 'Right X (m)',
      'Equivalent depth (m)', grid.span_m ? 'Liquid volume (m^3)' : 'Liquid area (m^2)',
      'Native phase fraction SHA-256', 'Grid SHA-256', 'History SHA-256']
    const rows = depths.map((value, i) => [source.run, source.revision, source.artifact, source.mesh_hash, time,
      edges[i], edges[i+1], value, value*(edges[i+1]-edges[i])*span, native, grid.checksum, checksum])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-liquid-depth-' + time + 's.csv')
  }
  return <details>
    <summary>Equivalent liquid depth</summary>
    <p>Liquid volume divided by the width and depth of each strip. The strip average includes any liquid above gas pockets.</p>
    <XYChart series={[{ label: 'Equivalent depth', samples }]} label="Equivalent liquid depth"
      unit="mm" argument="Strip centre X" argumentUnit="mm" active={active} select={select}
      stems logarithmic={false} table={false} />
    <div aria-live="polite">
      <PropertyFacts rows={[
        ['Strip', describe(1000*edges[active]) + ' to ' + describe(1000*edges[active+1]) + ' mm'],
        ['Equivalent depth', describe(samples[active].value) + ' mm'],
      ]} />
    </div>
    <button type="button" onClick={exportDepth}>Export liquid depth CSV</button>
  </details>
}
