import { EngineeringDialog } from './EngineeringForm'
import { useRef, useState, useEffect, useId } from 'react'
import { AlertTriangle, LoaderCircle, Trash2, X } from 'lucide-react'
import type { CadNode, CadSnapshot } from '../../experiments/p2/contracts'

export type Activity = {
  operation: string
  stage: string
  started: number
  progress?: number
  pending?: boolean
}
export function ActivityStrip({ task, detail }: { task: Activity; detail: () => void }) {
  const [now, tick] = useState(performance.now())
  useEffect(() => {
    const id = setInterval(() => tick(performance.now()), 500)
    return () => clearInterval(id)
  }, [])
  return (
    <button className="taskStrip" type="button" title="Open engineering diagnostics" onClick={detail}>
      <LoaderCircle />
      <b>{task.operation}</b>
      <span role="status">{task.pending ? 'Cancellation requested · waiting for worker' : task.stage}</span>
      <progress aria-label={task.operation} max={100} value={task.progress} />
      <time>{Math.max(0, Math.floor((now - task.started) / 1000))} s</time>
    </button>
  )
}

export function DeleteFeature({
  nodes,
  snapshot,
  cancel,
  remove,
}: {
  nodes: CadNode[]
  snapshot: CadSnapshot
  cancel: () => void
  remove: () => void
}) {
  const node = nodes[0]
  const selected = new Set(nodes.map((n) => n.node))
  const subtree = new Set(selected)
  for (const child of snapshot.nodes) if (child.parent && subtree.has(child.parent)) subtree.add(child.node)
  const consumers = snapshot.nodes.filter(
    (n) => !subtree.has(n.node) && n.uses.some((id) => subtree.has(id)),
  )
  const sets = Object.entries(snapshot.selections).filter(([, s]) =>
    s.entities.some((e) => e.owners.some((id) => subtree.has(id))),
  )
  if (nodes.length > 1) {
    const missing = snapshot.nodes.filter((n) => subtree.has(n.node) && !selected.has(n.node))
    const protectedNodes = nodes.filter((n) => !n.editable)
    const blocked = consumers.length || missing.length || protectedNodes.length
    const list = (items: CadNode[]) => (
      <ul>
        {items.map((n) => (
          <li key={n.node}>
            {n.label} · {n.tag}
          </li>
        ))}
      </ul>
    )
    return (
      <ReviewDialog
        title={blocked ? 'Selection is in use' : 'Delete selected features?'}
        cancel={cancel}
        actions={
          <>
            <button onClick={cancel}>Cancel</button>
            {!blocked && (
              <button className="danger" onClick={remove}>
                <Trash2 />
                Delete {nodes.length} features
              </button>
            )}
          </>
        }
      >
        <p>
          {nodes.length} definitions in r{snapshot.revision} · one undoable revision
        </p>
        {list(nodes)}
        {!!consumers.length && (
          <>
            <b>Dependent operations or bound supports</b>
            {list(consumers)}
          </>
        )}
        {!!missing.length && (
          <>
            <b>Select nested definitions explicitly</b>
            {list(missing)}
          </>
        )}
        {!!protectedNodes.length && (
          <>
            <b>Protected definitions</b>
            {list(protectedNodes)}
          </>
        )}
        {!!sets.length && (
          <p>Review named references after rebuilding · {sets.map(([name]) => name).join(', ')}</p>
        )}
        <p>Rebuild to refresh bodies and domains. Original import assets remain in project history.</p>
      </ReviewDialog>
    )
  }
  if (node.kind === 'component') {
    const features = snapshot.nodes.filter((n) => subtree.has(n.node) && n.editable)
    const named = Object.keys(snapshot.selections).filter(
      (k) => snapshot.selections[k].source.component === node.node,
    )
    const blocked = !!(features.length || named.length || consumers.length)
    return (
      <ReviewDialog
        title={blocked ? 'Component is in use' : 'Delete empty component?'}
        cancel={cancel}
        actions={
          <>
            <button onClick={cancel}>Cancel</button>
            {!blocked && (
              <button className="danger" onClick={remove}>
                <Trash2 />
                Delete component
              </button>
            )}
          </>
        }
      >
        <p>
          <b>{node.label}</b> · {node.tag} · r{snapshot.revision}
        </p>
        {blocked ? (
          <>
            <p>
              Review these references and remove or transfer the features first. Suppressed features are
              still definitions.
            </p>
            <ul>
              {[...features, ...consumers].map((n) => (
                <li key={n.node}>
                  {n.label} · {n.tag}
                </li>
              ))}
              {named.map((name) => (
                <li key={name}>Selection · {name}</li>
              ))}
            </ul>
          </>
        ) : (
          <p>
            Remove this component and its empty geometry, finalization and default containers. Undo restores
            their identities.
          </p>
        )}
      </ReviewDialog>
    )
  }
  return (
    <ReviewDialog
      title={consumers.length ? 'Feature is in use' : 'Delete feature?'}
      cancel={cancel}
      actions={
        <>
          <button onClick={cancel}>Cancel</button>
          {!consumers.length && (
            <button className="danger" onClick={remove}>
              <Trash2 />
              Delete feature
            </button>
          )}
        </>
      }
    >
      <p>
        <b>{node.label}</b> · {node.tag} · r{snapshot.revision}
      </p>
      {consumers.length ? (
        <p>Change the inputs or remove these dependent operations first.</p>
      ) : (
        <p>
          Remove this definition{subtree.size > 1 ? ' and ' + (subtree.size - 1) + ' nested features' : ''}{' '}
          from the history and rebuild its outputs. Undo restores the saved definition.
        </p>
      )}
      {consumers.length > 0 && (
        <ul>
          {consumers.map((n) => (
            <li key={n.node}>
              {n.label} · {n.tag}
            </li>
          ))}
        </ul>
      )}
      {node.kind === 'geom.import' && (
        <p>
          This removes the entire import feature, including all its bodies. The original file stays in
          project storage. Use body visibility to hide just one.
        </p>
      )}
      {sets.length > 0 && (
        <p>
          Named references may become unresolved after rebuild. Review {sets.map(([k]) => k).join(', ')}.
          The original assignments stay in history.
        </p>
      )}
      <p className="hint">
        To change the view only, use Hide. To cut a body, use a geometry operation such as Difference.
      </p>
    </ReviewDialog>
  )
}

export function ReviewDialog({
  title,
  cancel,
  actions,
  children,
}: {
  title: string
  cancel: () => void
  actions: React.ReactNode
  children: React.ReactNode
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const heading = useId()
  useEffect(() => {
    const d = dialog.current!
    const previous = document.activeElement
    d.showModal()
    d.querySelector<HTMLButtonElement>('footer button:enabled')?.focus()
    return () => {
      d.close()
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus()
    }
  }, [])
  return (
    <EngineeringDialog
      className="engineeringDialog"
      aria-labelledby={heading}
      ref={dialog}
      onCancel={(e) => {
        e.preventDefault()
        cancel()
      }}
    >
      <header>
        <AlertTriangle aria-hidden="true" />
        <h2 id={heading}>{title}</h2>
        <button aria-label="Close confirmation" onClick={cancel}>
          <X />
        </button>
      </header>
      <div className="review-content">{children}</div>
      <footer className="engineering-actions">{actions}</footer>
    </EngineeringDialog>
  )
}
