import { useRef, useState } from 'react'
import type { CadBuild } from '../../experiments/p2/contracts'
import type { Client } from './api'
import type { Camera, Layer, Style } from './scene'
import { combine, type Intent } from './selection'
import { initialStyle, Viewport } from './Viewport'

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
}

const titles = { domain: 'domains', boundary: 'boundary entities', edge: 'edges', point: 'vertices' }

function targets(review: CaseReview, row: RepairRow) {
  const entities = review.build.entities[row.level] || []
  const counts = new Map<string, number>()
  const signature = (item: (typeof entities)[number]) => JSON.stringify(item.signature.slice(0, 7))
  for (const item of entities) {
    const key = signature(item)
    counts.set(key, (counts.get(key) || 0) + 1)
  }
  const unique = entities.filter((item) => item.owners.length && counts.get(signature(item)) === 1)
  if (row.kind === 'material') {
    const occupied = Object.entries(review.materials ?? {}).flatMap(([node, ids]) => node === row.node ? [] : ids)
    return unique.filter((item) => !occupied.includes(item.number))
  }
  if (row.level !== 'boundary' || ['local.size', 'mesh.distribution'].includes(row.kind)) return unique
  return unique.filter(({ up }) => up.length === (row.kind === 'cd.ies' ? 2 : 1))
}

export function RepairPanel({ repair, update, save, cancel, locked }: {
  repair: CaseRepair
  update: (repair: CaseRepair) => void
  save: () => void
  cancel: () => void
  locked: boolean
}) {
  const { review, selections, node } = repair
  const row = review.rows.find((item) => item.node === node)!
  const picked = selections[node] ?? review.saved[node] ?? row.retained
  return (
    <section aria-label="Sweep case assignments" className="scienceFields">
      <h4>Case {review.case + 1} · repair assignments</h4>
      <p>Choose {titles[row.level]} in the case geometry. These assignments apply to this variation.</p>
      <label>
        Assignment
        <select aria-label="Assignment" value={node} onChange={(e) => update({ ...repair, node: e.target.value })}>
          {review.rows.map((item) => <option key={item.node} value={item.node}>{item.label}</option>)}
        </select>
      </label>
      <label>
        Selected {titles[row.level]}
        <select multiple aria-label={`Selected ${titles[row.level]}`} value={picked.map(String)}
          onChange={(e) => update({ ...repair, selections: { ...selections,
            [node]: [...e.target.selectedOptions].map((item) => Number(item.value)),
          } })}>
          {targets(review, row).map((item) => <option key={item.number} value={item.number}>{item.number}</option>)}
        </select>
      </label>
      {row.suggested.length > 0 && (
        <button type="button" onClick={() => update({ ...repair, selections: { ...selections, [node]: row.suggested } })}>
          Select suggested entities
        </button>
      )}
      <div className="row wrap">
        <button className="primary" disabled={locked || !Object.values(selections).some((ids) => ids.length)} onClick={save}>Save case assignments</button>
        <button onClick={cancel}>Cancel</button>
      </div>
    </section>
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
  const allowed = targets(review, row).map((item) => item.number)
  const picked = selections[node] ?? review.saved[node] ?? row.retained
  const planar = build.dimension === 2
  const projectDomains = row.level === 'domain' && !planar
  const faces = build.entities.boundary || []
  const related = (ids: number[]) => faces.filter(({ up }) => up.length === 1 && ids.includes(up[0])).map(({ number }) => number)
  const graphicsSelection = projectDomains ? related(picked) : picked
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
        camera={camera} setCamera={(value) => { camera.current = value }}
        style={{ ...style, highlight }} setStyle={setStyle}
        onPick={(_scene, hits, intent) => pick(hits, intent)} onScene={() => {}}
        inspectOwner={() => {}} describeOwner={() => row.label} geometry={close} />
    </>
  )
}
