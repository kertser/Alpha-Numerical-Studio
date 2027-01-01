import { useState } from 'react'
import { download } from './api'
import { csvCell } from './analysisReport'
import { PropertyFacts, PropertySection } from './EngineeringForm'
import { describe, XYChart } from './ScientificChart'
import type { FieldSource } from './scene'

export type TankReport = {
  liquid_width: number
  liquid_height: number
  liquid_density: number
  liquid_viscosity: number
  gas_density: number
  gas_viscosity: number
  gravity: number
  surface_tension: number
  samples: { time_s: number; liquid_area_m2: number; centroid_m: [number, number]; native_sha256: string }[]
  checksum: string
}

export function FreeSurfaceResults({ report, source, anchor, frame, show }: {
  report: TankReport; source: FieldSource; anchor: string; frame: number; show: (frame: number) => void
}) {
  const [selected, select] = useState<number>()
  const index = selected ?? frame + 1
  const current = report.samples[index]
  const initial = report.samples[0].liquid_area_m2
  const series = ['X', 'Y'].map((axis, i) => ({
    label: axis, samples: report.samples.map(sample => ({ coordinate: sample.time_s, value: sample.centroid_m[i] })),
  }))
  function exportHistory() {
    const columns = ['Run', 'Revision', 'Artifact SHA-256', 'Mesh SHA-256', 'Time (s)', 'Liquid area (m^2)',
      'Centroid X (m)', 'Centroid Y (m)', 'Native phase fraction SHA-256', 'History SHA-256']
    const rows = report.samples.map(sample => [source.run, source.revision, source.artifact, source.mesh_hash,
      sample.time_s, sample.liquid_area_m2, ...sample.centroid_m, sample.native_sha256, report.checksum])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-free-surface.csv')
  }
  return <PropertySection title="Free-surface results" id={anchor}>
    <XYChart series={series} label="Liquid centroid" ordinate="Position" unit="m" argument="Time" argumentUnit="s"
      active={index} select={select} logarithmic={false} />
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
  </PropertySection>
}
