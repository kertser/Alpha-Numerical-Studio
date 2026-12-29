import { Search } from 'lucide-react'
import { MainMenus } from './CadCommands'
import type { ComponentProps, ReactNode } from 'react'

export function Brand() {
  return (
    <div className="brand">
      <img width="35" height="35" src="/identity/studio.svg" alt="Alpha-Numerical Studio" />
      <span>
        Alpha-Numerical <b>Studio</b>
      </span>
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
      <div className="top">
        <Brand />
        <MainMenus {...menus} />
        <button className="discover" onClick={find}>
          <Search />
          Commands <kbd>Ctrl K</kbd>
        </button>
      </div>
      <div className="menu">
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
