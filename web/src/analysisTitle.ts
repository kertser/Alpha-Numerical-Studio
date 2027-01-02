// The title control accepts 80 UTF-16 code units. Reserve the entire suffix
// before truncating, and never split a supplementary character at the cut.
export function copyTitle(title: string, existing: string[]) {
  const used = new Set(existing)
  const stem = title.trim().replace(/ · copy(?: [0-9]+)?$/, '')
  for (let n = 1; ; n++) {
    const suffix = n === 1 ? ' · copy' : ' · copy ' + n
    const prefix = stem.slice(0, 80 - suffix.length).replace(/[\ud800-\udbff]$/, '').trimEnd()
    const candidate = prefix + suffix
    if (!used.has(candidate)) return candidate
  }
}
