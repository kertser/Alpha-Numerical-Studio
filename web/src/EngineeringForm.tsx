import { cloneElement, useId, type ComponentProps, type ReactElement, type ReactNode } from 'react'
import './engineering-form.css'

export function EngineeringDialog({ className = '', ...props }: ComponentProps<'dialog'>) {
  return <dialog className={`engineering-dialog ${className}`} {...props} />
}

export function PropertyEditor({ className = '', ...props }: ComponentProps<'div'>) {
  return <div className={`cadForm property-editor ${className}`} {...props} />
}

export function PropertyHeader({
  title,
  context,
  children,
}: {
  title: ReactNode
  context?: ReactNode
  children?: ReactNode
}) {
  return (
    <header className="property-header">
      <h2>{title}</h2>
      {context && <small>{context}</small>}
      {children}
    </header>
  )
}

export function EngineeringField({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}) {
  const fieldId = useId()
  const id = children.props.id || fieldId
  const hintId = hint ? fieldId + '-hint' : undefined
  return (
    <div className="engineering-field">
      <label className="engineering-label" htmlFor={id}>
        {label}
      </label>
      <span className="engineering-control">
        {cloneElement(children, {
          id,
          'aria-describedby':
            [children.props['aria-describedby'], hintId].filter(Boolean).join(' ') || undefined,
        })}
        {hint && <small id={hintId}>{hint}</small>}
      </span>
    </div>
  )
}

export function PropertyFacts({ rows }: { rows: [string, string][] }) {
  return (
    <dl className="property-facts">
      {rows.map(
        ([name, value]) =>
          value && (
            <div key={name}>
              <dt>{name}</dt>
              <dd>{value}</dd>
            </div>
          ),
      )}
    </dl>
  )
}
