import type { ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { createRoot } from 'react-dom/client'
import type { AnalysisFigure } from './analysisReport'

export function readAnalysisFigures(region: HTMLElement | null): AnalysisFigure[] {
  return Array.from(region?.querySelectorAll('canvas') ?? []).flatMap(canvas => {
    if (!canvas.width || !canvas.height || !canvas.clientWidth || !canvas.clientHeight) return []
    const figure = canvas.closest('figure')
    const heading = figure?.querySelector('figcaption')?.cloneNode(true) as Element | undefined
    heading?.querySelectorAll('button, input, select').forEach(widget => widget.remove())
    const label = (heading?.textContent?.trim() || canvas.getAttribute('aria-label')?.split('. Click')[0] ||
      'Analysis figure').replace(/\s+/g, ' ')
    const legend = Array.from(figure?.querySelectorAll('.profile-legend li') ?? []).map(item => {
      const line = getComputedStyle(item, '::before')
      return { label: item.textContent?.trim() ?? '', colour: line.borderTopColor, pattern: line.borderTopStyle }
    }).filter(item => item.label)
    const png = canvas.toDataURL('image/png')
    return png.startsWith('data:image/png;base64,') ? [{ png, label, legend }] : []
  })
}

export async function captureAnalysisFigures(view: ReactNode, signal: AbortSignal): Promise<AnalysisFigure[]> {
  signal.throwIfAborted()
  const mount = document.createElement('div')
  mount.className = 'report-figure-capture analysis-report'
  mount.inert = true
  document.body.append(mount)
  const root = createRoot(mount)
  try {
    flushSync(() => root.render(view))
    // Drawing effects run at the capture width. Resize observers get a paint
    // opportunity on a visible page. The deadline also works in a background tab.
    await new Promise<void>(resolve => {
      const paint = requestAnimationFrame(() => { window.clearTimeout(timer); resolve() })
      const timer = window.setTimeout(() => { cancelAnimationFrame(paint); resolve() }, 120)
    })
    signal.throwIfAborted()
    return readAnalysisFigures(mount)
  } finally {
    root.unmount()
    mount.remove()
  }
}
