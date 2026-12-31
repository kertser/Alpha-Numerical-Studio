import { EngineeringDialog, EngineeringField, PropertyFacts } from './EngineeringForm'
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  BookOpen,
  Check,
  ChevronRight,
  Clock3,
  Copy,
  Download,
  Eye,
  EyeOff,
  Layers,
  FileUp,
  Pencil,
  Plus,
  Search,
  Star,
  Trash2,
  X,
} from 'lucide-react'
import { download, type Client, explain } from './api'
import { OpticalSamples, SpectrumChart } from './OpticalSamples'
import { initialMediumLoss, initialScattering, MediumLossField, MediumScatteringField, mediumLossInput, scatteringInput } from './MediumLossField'
import { personal as personalOptics } from './optical'
import {
  asChoice,
  applicableFits,
  conductivityAxes,
  customCard,
  cryogenicCards,
  temperatureSamples,
  editable,
  engineeringCards,
  exchangeSchema,
  extra,
  importDrafts,
  missing,
  materialCategory,
  nativeCards,
  opticalCard,
  parseDraft,
  parseIndexRows,
  searchText,
  type Card,
  type Choice,
  type Draft,
  type Property,
} from './materials'
import type { Info } from './Science'
import './material-library.css'

type Props = {
  client: Client
  info: Info
  fields: Property[]
  heatAxes?: string[]
  domains: string
  scopeIssue: string
  eligible?: number[]
  graphical?: {
    available: boolean
    active: boolean
    ids: number[]
    begin: (ids: number[]) => void
    end: () => void
  }
  current: string
  savedSource?: string | null
  snapshot?: Record<string, string>
  indexSnapshot?: Draft
  addCustom?: boolean
  autoOpen?: boolean
  opticalAssignment?: boolean
  allowOpticalLoss?: boolean
  disabled: boolean
  choose: (choice: Choice, apply: boolean, domains?: number[], focusField?: string) => boolean
}

const sessionLists = new Map<string, string[]>()
function preferences(key: string) {
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '[]')
    if (Array.isArray(saved)) return saved.filter((s): s is string => typeof s === 'string')
  } catch {
    /* browser storage may be disabled */
  }
  return []
}
function useList(key: string) {
  const [list, set] = useState(() => sessionLists.get(key) ?? preferences(key))
  return [
    list,
    (next: string[]) => {
      sessionLists.set(key, next)
      set(next)
      try {
        localStorage.setItem(key, JSON.stringify(next.filter((k) => !k.startsWith('custom:'))))
      } catch {
        /* session only */
      }
    },
  ] as const
}
const toggle = (s: string[], id: string) => (s.includes(id) ? s.filter((k) => k !== id) : [...s, id])
const match = (c: Card, required: string[], magnetic: boolean, heatAxes?: string[]) =>
  (required.length > 0 || c.kind !== 'reference') && !missing(c, required, magnetic, heatAxes).length
const height = 56

function Results({
  list,
  item,
  select,
  stars,
}: {
  list: Card[]
  item?: Card
  select: (c: Card) => void
  stars: string[]
}) {
  const panel = useRef<HTMLDivElement>(null)
  const [offset, scroll] = useState(0)
  const first = Math.max(0, Math.floor(offset / height) - 4)
  const visible = list.slice(first, first + Math.ceil(window.innerHeight / height) + 10)
  useEffect(() => {
    if (!panel.current) return
    if (item && panel.current.querySelector('[aria-pressed=true]')) {
      const row = list.indexOf(item) * height
      if (row >= panel.current.scrollTop && row + height <= panel.current.scrollTop + panel.current.clientHeight)
        return
    }
    const index = item ? list.indexOf(item) : -1
    const top = Math.max(0, index * height - Math.floor(panel.current.clientHeight / 2))
    panel.current.scrollTop = top
    scroll(panel.current.scrollTop)
  }, [list, item])
  function navigate(i: number) {
    if (!panel.current || !list[i]) return
    select(list[i])
    const el = panel.current
    el.scrollTop = Math.max((i + 1) * height - el.clientHeight, Math.min(el.scrollTop, i * height))
    scroll(el.scrollTop)
    requestAnimationFrame(() =>
      el.querySelector<HTMLButtonElement>('[aria-pressed=true]')?.focus({ preventScroll: true }),
    )
  }
  return (
    <div
      className="mlResults"
      ref={panel}
      onScroll={(e) => scroll(e.currentTarget.scrollTop)}
      onKeyDown={(e) => {
        const focus = (e.target as HTMLElement).closest('button')
        const index = focus ? first + visible.findIndex((c) => c.id === focus.dataset.id) : 0
        const keys: Record<string, number> = {
          ArrowDown: index + 1,
          ArrowUp: index - 1,
          Home: 0,
          End: list.length - 1,
        }
        if (Object.hasOwn(keys, e.key)) {
          e.preventDefault()
          navigate(keys[e.key])
        }
      }}
    >
      <div style={{ height: first * height }} />
      {visible.map((c) => (
        <button
          key={c.id}
          data-id={c.id}
          aria-label={c.name}
          aria-pressed={c === item}
          onClick={() => select(c)}
          title={c.name}
          tabIndex={c === item || (c === visible[0] && !visible.includes(item!)) ? 0 : -1}
        >
          <span>
            <b>{c.name}</b>
            <small>
              {c.category} ·{' '}
              {c.id === 'project:index' ? 'Snapshot' : c.kind === 'preset' ? 'Preset' : c.kind === 'reference' ? 'Reference' : 'Custom use'}
            </small>
          </span>
          {stars.includes(c.id) && <Star className="mlStar" />}
          {c === item && <ChevronRight />}
        </button>
      ))}
      <div style={{ height: Math.max(0, list.length - first - visible.length) * height }} />
      {!list.length && <p>No matching materials.</p>}
    </div>
  )
}

function Details({
  card,
  fields,
  required,
  catalogue,
}: {
  card: Card
  fields: Property[]
  required: string[]
  catalogue: Card[]
}) {
  const spectrum = card.spectrum
  const optical = !!(spectrum || card.dispersion)
  const [propertyGroup, showGroup] = useState(optical ? 'Optical' : 'Overview')
  const [spectralProperty, selectSpectrum] = useState('index')
  const constants = !spectrum && !card.temperatureFits?.length && propertyGroup === 'Overview'
  const [temperatureFit, selectFit] = useState(0)
  const fit = card.temperatureFits?.[temperatureFit]
  const tempRows = useMemo(() => fit && temperatureSamples(fit), [fit])
  const [other, compareWith] = useState('')
  const [constantReference, compareConstants] = useState('')
  const constantFields = [...fields, ...extra.filter((e) => !fields.some((f) => e.key === f.key))]
    .filter((p) => required.includes(p.key) || card.properties[p.key])
  const constantOptions = constants ? catalogue.filter((candidate) => candidate.id !== card.id &&
    constantFields.some(({ key }) => card.properties[key] && candidate.properties[key])) : []
  const comparisonCard = constantOptions.find((candidate) => candidate.id === constantReference)
  const compareOptions = useMemo(
    () =>
      catalogue.flatMap((candidate) => {
        if (candidate.id === card.id) return []
        if (fit)
          return (candidate.temperatureFits || []).flatMap((match, i) =>
            match.key === fit.key && match.unit === fit.unit
              ? [
                  {
                    id: candidate.id + ':' + i,
                    name: candidate.name + ' · ' + match.equation.join('–') + ' K',
                    rows: temperatureSamples(match),
                  },
                ]
              : [],
          )
        return card.indexCurve && candidate.indexCurve
          ? [{ id: candidate.id, name: candidate.name, rows: candidate.indexCurve }]
          : []
      }),
    [catalogue, card.id, card.indexCurve, fit],
  )
  const comparison = compareOptions.find((entry) => entry.id === other)
  const compareControl = compareOptions.length ? (
    <EngineeringField label="Compare with" stacked>
      <select value={comparison?.id || ''} onChange={(event) => compareWith(event.target.value)}>
        <option value="">Select a material dataset</option>
        {compareOptions.map((entry) => (
          <option key={entry.id} value={entry.id}>
            {entry.name}
          </option>
        ))}
      </select>
    </EngineeringField>
  ) : null
  return (
    <>
      {!spectrum && optical && (
        <div className="mlSpectrumTools">
          {['Overview', 'Optical'].map((group) => (
            <button
              key={group}
              type="button"
              aria-pressed={propertyGroup === group}
              onClick={() => showGroup(group)}
            >
              {group}
            </button>
          ))}
        </div>
      )}
      {constants && (
        <>
          {!!constantOptions.length && (
            <EngineeringField label="Compare constants with" stacked>
              <select value={comparisonCard?.id ?? ''} onChange={(event) => compareConstants(event.target.value)}>
                <option value="">Select a reference material</option>
                {constantOptions.map((candidate) => (
                  <option key={candidate.id} value={candidate.id}>{candidate.name}</option>
                ))}
              </select>
            </EngineeringField>
          )}
          <table className="mlConstants">
            <thead>
              <tr>
                <th scope="col">Property</th>
                <th scope="col" title={card.name}>{comparisonCard ? 'Selected' : 'Value'}</th>
                {comparisonCard && <th scope="col" title={comparisonCard.name}>Reference</th>}
                <th scope="col">Unit</th>
              </tr>
            </thead>
            <tbody>
              {constantFields.map((p) => (
                  <tr
                    key={p.key}
                    title={[card.citation, card.conditions, card.grade, card.status].join(' · ')}
                  >
                    <th scope="row">
                      {p.label}
                      {required.includes(p.key) && <b className="mlRequired"> *</b>}
                    </th>
                    <td>{card.properties[p.key] || <small>Missing</small>}</td>
                    {comparisonCard && <td>{comparisonCard.properties[p.key] || '—'}</td>}
                    <td>{p.unit}</td>
                  </tr>
                ))}
            </tbody>
          </table>
          {comparisonCard && <PropertyFacts rows={[
            ['Reference', comparisonCard.name],
            ['Reference conditions', comparisonCard.conditions || 'Unspecified'],
            ['Reference source', comparisonCard.citation],
          ]} />}
        </>
      )}
      {fit && tempRows && (
        <section>
          <EngineeringField label="Temperature-dependent property" stacked>
            <select
              value={temperatureFit}
              onChange={(e) => {
                selectFit(Number(e.target.value))
                compareWith('')
              }}
            >
              {card.temperatureFits?.map((f, i) => (
                <option key={i} value={i}>
                  {f.label} · {Math.max(f.equation[0], f.measured[0])}–
                  {Math.min(f.equation[1], f.measured[1])} K
                </option>
              ))}
            </select>
          </EngineeringField>
          {compareControl}
          <SpectrumChart
            key={temperatureFit}
            comparison={comparison}
            seriesName={card.name}
            samples={{ columns: [fit.key], rows: tempRows }}
            unit="K"
            modeled={!card.index_nm}
            property={{ label: fit.label, unit: fit.unit }}
          />
          <p>
            Displayed range {tempRows[0][0]}–{tempRows.at(-1)![0]} K. Published fit error {fit.error}%.
            Equation range {fit.equation.join('–')} K. Experimental data range {fit.measured.join('–')} K.
          </p>
        </section>
      )}
      {spectrum &&
        Object.entries(spectrum.properties).map(([k, v]) => (
          <OpticalSamples key={card.id + ':' + k} title={k} text={v} />
        ))}
      {propertyGroup === 'Optical' && (card.medium_loss || card.medium_scattering) && (
        <EngineeringField label="Spectral property" stacked>
          <select value={spectralProperty} onChange={event => selectSpectrum(event.target.value)}>
            <option value="index">Refractive index n</option>
            {card.medium_loss && <option value="absorption">
              {card.medium_loss.quantity === 'kappa' ? 'Imaginary index κ' : 'Absorption μₐ'}
            </option>}
            {card.medium_scattering && <option value="scattering">Scattering μₛ</option>}
          </select>
        </EngineeringField>
      )}
      {propertyGroup !== 'Optical' || spectralProperty !== 'index' ? null : card.indexCurve ? (
        <>
          {compareControl}
          <SpectrumChart
            samples={{ columns: ['n'], rows: card.indexCurve }}
            unit="nm"
            modeled={!card.index_nm}
            comparison={comparison}
            seriesName={card.name}
          />
        </>
      ) : card.dispersion && !card.wavelength ? (
        <p>Refractive index n · {card.dispersion}</p>
      ) : null}
      {propertyGroup === 'Optical' && spectralProperty === 'absorption' && card.medium_loss && (
        <>
          <SpectrumChart samples={{ columns: ['loss'], rows: card.medium_loss.samples_nm }} unit="nm"
            property={card.medium_loss.quantity === 'kappa' ? { label: 'Imaginary index κ', unit: '1' } :
              { label: 'Absorption μₐ', unit: '1/m' }} ariaLabel="Material absorption spectrum"
            fileName="material-absorption.csv" sampleLabel="Linear between samples" />
          <PropertyFacts rows={[[card.medium_loss.quantity === 'kappa' ? 'Imaginary index source' : 'Absorption source',
            card.medium_loss.citation]]} />
        </>
      )}
      {propertyGroup === 'Optical' && spectralProperty === 'scattering' && card.medium_scattering && (
        <>
          <SpectrumChart samples={{ columns: ['scattering'], rows: card.medium_scattering.samples_nm }} unit="nm"
            property={{ label: 'Scattering μₛ', unit: '1/m' }} ariaLabel="Material scattering spectrum"
            fileName="material-scattering.csv" sampleLabel="Linear between samples" />
          <PropertyFacts rows={[[ 'Scattering source', card.medium_scattering.citation ]]} />
        </>
      )}
      {card.optical && (
        <p>
          {card.optical} {card.wavelength && card.wavelength.join('–') + ' nm'}
        </p>
      )}
      {spectrum?.metadata && spectrum.metadata !== '{}' && (
        <dl>
          {Object.entries(JSON.parse(spectrum.metadata)).map(([name, value]) => (
            <div key={name} style={{ display: 'contents' }}>
              <dt>{name}</dt>
              <dd>{String(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      {card.note && <p>{card.note}</p>}
      <h4>Source and conditions</h4>
      <dl>
        <dt>Grade / ID</dt>
        <dd>{card.grade || 'Unspecified'}</dd>
        <dt>Conditions</dt>
        <dd>{card.conditions || 'Unspecified'}</dd>
        <dt>Source</dt>
        <dd>
          {card.sourceLink ? (
            <a href={card.sourceLink} target="_blank" rel="noreferrer">
              {card.citation}
            </a>
          ) : (
            card.citation
          )}
        </dd>
        {card.aliases?.length ? (
          <>
            <dt>Aliases</dt>
            <dd>{card.aliases.join(', ')}</dd>
          </>
        ) : null}
      </dl>
      {card.refs && (
        <details>
          <summary>Property references</summary>
          <dl>
            {Object.entries(card.refs).map(([name, value]) => (
              <div key={name} style={{ display: 'contents' }}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
      {spectrum?.path && (
        <details>
          <summary>Record and SHA-256</summary>
          <pre>
            {spectrum.path} · {spectrum.digest}
          </pre>
        </details>
      )}
      {!spectrum && (
        <small>
          * Required by this route. All values share the source and conditions above unless indicated.
        </small>
      )}
    </>
  )
}

function Library({
  heatAxes,
  client,
  addCustom,
  opticalAssignment,
  allowOpticalLoss,
  info,
  fields,
  current,
  savedSource,
  snapshot,
  indexSnapshot,
  domains,
  scopeIssue,
  eligible,
  graphical,
  disabled,
  choose,
  close,
}: Props & { close: () => void }) {
  const modal = useRef<HTMLDialogElement>(null)
  const search = useRef<HTMLInputElement>(null)
  const launchPick = useRef<HTMLButtonElement>(null)
  const selectionBar = useRef<HTMLDivElement>(null)
  const libraryScroll = useRef<{ element: HTMLElement; top: number }[]>([])
  const [extras, load] = useState<Card[]>([])
  const [optics, preview] = useState<Card[]>([])
  const [drafts, update] = useState<Draft[]>([])
  const [revision, setRevision] = useState<number>()
  const [writing, setWriting] = useState(false)
  useEffect(() => {
    let current = true
    client
      .query<{ cards: Draft[]; revision: number }>({ op: 'personal-materials' })
      .then((data) => {
        if (!current) return
        update(data.cards.map((c) => parseDraft(c, [...fields, ...extra])))
        setRevision(data.revision)
      })
      .catch((e) => report('Cannot read the personal library. ' + explain(e)))
    return () => {
      current = false
    }
  }, [client])
  const [table, setTable] = useState('')
  const [loss, editLoss] = useState(() => initialMediumLoss())
  const [scattering, editScattering] = useState(() => initialScattering())
  const [editing, edit] = useState<Draft>()
  const [original, remember] = useState('')
  const [failure, report] = useState('')
  const [query, filter] = useState('')
  const [folder, open] = useState('All materials')
  const [scope, restrict] = useState(opticalAssignment ? 'Optical data' : 'All records')
  const [sort, order] = useState('Relevance')
  const [selected, inspect] = useState(current)
  const [stars, star] = useList('studio.materialStars')
  const [recent, record] = useList('studio.recentMaterials')
  const [hidden, hide] = useList('studio.hiddenMaterials')
  const browse = !editing
  const { required } = info
  const magnetic = info.route === 'mf'
  const route = opticalAssignment
    ? 'Ray Optics'
    : info.physics.find((entry) => entry.kind === info.route)?.title || 'Material assignment'
  const cards = useMemo(() => {
    const native = nativeCards(info.catalogue, fields)
    const saved = native.find((c) => c.name === savedSource && c.kind === 'preset')
    if (saved && snapshot && fields.some((f) => saved.properties[f.key] !== snapshot[f.key])) {
      saved.properties = snapshot
      saved.note = 'Showing the project snapshot. The current catalogue has changed.'
    }
    const indexOnly: Card[] = opticalAssignment
      ? Object.entries(info.indices || {})
          .filter(([name]) => !native.some((card) => card.name === name))
          .map(([name, index]) => ({
            id: 'index:' + name,
            name,
            grade: name,
            category: 'Optical datasets',
            citation: index.provenance,
            optical: index.provenance,
            conditions: 'See source',
            properties: {},
            status: 'Reference',
            kind: 'reference',
            note: 'Optical refractive index model.',
          }))
      : []
    const all = [...native, ...indexOnly, ...drafts.map(customCard), ...extras, ...optics]
    if (indexSnapshot) all.unshift({
      ...customCard(indexSnapshot),
      kind: 'reference',
      id: 'project:index',
      name: indexSnapshot.name + ' · Project',
      category: 'Project materials',
      note: 'Snapshot of the selected table. Compare with a current personal record.',
    })
    return all.map((c) => ({
      c,
      text: searchText(c, [...fields, ...extra.filter((e) => !fields.some((f) => e.key === f.key))]),
    }))
  }, [
    info.catalogue,
    fields,
    drafts,
    extras,
    optics,
    savedSource,
    snapshot,
    indexSnapshot,
    opticalAssignment,
    info.indices,
  ])
  const comparisonCards = useMemo(
    () => cards.map(({ c }) => c),
    [cards],
  )
  const groups = useMemo(() => {
    const counts = new Map<string, Map<string, number>>()
    for (const { c } of cards) {
      if (hidden.includes(c.id) || ['My materials', 'User materials', 'Project materials'].includes(c.category)) continue
      const [family, branch] = materialCategory(c.category)
      const branches = counts.get(family) || new Map<string, number>()
      branches.set(branch, (branches.get(branch) || 0) + 1)
      counts.set(family, branches)
    }
    return [...counts].sort(([a], [b]) => a.localeCompare(b))
  }, [cards, hidden])
  const readyIndex = (c: Card) => (!c.medium_loss || allowOpticalLoss) && !!(c.index_nm || (
    !c.spectrum && !c.refs &&
    (c.id.startsWith('studio:') || c.id.startsWith('index:')) &&
    Object.hasOwn(info.indices || {}, c.name)
  ))
  const list = useMemo(() => {
    const words = query.trim().toLowerCase().split(/\s+/)
    const rows = cards
      .filter(
        ({ c, text }) =>
          (folder === 'Hidden'
            ? hidden.includes(c.id)
            : !hidden.includes(c.id) &&
              (folder === 'All materials' ||
                folder === c.category ||
                materialCategory(c.category).join('/') === folder ||
                materialCategory(c.category)[0] === folder ||
                (folder === 'Project materials' &&
                  (c.name === savedSource ||
                    info.rows.some(
                      (r) =>
                        r.kind === 'material' &&
                        (r.source?.library === c.name || r.source?.custom?.name === c.name),
                    ))) ||
                (folder === 'Favorites' && stars.includes(c.id)) ||
                (folder === 'Recently used' && recent.includes(c.id)))) &&
          (scope === 'All records' ||
            (scope === 'Ready for route' && (opticalAssignment ? readyIndex(c) : match(c, required, magnetic, heatAxes))) ||
            (scope === 'Reviewed presets' && c.kind === 'preset') ||
            (scope === 'Optical data' && c.optical) ||
            (scope === 'Thermal data' && (c.properties.k || conductivityAxes.some(key => c.properties[key]) ||
              c.temperatureFits?.length)) ||
            (scope === 'Electrical data' && c.properties.sigma) ||
            (scope === 'Elastic data' && (c.properties.E || c.properties.bulk))) &&
          words.every((w) => text.includes(w)),
      )
      .map((r) => r.c)
    function rank(c: Card) {
      return (
        (c.name.toLowerCase() === query.trim().toLowerCase() ? -10 : 0) +
        (c.kind === 'preset' ? 0 : c.kind === 'custom' ? 1 : c.kind === 'sample' ? 2 : 3) +
        (opticalAssignment ? (readyIndex(c) ? 0 : 4) : match(c, required, magnetic, heatAxes) ? 0 : 4)
      )
    }
    return rows.sort((a, b) => {
      if (sort === 'Relevance' && folder === 'Recently used')
        return recent.indexOf(a.id) - recent.indexOf(b.id)
      const delta =
        sort === 'Relevance'
          ? rank(a) - rank(b)
          : sort === 'Thermal k ↓'
            ? Number(b.properties.k || 0) - Number(a.properties.k || 0)
            : 0
      return delta || a.name.localeCompare(b.name)
    })
  }, [cards, query, folder, scope, sort, required, hidden, stars, recent, info.rows, savedSource, magnetic, heatAxes,
    opticalAssignment, allowOpticalLoss, info.indices])
  const item = list.find((c) => c.id === selected)
  const [evaluation, setEvaluation] = useState('')
  const [evaluated, setEvaluated] = useState<string[]>()
  const [target, setTarget] = useState<number[]>()
  const [picking, setPicking] = useState(false)
  const selectedDomains = target?.filter((id) => eligible?.includes(id))
  const validGraphics = !!graphical?.ids.length && graphical.ids.every((id) => eligible?.includes(id))
  const selectionError = selectedDomains
    ? selectedDomains.length
      ? ''
      : 'Choose at least one eligible domain.'
    : scopeIssue
  const opticalReady = !!(opticalAssignment && item && readyIndex(item))
  const missingOpticalDomain = opticalAssignment && item?.medium_loss && !allowOpticalLoss
  const fits = item ? applicableFits(item, fields) : []
  const fitFields = fields.filter((field) => fits.some((fit) => fit.key === field.key))
  const requiredFits = fitFields.filter((field) => required.includes(field.key))
  const toEvaluate = evaluated ?? (requiredFits.length ? requiredFits : fitFields).map((field) => field.key)
  const selectable =
    !!item &&
    (opticalAssignment
      ? opticalReady
      : (!item.index_nm && item.kind !== 'reference') ||
        fits.length > 0 ||
        Object.keys(editable(item.properties, fields)).length > 0)
  const sourceGroup =
    item && !item.spectrum && item.kind !== 'custom'
      ? list.filter(
          (card) =>
            !card.spectrum &&
            card.kind !== 'custom' &&
            card.grade.toLowerCase() === item.grade.toLowerCase() &&
            card.category === item.category,
        )
      : []
  let assignment: Choice | undefined
  let evaluationError = ''
  if (item && selectable && !opticalAssignment) {
    try {
      assignment = asChoice(item, fields, evaluation.trim() ? Number(evaluation) : undefined, toEvaluate)
    } catch (error) {
      evaluationError = (error as Error).message
    }
  }
  const missingKeys = assignment ? missing(assignment, required, magnetic, heatAxes) : []
  const needed = missingKeys.map((key) => {
    const field = fields.find((p) => p.key === key)
    return field ? [field.label, field.unit].filter(Boolean).join(' · ') : key
  })
  const personal = item?.category === 'User materials'
  const custom = item?.kind === 'custom'
  const used =
    custom && (current === item.id || indexSnapshot?.name === item.name ||
      info.rows.some((r) => r.source?.custom?.name === item.name || r.dispersion?.index_card?.name === item.name))
  useEffect(() => {
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : undefined
    modal.current?.showModal()
    search.current?.focus()
    Promise.all([import('./engineering.json'), import('./optical.json'), import('./nist-cryogenic.json')])
      .then(([e, o, n]) => {
        load([
          ...engineeringCards(e.default),
          ...cryogenicCards(n.default),
          ...o.default.map((r) =>
            opticalCard({
              ...r,
              properties: Object.fromEntries(Object.entries(r.properties).map(([k, v]) => [k, String(v)])),
              assignable: false,
            }),
          ),
        ])
      })
      .catch(() => report('Offline references unavailable. Check the installed build.'))
    return () => opener?.focus()
  }, [])
  function reset(next: string) {
    open(next)
    filter('')
    restrict('All records')
    order('Relevance')
    report('')
  }
  function pick(card: Card) {
    if (selected !== card.id) {
      setEvaluation('')
      setEvaluated(undefined)
    }
    inspect(card.id)
    report('')
  }
  function beginGraphics() {
    if (!graphical?.available || !modal.current) return
    const panels = modal.current.querySelectorAll<HTMLElement>('.mlGrid nav, .mlResults, .mlBody')
    libraryScroll.current = [...panels].map((element) => ({ element, top: element.scrollTop }))
    const start = selectedDomains ?? domains.split(',').map(Number).filter((id) => eligible?.includes(id))
    modal.current.close()
    setPicking(false)
    graphical.begin(start)
    requestAnimationFrame(() => selectionBar.current?.focus())
  }
  function endGraphics(keep: boolean) {
    if (!graphical?.active || (keep && !validGraphics)) return
    if (keep) setTarget(graphical.ids)
    graphical.end()
    modal.current?.showModal()
    for (const { element, top } of libraryScroll.current) element.scrollTop = top
    launchPick.current?.focus({ preventScroll: true })
  }
  useEffect(() => {
    if (!graphical?.active) return
    const cancelPick = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      event.preventDefault()
      event.stopPropagation()
      endGraphics(false)
    }
    window.addEventListener('keydown', cancelPick, true)
    return () => window.removeEventListener('keydown', cancelPick, true)
  }, [graphical])
  async function setDrafts(next: Draft[], name?: string) {
    if (revision === undefined || writing) return
    setWriting(true)
    try {
      const saved = await client.query<{ revision: number }>({
        op: 'save-materials',
        previous: revision,
        cards: next,
      })
      setRevision(saved.revision)
    } catch (e) {
      report('Library was not saved. ' + explain(e) + ' · Reopen the library to refresh.')
      return
    } finally {
      setWriting(false)
    }
    update(next)
    edit(undefined)
    reset('My materials')
    if (name) inspect('custom:' + name)
  }
  function add(from?: Card, modify = false) {
    report('')
    setTable(from?.index_nm?.map(row => row.join('\t')).join('\n') ?? '')
    editLoss(initialMediumLoss(from?.medium_loss))
    editScattering(initialScattering(from?.medium_scattering))
    remember(modify && from ? from.name : '')
    edit(
      from
        ? {
            name: modify ? from.name : from.name.slice(0, 73) + ' copy',
            grade: from.grade,
            conditions: from.conditions,
            citation: modify
              ? from.citation
              : ('Adapted from ' + from.name + ' · ' + from.citation).slice(0, 480),
            properties: editable(from.properties, [...fields, ...extra.filter((p) => p.key === 'mu')]),
          }
        : { name: '', grade: '', conditions: '', citation: '', properties: {} },
    )
  }
  useEffect(() => {
    if (addCustom) add()
  }, [])
  function exportDrafts(entries: Draft[]) {
    download(
      new Blob([JSON.stringify({ schema: exchangeSchema(entries), entries }, null, 2)], { type: 'application/json' }),
      'studio-materials.json',
    )
  }
  function save(persist = false) {
    try {
      const next = parseDraft({ ...editing, index_nm: parseIndexRows(table), medium_loss: mediumLossInput(loss),
        medium_scattering: scatteringInput(scattering) }, [...fields, ...extra.filter((p) => p.key === 'mu')])
      const rest = drafts.filter((d) => d.name !== original)
      if (rest.length >= 500 || rest.some((d) => d.name.toLowerCase() === next.name.toLowerCase()))
        throw Error('Choose a unique name. Limit 500 personal materials.')
      if (persist) exportDrafts([...rest, next])
      setDrafts([...rest, next], next.name)
    } catch (e) {
      report((e as Error).message)
    }
  }
  function opticalChoice(card: Card): Choice {
    const indexCard = card.id === 'project:index' ? indexSnapshot : drafts.find(d => card.id === 'custom:' + d.name)
    if (card.index_nm && !indexCard) throw Error('Select the table again.')
    return { library: indexCard?.name || card.name, properties: {}, indexCard }
  }
  function use(apply: boolean) {
    if (!item || !selectable || writing || disabled) return
    try {
      const choice = opticalAssignment
        ? opticalChoice(item)
        : asChoice(item, fields, evaluation.trim() ? Number(evaluation) : undefined, toEvaluate)
      if (!choose(choice, apply, selectedDomains, apply ? undefined : missingKeys[0])) return
      record([item.id, ...recent.filter((k) => k !== item.id)].slice(0, 20))
      close()
    } catch (e) {
      report((e as Error).message)
    }
  }
  const file = useRef<HTMLInputElement>(null),
    optical = useRef<HTMLInputElement>(null)
  async function read(input: HTMLInputElement, spectral: boolean) {
    const f = input.files?.[0]
    if (!f) return
    input.value = ''
    try {
      if (spectral) {
        const entries = await personalOptics(f)
        preview(entries.map(opticalCard))
        reset('User materials')
      } else {
        const entries = await importDrafts(f, [...fields, ...extra.filter((p) => p.key === 'mu')], drafts)
        setDrafts([...drafts, ...entries], entries[0].name)
      }
    } catch (e) {
      report(
        spectral ? 'Expected Studio optical JSON with 1–500 entries up to 2 MB.' : (e as Error).message,
      )
    }
  }
  return (
    <>
    {graphical?.active && (
      <div ref={selectionBar} tabIndex={-1} className="mlGraphicPick" role="region" aria-label="Pick material domains">
        <strong>{item?.name || 'Material assignment'}</strong>
        <span role="status">
          {!graphical.ids.length ? 'Select domains in the geometry view.' :
            validGraphics ? 'Domains ' + graphical.ids.join(', ') : 'Choose domains available for this assignment.'}
        </span>
        <div>
          <button type="button" onClick={() => endGraphics(false)}>Cancel selection</button>
          <button className="primary" type="button" disabled={disabled || !validGraphics} onClick={() => endGraphics(true)}>Done</button>
        </div>
      </div>
    )}
    <EngineeringDialog
      ref={modal}
      className="materialLibrary"
      aria-label="Material Library"
      aria-busy={writing}
      data-library-version={revision}
      onClickCapture={(e) => {
        if (writing) {
          e.preventDefault()
          e.stopPropagation()
        }
      }}
      onKeyDown={(e) => e.stopPropagation()}
      onCancel={(e) => {
        e.preventDefault()
        if (writing) return
        if (editing) edit(undefined)
        else close()
      }}
    >
      <div className="mlHeader">
        <BookOpen />
        <strong>Material Library</strong>
        <small role="status">{writing ? 'Saving personal library…' : ''}</small>
        <small>{cards.length.toLocaleString('en-US')} records</small>
        <div className="mlSpacer" />
        <button disabled={!browse} onClick={() => add()}>
          <Plus />
          Add custom material
        </button>
        <input
          hidden
          ref={file}
          aria-label="Import solid materials"
          disabled={writing || revision === undefined}
          type="file"
          accept=".json"
          onChange={(e) => read(e.currentTarget, false)}
        />
        <details className="mlImport">
          <summary>
            <FileUp /> Import
          </summary>
          <div>
            <button
              disabled={!browse || writing || revision === undefined}
              onClick={() => file.current?.click()}
            >
              Studio material library
            </button>
            <button disabled={!browse} onClick={() => optical.current?.click()}>
              Legacy optical references
            </button>
          </div>
        </details>
        <input
          hidden
          ref={optical}
          aria-label="Import optical materials"
          type="file"
          accept=".json"
          onChange={(e) => read(e.currentTarget, true)}
        />
        <button
          disabled={!browse || !drafts.length}
          title="Export my materials as SI JSON"
          onClick={() => exportDrafts(drafts)}
        >
          <Download />
          Export ({drafts.length})
        </button>
        <button aria-label="Close material library" onClick={close}>
          <X />
        </button>
      </div>
      <div className="mlTools">
        <label>
          <Search />
          <input
            type="search"
            ref={search}
            aria-label="Search materials"
            placeholder="Name, grade, formula or property"
            value={query}
            disabled={!browse}
            onChange={(e) => {
              filter(e.target.value)
              report('')
            }}
          />
        </label>
        <select
          aria-label="Filter materials"
          value={scope}
          disabled={!browse}
          onChange={(e) => {
            restrict(e.target.value)
          }}
        >
          {[
            'All records',
            'Ready for route',
            'Reviewed presets',
            'Thermal data',
            'Electrical data',
            'Elastic data',
            'Optical data',
          ].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
        <select
          aria-label="Sort materials"
          value={sort}
          disabled={!browse}
          onChange={(e) => order(e.target.value)}
        >
          {['Relevance', 'Name', 'Thermal k ↓'].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </div>
      <div className="mlGrid">
        <nav aria-label="Material categories">
          {[
            'All materials',
            'Favorites',
            'Recently used',
            'Project materials',
            'My materials',
            'User materials',
            'Hidden',
          ].map((name, i) => (
            <button
              key={name}
              disabled={!browse}
              aria-pressed={folder === name}
              onClick={() => reset(name)}
            >
              {[<BookOpen />, <Star />, <Clock3 />, <Layers />, <Pencil />, <FileUp />, <EyeOff />][i]}
              {name === 'User materials' ? 'Optical imports' : name}
            </button>
          ))}
          {groups.map(([family, branches]) => (
            <details key={family}>
              <summary>{family}</summary>
              <button disabled={!browse} aria-pressed={folder === family} onClick={() => reset(family)}>
                All in {family}
              </button>
              {[...branches]
                .filter(([branch]) => branch)
                .sort(([a], [b]) => a.localeCompare(b))
                .map(([branch, count]) => {
                  const path = family + '/' + branch
                  return (
                    <button
                      key={branch}
                      disabled={!browse}
                      aria-pressed={folder === path}
                      onClick={() => reset(path)}
                    >
                      <span>{branch}</span>
                      <small>{count}</small>
                    </button>
                  )
                })}
            </details>
          ))}
        </nav>
        <div className="mlStack" inert={!browse}>
          <div className="mlCount">
            {list.length.toLocaleString('en-US')} {list.length === 1 ? 'match' : 'matches'}
          </div>
          <Results list={list} item={item} select={pick} stars={stars} />
        </div>
        <div className="mlBody" key={editing ? 'edit' : item?.id}>
          {editing ? (
            <div className="mlEdit">
              <h2>{original ? 'Edit' : 'Add custom material'}</h2>
              <p>Identify your data source. Enter only the properties it supplies.</p>
              {(['name', 'grade', 'citation', 'conditions'] as const).map((k) => (
                <label key={k}>
                  {{ name: 'Name', grade: 'Grade', citation: 'Source', conditions: 'Conditions' }[k]}
                  <input
                    disabled={k === 'name' && !!original}
                    value={editing[k]}
                    onChange={(e) => edit({ ...editing, [k]: e.target.value })}
                  />
                </label>
              ))}
              <label>
                Refractive index n
                <textarea aria-label="Refractive index table" rows={5} spellCheck={false}
                  aria-describedby="indexHelp" value={table} maxLength={262144}
                  placeholder={'Wavelength (nm)    n'} onChange={e => setTable(e.target.value)} />
              </label>
              <p id="indexHelp">Paste two columns from a spreadsheet or CSV without headings. Use increasing
                wavelengths in nm and a decimal point. Linear interpolation only, with no extrapolation.</p>
              <details open={loss.mode !== 'constant' || scattering.tabulated || undefined}>
                <summary>Spectral absorption and scattering</summary>
                <MediumLossField value={loss} change={editLoss} library />
                <MediumScatteringField value={scattering} change={editScattering} library />
              </details>
              {fields.map((p) => (
                <label key={p.key}>
                  {p.label} · {p.unit}
                  <input
                    aria-label={'Custom ' + p.key}
                    value={editing.properties[p.key] || ''}
                    onChange={(e) =>
                      edit({ ...editing, properties: { ...editing.properties, [p.key]: e.target.value } })
                    }
                  />
                </label>
              ))}
            </div>
          ) : item ? (
            <>
              <div className="mlActions">
                {!personal && item.id !== 'project:index' && (
                  <button
                    aria-label={stars.includes(item.id) ? 'Remove favorite' : 'Add favorite'}
                    aria-pressed={stars.includes(item.id)}
                    onClick={() => star(toggle(stars, item.id))}
                  >
                    <Star />
                  </button>
                )}
                {!item.spectrum &&
                  !item.id.startsWith('fluid:') &&
                  !['Gases', 'Liquids', 'Other'].includes(item.category) && (
                    <button onClick={() => add(item)}>
                      <Copy />
                      Duplicate
                    </button>
                  )}
                {custom ? (
                  <>
                    <button onClick={() => add(item, true)}>
                      <Pencil />
                      Edit
                    </button>
                    <button
                      disabled={used || writing}
                      onClick={() => {
                        if (
                          window.confirm(
                            'Delete ' + item.name + ' from your personal library on this server?',
                          )
                        )
                          setDrafts(drafts.filter((d) => d.name !== item.name))
                      }}
                    >
                      <Trash2 />
                      Delete
                    </button>
                  </>
                ) : (
                  !personal && item.id !== 'project:index' && (
                    <button onClick={() => hide(toggle(hidden, item.id))}>
                      {folder === 'Hidden' ? (
                        <>
                          <Eye />
                          Restore
                        </>
                      ) : (
                        <>
                          <EyeOff />
                          Hide
                        </>
                      )}
                    </button>
                  )
                )}
              </div>
              {used && (
                <p>
                  In use in this project or draft. Remove the assignment before deleting. Edits leave saved
                  values intact.
                </p>
              )}
              <header className="mlDocumentTitle">
                <h2>{item.name}</h2>
                <p>
                  {item.category} · {item.status.replace(' · unverified', '')}
                </p>
              </header>
              {sourceGroup.length > 1 && (
                <label className="mlSourceChoice">
                  Dataset for {item.grade}
                  <select
                    value={item.id}
                    onChange={(event) => {
                      const source = sourceGroup.find((card) => card.id === event.target.value)
                      if (source) pick(source)
                    }}
                  >
                    {sourceGroup.map((card) => (
                      <option key={card.id} value={card.id}>
                        {card.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!!fits.length && !opticalAssignment && (
                <fieldset className="mlEvaluation">
                  <legend>Evaluate for a constant-property study</legend>
                  <label className="mlCompare">
                    Evaluate as constants at temperature (K)
                    <input
                      type="number"
                      step="any"
                      min="0"
                      value={evaluation}
                      placeholder="Leave blank to assign a draft"
                      onChange={(e) => {
                        setEvaluation(e.target.value)
                        report('')
                      }}
                    />
                  </label>
                  {evaluation.trim() &&
                    fitFields.map((field) => (
                      <label key={field.key} className="mlPropertyChoice">
                        <input
                          type="checkbox"
                          checked={toEvaluate.includes(field.key)}
                          onChange={(event) => {
                            setEvaluated(
                              event.target.checked
                                ? [...toEvaluate, field.key]
                                : toEvaluate.filter((key) => key !== field.key),
                            )
                            report('')
                          }}
                        />
                        {field.label} ({field.unit})
                      </label>
                    ))}
                </fieldset>
              )}
              <Details card={item} fields={fields} required={required} catalogue={comparisonCards} />
            </>
          ) : (
            <p>
              {list.length
                ? 'Select a material to see its properties.'
                : 'Choose another category or clear the search and filters.'}
            </p>
          )}
        </div>
      </div>
      {failure && (
        <div role="alert" className="mlWarning">
          {failure}
        </div>
      )}
      <div className="mlFooter">
        <span>
          <b>{route}</b> · Domains {selectedDomains ? selectedDomains.join(', ') || '—' : domains || '—'}
          {!!eligible?.length && !editing && (
            <span className="mlDomainActions">
              {graphical?.available && (
                <button type="button" ref={launchPick} disabled={disabled} onClick={beginGraphics}>Pick in graphics</button>
              )}
              {eligible.length > 1 && <>
              <button
                type="button"
                aria-expanded={picking}
                onClick={() => {
                  if (!target)
                    setTarget(
                      domains
                        .split(',')
                        .map(Number)
                        .filter((id) => eligible.includes(id)),
                    )
                  setPicking(!picking)
                }}
              >
                Domain list
              </button>
              <button
                type="button"
                onClick={() => {
                  setTarget(eligible)
                  setPicking(false)
                }}
              >
                All eligible
              </button>
              </>}
            </span>
          )}
          <br />
          <small>
            {editing
              ? 'Save to your personal library on this server.'
              : missingOpticalDomain
                ? 'Select an optical domain to apply this absorption table.'
                : opticalReady
                ? 'The assignment saves a copy of the selected material data.'
                : !item
                  ? 'Select a material.'
                  : !selectable
                    ? opticalAssignment
                      ? 'Choose an index model supported by Ray Tracing.'
                      : 'Choose a dataset with properties supported by this editor.'
                    : selectionError ||
                      evaluationError ||
                      (needed.length ? 'Draft · missing ' + needed.join(', ') : 'Ready to assign.')}
          </small>
        </span>
        {picking && (
          <fieldset className="mlDomainList">
            <legend>Eligible domains</legend>
            {eligible?.map((id) => (
              <label key={id}>
                <input
                  type="checkbox"
                  checked={!!selectedDomains?.includes(id)}
                  onChange={(event) =>
                    setTarget(
                      event.target.checked
                        ? [...(selectedDomains || []), id]
                        : selectedDomains?.filter((entry) => entry !== id),
                    )
                  }
                />
                Domain {id}
              </label>
            ))}
          </fieldset>
        )}
        <div className="mlSpacer" />
        <button
          onClick={() => {
            if (editing) {
              edit(undefined)
              report('')
            } else close()
          }}
        >
          Cancel
        </button>
        {editing ? (
          <>
            <button disabled={writing || revision === undefined} onClick={() => save()}>
              Save draft
            </button>
            <button
              className="primary"
              disabled={writing || revision === undefined}
              onClick={() => save(true)}
            >
              Save and export library
            </button>
          </>
        ) : (
          <>
            <button
              disabled={!selectable || disabled || writing || !!evaluationError}
              aria-label={item ? 'Use ' + item.name : undefined}
              onClick={() => use(false)}
            >
              Use in Properties
            </button>
            <button
              className="primary"
              disabled={!selectable || writing || disabled || !!selectionError || !!evaluationError}
              onClick={() => use(true)}
            >
              <Check />
              Assign
            </button>
          </>
        )}
      </div>
    </EngineeringDialog>
    </>
  )
}

export function MaterialLibrary(props: Props) {
  const [open, show] = useState(!!props.autoOpen)
  return (
    <div className="materialPicker">
      <button disabled={open} onClick={() => show(true)}>
        <BookOpen />
        Browse material library
      </button>
      {open && <Library {...props} close={() => show(false)} />}
    </div>
  )
}
