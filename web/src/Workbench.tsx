import { Search } from 'lucide-react'
import { MainMenus } from './CadCommands'
import type { ComponentProps, ReactNode } from 'react'
import './workbench.css'

export function Brand() {
  return (
    <div className="brand">
      <img width="35" height="35" src="/identity/studio.png" alt="Alpha-Numerical Studio" />
      <span>
        Alpha-Numerical <b>Studio</b>
      </span>
    </div>
  )
}

export function CommandGroup({ name, children, contextual = false }: {
  name: string
  children: ReactNode
  contextual?: boolean
}) {
  return (
    <div className={contextual ? 'command-group contextual-commands' : 'command-group'} role="group" aria-label={name}>
      {children}
    </div>
  )
}

export function Workbench({
  find,
  workspace,
  tools,
  statusBar,
  state,
  children,
  ...menus
}: ComponentProps<typeof MainMenus> & {
  find: () => void
  workspace?: ReactNode
  tools: ReactNode
  statusBar: ReactNode
  state?: string
  children: ReactNode
}) {
  return (
    <div className="studio cad">
      <header className="top workbench-header">
        <Brand />
        <MainMenus {...menus} />
        <button className="discover" aria-label="Commands" title="Find commands (Ctrl K)" onClick={find}>
          <Search aria-hidden="true" />
          <span>Commands</span> <kbd>Ctrl K</kbd>
        </button>
      </header>
      <div className="menu workbench-commands" role="group" aria-label="Project commands">
        {tools}
        {workspace}
      </div>
      {children}
      <footer aria-live="polite" className={`status-bar${state ? ' ' + state : ''}`}>
        {statusBar}
      </footer>
    </div>
  )
}
