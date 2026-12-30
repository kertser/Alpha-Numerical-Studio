import type { Manifest } from './scene'

// Classes always progress from worse to better. Native element counts precede display tessellation.
export const qualityNames = {
  quality: 'minSICN',
  scaledJacobian: 'Scaled Jacobian',
  edgeRatio: 'Edge ratio',
  aspectRatio: 'Aspect ratio',
  angleSkew: 'Equiangular skewness',
}
export type QualityMetric = keyof typeof qualityNames
export const isQuality = (id?: string): id is QualityMetric => !!id && Object.hasOwn(qualityNames, id)

export function qualityDescription(id: QualityMetric, planar: boolean, quad: boolean) {
  switch (id) {
    case 'quality': return 'Archived Gmsh minimum signed inverse condition number. Negative values indicate inversion.'
    case 'scaledJacobian': return planar
      ? 'Minimum signed corner sine in XY' + (quad ? '.' : ' × 2/√3.') + ' Positive orientation is counterclockwise.'
      : '√2 times the signed corner determinant divided by the largest product of three incident edge lengths.'
    case 'angleSkew': return 'Largest angular departure from ' + (quad ? '90°' : '60°') +
      ', divided by the available angle to 0° or 180°. Reflex quadrilaterals are excluded.'
    case 'edgeRatio': return 'Longest corner edge divided by the shortest. This ratio can miss flat elements.'
    case 'aspectRatio': return 'Longest edge divided by minimum altitude, normalized by ' +
      (planar ? '√3/2' : '√(2/3)') + ' so the regular element scores 1.'
  }
}

const ratio = [10, 8, 6, 5, 4, 3, 2.5, 2, 1.5, 1.2, 1]
export function qualityBin(id: QualityMetric, i: number): [string, string] {
  if (i === 11) return ['×', 'Invalid']
  if (i === 12) return ['?', 'Missing']
  if (id === 'edgeRatio' || id === 'aspectRatio')
    return [String(ratio[i]), i ? `[${ratio[i]}, ${ratio[i-1]})` : '≥ 10']
  if (id === 'angleSkew')
    return [String((10-i)/10), i ? `[${(10-i)/10}, ${(11-i)/10})` : '1']
  return i === 0 ? ['−', id === 'quality' ? 'Inverted · [−1, 0)' : 'Negative · [−1, 0)']
    : [String((i-1)/10), `[${(i-1)/10}, ${i/10}${i === 10 ? ']' : ')'}`]
}


export function compatibleQuality(a: Manifest, b: Manifest) {
  if (!a.metrics || !b.metrics || a.project !== b.project || !a.component || a.component !== b.component ||
    !a.topology || a.topology !== b.topology || !a.meshFrame || a.meshFrame !== b.meshFrame ||
    a.surface !== b.surface || a.elementOrder !== b.elementOrder || a.elementFamily !== b.elementFamily ||
    !isQuality(a.metric) || a.metric !== b.metric || !!a.cut !== !!b.cut) return false
  if (!a.cut) return true
  const x = a.metrics.sectionOffset, y = b.metrics.sectionOffset
  return a.cut.normal.join() === b.cut?.normal.join() && x !== undefined && y !== undefined &&
    Math.abs(x-y) <= 1e-12*Math.max(1, Math.abs(x), Math.abs(y))
}

export function qualityAxis(count: number, total: number, share: boolean) {
  return share ? (total > 0 ? 100*count/total : 0) : count
}
