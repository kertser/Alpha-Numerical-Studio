import { useEffect, useState } from 'react'
import type { IntegralAnalysis } from '../../experiments/p2/contracts'
import { explain, type Client } from './api'
import { EngineeringField } from './EngineeringForm'
import { fieldLabel } from './fieldCatalogue'

export type IntegrationScope = {
  domain: number[]
  boundary: number[]
  dimension: number
  axisymmetric: boolean
}

export function IntegralForm({
  spec,
  change,
  client,
  initial,
}: {
  spec: IntegralAnalysis
  change: (spec: IntegralAnalysis) => void
  client: Client
  initial?: IntegrationScope
}) {
  const [scope, setScope] = useState(initial)
  const [issue, fail] = useState('')
  const [filter, search] = useState('')
  const { source, entities, level } = spec
  const { run, revision, artifact, field, checksum, mesh, frame } = source
  useEffect(() => {
    if (initial) return
    const controller = new AbortController()
    client
      .query<{ integration?: IntegrationScope }>(
        { op: 'nodal-statistics', run, revision, artifact, field, checksum, mesh, frame },
        controller.signal,
      )
      .then(({ integration }) => {
        if (!controller.signal.aborted) {
          if (integration) setScope(integration)
          else fail('Spatial integration is unavailable for this source.')
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) fail(explain(e))
      })
    return () => controller.abort()
  }, [initial, client, run, revision, artifact, field, checksum, mesh, frame])
  if (!scope)
    return issue ? <p role="alert">{issue}</p> : <p role="status">Reading the archived selection…</p>
  const available = scope[level]
  const list = available.filter((id) => String(id).includes(filter.trim()))
  const allDomains = level === 'domain' && !entities.length
  return (
    <>
      <p>
        {fieldLabel(field)}
        {field !== source.name && ' · ' + source.name} · {scope.dimension}D
      </p>
      <EngineeringField label="Integrate over">
        <select
          value={level}
          onChange={(e) => {
            search('')
            change({ ...spec, level: e.target.value as IntegralAnalysis['level'], entities: [] })
          }}
        >
          <option value="domain">Domains</option>
          {scope.boundary.length > 0 && <option value="boundary">Boundaries</option>}
        </select>
      </EngineeringField>
      {scope.axisymmetric && (
        <label>
          <input
            type="checkbox"
            checked={spec.revolved}
            onChange={(e) => change({ ...spec, revolved: e.target.checked })}
          />{' '}
          Revolve around the symmetry axis (2πr)
        </label>
      )}
      <div className="engineering-actions">
        <b>{allDomains ? 'All available domains' : entities.length + ' selected'}</b>
        {level === 'boundary' && available.length <= 512 && (
          <button type="button" onClick={() => change({ ...spec, entities: available })}>
            Select all
          </button>
        )}
        <button type="button" disabled={!entities.length} onClick={() => change({ ...spec, entities: [] })}>
          {level === 'domain' ? 'All domains' : 'Clear'}
        </button>
      </div>
      {available.length > 16 && (
        <EngineeringField label="Filter by number">
          <input type="search" value={filter} onChange={(e) => search(e.target.value)} />
        </EngineeringField>
      )}
      <div className="integration-region" role="group" aria-label="Archived entities">
        {list.slice(0, 256).map((id) => (
          <label key={id}>
            <input
              type="checkbox"
              checked={entities.includes(id)}
              disabled={!entities.includes(id) && entities.length >= 512}
              onChange={(e) =>
                change({
                  ...spec,
                  entities: e.target.checked ? [...entities, id] : entities.filter((n) => n !== id),
                })
              }
            />
            {level === 'domain' ? 'Domain' : 'Boundary'} {id}
          </label>
        ))}
        {!list.length && <p>No matches.</p>}
      </div>
      {list.length > 256 && <small>First 256 matches. Filter by number to narrow the list.</small>}
      <small>
        IDs refer to the archived mesh. Boundary totals include every selected face or edge, including
        internal interfaces.
      </small>
    </>
  )
}
