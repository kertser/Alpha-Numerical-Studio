import type { MaterialOrigin, OpticalLoss, PersonalCard, SpectralCoefficientTable } from '../../experiments/p2/contracts'
import type { Reference } from './optical'

export type Property = { key: string; label: string; unit: string }
export type Values = Record<string, string>
export const conductivityAxes = ['kxx', 'kyy', 'kzz']
export const planarConductivityAxes = conductivityAxes.slice(0, 2)
export type Origin = Omit<MaterialOrigin, 'acknowledged'>
export type Draft = PersonalCard
export type Choice = { library: string; properties: Values; custom?: MaterialOrigin; indexCard?: Draft }
export type NativeCard = {
  citation?: string
  grade?: string
  aliases?: string[]
  conditions?: string
  name: string
  category: string
  note: string
  properties: Values
  optical?: string
  dispersion?: string
  wavelength?: number[]
  indexCurve?: number[][] | null
  assignable: boolean
}
export type TemperatureFit = (typeof import('./nist-cryogenic.json'))[number]['fits'][number]
export type Card = Draft & {
  id: string
  category: string
  status:
    'Reviewed preset' | 'Reference' | 'Custom · unverified' | 'Measured · unverified' | 'Grade · unverified'
  kind: 'preset' | 'reference' | 'sample' | 'custom'
  note: string
  aliases?: string[]
  optical?: string
  dispersion?: string
  wavelength?: number[]
  indexCurve?: number[][] | null
  temperatureFits?: TemperatureFit[]
  sourceLink?: string
  spectrum?: Reference
  refs?: Values
}

// The server describes all editable fields. Only read-only references have
// additional quantities. Never map an optical extinction coefficient to k.
export const extra: Property[] = [
  { key: 'mu', label: 'Dynamic viscosity', unit: 'Pa*s' },
  { key: 'c', label: 'Speed of sound', unit: 'm/s' },
  { key: 'bulk', label: 'Bulk modulus · VRH', unit: 'GPa' },
  { key: 'shear', label: 'Shear modulus · VRH', unit: 'GPa' },
  { key: 'porosity', label: 'Porosity', unit: '%' },
]

export function nativeCards(rows: NativeCard[], fields: Property[]): Card[] {
  return rows.map((r) => {
    const properties: Values = {}
    for (const { key, unit } of [...fields, ...extra]) {
      const value = r.properties[key]
      if (value?.endsWith(' ' + unit)) properties[key] = value.slice(0, -1 - unit.length)
    }
    if (r.citation)
      return {
        ...r,
        properties,
        id: 'grade:' + r.name,
        citation: r.citation,
        grade: r.grade || r.name,
        conditions: r.conditions || 'Unspecified',
        kind: 'sample',
        status: 'Grade · unverified',
      }
    return {
      ...r,
      properties,
      id: 'studio:' + r.name,
      grade: r.name,
      citation: 'Studio · handbook values',
      conditions: r.name === 'Vacuum' ? 'Unspecified' : '20 °C · approximate constants',
      kind: r.assignable ? 'preset' : 'reference',
      status: r.assignable ? 'Reviewed preset' : 'Reference',
    }
  })
}

export function opticalCard(r: Reference): Card {
  return {
    name: r.name,
    aliases: r.aliases,
    category: r.category,
    note: r.note,
    properties: {},
    id: 'optical:' + (r.path || r.name),
    grade: r.name,
    spectrum: r,
    kind: 'reference',
    status: 'Reference',
    optical: r.optical,
    conditions: r.conditions || 'Unspecified',
    citation: r.path ? 'RefractiveIndex.INFO · CC0 · e6d15e3' : 'Private preview · unverified',
  }
}

export function engineeringCards(data: typeof import('./engineering.json')): Card[] {
  const cards: Card[] = []
  for (const r of data.stones)
    cards.push({
      name: r.name,
      grade: r.id,
      id: 'stone:' + r.id,
      category: 'Natural stone',
      properties: r.properties,
      citation:
        'L. Vanhoutteghem et al. · RIBuild 2020 · doi:10.5281/zenodo.3834309 · row ' +
        r.row +
        ' · CC BY 4.0',
      conditions: 'Temperature and moisture unspecified',
      kind: 'sample',
      status: 'Measured · unverified',
      note: 'RTU specimen. Bulk density and specific heat capacity (converted from J/g K). Review the conditions before using constant values.',
    })
  for (const r of data.fluids)
    cards.push({
      name: r.name + ' · HEOS',
      grade: r.id,
      id: 'fluid:' + r.id,
      category: r.phase === 'liquid' ? 'Liquids' : 'Gases',
      aliases: r.aliases,
      properties: Object.fromEntries(
        Object.entries(r.properties).filter(([, v]) => v !== undefined),
      ) as Values,
      refs: Object.fromEntries(Object.entries(r.refs).filter(([, v]) => v !== undefined)) as Values,
      citation: 'CoolProp 7.2.0 · HEOS · 98b3523 · MIT',
      conditions: '293.15 K · 101325 Pa · ' + r.phase.replace('_', ' '),
      kind: 'reference',
      status: 'Reference',
      note: 'Calculated fluid properties at the stated temperature, pressure and phase.',
    })
  for (const r of data.crystals)
    cards.push({
      name: r.name + ' · ' + r.id,
      grade: r.id,
      id: 'crystal:' + r.id,
      category: 'Crystals · elasticity',
      properties: r.properties,
      citation: 'M. de Jong et al. · Dryad 2016 · doi:10.5061/dryad.h505v · CC0',
      conditions: 'DFT · relaxed crystal · space group ' + r.group,
      kind: 'reference',
      status: 'Reference',
      note: 'Calculated elastic properties. Voigt–Reuss–Hill averages for the indicated structure. No thermal data.',
    })
  return cards
}

/** Taxonomy for existing source families. Imports and project views retain their own records. */
export function materialCategory(category: string): [string, string] {
  const split = category.split(' / ')
  if (split[0] === 'Metals') return ['Metals and alloys', split[1]]
  if (split[0] === 'Polymers') return ['Polymers', split[1]]
  switch (category) {
    case 'Glasses and ceramics':
      return ['Glasses and ceramics', '']
    case 'Optics · Elements':
      return ['Optical datasets', 'Elements']
    case 'Optics · Molecules and compounds':
      return ['Optical datasets', 'Compounds']
    case 'Crystals · elasticity':
      return ['Crystals and minerals', 'Elasticity datasets']
    case 'Natural stone':
      return ['Construction materials', 'Natural stone']
    case 'Liquids':
    case 'Gases':
    case 'Electrolytes':
      return ['Liquids and gases', category]
    default:
      return [category, '']
  }
}

export function cryogenicCards(data: typeof import('./nist-cryogenic.json')): Card[] {
  return data.map((dataset) => ({
    id: 'nist:' + dataset.id,
    name: dataset.name + ' · NIST',
    grade: dataset.name,
    category: dataset.category,
    aliases: dataset.aliases,
    properties: {},
    citation: 'NIST Cryogenic Technologies Group · Cryogenic Materials Properties',
    sourceLink: dataset.url,
    conditions: 'Cryogenic to room temperature · see each fit range',
    kind: 'reference',
    status: 'Reference',
    note: 'Published temperature-dependent reference data.',
    temperatureFits: dataset.fits,
  }))
}

export function temperatureRange(fit: TemperatureFit): [number, number] {
  return [Math.max(fit.equation[0], fit.measured[0]), Math.min(fit.equation[1], fit.measured[1])]
}

function evaluateFit(fit: TemperatureFit, temperature: number) {
  const polynomial = 'law' in fit
  const x = polynomial ? temperature : Math.log10(temperature)
  const value = fit.coefficients.reduceRight((sum, coefficient) => sum * x + coefficient, 0)
  if (!polynomial) return 10 ** value
  if (fit.law === 'relative-expansion') return (temperature < 23 ? -300.04 : value) * 1e-5
  return value
}

export function temperatureSamples(fit: TemperatureFit) {
  const [low, high] = temperatureRange(fit)
  return Array.from({ length: 161 }, (_, i) => {
    const temperature = low + ((high - low) * i) / 160
    return [temperature, evaluateFit(fit, temperature)]
  })
}

export function customCard(draft: Draft): Card {
  return {
    ...draft,
    ...(draft.index_nm && {
      optical: 'Personal optical data · model wavelength range',
      dispersion: 'Tabulated refractive index',
      indexCurve: draft.index_nm,
      wavelength: opticalRange(draft),
    }),
    id: 'custom:' + draft.name,
    category: 'My materials',
    status: 'Custom · unverified',
    kind: 'custom',
    note: 'Project assignments keep their own snapshot.',
  }
}

export function editable(properties: Values, fields: Property[]): Values {
  return Object.fromEntries(fields.filter((f) => properties[f.key]).map((f) => [f.key, properties[f.key]]))
}

export function missing(card: Pick<Card, 'properties'>, required: string[], magnetic = false, heatAxes = conductivityAxes) {
  const directional = conductivityAxes.some(key => !!card.properties[key]?.trim())
  return required.flatMap(key => key === 'k' && directional ? heatAxes : [key]).filter((key) => {
    const text = card.properties[key]?.trim()
    const value = Number(text)
    if (!text || !Number.isFinite(value)) return true
    if (key === 'nu') return value <= -1 || value >= 0.5
    if (key === 'eps') return value < 0 || value > 1
    if (key === 'sigma' && magnetic) return value < 0
    return key !== 'alpha' && value <= 0
  })
}

function fitScale(fit: TemperatureFit, field: Property) {
  const unit = fit.unit.replaceAll('·', '*')
  if (unit === field.unit) return 1
  if (unit === 'GPa' && field.unit === 'Pa') return 1e9
}

export function applicableFits(card: Card, fields: Property[]) {
  return (card.temperatureFits || []).filter((fit) =>
    fields.some((field) => field.key === fit.key && fitScale(fit, field) !== undefined),
  )
}

export function asChoice(
  card: Card,
  fields: Property[],
  temperature?: number,
  evaluated?: string[],
): Choice {
  const { name, grade, conditions, citation, kind, sourceLink } = card
  const properties = editable(card.properties, fields)
  const available = applicableFits(card, fields)
  const fits = evaluated ? available.filter((fit) => evaluated.includes(fit.key)) : available
  if (kind === 'reference' && !available.length && !Object.keys(properties).length)
    throw Error('This dataset has no properties supported by this material editor.')
  if (temperature !== undefined) {
    for (const field of fields) {
      const candidates = fits.filter((fit) => fit.key === field.key && fitScale(fit, field) !== undefined)
      if (!candidates.length) continue
      // At a shared endpoint use the fit for the interval beginning there.
      const fit = candidates.findLast((entry) => {
        const [low, high] = temperatureRange(entry)
        return Number.isFinite(temperature) && temperature >= low && temperature <= high
      })
      if (!fit) {
        const ranges = candidates.map((entry) => temperatureRange(entry).join('–')).join(', ')
        throw Error(
          field.label + ' is available from ' + ranges + ' K. Choose a temperature in that range.',
        )
      }
      const value = evaluateFit(fit, temperature) * fitScale(fit, field)!
      if (!Number.isFinite(value) || value <= 0)
        throw Error(field.label + ' has no valid constant at this temperature.')
      properties[field.key] = String(value)
    }
  }
  if (kind === 'preset') return { library: name, properties }
  return {
    library: '',
    properties,
    custom: {
      name,
      grade,
      conditions: temperature === undefined ? conditions : 'Constants evaluated at ' + temperature + ' K',
      citation: sourceLink ? citation + ' · ' + sourceLink : citation,
      acknowledged: false,
    },
  }
}

export function overrides(values: Values, baseline: Values): Values {
  return Object.fromEntries(Object.entries(values).filter(([k, v]) => v.trim() && v !== baseline[k]))
}

export function searchText(c: Card, fields: Property[]) {
  return [
    c.name,
    c.grade,
    c.category,
    c.citation,
    c.note,
    ...(c.aliases || []),
    c.optical ? 'optics' : '',
    c.medium_loss ? 'absorption extinction ' + c.medium_loss.citation : '',
    c.medium_scattering ? 'scattering ' + c.medium_scattering.citation : '',
    c.properties.k ? 'heat' : '',
    c.properties.sigma ? 'currents' : '',
    ...fields.filter((p) => p.key in c.properties).map((p) => p.label + ' ' + p.key),
  ]
    .join(' ')
    .toLowerCase()
}

const validString = (value: unknown, limit: number): value is string =>
  typeof value === 'string' && value.length <= limit && !/[\u0000-\u001f]/.test(value)

function indexTable(input: unknown): NonNullable<Draft['index_nm']> {
  if (!Array.isArray(input) || input.length < 2 || input.length > 4096)
    throw Error('Enter 2–4096 rows of wavelength (nm) and refractive index.')
  let previous = 0
  for (const [i, row] of input.entries()) {
    if (!Array.isArray(row) || row.length !== 2 ||
        row.some(v => !Number.isFinite(v) || v <= 0 || v > 1e12))
      throw Error('Row ' + (i + 1) + ' needs two positive numbers, wavelength (nm) and n.')
    if (row[0] <= previous)
      throw Error('Row ' + (i + 1) + ' must have a longer wavelength than the preceding row.')
    previous = row[0]
  }
  return input as NonNullable<Draft['index_nm']>
}

export function spectralRows(text: string) {
  return text.trim().split(/\r?\n/).map(line =>
    line.trim().split(line.includes(',') ? /\s*,\s*/ : /\s+/).map(field =>
      /^[+]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(field) ? Number(field) : NaN))
}

export function parseIndexRows(text: string) {
  if (!text.trim()) return undefined
  return indexTable(spectralRows(text))
}

export function parseLossRows(text: string, property = 'loss') {
  return coefficientRows(spectralRows(text), property)
}

function coefficientRows(rows: unknown, property: string) {
  if (!Array.isArray(rows) || rows.length < 2 || rows.length > 4096)
    throw Error('Enter 2–4096 rows of wavelength (nm) and ' + property + '.')
  let previous = 0
  for (const [i, row] of rows.entries()) {
    if (!Array.isArray(row) || row.length !== 2 || row.some(v => !Number.isFinite(v) || v < 0 || v > 1e9) || row[0] === 0)
      throw Error('Row ' + (i + 1) + ' needs a positive wavelength and a nonnegative ' + property + ', both at most 1e9.')
    if (row[0] <= previous)
      throw Error('Wavelengths must increase at row ' + (i + 1) + '.')
    previous = row[0]
  }
  return rows as OpticalLoss['samples_nm']
}

function spectralCoefficient(input: unknown, label: string, allowQuantity = false): SpectralCoefficientTable {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw Error('Expected a ' + label + ' table.')
  const { citation, samples_nm } = input as Record<string, unknown>
  if (!validString(citation, 480) || !citation.trim() ||
      Object.keys(input).some(key => key !== 'citation' && key !== 'samples_nm' && !(allowQuantity && key === 'quantity')))
    throw Error('Check the fields and source of the ' + label + ' table.')
  return { citation, samples_nm: coefficientRows(samples_nm, label) }
}

function opticalRange(card: Draft) {
  const tables = [card.index_nm, card.medium_loss?.samples_nm, card.medium_scattering?.samples_nm].filter(table => table != null)
  return [Math.max(...tables.map(rows => rows[0][0])), Math.min(...tables.map(rows => rows.at(-1)![0]))]
}

// Exchange records contain SI constants, measured wavelength pairs and their sources.
export function parseDraft(input: unknown, fields: Property[]): Draft {
  if (!input || typeof input !== 'object' || Array.isArray(input))
    throw Error('Expected a material record.')
  const { name, grade, conditions, citation, properties, index_nm, medium_loss, medium_scattering } = input as Record<string, unknown>
  if (
    Object.keys(input).some(
      (k) => !['name', 'grade', 'conditions', 'citation', 'properties', 'index_nm', 'medium_loss', 'medium_scattering'].includes(k),
    ) ||
    !validString(name, 80) ||
    !name.trim() ||
    /[\\/]/.test(name) ||
    !validString(citation, 480) ||
    !citation.trim() ||
    !validString(grade, 120) ||
    !validString(conditions, 200)
  )
    throw Error('Enter a name without slashes and identify the source. Check text lengths and fields.')
  if (!properties || typeof properties !== 'object' || Array.isArray(properties))
    throw Error('Expected scalar properties.')
  const values: Values = {}
  for (const [k, v] of Object.entries(properties)) {
    const field = fields.find((f) => f.key === k)
    if (!field || !validString(v, 60)) throw Error('Unknown property or value type.')
    if (!v.trim()) continue
    const n = Number(v)
    if (
      !/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(v.trim()) ||
      !Number.isFinite(n) ||
      Math.abs(n) > 1e12 ||
      (k === 'nu' ? n <= -1 || n >= 0.5 : k === 'eps' ? n < 0 || n > 1 : k !== 'alpha' && n <= 0)
    )
      throw Error('Invalid scalar for ' + field.label + ' (' + field.unit + ').')
    values[k] = v.trim()
  }
  const draft: Draft = { name: name.trim(), grade, conditions, citation, properties: values }
  if (index_nm != null) draft.index_nm = indexTable(index_nm)
  if (medium_loss != null) {
    const { quantity } = medium_loss as { quantity?: unknown }
    if (quantity !== 'absorption_per_m' && quantity !== 'kappa') throw Error('Choose an absorption quantity for the loss table.')
    draft.medium_loss = { ...spectralCoefficient(medium_loss, 'optical loss', true), quantity }
  }
  if (medium_scattering != null) draft.medium_scattering = spectralCoefficient(medium_scattering, 'scattering coefficient')
  if (draft.medium_loss || draft.medium_scattering) {
    if (!draft.index_nm) throw Error('Add a refractive index table for the optical material.')
    const [minimum, maximum] = opticalRange(draft)
    if (minimum > maximum) throw Error('Choose spectral tables with a shared wavelength range.')
  }
  if (!draft.index_nm && !Object.keys(values).length) throw Error('Enter a property or a refractive index table.')
  return draft
}

export const schema = 'studio.solid-si/1'
const spectraSchema = 'studio.materials/3'

export function exchangeSchema(entries: Draft[]) {
  return entries.some(entry => entry.medium_loss || entry.medium_scattering) ? spectraSchema :
    entries.some(entry => entry.index_nm) ? 'studio.materials/2' : schema
}

export async function importDrafts(file: File, fields: Property[], existing: Draft[]) {
  if (file.size > 2_000_000) throw Error('Choose a file smaller than 2 MB.')
  const parsed = JSON.parse(await file.text())
  if (
    ![schema, 'studio.materials/2', spectraSchema].includes(parsed?.schema) ||
    !Array.isArray(parsed.entries) ||
    parsed.entries.length < 1 ||
    parsed.entries.length + existing.length > 500
  )
    throw Error('Expected Studio material JSON. Limit 500 drafts per session.')
  const names = new Set(existing.map((d) => d.name.toLowerCase()))
  return parsed.entries.map((entry: unknown) => {
    const draft = parseDraft(entry, fields)
    if (names.has(draft.name.toLowerCase())) throw Error('Duplicate material name · ' + draft.name)
    names.add(draft.name.toLowerCase())
    return draft
  }) as Draft[]
}
