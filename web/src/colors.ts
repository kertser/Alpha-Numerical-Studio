// Sequential stops sampled at 1/16 intervals from Matplotlib 3.11.2.
// Diverging blue–neutral–red is reserved for an explicit reference.
export const maps = {
  Viridis: [
    '#440154',
    '#48186a',
    '#472d7b',
    '#424086',
    '#3b528b',
    '#33638d',
    '#2c728e',
    '#26828e',
    '#21918c',
    '#1fa088',
    '#28ae80',
    '#3fbc73',
    '#5ec962',
    '#84d44b',
    '#addc30',
    '#d8e219',
    '#fde725',
  ],
  Cividis: [
    '#00224e',
    '#002e6a',
    '#1a386f',
    '#32436d',
    '#434e6c',
    '#535a6d',
    '#61656f',
    '#6f7073',
    '#7d7c78',
    '#8c8878',
    '#9b9476',
    '#aba072',
    '#bcae6c',
    '#cdbb63',
    '#dec958',
    '#f0d846',
    '#fee838',
  ],
  'Blue–red': [
    '#234c8b',
    '#487bb5',
    '#8bb4da',
    '#c2dbee',
    '#f6f6f4',
    '#f3cdba',
    '#e69878',
    '#bf573b',
    '#8f2526',
  ],
  'Classic Studio': [
    '#352a87',
    '#2155a8',
    '#1487b9',
    '#16b2ad',
    '#76cd83',
    '#d6df55',
    '#ffbc38',
    '#f57024',
    '#b92435',
  ],
}
export type Palette = keyof typeof maps
export function transfer(
  palette: Palette | undefined,
  center: number | undefined,
  min: number,
  max: number,
) {
  const name = palette && Object.hasOwn(maps, palette) ? palette : 'Viridis'
  const colors = maps[name]
  const mid = Math.floor(colors.length / 2)
  const diverge = name === 'Blue–red'
  if (diverge && !(center !== undefined && min < center && center < max)) return transferDefault()
  function transferDefault() {
    return {
      name: 'Viridis' as Palette,
      stops: maps.Viridis.map((color, i) => ({ color, t: i / (maps.Viridis.length - 1) })),
    }
  }
  const pivot = diverge ? (center! - min) / (max - min) : 0.5
  const stops = colors.map((color, i) => ({
    color,
    t: i <= mid ? (pivot * i) / mid : pivot + ((1 - pivot) * (i - mid)) / mid,
  }))
  return { name, stops }
}

export function rgba(stops: ReturnType<typeof transfer>['stops']) {
  const colors = new Uint8Array(1024 * 4)
  const rgb = stops.map(({ color }) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16)))
  for (let i = 0, k = 0; i < 1024; i++) {
    const t = i / 1023
    while (k < stops.length - 2 && t > stops[k + 1].t) k++
    const f = (t - stops[k].t) / (stops[k + 1].t - stops[k].t)
    colors.set([...rgb[k].map((v, j) => Math.round(v + (rgb[k + 1][j] - v) * f)), 255], i * 4)
  }
  return colors
}

export type Limits = 'symmetric' | [number, number]

// Pad nearly constant fields at the six-significant-digit display precision.
// This changes the lookup table only. Native extrema remain available.
export function colorLimits(low: number, high: number, limits?: Limits) {
  const scale = Math.max(Math.abs(low), Math.abs(high))
  if (limits === 'symmetric' && scale > 0) return { minimum: -scale, maximum: scale }
  if (
    Array.isArray(limits) &&
    limits.length === 2 &&
    limits.every(Number.isFinite) &&
    limits[1] > limits[0] &&
    Number.isFinite(limits[1] - limits[0])
  )
    return { minimum: limits[0], maximum: limits[1] }
  if (high - low <= scale * 1e-5) {
    const mid = low + (high - low) / 2
    const pad = scale === 0 ? 1 : scale * 1e-4
    return { minimum: mid - pad, maximum: mid + pad, padded: true }
  }
  return { minimum: low, maximum: high }
}

// minSICN is signed. The final classes denote invalid and missing observations.
export const qualityColors = [
  '#a62d25',
  '#e5653d',
  '#f29a4c',
  '#eeb56b',
  '#dbc38b',
  '#c2cda4',
  '#a5cdbb',
  '#83bfb2',
  '#62b1a5',
  '#459b92',
  '#17796f',
  '#883f8a',
  '#89929e',
]
export const qualityStops = qualityColors.map((color, index) => ({
  color,
  t: index / (qualityColors.length - 1),
}))
