import { EngineeringDialog } from './EngineeringForm'
import { useState, useRef, useEffect } from 'react'
import { X, Thermometer, Zap, Workflow, Waves, Boxes, Calculator, Atom, Sun, Compass } from 'lucide-react'
import type { SymbolRow } from './Expressions'
import { ActionButton, type Action } from './CadCommands'
import type { Info } from './Science'
import './catalogues.css'

const notation: Record<string, string> = {
  pi: 'π',
  e_const: 'e',
  epsilon0_const: 'ε₀',
  mu0_const: 'μ₀',
  sigma_const: 'σꜱʙ',
  k_B_const: 'kᵦ',
  N_A_const: 'Nₐ',
  g_const: 'g',
  R_const: 'R',
  F_const: 'F',
  c_const: 'c',
  h_const: 'h',
  e: 'e⁻',
}
const meanings: Record<string, string> = {
  pi: 'Circle constant',
  e_const: 'Euler number',
  epsilon0_const: 'Vacuum permittivity epsilon_0',
  mu0_const: 'Vacuum permeability mu_0',
  sigma_const: 'Stefan–Boltzmann sigma_SB',
  k_B_const: 'Boltzmann',
  N_A_const: 'Avogadro',
  g_const: 'Standard gravity',
  R_const: 'Gas constant',
  F_const: 'Faraday',
  c_const: 'Speed of light in vacuum',
  h_const: 'Planck',
  e: 'Elementary charge',
  sqrt: 'Square root',
  asin: 'Arc sine',
  acos: 'Arc cosine',
  atan: 'Arc tangent',
  sin: 'Sine',
  cos: 'Cosine',
  tan: 'Tangent',
  exp: 'Exponential',
  log: 'Natural logarithm ln',
  log10: 'Common logarithm',
  abs: 'Absolute value',
  ceil: 'Round up',
  floor: 'Round down',
}
const group = (s: SymbolRow) => {
  if (s.descr?.startsWith('Project function')) return 'Project functions'
  if (s.descr === 'Physical or mathematical constant')
    return ['pi', 'e_const'].includes(s.name) ? 'Mathematical constants' : 'Physical constants'
  if (!s.name.endsWith('()')) return 'Parameters and variables'
  const name = s.name.slice(0, -2)
  if (['sin', 'cos', 'tan'].includes(name)) return 'Trigonometric'
  if (['asin', 'acos', 'atan'].includes(name)) return 'Inverse trigonometric'
  if (name.endsWith('h')) return 'Hyperbolic'
  if (['log', 'log10', 'exp'].includes(name)) return 'Exponential and logarithmic'
  if (name === 'sqrt') return 'Roots'
  return 'Rounding and absolute value'
}
export function SymbolCatalogue({
  symbols,
  expected,
  choose,
  cancel,
}: {
  symbols: SymbolRow[]
  expected?: string
  choose: (name: string) => void
  cancel: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [text, search] = useState(''),
    [filter, category] = useState(''),
    [match, restrict] = useState(false)
  useEffect(() => {
    const d = dialog.current!
    d.showModal()
    d.querySelector('input')?.focus()
    return () => d.close()
  }, [])
  const items = symbols
    .map((s) => {
      const key = s.name.replace('()', ''),
        family = group(s),
        fn = s.name.endsWith('()')
      const math = family.endsWith('constants') ? notation[key] || key : fn ? key + '(x)' : key
      const description =
        (fn || family.endsWith('constants')) && Object.hasOwn(meanings, key)
          ? meanings[key]
          : s.descr || family
      const hint = s.si !== undefined ? Number(s.si.toPrecision(8)) + ' ' + (s.unit || '') : s.unit || ''
      const example = family === 'Project functions' ? s.descr : fn ? key + '(0.5)' : s.name
      return { ...s, key, math, family, description, hint, example }
    })
    .filter(
      (s) =>
        (!match || s.unit === expected) &&
        [s.math, s.key, s.description, s.hint, s.family]
          .join(' ')
          .toLowerCase()
          .includes(text.trim().toLowerCase()),
    )
  const groups = [...new Set(items.map((s) => s.family))]
  const visible = items.filter((s) => !filter || s.family === filter)
  return (
    <EngineeringDialog
      ref={dialog}
      className="symbolExplorer"
      aria-label="Insert expression"
      onKeyDown={(e) => e.stopPropagation()}
      onCancel={(e) => {
        e.preventDefault()
        cancel()
      }}
    >
      <header>
        <b>Functions and symbols</b>
        <button type="button" aria-label="Close catalogue" onClick={cancel}>
          <X />
        </button>
      </header>
      <div className="symbolTools">
        <input
          type="search"
          aria-label="Find symbol"
          placeholder="Search name, symbol or unit"
          value={text}
          onChange={(e) => {
            search(e.target.value)
            category('')
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              if (visible[0]) choose(visible[0].name)
            }
          }}
        />
        {expected && (
          <label>
            <input
              type="checkbox"
              checked={match}
              onChange={(e) => {
                restrict(e.target.checked)
                category('')
              }}
            />
            Known dimension · {expected}
          </label>
        )}
      </div>
      <section>
        <nav>
          {['', ...groups].map((g) => (
            <button type="button" key={g} aria-pressed={g === filter} onClick={() => category(g)}>
              {g || 'All symbols'}
            </button>
          ))}
        </nav>
        <article>
          {!visible.length && <p>No matching symbols</p>}
          {groups
            .filter((g) => !filter || g === filter)
            .map((g) => (
              <div key={g}>
                <h4>{g}</h4>
                {visible
                  .filter((s) => s.family === g)
                  .map((s) => (
                    <button type="button" key={s.name} title={s.example} onClick={() => choose(s.name)}>
                      <strong>
                        {s.key === 'sigma_const' ? (
                          <>
                            σ<sub>SB</sub>
                          </>
                        ) : (
                          s.math
                        )}
                      </strong>
                      <span>
                        {s.description}
                        <small>
                          {s.example} {s.hint}
                        </small>
                      </span>
                    </button>
                  ))}
              </div>
            ))}
        </article>
      </section>
      <footer>
        <small>Arithmetic · + − × ÷ using + - * / and parentheses</small>
        <button type="button" onClick={cancel}>
          Cancel
        </button>
      </footer>
    </EngineeringDialog>
  )
}

export function PhysicsCatalogue({ info, actions }: { info: Info; actions: Action[] }) {
  const [term, search] = useState(''),
    [all, show] = useState(true)
  const query = term.trim().toLowerCase()
  const rows = info.physics.filter(
    (p) =>
      (all || p.admitted) &&
      [
        p.title,
        p.description,
        p.category,
        p.status,
        p.formulation,
        ...(p.features || []).flatMap((f) => [f.title, ...f.options]),
        p.backend,
        ...p.dimensions,
        ...(p.studies || []),
      ]
        .join(' ')
        .toLowerCase()
        .includes(query),
  )
  return (
    <section className="physicsBrowser">
      <h3>Physics catalogue</h3>
      <div className="row wrap">
        <input
          type="search"
          aria-label="Find physics"
          placeholder="Physics, condition or law"
          value={term}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label="Availability"
          value={all ? 'all' : 'available'}
          onChange={(e) => show(e.target.value === 'all')}
        >
          <option value="available">Available</option>
          <option value="all">All capabilities</option>
        </select>
      </div>
      {!rows.length && <p>No matching interfaces</p>}
      {[...new Set(rows.map((p) => p.category))].map((g) => {
        const Icon =
          (
            {
              'Heat Transfer': Thermometer,
              'Electrical and Electromagnetic Fields': Zap,
              'Multiphysics Couplings': Workflow,
              'Fluid Flow': Waves,
              'Structural Mechanics': Boxes,
              'Mathematical Models and PDEs': Calculator,
              'Optics and Radiation': Sun,
              'Particle Tracking': Atom,
              Acoustics: Waves,
              'Chemical Species Transport': Atom,
              Electrochemistry: Zap,
            } as Record<string, typeof Zap>
          )[g] || Compass
        return (
          <details key={g} open={!all || !!term || rows.some((p) => p.category === g && p.admitted)}>
            <summary>
              <Icon />
              {g}
            </summary>
            {rows
              .filter((p) => p.category === g)
              .map((p) => {
                const action = p.admitted && actions.find((a) => a.id === 'add-' + p.kind)
                const matches = query
                  ? p.features?.filter((f) =>
                      [f.title, ...f.options].some((label) => label.toLowerCase().includes(query)),
                    )
                  : []
                return (
                  <article key={p.title}>
                    {action ? <ActionButton action={action} /> : <b>{p.title}</b>}
                    <small>
                      {p.status}
                      {p.backend
                        ? ' · ' + [p.dimensions.join(', '), p.studies?.join(', '), p.backend].join(' · ')
                        : ''}
                      {!p.backend && p.dimensions.length > 0 && ' · Legacy ' + p.dimensions.join(', ')}
                    </small>
                    <p>
                      {p.formulation && (
                        <b>
                          {p.formulation}
                          <br />
                        </b>
                      )}
                      {p.description}
                    </p>
                    {matches?.map((f) => {
                      const input = actions.find((a) => a.id === 'input-' + f.kind)
                      const options = f.options.filter((v) => v.toLowerCase().includes(query))
                      return (
                        <div key={f.kind}>
                          {input ? <ActionButton action={input} /> : <strong>{f.title}</strong>}
                          {options.length > 0 && <small>{options.join(' · ')}</small>}
                        </div>
                      )
                    })}
                  </article>
                )
              })}
          </details>
        )
      })}
    </section>
  )
}
