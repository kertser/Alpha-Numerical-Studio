export type BoundaryTransport = {
  normal: string
  outward_m3_s: number
  bidirectional: boolean
  velocity_hash: string
} & ({ mixed_K: number | null } | { mixed_mol_m3: number | null; advective_mol_s: number })

export function transportReadings(port: BoundaryTransport): [string, number | null, string][] {
  const flow: [string, number, string] = ['Net outward flow', port.outward_m3_s, 'm³/s']
  return 'advective_mol_s' in port
    ? [flow, ['Advective molar flow', port.advective_mol_s, 'mol/s'],
        ['Flow-weighted concentration', port.mixed_mol_m3, 'mol/m³']]
    : [flow, ['Flow-weighted temperature', port.mixed_K, 'K']]
}

export type StressResultant = {
  force: number[]
  moment: number[]
  origin_m: number[]
  per_depth: boolean
  stress_domain?: number
}

export function loadReadings(load: StressResultant): [string, number, string][] {
  const force = load.per_depth ? 'N/m' : 'N'
  const moment = load.per_depth ? 'N·m/m' : 'N·m'
  const axes = ['X', 'Y', 'Z']
  const rows: [string, number, string][] = []
  for (const i of load.per_depth ? [0, 1] : [0, 1, 2]) rows.push(['Force ' + axes[i], load.force[i], force])
  for (const i of load.per_depth ? [2] : [0, 1, 2]) rows.push(['Moment ' + axes[i], load.moment[i], moment])
  for (const i of load.per_depth ? [0, 1] : [0, 1, 2]) rows.push(['Origin ' + axes[i], load.origin_m[i], 'm'])
  return rows
}
