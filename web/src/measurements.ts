import type { CadBuild } from '../../experiments/p2/contracts'

export function tuple(values: number[], format: (n: number) => string) {
  return values.length ? '(' + values.map(format).join(', ') + ')' : ''
}

export function quantity(value: number, b: CadBuild, dim: number, format: (n: number) => string) {
  return format(value / b.scale ** dim) + ' ' + b.unit + ['', '', '²', '³'][dim]
}

// Machine data is taken directly from the native inventory, never rendered cells.
export function domainTable(b: CadBuild, ids: number[], separator = ',') {
  const columns = [
    'project',
    'revision',
    'component',
    'target',
    'build',
    'topology',
    'gmsh',
    'scope',
    'domain',
    'owners',
    b.dimension === 3 ? 'volume_m3' : 'area_m2',
    'coordinate_unit',
    'x_min',
    'y_min',
    'z_min',
    'x_max',
    'y_max',
    'z_max',
    'boundaries',
  ]
  const rows = ids.map((id) => {
    const e = b.entities.domain[id - 1]
    return [
      b.project,
      b.revision,
      b.component,
      b.target,
      b.build,
      b.topology,
      b.kernel,
      b.final ? 'final' : b.local ? 'local' : 'prefix',
      id,
      e.owners.join('|'),
      e.measure,
      b.unit,
      ...e.bounds,
      e.down.join('|'),
    ]
  })
  return (
    [columns, ...rows]
      .map((row) =>
        row
          .map((cell) => {
            const raw = String(cell ?? '')
            return raw.includes(separator) || /["\r\n]/.test(raw)
              ? '"' + raw.replaceAll('"', '""') + '"'
              : raw
          })
          .join(separator),
      )
      .join('\r\n') + '\r\n'
  )
}
