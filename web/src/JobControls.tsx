import { useState } from 'react'
import { ReviewDialog } from './Engineering'
import { explain, type Client } from './api'

export type Supervision = {
  state: string
  stop_at: number | null
  force_at: number | null
  owned: boolean
  can_force: boolean
  problem: string | null
  grace_s: number
}

const labels: Record<string, string> = {
  cancelled: 'Stopped',
  'stop-timed-out': 'Stop timed out',
  'termination-failed': 'Termination failed',
  unknown: 'Ownership unconfirmed',
}

export function jobStatus(status: string) {
  return labels[status] || status[0].toUpperCase() + status.slice(1).replaceAll('-', ' ')
}

export function JobControls({
  client,
  project,
  run,
  attempt,
  stage,
  supervision,
  disabled,
}: {
  client: Client
  project: string
  run: string
  attempt: string
  stage: string
  supervision?: Supervision
  disabled?: boolean
}) {
  const [confirm, review] = useState(false)
  const [sent, sending] = useState(false)
  const [problem, issue] = useState('')
  if (!supervision) return null
  return (
    <div className="jobControls">
      {(supervision.stop_at !== null || supervision.problem) && (
        <p role="status">
          {supervision.stop_at !== null &&
            `Stop requested at ${new Date(1000 * supervision.stop_at).toLocaleTimeString()}. `}
          {supervision.problem ||
            (supervision.state === 'stop-timed-out' &&
              (supervision.owned
                ? 'You can force terminate this job.'
                : 'Reconnect to verify the job on its workstation.'))}
        </p>
      )}
      {supervision.can_force && (
        <button className="stop" disabled={disabled || sent} onClick={() => review(true)}>
          Force terminate…
        </button>
      )}
      {problem && <p role="alert">{problem}</p>}
      {confirm && (
        <ReviewDialog
          title="Force terminate job?"
          cancel={() => review(false)}
          actions={
            <>
              <button onClick={() => review(false)}>Cancel</button>
              <button
                className="stop"
                disabled={disabled || sent || !supervision.can_force}
                onClick={async () => {
                  if (sent) return
                  review(false)
                  issue('')
                  sending(true)
                  try {
                    await client.query({ op: 'force-job', run, attempt, key: crypto.randomUUID() })
                  } catch (error) {
                    issue(explain(error))
                    sending(false)
                  }
                }}
              >
                Force terminate
              </button>
            </>
          }
        >
          <p>
            {project} · {stage}
          </p>
          <p>
            Job <code>{run}</code>
          </p>
          <p>
            Only this job and its owned processes will be stopped. Incomplete output stays out of Results.
          </p>
        </ReviewDialog>
      )}
    </div>
  )
}
