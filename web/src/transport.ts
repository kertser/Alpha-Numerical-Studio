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
