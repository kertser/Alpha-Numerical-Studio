import { useEffect, useState } from 'react'
import { download } from './api'
import { csvCell } from './analysisReport'
import { PropertyFacts, PropertySection } from './EngineeringForm'
import { describe, XYChart } from './ScientificChart'
import type { FieldSource } from './scene'

type VentFlux = {
  liquid_out_m2_s: number
  liquid_in_m2_s: number
  gas_out_m2_s: number
  gas_in_m2_s: number
}

export type TankReport = {
  liquid_width: number
  liquid_height: number
  liquid_density: number
  liquid_viscosity: number
  gas_density: number
  gas_viscosity: number
  gravity: number
  surface_tension: number
  vent_boundary?: number | null
  vent_pressure_Pa?: number
  vent_source?: { entry: string; checksum: string }
  samples: { time_s: number; liquid_area_m2: number; centroid_m: [number, number]; native_sha256: string
    column_depths_m?: number[]; vent_flux?: VentFlux }[]
  column_grid?: { edges_m: number[]; checksum: string }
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
  const initial = report.samples[0].liquid_area_m2
  const series = ['X', 'Y'].map((axis, i) => ({
    label: axis, samples: report.samples.map(sample => ({ coordinate: sample.time_s, value: sample.centroid_m[i] })),
  }))
  function exportHistory() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Mesh SHA-256', 'Time (s)', 'Liquid area (m^2)',
      'Centroid X (m)', 'Centroid Y (m)', 'Native phase fraction SHA-256', 'History SHA-256']
    if (vent) columns.push('Top edge', 'Atmospheric pressure (Pa)', 'Liquid inflow (m^2/s)', 'Liquid outflow (m^2/s)',
      'Gas inflow (m^2/s)', 'Gas outflow (m^2/s)', 'Vent flux SHA-256')
    const rows = report.samples.map(sample => [source.run, source.revision, source.artifact, source.mesh_hash,
      sample.time_s, sample.liquid_area_m2, ...sample.centroid_m, sample.native_sha256, report.checksum,
      ...(vent ? [report.vent_boundary, report.vent_pressure_Pa, sample.vent_flux?.liquid_in_m2_s,
        sample.vent_flux?.liquid_out_m2_s, sample.vent_flux?.gas_in_m2_s, sample.vent_flux?.gas_out_m2_s,
        report.vent_source?.checksum] : [])])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-free-surface.csv')
  }
  return <PropertySection title="Free-surface results" id={anchor}>
    <XYChart series={series} label="Liquid centroid" ordinate="Position" unit="m" argument="Time" argumentUnit="s"
      active={index} select={select} logarithmic={false} table={false} />
    <PropertyFacts rows={[
      ['Time', describe(current.time_s) + ' s'],
      ['Liquid volume per unit depth', describe(current.liquid_area_m2) + ' m²'],
      ['Change from initial fill', describe(100*(current.liquid_area_m2/initial-1)) + '%'],
      ['Liquid centroid', current.centroid_m.map(describe).join(', ') + ' m'],
    ]} />
    <small>Integrals use the native cell volume fractions. The surface plot uses a bounded nodal average.</small>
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
        ['Top edge', String(report.vent_boundary)],
        ['Static pressure', describe(report.vent_pressure_Pa!) + ' Pa'],
      ]} />
      {current.vent_flux ? <PropertyFacts rows={[
        ['Liquid inflow', describe(current.vent_flux.liquid_in_m2_s) + ' m²/s'],
        ['Liquid outflow', describe(current.vent_flux.liquid_out_m2_s) + ' m²/s'],
        ['Gas inflow', describe(current.vent_flux.gas_in_m2_s) + ' m²/s'],
        ['Gas outflow', describe(current.vent_flux.gas_out_m2_s) + ' m²/s'],
      ]} /> : <p>Flow rates are available at saved solver outputs.</p>}
      <small>Rates sum native face fluxes separately in each direction, per unit tank depth.</small>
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
  const samples = depths.map((value, i) => ({
    coordinate: 500*(edges[i]+edges[i+1]), value: 1000*value,
  }))
  function exportDepth() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Mesh SHA-256', 'Time (s)', 'Left X (m)', 'Right X (m)',
      'Equivalent depth (m)', 'Liquid area (m^2)', 'Native phase fraction SHA-256', 'Grid SHA-256', 'History SHA-256']
    const rows = depths.map((value, i) => [source.run, source.revision, source.artifact, source.mesh_hash, time,
      edges[i], edges[i+1], value, value*(edges[i+1]-edges[i]), native, grid.checksum, checksum])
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
