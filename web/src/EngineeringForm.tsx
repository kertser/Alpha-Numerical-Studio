import { cloneElement, useId, type ComponentProps, type ReactElement, type ReactNode } from 'react'
import './engineering-form.css'

export function EngineeringDialog({ className = '', onCancel, onClose, ...props }: ComponentProps<'dialog'>) {
  return <dialog className={`engineering-dialog ${className}`} {...props}
    onCancel={event => {
      event.stopPropagation()
      onCancel?.(event)
    }}
    onClose={event => {
      event.stopPropagation()
      onClose?.(event)
    }} />
}

export function PropertyEditor({ className = '', ...props }: ComponentProps<'div'>) {
  return <div className={`cadForm property-editor ${className}`} {...props} />
}

export function ToolOptions({ label, icon, children }: { label: string; icon?: ReactNode; children: ReactNode }) {
  const id = useId()
  return (
    <>
      <button type="button" popoverTarget={id} className="tool-options-trigger" aria-label={label} title={label}>
        {icon || label}
      </button>
      <section id={id} popover="auto" aria-label={label} className="tool-options">
        <header>
          <b>{label}</b>
          <button type="button" aria-label={'Close ' + label} popoverTarget={id} popoverTargetAction="hide">×</button>
        </header>
        {children}
      </section>
    </>
  )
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

export function PropertySection({
  id,
  title,
  children,
}: {
  id?: string
  title: string
  children: ReactNode
}) {
  const heading = useId()
  return (
    <section id={id} aria-labelledby={heading} className="property-group" tabIndex={id ? -1 : undefined}>
      <h3 id={heading}>{title}</h3>
      {children}
    </section>
  )
}

export function PropertyLinks({ label, links }: { label: string; links: [string, string][] }) {
  return (
    <nav className="property-links" aria-label={label}>
      {links.map(([id, name]) => (
        <a
          key={id}
          href={'#' + id}
          onClick={(event) => {
            if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
            const section = document.getElementById(id)
            if (!section) return
            event.preventDefault()
            section.focus({ preventScroll: true })
            section.scrollIntoView({ block: 'start' })
          }}
        >
          {name}
        </a>
      ))}
    </nav>
  )
}

export function EngineeringField({
  label,
  hint,
  title,
  addon,
  detail,
  stacked,
  children,
}: {
  label: string
  hint?: string
  title?: string
  addon?: ReactNode
  detail?: ReactNode
  stacked?: boolean
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}) {
  const fieldId = useId()
  const id = children.props.id || fieldId
  const hintId = hint ? fieldId + '-hint' : undefined
  const control = cloneElement(children, {
    id,
    'aria-describedby': [children.props['aria-describedby'], hintId].filter(Boolean).join(' ') || undefined,
  })
  return (
    <div className={`engineering-field${stacked ? ' engineering-field-stacked' : ''}`} title={title}>
      <label className="engineering-label" htmlFor={id}>
        {label}
      </label>
      <div className="engineering-control">
        {addon ? (
          <div className="engineering-input-group">
            {control}
            {addon}
          </div>
        ) : (
          control
        )}
        {hint && <small id={hintId}>{hint}</small>}
        {detail}
      </div>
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
