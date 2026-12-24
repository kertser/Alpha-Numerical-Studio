// The intersection at (9,9) is the pick point, in CSS pixels. The small glyph identifies the filter.
const glyphs: Record<string, string> = {
  object: 'M15 18l6-3 6 3v7l-6 3-6-3z M15 18l6 3 6-3M21 21v7',
  domain: 'M16 16h11v11H16z M19 19h5v5h-5z',
  boundary: 'M14 19l8-4 7 4-8 4z M14 19v6l7 4 8-4v-6M21 23v6',
  edge: 'M16 27l11-11M15 25v3h3M25 15h3v3',
  point: 'M21 17a4 4 0 1 0 .01 0M21 21h.1',
  window: 'M15 16h13v10H15z M18 21h7l-3-3m3 3-3 3',
  crossing: 'M15 16h13v10H15z M25 21h-7l3-3m-3 3 3 3',
  measure: 'M14 24l10-10 5 5-10 10z M17 21l3 3m0-6 2 2m1-5 3 3',
  rotate: 'M5 3a7 7 0 1 1-3 9M2 6l3-3 2 4M1 8Q10 16 18 8',
}
const cross = 'M1 9h6m4 0h6M9 1v6m0 4v6M9 9h.01'
const icons = new Map<string, string>()
export function cadCursor(mode: string, modifier = '') {
  if (['move', 'zoom-in', 'zoom-out', 'default'].includes(mode)) return mode
  const key = mode + modifier
  if (!icons.has(key)) {
    const path =
      (mode === 'rotate' ? '' : cross) +
      (glyphs[mode] || '') +
      (modifier === 'add' ? 'M20 7h8m-4-4v8' : modifier === 'toggle' ? 'M20 5h8m-4-3v6m-4 3h8' : '')
    const svg =
      '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><g fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="' +
      path +
      '" stroke="white" stroke-width="3.6"/><path d="' +
      path +
      '" stroke="' +
      (mode === 'crossing' ? '#006458' : '#122d4b') +
      '" stroke-width="1.6"/>' +
      (mode === 'boundary' ? '<path d="M15 19l7-3 6 3-7 3z" fill="#18c5c9"/>' : '') +
      '</g></svg>'
    icons.set(key, 'url("data:image/svg+xml,' + encodeURIComponent(svg) + '") 9 9, crosshair')
  }
  return icons.get(key)
}
