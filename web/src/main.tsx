import { CadStudio, type CadSnapshot } from './CadStudio'
import { createRoot } from 'react-dom/client'
import { useState } from 'react'
import { connect, explain, type Client, type Snapshot } from './api'
import { Studio } from './Studio'
import './studio.css'

function App() {
  const [auth, set] = useState<{ client: Client; snap: Snapshot }>(),
    [error, fail] = useState(''),
    [busy, wait] = useState(false)
  if (auth?.snap.capability === 'cad-v1')
    return <CadStudio client={auth.client} initial={auth.snap as unknown as CadSnapshot} />
  if (auth) return <Studio {...auth} />
  return (
    <div className="pair">
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          wait(true)
          fail('')
          const input = e.currentTarget.elements.namedItem('pair') as HTMLInputElement
          try {
            const client = await connect(input.value)
            input.value = ''
            const snap = await client.query<Snapshot>({ op: 'snapshot' })
            set({ client, snap })
          } catch (e) {
            fail(explain(e) + ' · Reload to request a fresh pairing code.')
          } finally {
            wait(false)
          }
        }}
      >
        <img
          className="productLogo"
          src="/identity/alpha-numerical-studio.jpeg"
          alt="Alpha-Numerical Studio"
        />
        <h2>Connect to Studio</h2>
        <label>
          One-time launch code
          <input name="pair" type="password" required autoComplete="off" />
        </label>
        <button className="primary" disabled={busy}>
          {busy ? 'Opening…' : 'Open workbench'}
        </button>
        <p role="alert">{error}</p>
      </form>
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
