import { EngineeringField } from './EngineeringForm'
import { useState } from 'react'
import type { Change, GuidedModel } from '../../experiments/p2/contracts'
import type { Info } from './Science'

type Study = NonNullable<GuidedModel['study']>

export type GuidedDimension = {
  dimension: GuidedModel['dimension']
  title: string
  options: {
    interfaces: NonNullable<GuidedModel['interfaces']>
    studies: Study[]
    coupling?: string | null
  }[]
}

const studyNames: Record<Study, string> = {
  stationary: 'Stationary',
  time: 'Time dependent',
  freq: 'Frequency domain',
  eigen: 'Eigenfrequency',
  raytrace: 'Ray tracing',
}

export function ModelWizard({
  catalogue,
  physics,
  geometry,
  component,
  disabled,
  apply,
}: {
  catalogue: GuidedDimension[]
  physics: Info['physics']
  geometry?: string
  component: boolean
  disabled: boolean
  apply: (change: Change) => Promise<void>
}) {
  const [dimension, setDimension] = useState(catalogue[0]?.dimension ?? '3D')
  const [selection, choose] = useState('ht')
  const [study, setStudy] = useState<Study | '' | undefined>()
  const current = catalogue.find((choice) => choice.dimension === dimension) ?? catalogue[0]
  if (!current) return <p>Guided setup requires a component without existing physics or studies.</p>
  const key = (entry: GuidedDimension['options'][number]) => entry.interfaces.join('+')
  const choice = current.options.find((entry) => key(entry) === selection) ?? current.options[0]
  const compatibleStudy =
    study === '' ? '' : study && choice.studies.includes(study) ? study : (choice.studies[0] ?? '')
  const name = (kind: string) => physics.find((entry) => entry.kind === kind)?.title ?? kind
  const choices = new Map<string, GuidedDimension['options']>()
  for (const option of current.options) {
    if (!option.interfaces.length) continue
    const group =
      option.interfaces.length > 1
        ? 'Coupled interfaces'
        : (physics.find((entry) => entry.kind === option.interfaces[0])?.category ?? 'Physics')
    choices.set(group, [...(choices.get(group) ?? []), option])
  }
  return (
    <form
      className="engineering-form modelWizard"
      onSubmit={(event) => {
        event.preventDefault()
        void apply({
          op: 'guided-model',
          dimension: current.dimension,
          interfaces: choice.interfaces,
          study: compatibleStudy || null,
          build: geometry,
        })
      }}
    >
      <fieldset disabled={disabled}>
        <EngineeringField label="Space dimension">
          <select
            value={current.dimension}
            disabled={component}
            onChange={(event) => setDimension(event.target.value as GuidedModel['dimension'])}
          >
            {catalogue.map((entry) => (
              <option key={entry.dimension} value={entry.dimension}>
                {entry.title}
              </option>
            ))}
          </select>
        </EngineeringField>
        {current.dimension === '2Daxi' && <p>Draw the meridional section with radius X ≥ 0.</p>}
        <EngineeringField label="Physics">
          <select
            aria-label="Physics route"
            value={key(choice)}
            onChange={(event) => choose(event.target.value)}
          >
            <option value="">Choose physics later</option>
            {[...choices].map(([group, options]) => (
              <optgroup key={group} label={group}>
                {options.map((entry) => (
                  <option key={key(entry)} value={key(entry)}>
                    {entry.coupling ? name(entry.coupling) : entry.interfaces.map(name).join(' + ')}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </EngineeringField>
        {key(choice) !== selection && <p>The previous physics choice is unavailable in {current.title}.</p>}
        {choice.studies.length > 0 && (
          <EngineeringField label="Study type">
            <select
              value={compatibleStudy}
              onChange={(event) => setStudy(event.target.value as Study | '')}
            >
              <option value="">Choose study later</option>
              {choice.studies.map((kind) => (
                <option key={kind} value={kind}>
                  {studyNames[kind]}
                </option>
              ))}
            </select>
          </EngineeringField>
        )}
        <div className="engineering-actions">
          <button className="primary" type="submit" disabled={component && !choice.interfaces.length}>
            Create model settings
          </button>
          {!component && (
            <button type="button" onClick={() => apply({ op: 'component', dimension: current.dimension })}>
              Add {current.title} component
            </button>
          )}
        </div>
      </fieldset>
    </form>
  )
}
