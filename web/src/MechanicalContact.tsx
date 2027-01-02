import { useEffect, useState } from 'react'
import { csvCell } from './analysisReport'
import { download, explain, type Client } from './api'
import { EngineeringField, PropertyFacts, PropertySection } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import { describe, XYChart } from './ScientificChart'
import type { FieldSource } from './scene'
import { ContactFaceMap } from './ContactFaceMap'

export type MechanicalContactReport = {
  pair: string
  label: string
  source: number[]
  destination: number[]
  status: 'open' | 'touching' | 'engaged'
  initial_clearance_m?: number
  minimum_gap_m: number
  maximum_gap_m: number
  mean_pressure_Pa: number
  active_nodes: number
  nodes: number
  inputs: Record<'gap' | 'pressure' | 'weight' | 'active' | 'contact_load', string> & { shear?: string; stick?: string }
  sliding?: { coefficient: number; direction: [number, number, number]; resistance: number }
  sticking?: { maximum_tangential_jump_m: number; resultant: number; integrated_shear: number; nodes: number }
  coulomb?: { coefficient: number; regime: 'open' | 'stick' | 'slide'; active_nodes: number;
    minimum_cone_excess_Pa?: number; maximum_cone_excess_Pa?: number; minimum_slip_m?: number;
    maximum_slip_m?: number; stick_trial_sha256?: string; free_trial_sha256?: string }
} & ({ length_m: number; compressive_force_N_per_m: number } |
  { area_m2: number; compressive_force_N: number })

export function MechanicalContact({ report, source, client }: { report: MechanicalContactReport; source: FieldSource; client: Client }) {
  const spatial = 'area_m2' in report
  const kind = spatial ? 'face' : 'edge'
  const measure = spatial ? report.area_m2 : report.length_m
  const force = spatial ? report.compressive_force_N : report.compressive_force_N_per_m
  const { sliding, sticking, coulomb } = report
  const forceUnit = spatial ? 'N' : 'N/m'
  function exportContact() {
    const fields = ['gap', 'pressure', 'weight', 'active', 'contact_load'] as const
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'pair', 'source_' + kind + 's',
      'destination_' + kind + 's', 'state', 'minimum_gap_m', 'maximum_gap_m', spatial ? 'area_m2' : 'length_m',
      spatial ? 'compressive_force_N' : 'compressive_force_N_per_m',
      'mean_pressure_Pa', 'active_nodes', 'nodes', ...fields.map(name => name + '_sha256'),
      ...(report.initial_clearance_m === undefined ? [] : ['initial_clearance_m']),
      ...(sliding ? ['sliding_friction', 'slide_x', 'slide_y', 'slide_z', 'sliding_force_' + (spatial ? 'N' : 'N_per_m'),
        'shear_sha256'] : []),
      ...(sticking ? ['sticking_nodes', 'maximum_tangential_jump_m', 'shear_resultant_' + (spatial ? 'N' : 'N_per_m'),
        'integrated_shear_' + (spatial ? 'N' : 'N_per_m'), 'shear_sha256', 'stick_sha256'] : []),
      ...(coulomb ? ['coulomb_friction', 'coulomb_state', 'trial_active_nodes', 'minimum_trial_cone_excess_Pa',
        'maximum_trial_cone_excess_Pa', 'minimum_slip_m', 'maximum_slip_m', 'stick_trial_sha256', 'free_trial_sha256'] : [])]
    const row = [source.run, source.revision, source.artifact, source.mesh_hash, report.pair,
      report.source.join(' '), report.destination.join(' '), report.status, report.minimum_gap_m,
      report.maximum_gap_m, measure, force, report.mean_pressure_Pa,
      report.active_nodes, report.nodes, ...fields.map(name => report.inputs[name]),
      ...(report.initial_clearance_m === undefined ? [] : [report.initial_clearance_m]),
      ...(sliding ? [sliding.coefficient, ...sliding.direction, sliding.resistance, report.inputs.shear] : []),
      ...(sticking ? [sticking.nodes, sticking.maximum_tangential_jump_m, sticking.resultant, sticking.integrated_shear,
        report.inputs.shear, report.inputs.stick] : []),
      ...(coulomb ? [coulomb.coefficient, coulomb.regime, coulomb.active_nodes, coulomb.minimum_cone_excess_Pa,
        coulomb.maximum_cone_excess_Pa, coulomb.minimum_slip_m, coulomb.maximum_slip_m,
        coulomb.stick_trial_sha256, coulomb.free_trial_sha256] : [])]
    const csv = [columns, row].map(values => values.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-' + report.pair + '-mechanical-contact.csv')
  }
  return <PropertySection title={coulomb ? 'Automatic Coulomb contact results' : sticking ? 'Sticking contact results'
    : sliding ? 'Steady sliding contact results' : 'Frictionless contact results'}>
    <PropertyFacts rows={[
      ['Pair', report.label + ' · ' + kind + 's ' + report.source.join(', ') + ' ↔ ' + report.destination.join(', ')],
      ['State', report.status.charAt(0).toUpperCase() + report.status.slice(1)],
      ...(report.initial_clearance_m === undefined ? [] :
        [['Initial clearance', describe(report.initial_clearance_m) + ' m'] as [string, string]]),
      ['Gap range', describe(report.minimum_gap_m) + ' … ' + describe(report.maximum_gap_m) + ' m'],
      ['Compressive force', describe(force) + ' ' + forceUnit],
      ...(coulomb ? [
        ['Tangential state', {open:'Open',stick:'Sticking',slide:'Sliding'}[coulomb.regime]],
        ['Coulomb coefficient', describe(coulomb.coefficient)],
        ...(coulomb.maximum_slip_m === undefined ? [] : [
          ['Slip range', describe(coulomb.minimum_slip_m ?? 0) + ' … ' + describe(coulomb.maximum_slip_m) + ' m'],
        ]),
      ] as [string, string][] : []),
      ...(sliding ? [
        ...(!coulomb ? [['Friction coefficient', describe(sliding.coefficient)]] : []),
        [coulomb ? 'Source sliding direction' : 'Prescribed source sliding direction', sliding.direction.map(describe).join(', ')],
        ['Integrated shear magnitude', describe(sliding.resistance) + ' ' + forceUnit],
      ] as [string, string][] : []),
      ...(sticking ? [
        ['Sticking source nodes', sticking.nodes + ' / ' + report.nodes],
        ['Maximum tangential displacement jump', describe(sticking.maximum_tangential_jump_m) + ' m'],
        ['Shear resultant magnitude', describe(sticking.resultant) + ' ' + forceUnit],
        ['Integrated shear magnitude', describe(sticking.integrated_shear) + ' ' + forceUnit],
      ] as [string, string][] : []),
      ['Mean pressure over the source ' + kind, describe(report.mean_pressure_Pa) + ' Pa'],
      ['Active source nodes', report.active_nodes + ' / ' + report.nodes],
    ]} />
    <div className="engineering-actions"><button type="button" onClick={exportContact}>Export contact results (CSV)</button></div>
    {spatial ? <ContactFaceMap report={report} source={source} client={client} />
      : <ContactProfile report={report} source={source} client={client} />}
  </PropertySection>
}

type EdgeProfile = {
  axis: 'x' | 'y'
  edge: number
  pair: string
  inputs: MechanicalContactReport['inputs']
  mesh_hash: string
  gap_tolerance_m: number
  samples: {
    index: number
    coordinate_m: number
    xyz_m: [number, number, number]
    pressure_Pa: number
    shear_Pa?: number
    stick?: number
    gap_m: number
    weight_m: number
    active: number
  }[]
}

function ContactProfile({ report, source, client }: {
  report: MechanicalContactReport; source: FieldSource; client: Client
}) {
  const [requested, request] = useState(0)
  const [profile, load] = useState<EdgeProfile>()
  const [error, fail] = useState('')
  const [quantity, choose] = useState<'pressure_Pa' | 'gap_m' | 'shear_Pa'>('pressure_Pa')
  const [active, select] = useState(0)
  const { run, revision, artifact, mesh_hash: meshHash } = source
  const pair = report.pair
  const shear = !!report.inputs.shear
  const stick = !!report.inputs.stick
  const shearLabel = stick ? 'Tangential traction' : 'Sliding shear'
  useEffect(() => {
    if (!requested || profile) return
    const abort = new AbortController()
    client.query<EdgeProfile>({ op: 'mechanical-contact-profile', run, revision, artifact, pair }, abort.signal)
      .then(data => {
        if (data.mesh_hash !== meshHash || data.pair !== pair ||
          Object.entries(report.inputs).some(([key, hash]) => data.inputs[key as keyof EdgeProfile['inputs']] !== hash) ||
          (shear && data.samples.some(sample => !Number.isFinite(sample.shear_Pa))) ||
          (stick && data.samples.some(sample => !Number.isInteger(sample.stick)))) {
          throw new Error('The contact profile does not match the selected archive.')
        }
        load(data)
      })
      .catch(issue => {
        if (!abort.signal.aborted) fail(explain(issue))
      })
    return () => abort.abort()
  }, [artifact, client, meshHash, pair, profile, report.inputs, requested, revision, run, shear, stick])
  if (!profile) return <div className="engineering-actions">
    <button type="button" disabled={requested > 0 && !error} onClick={() => {
      fail('')
      request(attempt => attempt + 1)
    }}>{requested && !error ? 'Loading edge profile…' : 'Inspect edge profile'}</button>
    {error && <p role="alert">{error}</p>}
  </div>

  const sample = profile.samples[active]
  const stress = quantity !== 'gap_m'
  const label = quantity === 'shear_Pa' ? shearLabel : stress ? 'Normal pressure' : 'Normal gap'
  const [distanceUnit, distanceScale] = chartScale('m', profile.samples.at(-1)!.coordinate_m)
  const peak = profile.samples.reduce((maximum, point) => Math.max(maximum, Math.abs(point[quantity]!)), 0)
  const [unit, scale] = stress ? chartScale('Pa', peak) : chartScale('m', Math.max(peak, 1e-6))
  const resolution = scale * (stress ? 1e-11 * peak : profile.gap_tolerance_m)
  function exportProfile(data: EdgeProfile) {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'pair', 'source_edge',
      'node_index', 'distance_m', 'x_m', 'y_m', 'z_m', 'pressure_Pa', 'gap_m', 'weight_m', 'active',
      'pressure_sha256', 'gap_sha256', 'weight_sha256', 'active_sha256',
      ...(shear ? [stick ? 'tangential_traction_Pa' : 'sliding_shear_Pa', 'shear_sha256'] : []),
      ...(stick ? ['stick', 'stick_sha256'] : [])]
    const rows = data.samples.map(point => [source.run, source.revision, source.artifact, data.mesh_hash,
      data.pair, data.edge, point.index, point.coordinate_m, ...point.xyz_m, point.pressure_Pa,
      point.gap_m, point.weight_m, point.active, data.inputs.pressure, data.inputs.gap,
      data.inputs.weight, data.inputs.active, ...(shear ? [point.shear_Pa, data.inputs.shear] : []),
      ...(stick ? [point.stick, data.inputs.stick] : [])])
    const csv = [columns, ...rows].map(values => values.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-' + data.pair + '-contact-profile.csv')
  }
  return <div className="definition-plot">
    <EngineeringField label="Edge profile">
      <select aria-label="Edge profile" value={quantity} onChange={event =>
        choose(event.target.value as typeof quantity)}>
        <option value="pressure_Pa">Normal pressure</option>
        <option value="gap_m">Normal gap</option>
        {shear && <option value="shear_Pa">{shearLabel}</option>}
      </select>
    </EngineeringField>
    <XYChart label={label + ' on source edge ' + profile.edge} ordinate={label} unit={unit}
      argument={'Distance along +' + profile.axis.toUpperCase()} argumentUnit={distanceUnit}
      series={[{ label, samples: profile.samples.map(point => ({
        coordinate: point.coordinate_m * distanceScale, value: point[quantity]! * scale,
      })) }]} active={active} select={select} markSamples logarithmic={false} ordinateResolution={resolution} />
    <output>Distance {describe(sample.coordinate_m * distanceScale)} {distanceUnit} · {label} {describe(sample[quantity]! * scale)} {unit}
      {sample.stick !== undefined && (sample.stick === 1 ? ' · Sticking' : ' · Free tangentially')}
    </output>
    <div className="engineering-actions">
      <button type="button" onClick={() => exportProfile(profile)}>Export edge profile (CSV)</button>
    </div>
  </div>
}
