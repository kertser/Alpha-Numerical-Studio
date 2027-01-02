import { useLayoutEffect, useRef, useState } from 'react'
import type { CadBuild } from '../../experiments/p2/contracts'
import type { Client } from './api'
import type { Camera, Layer, Style } from './scene'
import { combine, type Intent } from './selection'
import { initialStyle, Viewport } from './Viewport'
import { EngineeringField, PropertySection } from './EngineeringForm'
import './sweep-repair.css'

type Entity = 'domain' | 'boundary' | 'edge' | 'point'
type RepairRow = { node: string; label: string; level: Entity; kind: string; retained: number[]; suggested: number[] }
export type CaseReview = {
  build: Pick<CadBuild, 'build' | 'project' | 'revision' | 'topology' | 'component' | 'dimension' | 'packet' | 'entities'>
  run: string
  case: number
  version: number
  rows: RepairRow[]
  saved: Record<string, number[]>
  materials?: Record<string, number[]>
}
export type CaseRepair = {
  review: CaseReview
  node: string
  selections: Record<string, number[]>
  notice?: string
}

function entityNames(review: CaseReview, entity: Entity): [string, string] {
  if (entity === 'boundary') return review.build.dimension === 2 ? ['boundary edge', 'boundary edges'] : ['boundary face', 'boundary faces']
  if (entity === 'point') return ['vertex', 'vertices']
  return [entity, entity + 's']
}

export function refreshRepair(draft: CaseRepair, review: CaseReview): CaseRepair {
  if (draft.review.build.packet !== review.build.packet || draft.review.version >= review.version) return draft
  return { ...draft, review, notice: 'Saved case assignments changed. Review your selections before saving.' }
}

function targets(review: CaseReview, row: RepairRow, selections: CaseRepair['selections']) {
  const entities = review.build.entities[row.level] || []
  const counts = new Map<string, number>()
  const signature = (item: (typeof entities)[number]) => JSON.stringify(item.signature.slice(0, 7))
  for (const item of entities) {
    const key = signature(item)
    counts.set(key, (counts.get(key) || 0) + 1)
  }
  const unique = entities.filter((item) => item.owners.length && counts.get(signature(item)) === 1)
  if (row.kind === 'material') {
    const occupied = Object.entries(review.materials ?? {}).flatMap(([node, ids]) =>
      node === row.node ? [] : selections[node] ?? review.saved[node] ?? ids)
    return unique.filter((item) => !occupied.includes(item.number))
  }
  if (row.level !== 'boundary' || ['local.size', 'mesh.distribution'].includes(row.kind)) return unique
  return unique.filter(({ up }) => up.length === (row.kind === 'cd.ies' ? 2 : 1))
}

export function RepairPanel({ repair, update, save, cancel, graphics, locked }: {
  repair: CaseRepair
  update: (repair: CaseRepair) => void
  save: () => void
  cancel: () => void
  graphics: () => void
  locked: boolean
}) {
  const { review, selections, node, notice } = repair
  const row = review.rows.find((item) => item.node === node)!
  const current = (item: RepairRow) => selections[item.node] ?? review.saved[item.node] ?? item.retained
  const picked = current(row)
  const [, targetTitle] = entityNames(review, row.level)
  const pickedSummary = picked.length ? 'Selected IDs ' + picked.slice(0, 12).join(', ') +
    (picked.length > 12 ? ` and ${picked.length - 12} more.` : '.') : undefined
  const candidates = targets(review, row, selections)
  const suggested = row.suggested.filter(id => candidates.some(item => item.number === id))
  const next = review.rows.find(item => item.node !== node && !current(item).length)
  const assignmentList = useRef<HTMLUListElement>(null)
  useLayoutEffect(() => {
    const active = assignmentList.current?.querySelector<HTMLButtonElement>('[aria-pressed=true]')
    active?.scrollIntoView({block: 'nearest'})
    active?.focus({preventScroll: true})
  }, [review.run, node])
  return (
    <PropertySection title={`Case ${review.case + 1} assignments`}>
      <fieldset className="engineering-form" aria-label="Sweep case assignments" disabled={locked}>
        {notice && <p role="status">{notice}</p>}
        <ul ref={assignmentList} className="repair-assignments" aria-label="Assignments to review">
          {review.rows.map(item => <li key={item.node}>
            <button type="button" aria-pressed={node === item.node}
              onClick={() => update({...repair, node: item.node})}>
              <span>{item.label}</span>
              <small>{current(item).length ? (selections[item.node] ? 'Draft' : review.saved[item.node] ? 'Saved' : 'Retained')
                + ' · ' + current(item).length : 'Selection needed'}</small>
            </button>
          </li>)}
        </ul>
        <EngineeringField label={`Selected ${targetTitle}`} stacked
          hint={pickedSummary ?? `Choose ${targetTitle} in the case geometry or use their entity numbers.`}>
          <select multiple value={picked.map(String)} size={Math.min(6, Math.max(2, candidates.length))}
          onChange={(e) => update({ ...repair, selections: { ...selections,
            [node]: [...e.target.selectedOptions].map((item) => Number(item.value)),
          } })}>
            {candidates.map((item) => <option key={item.number} value={item.number}>{item.number}</option>)}
          </select>
        </EngineeringField>
        <div className="engineering-actions">
          {suggested.length > 0 && <button type="button"
            onClick={() => update({...repair, selections: {...selections, [node]: suggested}})}>Select suggested entities</button>}
          <button type="button" onClick={graphics}>Show case geometry</button>
          {next &&
            <button type="button" onClick={() => update({...repair, node: next.node})}>
              Next unresolved
            </button>}
        </div>
        <div className="engineering-actions">
          <button type="button" className="primary" disabled={!Object.values(selections).some(ids => ids.length)}
            onClick={save}>Save case assignments</button>
          <button type="button" onClick={cancel}>Cancel</button>
        </div>
      </fieldset>
    </PropertySection>
  )
}

export function RepairViewport({ client, repair, update, close }: {
  client: Client
  repair: CaseRepair
  update: (repair: CaseRepair) => void
  close: () => void
}) {
  const { review, selections, node } = repair
  const row = review.rows.find((item) => item.node === node)!
  const build = review.build
  const camera = useRef<Camera | undefined>(undefined)
  const epoch = useRef(0)
  const [style, setStyle] = useState<Style>(initialStyle)
  const [notice, setNotice] = useState('')
  const allowed = targets(review, row, selections).map((item) => item.number)
  const picked = selections[node] ?? review.saved[node] ?? row.retained
  const planar = build.dimension === 2
  const projectDomains = row.level === 'domain' && !planar
  const faces = build.entities.boundary || []
  const related = (ids: number[]) => faces.filter(({ up }) => up.length === 1 && ids.includes(up[0])).map(({ number }) => number)
  const graphicsSelection = projectDomains ? related(picked) : picked
  const [entity, entities] = entityNames(review, row.level)
  const selectionCaption = picked.length === 1 ? entity[0].toUpperCase() + entity.slice(1) + ' ' + picked[0] :
    picked.length ? picked.length + ' ' + entities : undefined
  function pick(hits: number[], intent: Intent) {
    const ids = projectDomains ? hits.flatMap((id) => (faces.find((item) => item.number === id)?.up || [])) : hits
    const accepted = ids.filter((id) => allowed.includes(id))
    setNotice(accepted.length < ids.length ? 'Some entities are outside the scope of this assignment.' : '')
    if (ids.length && !accepted.length) return
    update({ ...repair, selections: { ...selections, [node]: combine(picked, accepted, intent) } })
  }
  const highlight = row.level === 'point' ? 'point' : row.level === 'edge' || planar && row.level === 'boundary' ? 'curve' : 'face'
  const layer: Layer = { ...build, source: null, artifact: null, run: null, sweepReview: review.run }
  return (
    <>
      <div className="row wrap pad" role="status">Case {review.case + 1} · {row.label}{notice && ` · ${notice}`}</div>
      <Viewport client={client} current={build.revision} layer={layer} reviewedPick
        eligibleIds={projectDomains ? related(allowed) : allowed} selected={graphicsSelection} epoch={epoch}
        selectionCaption={selectionCaption}
        camera={camera} setCamera={(value) => { camera.current = value }}
        style={{ ...style, highlight }} setStyle={setStyle}
        onPick={(_scene, hits, intent) => pick(hits, intent)} onScene={() => {}}
        inspectOwner={() => {}} describeOwner={() => row.label} geometry={close} />
    </>
  )
}
