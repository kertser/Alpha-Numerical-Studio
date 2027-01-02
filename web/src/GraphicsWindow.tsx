import { useEffect, useImperativeHandle, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { createPortal } from 'react-dom'

type Props = {
  command: RefObject<{ open: () => void } | null>
  title: string
  available: boolean
  children: ReactNode
  showInline: () => void
}

function moveGraphics(container: HTMLElement, parent: HTMLElement) {
  if (container.parentElement === parent) return
  parent.append(container)
  for (const canvas of container.querySelectorAll('canvas')) canvas.dispatchEvent(new Event('studio-graphics-window'))
}

export function GraphicsWindow({ command, title, available, children, showInline }: Props) {
  const inline = useRef<HTMLDivElement>(null)
  const [container] = useState(() => {
    const element = document.createElement('div')
    element.className = 'graphics-window-content'
    return element
  })
  const detached = useRef<{ view: Window; stop: () => void } | null>(null)
  const [external, setExternal] = useState(false)
  const [problem, setProblem] = useState('')

  useLayoutEffect(() => {
    inline.current?.append(container)
    return () => {
      detached.current?.stop()
      detached.current?.view.close()
      detached.current = null
      container.remove()
    }
  }, [container])

  function returnGraphics(close: boolean, show = true) {
    const current = detached.current
    if (!current) return
    current.stop()
    detached.current = null
    if (inline.current) moveGraphics(container, inline.current)
    if (close && !current.view.closed) current.view.close()
    setExternal(false)
    if (show) showInline()
  }

  useEffect(() => {
    if (!available && detached.current) returnGraphics(true, false)
    else if (external && detached.current) detached.current.view.document.title = title
  }, [available, external, title])

  useImperativeHandle(command, () => ({
    open() {
      if (!available) return
      if (detached.current && !detached.current.view.closed) {
        detached.current.view.focus()
        return
      }
      const url = new URL('/graphics.html', location.origin).href
      const view = window.open(url, '_blank', 'popup,width=1000,height=750')
      if (!view) {
        setProblem('The browser blocked the graphics window. Graphics are available here.')
        showInline()
        return
      }
      setProblem('')
      const onClose = () => returnGraphics(false)
      const onParentClose = () => {
        detached.current?.stop()
        detached.current = null
        view.close()
      }
      const deadline = performance.now() + 8000
      let copied = false
      let attached = false
      const timer = window.setInterval(() => {
        if (view.closed) return returnGraphics(false, false)
        if (performance.now() > deadline) {
          setProblem('Unable to load the graphics window. Graphics are available here.')
          return returnGraphics(true)
        }
        let target: Document
        try {
          if (view.location.href !== url) return
          target = view.document
        } catch {
          return returnGraphics(false, false)
        }
        const page = target.querySelector<HTMLElement>('.detached-graphics')
        const back = page?.querySelector<HTMLButtonElement>('button')
        if (!page || !back) return
        if (!copied) {
          copied = true
          for (const style of document.querySelectorAll<HTMLLinkElement>('link[rel="stylesheet"]')) {
            const copy = target.importNode(style, true)
            copy.href = style.href
            target.head.append(copy)
          }
        }
        if ([...target.querySelectorAll<HTMLLinkElement>('link[rel="stylesheet"]')].some(link => !link.sheet)) return
        window.clearInterval(timer)
        target.title = title
        back.disabled = false
        back.onclick = () => returnGraphics(true)
        moveGraphics(container, page)
        view.addEventListener('pagehide', onClose)
        attached = true
        setExternal(true)
        back.focus()
      }, 50)
      window.addEventListener('pagehide', onParentClose)
      detached.current = { view, stop: () => {
        window.clearInterval(timer)
        if (attached) view.removeEventListener('pagehide', onClose)
        window.removeEventListener('pagehide', onParentClose)
      } }
      view.focus()
    },
  }))

  return <>
    {problem && !external && <p className="graphics-window-message" role="status">{problem}</p>}
    <div className="graphics-window-content" ref={inline} hidden={external} />
    {external && <div className="cadStart">
      <p>Graphics are open in a separate window.</p>
      <div className="engineering-actions">
        <button type="button" onClick={() => detached.current?.view.focus()}>Focus graphics window</button>
        <button type="button" onClick={() => returnGraphics(true)}>Return graphics</button>
      </div>
    </div>}
    {createPortal(children, container)}
  </>
}
