import { Position, useCoordinateUnit } from './CoordinateFields'
import { createPortal } from 'react-dom'
import { FacePicker } from './FacePicker'
import type { FaceMesh } from './faceMap'
import { useEffect, useRef, useState } from 'react'
import type { IntegralAnalysis } from '../../experiments/p2/contracts'
import { explain, type Client } from './api'
import { EngineeringField } from './EngineeringForm'
import { describe } from './ScientificChart'
import { fieldLabel } from './fieldCatalogue'

export type IntegrationScope = {
  domain: number[]
  boundary: number[]
  dimension: number
  axisymmetric: boolean
  magnetic_domains?: number[]
  stress_domains?: number[]
  history_axis?: 'time' | 'frequency'
  bounds_m?: Record<IntegralAnalysis['level'], Record<string, [number[], number[]]>>
  surface?: FaceMesh | null
  edges_m?: Record<string, number[][]>
  expression_symbols?: Record<string, string>
  named?: { label: string; checksum: string; level: IntegralAnalysis['level']; numbers: number[] }[]
}

function extent(scope: IntegrationScope, level: IntegralAnalysis['level'], id: number) {
  const bounds = scope.bounds_m?.[level][id]
  if (!bounds) return ''
  const [lo, hi] = bounds
  const axes = scope.axisymmetric ? ['r', 'z'] : ['x', 'y', 'z']
  return axes.slice(0, scope.dimension).map((axis, i) =>
    axis + ' ' + describe(lo[i]) + (lo[i] === hi[i] ? '' : '…' + describe(hi[i]))).join('  ·  ') + ' m'
}

function EdgeMap({ scope, selected, focus, highlight, toggle }: {
  scope: IntegrationScope; selected: number[]; focus?: number
  highlight: (id?: number) => void; toggle: (id: number) => void
}) {
  const bounds = scope.boundary.flatMap(id => scope.bounds_m?.boundary[id] ?? [])
  if (!bounds.length || !scope.edges_m) return null
  const x = bounds.map(p => p[0]), y = bounds.map(p => p[1])
  const left = Math.min(...x), top = Math.max(...y)
  const scale = Math.max((Math.max(...x) - left) / 360, (top - Math.min(...y)) / 140)
  if (!scale) return null
  const width = (Math.max(...x) - left) / scale
  const height = (top - Math.min(...y)) / scale
  const cursor = focus ?? selected.at(-1)
  return (
    <div className="integration-map">
      <svg viewBox={[-12, -12, width + 24, height + 24].join(' ')} aria-label="Archived boundary mesh"
        onPointerLeave={() => highlight()}>
        {Object.entries(scope.edges_m).map(([key, lines]) => {
          const id = Number(key)
          const commands = lines.map(line => {
            const coords = line.map((v, i) => ((i % 2 ? top - v : v - left) / scale).toFixed(4))
            return 'M' + coords.join(' ')
          }).join('')
          return <g key={key} data-selected={selected.includes(id)} data-focus={focus === id}
            onPointerEnter={() => highlight(id)}
            onClick={() => toggle(id)}>
            <title>{'Boundary ' + id + ' · ' + extent(scope, 'boundary', id)}</title>
            <path d={commands} className="edge-hit" />
            <path d={commands} className="mesh-edge" />
          </g>
        })}
      </svg>
      <small>{cursor ? 'Boundary ' + cursor + ' · ' + extent(scope, 'boundary', cursor)
        : 'Select edges on the archived mesh or in the list.'}</small>
    </div>
  )
}

export function IntegralForm({
  spec,
  change,
  client,
  initial,
  mapSlot,
}: {
  mapSlot: HTMLFieldSetElement | null
  spec: IntegralAnalysis
  change: (spec: IntegralAnalysis) => void
  client: Client
  initial?: IntegrationScope
}) {
  const [wide, setWide] = useState(false)
  useEffect(() => {
    if (!mapSlot) return
    const watch = new ResizeObserver(() => setWide(mapSlot.offsetWidth > 0))
    watch.observe(mapSlot)
    return () => watch.disconnect()
  }, [mapSlot])
  const [scope, setScope] = useState(initial)
  const [issue, fail] = useState('')
  const [filter, search] = useState('')
  const [focus, highlight] = useState<number>()
  const listRef = useRef<HTMLDivElement>(null)
  const { source, entities, level } = spec
  const originUnit = useCoordinateUnit(!spec.moment_origin_m || spec.moment_origin_m.every(Number.isFinite))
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
  const [mapIssue, setMapIssue] = useState('')
  const requestMap = level === 'boundary' && scope?.dimension === 3 && scope.surface === undefined
  useEffect(() => {
    if (!requestMap) return
    setMapIssue('')
    const controller = new AbortController()
    client.query<{ integration?: IntegrationScope }>(
      { op: 'nodal-statistics', run, revision, artifact, field, checksum, mesh, frame, boundary_map: true },
      controller.signal,
    ).then(({ integration }) => {
      if (!controller.signal.aborted) setScope(prev => prev && { ...prev, surface: integration?.surface ?? null })
    }).catch(e => {
      if (!controller.signal.aborted) setMapIssue(explain(e))
    })
    return () => controller.abort()
  }, [requestMap, client, run, revision, artifact, field, checksum, mesh, frame])
  if (!scope)
    return issue ? <p role="alert">{issue}</p> : <p role="status">Reading the archived selection…</p>
  const magnetic = spec.magnetic_force === true
  const available = magnetic ? scope.magnetic_domains ?? [] : scope[level]
  const groups = (scope.named ?? []).filter(group => group.level === level && group.numbers.every(id => available.includes(id)))
  const list = available.filter((id) => String(id).includes(filter.trim()))
  const toggle = (id: number) => {
    const checked = entities.includes(id)
    if (!checked && entities.length >= 512) return
    change({ ...spec, selection: undefined, entities: checked ? entities.filter(n => n !== id) : [...entities, id] })
  }
  const revealEntity = (id: number) => {
    if (!list.slice(0, 256).includes(id)) search(String(id))
    requestAnimationFrame(() => {
      const pane = listRef.current
      const item = pane?.querySelector('[data-entity="' + id + '"]')
      if (pane && item) {
        const position = item.getBoundingClientRect().top - pane.getBoundingClientRect().top
        pane.scrollTop += position + (item.clientHeight - pane.clientHeight) / 2
      }
    })
  }
  const fromMap = (id: number) => {
    toggle(id)
    revealEntity(id)
  }
  const faces = scope.bounds_m?.boundary
  const pickLabel = scope.dimension === 3 ? 'Select coplanar end faces' : 'Select edges at coordinate limit'
  const axes = scope.axisymmetric ? ['Radius', 'Axial'] : ['X', 'Y', 'Z'].slice(0, scope.dimension)
  const ends = level === 'boundary' && faces && available.length &&
    available.every(id => faces[id]) ? axes.flatMap((axis, i) => {
      const min = Math.min(...available.map(id => faces[id][0][i]))
      const max = Math.max(...available.map(id => faces[id][1][i]))
      return [min, max].flatMap((x, end) => {
        const ids = available.filter(id => faces[id].every(point => Math.abs(point[i] - x) <= (max-min)*1e-10))
        return ids.length && ids.length <= 512 ? [{ ids, label: axis + (end ? ' max' : ' min'), x }] : []
      })
    }) : []
  const map = level !== 'boundary' ? null : scope.surface ?
    <FacePicker mesh={scope.surface} selected={entities} focus={focus} highlight={highlight} toggle={fromMap} /> :
    scope.edges_m ? <EdgeMap scope={scope} selected={entities} focus={focus} highlight={highlight} toggle={fromMap} /> : null
  const expressions = spec.expressions ?? []
  const hasFormula = Boolean(spec.expression || expressions.length)
  function setExpressions(values: string[]) {
    change({ ...spec, expression: values.length === 1 ? values[0] || undefined : undefined,
      expressions: values.length > 1 ? [values[0], values[1], ...values.slice(2)] : undefined, moment_origin_m: undefined, stress_domain: undefined,
      reduction: spec.reduction === 'outward' ? 'mean' : spec.reduction })
  }

  const allDomains = level === 'domain' && !magnetic && !entities.length
  const acousticPower = (field === 'active_intensity' || field === 'reactive_intensity') && level === 'boundary'
  const powerAvailable = acousticPower && (!scope.axisymmetric || spec.revolved)
  return (
    <>
      <p>
        {fieldLabel(field)}
        {spec.reduction !== 'outward' && field !== source.name && ' · ' + source.name} · {scope.dimension}D
      </p>
      {scope.magnetic_domains?.length && level === 'domain' ? <EngineeringField label="Operation"
        hint={magnetic ? 'Choose bodies surrounded by source-free air or vacuum.' : undefined}>
        <select value={magnetic ? 'magnetic' : 'integral'} onChange={event => {
          const selected = event.target.value === 'magnetic'
          change({...spec, magnetic_force: selected ? true : undefined, revolved: selected || spec.revolved,
            selection: undefined, entities: selected ? entities.filter(id => scope.magnetic_domains!.includes(id)) : entities,
            expression: selected ? undefined : spec.expression, expressions: selected ? undefined : spec.expressions,
            moment_origin_m: undefined})
        }}>
          <option value="integral">Integral and mean</option>
          <option value="magnetic">Axial magnetic force</option>
        </select>
      </EngineeringField> : null}
      {!magnetic && scope.expression_symbols && <details open={hasFormula ? true : undefined}>
        <summary>Nodal expression</summary>
        <small>{scope.axisymmetric ? 'Use value for the selected quantity, x for radius and y for the axial coordinate in metres.'
          : 'Use value for the selected quantity. Coordinates x, y and z are in metres.'}</small>
        {(expressions.length ? expressions : [spec.expression ?? '']).map((text, index, list) =>
          <EngineeringField key={index} label={list.length === 1 ? 'Expression' : 'Expression ' + (index + 1)} stacked>
            <div className="row wrap">
              <input aria-label={list.length === 1 ? 'Expression' : 'Expression ' + (index + 1)}
                maxLength={160} value={text} placeholder="value"
                onChange={event => setExpressions(list.map((value, i) => i === index ? event.target.value : value))} />
              {list.length > 1 && <button type="button" aria-label={'Remove expression ' + (index + 1)}
                onClick={() => setExpressions(list.filter((_, i) => i !== index))}>Remove</button>}
            </div>
          </EngineeringField>
        )}
        {!spec.history_axis && <button type="button" disabled={expressions.length >= 8}
          onClick={() => setExpressions([...(expressions.length ? expressions : [spec.expression || 'value']), ''])}>
          Add expression
        </button>}
        <details>
          <summary>Archived quantities</summary>
          <div className="scientificTable" role="region" aria-label="Expression quantities" tabIndex={0}>
            <table>
              <thead><tr><th scope="col">Symbol</th><th scope="col">Unit</th></tr></thead>
              <tbody>{Object.entries(scope.expression_symbols).sort(([a], [b]) => a.localeCompare(b))
                .map(([name, unit]) => <tr key={name}><th scope="row"><code>{name}</code></th><td>{unit}</td></tr>)}</tbody>
            </table>
          </div>
        </details>
      </details>}
      <EngineeringField label="Integrate over">
        <select
          value={level}
          onChange={(e) => {
            search('')
            highlight(undefined)
            change({ ...spec, level: e.target.value as IntegralAnalysis['level'], entities: [], selection: undefined,
              moment_origin_m: undefined, magnetic_force: undefined, stress_domain: undefined,
              reduction: spec.reduction === 'outward' ? 'integral' : spec.reduction })
          }}
        >
          <option value="domain">Domains</option>
          {scope.boundary.length > 0 && <option value="boundary">Boundaries</option>}
        </select>
      </EngineeringField>
      {(groups.length > 0 || spec.selection) && <EngineeringField label="Archived named set" stacked>
        <select value={spec.selection?.checksum ?? ''} title={spec.selection?.label} onChange={event => {
          const group = groups.find(entry => entry.checksum === event.target.value)
          change({ ...spec, selection: group && { label: group.label, checksum: group.checksum },
            entities: group?.numbers ?? entities })
          if (group) {
            search('')
            highlight(undefined)
            revealEntity(group.numbers[0])
          }
        }}>
          <option value="">Explicit entities</option>
          {spec.selection && !groups.some(group => group.checksum === spec.selection?.checksum) &&
            <option value={spec.selection.checksum} disabled>{spec.selection.label}</option>}
          {groups.map(group => <option key={group.checksum} value={group.checksum}>
            {group.label} · {group.numbers.length}
          </option>)}
        </select>
      </EngineeringField>}
      {scope.history_axis && !expressions.length && <EngineeringField label="Evaluate over">
        <select value={spec.history_axis ? spec.reduction ?? '' : ''} onChange={event => {
          const reduction = (event.target.value || undefined) as IntegralAnalysis['reduction']
          change({ ...spec, reduction, history_axis: reduction ? scope.history_axis : undefined,
            moment_origin_m: reduction ? undefined : spec.moment_origin_m,
            plot_scale: reduction ? spec.plot_scale : undefined })
        }}>
          <option value="">Selected frame</option>
          <option value="mean">Spatial mean over {scope.history_axis}</option>
          <option value="integral">Spatial integral over {scope.history_axis}</option>
          {powerAvailable && !hasFormula && scope.history_axis === 'frequency' &&
            <option value="outward">Outward acoustic power over frequency</option>}
        </select>
      </EngineeringField>}
      {acousticPower && !hasFormula && !spec.history_axis &&
        <small>{powerAvailable ? <>
          Outward power integrates the full intensity vector over the selected exterior.
          {field === 'active_intensity' ? ' Positive values leave the domain.' : ' Reactive power is the quadrature component.'}
        </> : 'Enable revolution to calculate outward acoustic power in watts.'}</small>}
      {!hasFormula && !spec.history_axis && level === 'boundary' && field === 'stress' && (
        scope.axisymmetric && !spec.revolved ? <small>Enable revolution to estimate the axial force.</small> : <>
          {scope.stress_domains ? <EngineeringField label="Domain side"
            hint="Choose the domain whose outward normal defines the force on the selected boundary.">
            <select value={spec.stress_domain ?? ''} onChange={event => change({
              ...spec, stress_domain: event.target.value ? Number(event.target.value) : undefined,
              moment_origin_m: event.target.value ? spec.moment_origin_m : undefined,
            })}>
              <option value="">Scalar integral and mean</option>
              {scope.stress_domains.map(domain => <option key={domain} value={domain}>{'Domain ' + domain}</option>)}
            </select>
          </EngineeringField> : <small>For a stationary small-strain solid, estimate force from the full stress tensor and outward normals.
            {scope.dimension === 2 && !scope.axisymmetric && ' Resultants are per metre of thickness.'}</small>}
          {(!scope.stress_domains || spec.stress_domain !== undefined && spec.stress_domain !== null) && <>
          <label>
            <input type="checkbox" checked={!!spec.moment_origin_m}
              onChange={e => change({ ...spec, moment_origin_m: e.target.checked ? [0, 0, 0] : undefined })} />
            {' '}Shift moment origin
          </label>
          {spec.moment_origin_m && <>
            {originUnit.control}
            <Position name="Moment origin" point={spec.moment_origin_m} unit={originUnit.unit}
              planar={scope.dimension === 2 && !scope.axisymmetric}
              change={moment_origin_m => change({ ...spec, moment_origin_m })} />
          </>}
          </>}
        </>
      )}
      {!hasFormula && !spec.history_axis && level === 'boundary' && scope.dimension === 3 && field === 'concentration' && !source.derived &&
        <small>For advective molar flow, select faces on one outer plane with matching archived velocity.
          Diffusion and migration are excluded.</small>}
      {!hasFormula && !spec.history_axis && level === 'boundary' && ['electric_displacement', 'conduction_current', 'heat_flux', 'electrolyte_current', 'electrode_current', 'ion_flux', 'migration_flux', 'diffusive_flux', 'convective_flux', 'species_flux', 'velocity'].includes(field) &&
        <small>{scope.axisymmetric && !spec.revolved ? 'Enable revolution for a net outward rate.' :
          (field === 'electrode_current' || field === 'electrolyte_current' && scope.dimension === 3
            ? 'The outward rate uses the full vector on the selected phase side. Positive leaves that domain.'
            : 'The outward rate uses the full vector on supported exterior edges or coplanar faces. Positive leaves the domain.')}</small>}
      {!!ends.length && (
        <EngineeringField label={pickLabel} stacked>
          <select value={ends.find(entry => entry.ids.length === entities.length &&
            entry.ids.every(id => entities.includes(id)))?.label ?? ''} aria-label={pickLabel} onChange={event => {
            const match = ends.find(entry => entry.label === event.target.value)
            if (match) {
              search('')
              change({ ...spec, entities: match.ids, selection: undefined })
              revealEntity(match.ids[0])
            }
          }}>
            <option value="">Choose a coordinate limit</option>
            {ends.map(({ label, x, ids }) => (
              <option key={label} value={label}>{label} · {describe(x)} m · {ids.length} {scope.dimension === 2 ? 'edge' : 'face'}{ids.length !== 1 && 's'}</option>
            ))}
          </select>
        </EngineeringField>
      )}
      {scope.axisymmetric && !magnetic && (
        <label>
          <input
            type="checkbox"
            checked={spec.revolved}
            onChange={(e) => change({ ...spec, revolved: e.target.checked, moment_origin_m: undefined,
              reduction: !e.target.checked && spec.reduction === 'outward' ? 'integral' : spec.reduction })}
          />{' '}
          Revolve around the symmetry axis (2πr)
        </label>
      )}
      <div className="engineering-actions">
        <b>{allDomains ? 'All available domains' : entities.length + ' selected'}</b>
        {level === 'boundary' && available.length <= 512 && (
          <button type="button" onClick={() => change({ ...spec, entities: available, selection: undefined })}>
            Select all
          </button>
        )}
        <button type="button" disabled={!entities.length} onClick={() => change({ ...spec, entities: [], selection: undefined })}>
          {level === 'domain' && !magnetic ? 'All domains' : 'Clear'}
        </button>
      </div>
      {requestMap && <small role="status">{mapIssue || 'Reading archived faces…'}</small>}
      {map && mapSlot && wide ? createPortal(map, mapSlot) : map}
      {available.length > 16 && (
        <EngineeringField label="Filter by number">
          <input type="search" value={filter} onChange={(e) => search(e.target.value)} />
        </EngineeringField>
      )}
      <div ref={listRef} className="integration-region" data-bounds={!!scope.bounds_m} role="group" aria-label="Archived entities">
        {list.slice(0, 256).map((id) => (
          <label key={id} data-entity={id} data-focus={focus === id}
            onPointerEnter={() => highlight(id)} onPointerLeave={() => highlight(undefined)}
            onFocus={() => highlight(id)} onBlur={() => highlight(undefined)}>
            <input
              type="checkbox"
              checked={entities.includes(id)}
              disabled={!entities.includes(id) && entities.length >= 512}
              onChange={() => toggle(id)}
            />
            <span>{level === 'domain' ? 'Domain' : 'Boundary'} {id}</span>
            {scope.bounds_m && <small>{extent(scope, level, id)}</small>}
          </label>
        ))}
        {!list.length && <p>No matches.</p>}
      </div>
      {list.length > 256 && <small>First 256 matches. Filter by number to narrow the list.</small>}
      <small>IDs refer to the archived mesh. {level === 'boundary' &&
        (spec.reduction === 'outward' ? 'Select exterior faces or edges for outward power.' :
          'Boundary totals include every selected face or edge, including internal interfaces.')}</small>
    </>
  )
}
