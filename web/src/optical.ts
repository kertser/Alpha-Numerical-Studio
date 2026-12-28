/** Reference-only data. Never pass optical constants to the stationary solid setter. */
export type Reference = {
  name: string
  category: string
  note: string
  optical: string
  aliases: string[]
  properties: Record<string, string>
  conditions?: string
  metadata?: string
  path?: string
  digest?: string
  assignable: false
}

export async function personal(file: File): Promise<Reference[]> {
  if (file.size > 2_000_000) throw Error('Choose a library smaller than 2 MB')
  const parsed = JSON.parse(await file.text())
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw Error()
  const entries = Object.entries(parsed)
  if (!entries.length || entries.length > 500) throw Error('Expected 1–500 records')
  return entries.map(([name, value]) => {
    if (!name.trim() || name.length > 120 || !value || typeof value !== 'object') throw Error()
    const row = value as Record<string, unknown>
    const properties: Record<string, string> = {}
    for (const key of ['n', 'absorption', 'scattering', 'g']) {
      const field = row[key]
      if (field === undefined && key !== 'n') continue
      if (typeof field !== 'string' && typeof field !== 'number') throw Error()
      properties[key] = String(field)
    }
    return {
      name: 'Personal · ' + name,
      category: 'User materials',
      note: 'Local preview · unvalidated optical record',
      optical: typeof row.provenance === 'string' ? row.provenance : 'Source unspecified',
      properties,
      aliases: [],
      assignable: false,
    }
  })
}

/** Only bundled tables with a declared wavelength and known columns.
 * Preserve source order, including repeated wavelengths. */
export function opticalSamples(title: string, text: string) {
  const match = /^\d+ · λ \(µm\), (n, k|n|k)$/.exec(title)
  if (!match) return
  const columns = match[1].split(', ')
  const rows = text
    .trim()
    .split(/\r?\n/)
    .map((line) => line.trim().split(/\s+/).map(Number))
  if (
    rows.length < 2 ||
    rows.length > 50000 ||
    rows.some((row) => row.length !== columns.length + 1 || !row.every(Number.isFinite) || row[0] <= 0)
  )
    return
  return { columns, rows }
}
