type Reading = { complex?: { real: number; imaginary: number } }

export function polarScale(samples: Reading[]) {
  const peak = samples.reduce((max, { complex: c }) => c ? Math.max(max, Math.hypot(c.real, c.imaginary)) : max, 0)
  if (!peak) return 0
  const step = 10 ** (Math.floor(Math.log10(peak)) - 1)
  const limit = Math.ceil(peak / step / 4) * 4 * step
  return Number.isFinite(limit) && limit >= peak ? limit : peak
}

// Direct projection avoids phase wrapping and preserves the zero-amplitude sample.
export function polarPoints(samples: Reading[], cx: number, cy: number, radius: number) {
  const limit = polarScale(samples)
  const points = samples.map(({ complex }) => complex && ({
    x: cx + complex.real / (limit || 1) * radius,
    y: cy - complex.imaginary / (limit || 1) * radius,
  }))
  return { limit, points }
}

export function pickPhasor(points: ReturnType<typeof polarPoints>['points'], x: number, y: number, active: number) {
  let nearest = 12
  let hit = -1
  for (let step = 1; step <= points.length; step++) {
    const index = (active + step) % points.length
    const point = points[index]
    if (!point) continue
    const distance = Math.hypot(x - point.x, y - point.y)
    if (distance < nearest) {
      hit = index
      nearest = distance
    }
  }
  return hit
}
