import { CadStudio, type CadSnapshot } from './CadStudio'
import { createRoot } from 'react-dom/client'
import { useEffect, useState } from 'react'
import { connect, type Client, type Snapshot } from './api'
import { Studio } from './Studio'
import './studio-tokens.css'
import './studio.css'

// Cancel browser chrome independently of pointer gestures. Preserve native editing and text copy.
document.addEventListener(
  'contextmenu',
  (e) => {
    const target = e.target
    if (
      target instanceof Element &&
      !target.closest('input, textarea, [contenteditable=true]') &&
      !(window.getSelection()?.toString() && target.closest('pre, p, code'))
    )
      e.preventDefault()
  },
  true,
)

function App() {
  const [auth, set] = useState<{ client: Client; snap: Snapshot }>(),
    [stage, report] = useState('Waiting for the trusted Studio launcher…'),
    [error, fail] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    const timer = setTimeout(() => fail(true), 15000)
    window.addEventListener(
      'studio:launch',
      async (event) => {
        clearTimeout(timer)
        try {
          report('Establishing the authenticated session…')
          const client = await connect((event as CustomEvent<string>).detail)
          report('Loading the project and preparing the workbench…')
          const snap = await client.query<Snapshot>({ op: 'snapshot' })
          set({ client, snap })
        } catch {
          fail(true)
        }
      },
      { once: true, signal: controller.signal },
    )
    document.documentElement.dataset.launch = 'ready'
    return () => {
      controller.abort()
      clearTimeout(timer)
    }
  }, [])
  if (auth?.snap.capability === 'cad-v1')
    return <CadStudio client={auth.client} initial={auth.snap as unknown as CadSnapshot} />
  if (auth) return <Studio {...auth} />
  return (
    <div className="pair">
      <main className="launchSurface" role="status">
        <img src="/identity/studio.png" width="46" height="46" alt="" />
        <h2>Alpha-Numerical Studio</h2>
        {error ? (
          <>
            <p role="alert">
              Session unavailable. Reopen with the trusted Studio launcher or request a fresh session.
            </p>
            <button onClick={() => location.reload()}>Reconnect</button>
          </>
        ) : (
          <>
            <p>{stage}</p>
            <progress aria-label="Opening project" />
          </>
        )}
      </main>
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
