import { useEffect, useRef, useState } from 'react'
import { Search } from 'lucide-react'
import type { ConfigureFlow, Interface } from '../../experiments/p2/contracts'
import { FlowFormulation, flowDetails, type Closure } from './FlowBackend'
import { EngineeringDialog, PropertyFacts } from './EngineeringForm'
import { symbol } from './CadCommands'
import type { Info } from './Science'
import './physics-picker.css'

type Kind = Interface['kind']
const studyName: Record<string, string> = {
  stationary: 'Stationary',
  time: 'Time dependent',
  freq: 'Frequency domain',
  eigen: 'Eigenfrequency',
  raytrace: 'Ray tracing',
}
const properties: Record<string, string> = {
  k: 'Thermal conductivity',
  rho: 'Density',
  Cp: 'Heat capacity',
  mu: 'Dynamic viscosity',
  E: 'Young’s modulus',
  nu: 'Poisson’s ratio',
  sigma: 'Electrical conductivity',
  epsr: 'Relative permittivity',
  mur: 'Relative permeability',
  c: 'Speed of sound',
}
const disciplines = [
  'Structural Mechanics',
  'Fluid Flow',
  'Heat Transfer',
  'Electrical and Electromagnetic Fields',
  'Electrochemistry',
  'Chemical Species Transport',
  'Acoustics',
  'Optics and Radiation',
  'Mathematical Models and PDEs',
  'Multiphysics Couplings',
]
const terms: Record<string, string> = {
  ht: 'thermal conduction temperature convection',
  spf: 'fluid CFD Stokes creeping Navier Stokes velocity laminar turbulent RANS k-epsilon k-omega SST RNG realizable',
  solid: 'structural mechanics elasticity stress strain displacement',
  es: 'charge voltage permittivity',
  ec: 'current voltage conduction',
  tds: 'species diffusion concentration',
  acpr: 'sound waves pressure Helmholtz',
}

export function PhysicsPicker({
  info,
  dimension,
  couplings,
  close,
  busy,
  error,
  add,
}: {
  info: Info
  dimension?: string
  couplings: boolean
  close: () => void
  busy: boolean
  error: string
  add: (kind: Kind, also?: Kind, flow?: ConfigureFlow) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const queryInput = useRef<HTMLInputElement>(null)
  const [query, search] = useState('')
  const [focus, setFocus] = useState('')
  const [chosen, select] = useState<Kind[]>([])
  const [flow, setFlow] = useState<[ConfigureFlow['formulation'], Closure]>(['laminar', 'k_epsilon'])
  const [collapsed, collapse] = useState<string[]>([])
  const allowed = new Set(info.interfaces.filter(({ kind }) => !studyName[kind]).map(({ kind }) => kind))
  const words = query.trim().toLowerCase().split(/\s+/)
  const groups = new Map<string, typeof info.physics>()
  for (const item of info.physics) {
    if (item.kind.startsWith('mp.') !== couplings || !allowed.has(item.kind as Kind)) continue
    const text = [
      item.title,
      item.category,
      item.formulation,
      item.description,
      terms[item.kind],
      ...(item.features || []).map((f) => f.title + ' ' + f.options.join(' ')),
    ]
      .join(' ')
      .toLowerCase()
    if (!words.every((word) => text.includes(word))) continue
    groups.set(item.category, [...(groups.get(item.category) || []), item])
  }
  const orderedGroups = [...groups].sort(([a], [b]) => {
    const order = (category: string) =>
      disciplines.includes(category) ? disciplines.indexOf(category) : disciplines.length
    return order(a) - order(b) || a.localeCompare(b)
  })
  const current =
    [...groups.values()].flat().find((i) => i.kind === focus) || groups.values().next().value?.[0]
  const pair = (k: Kind) => info.interfacePairs?.find((p) => p.includes(k) && p.includes(chosen[0]))
  const canSelect = (k: Kind) => chosen.includes(k) || !chosen.length || (chosen.length === 1 && !!pair(k))
  const toggle = (k: Kind) => {
    if (chosen.includes(k)) select(chosen.filter((value) => value !== k))
    else if (canSelect(k)) select([...chosen, k])
  }
  const addFlow = chosen.length === 1 && chosen[0] === 'spf'
  function submit() {
    if (busy) return
    if (addFlow) dialog.current?.querySelector<HTMLFormElement>('#add-flow-form')?.requestSubmit()
    else if (chosen.length === 1) add(chosen[0])
    else if (chosen.length === 2) {
      const accepted = pair(chosen[1])
      if (accepted) add(accepted[0], accepted[1])
    }
  }
  useEffect(() => {
    const last = document.activeElement as HTMLElement
    dialog.current?.showModal()
    queryInput.current?.focus()
    return () => {
      if (last.isConnected) last.focus()
    }
  }, [])
  const CurrentIcon = current
    ? symbol(current.kind.startsWith('mp.') ? 'multiphysics' : 'physics.' + current.kind)
    : undefined
  const preview = current?.kind === 'spf' && addFlow ? flowDetails(...flow, dimension === '2D', dimension === '2Daxi') : undefined
  const flowEditor = addFlow && (
    <FlowFormulation
      formId="add-flow-form"
      value={flow[0]}
      turbulence={{ closure: flow[1], intensity: 0.05 }}
      versions={['14']}
      planar={dimension === '2D'} axial={dimension === '2Daxi'}
      coupled={!!info.route || !!info.rows?.some(row => row.kind === 'physics.ht')}
      planarTransient={false}
      locked={busy}
      onSelection={(formulation, closure) => setFlow([formulation, closure])}
      commit={(setting) => add('spf', undefined, setting)}
    />
  )
  return (
    <EngineeringDialog
      ref={dialog}
      className="physicsPicker"
      aria-label={couplings ? 'Add Multiphysics Coupling' : 'Add Physics'}
      onKeyDown={(event) => {
        if (
          event.key === 'Enter' &&
          (event.target === queryInput.current ||
            (event.target as HTMLElement).matches('[data-physics], input[type=checkbox]'))
        ) {
          event.preventDefault()
          submit()
        }
        if (!['ArrowDown', 'ArrowUp'].includes(event.key)) return
        const keys = Array.from(
          dialog.current?.querySelectorAll<HTMLButtonElement>('[data-physics]') || [],
        ).filter((element) => element.getClientRects().length)
        const index = keys.indexOf(event.target as HTMLButtonElement)
        if (index < 0 && event.target !== queryInput.current) return
        const next = index < 0 ? 0 : index + (event.key === 'ArrowDown' ? 1 : -1)
        event.preventDefault()
        keys[next]?.focus()
      }}
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
    >
      <header>
        <h2>{couplings ? 'Add Multiphysics Coupling' : 'Add Physics'}</h2>
        <span>
          {dimension || 'New component'} ·{' '}
          {couplings ? 'Select a compatible coupling' : 'Select compatible interfaces'}
        </span>
      </header>
      <div className="physicsPickerContent">
        <nav aria-label="Available physics">
          <label className="physicsSearch">
            <Search />
            <input
              ref={queryInput}
              type="search"
              value={query}
              placeholder="Search interfaces or features"
              aria-label="Find physics"
              onChange={(event) => search(event.target.value)}
            />
          </label>
          {orderedGroups.map(([category, items]) => (
            <details key={category} open={!collapsed.includes(category)}>
              <summary
                onClick={(event) => {
                  event.preventDefault()
                  collapse((previous) =>
                    previous.includes(category)
                      ? previous.filter((entry) => entry !== category)
                      : [...previous, category],
                  )
                }}
              >
                {category}
              </summary>
              {items.map((item) => {
                const kind = item.kind as Kind
                const Icon = symbol(kind.startsWith('mp.') ? 'multiphysics' : 'physics.' + kind)
                return (
                  <div className="physicsPickerRow" key={kind} data-current={kind === current?.kind}>
                    <button
                      type="button"
                      data-physics={kind}
                      onClick={() => setFocus(kind)}
                      onFocus={() => setFocus(kind)}
                      onKeyDown={(event) => {
                        if (event.key !== ' ') return
                        event.preventDefault()
                        toggle(kind)
                      }}
                      aria-pressed={kind === current?.kind}
                    >
                      <Icon />
                      {item.title}
                    </button>
                    <input
                      type="checkbox"
                      aria-label={'Select ' + item.title}
                      title={canSelect(kind) ? undefined : 'Unavailable with the selected interfaces'}
                      disabled={!canSelect(kind)}
                      checked={chosen.includes(kind)}
                      onChange={() => {
                        setFocus(kind)
                        toggle(kind)
                      }}
                    />
                  </div>
                )
              })}
            </details>
          ))}
          {!groups.size && (
            <p>
              {query
                ? 'No available interface matches your search.'
                : 'No additional interfaces are available for this model.'}
            </p>
          )}
        </nav>
        <section aria-label="Formulation details">
          {current?.kind !== 'spf' && flowEditor && (
            <div className="physicsSelectionSettings">
              <h3>Single-Phase Flow</h3>
              {flowEditor}
            </div>
          )}
          {current && CurrentIcon && (
            <>
              <div className="physicsPickerHeading">
                <h2>{current.title}</h2>
                <CurrentIcon />
              </div>
              {current.kind === 'spf' && flowEditor}
              <p>{preview?.description ?? current.description}</p>
              {!canSelect(current.kind as Kind) && (
                <p className="warning">Remove a selected interface to add {current.title}.</p>
              )}
              <PropertyFacts
                rows={[
                  ['Space dimension', dimension || current.dimensions.join(' / ')],
                  [
                    'Studies',
                    preview?.studies ?? current.studies?.map((s) => studyName[s] || s).join(' / ') ?? '',
                  ],
                  ['Solver backend', preview?.backend ?? current.backend ?? ''],
                  ['Formulation', preview ? '' : (current.formulation ?? '')],
                  [
                    'Material properties',
                    current.material?.map((key) => properties[key] || key).join(', ') ?? '',
                  ],
                ]}
              />
              {!!current.features?.length && (
                <details>
                  <summary>Available features</summary>
                  <ul>
                    {current.features.map((feature) => (
                      <li key={feature.kind}>{feature.title}</li>
                    ))}
                  </ul>
                </details>
              )}
            </>
          )}
        </section>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="physicsPickerFooter">
        <div aria-label="Selected interfaces">
          {chosen.map((k) => (
            <button
              key={k}
              aria-label={'Remove ' + info.physics.find((i) => i.kind === k)?.title}
              onClick={() => toggle(k)}
            >
              {info.physics.find((i) => i.kind === k)?.title} ×
            </button>
          ))}
        </div>
        <button onClick={close} disabled={busy}>
          Cancel
        </button>
        <button className="primary" disabled={busy || !chosen.length} onClick={submit}>
          {couplings ? 'Add coupling' : chosen.length === 2 ? 'Add 2 interfaces' : 'Add interface'}
        </button>
      </div>
    </EngineeringDialog>
  )
}
