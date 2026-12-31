import { flushSync } from 'react-dom'
import { createRoot } from 'react-dom/client'
import type { Client } from './api'
import { exportPlotFigure } from './figureExport'
import { fieldTitle, type FrameRequest, type Manifest } from './scene'
import { initialStyle, Viewport } from './Viewport'
import type { ResultView } from './resultView'
import './report-plot-figure.css'

const ignore = () => {}

export async function captureReportPlot(client: Client, view: ResultView, signal: AbortSignal): Promise<Blob> {
  signal.throwIfAborted()
  const { layer } = view
  const field = layer.source?.quantity
  if (!field) throw Error('The saved field is unavailable.')
  const mount = document.createElement('div')
  mount.className = 'report-plot-figure'
  mount.inert = true
  document.body.append(mount)
  const root = createRoot(mount)
  let manifest: Manifest | undefined
  let accept!: (png: Blob) => void
  let fail!: (error: unknown) => void
  const pending = new Promise<Blob>((resolve, reject) => { accept = resolve; fail = reject })
  const abort = () => fail(signal.reason)
  signal.addEventListener('abort', abort, { once: true })
  const timer = setTimeout(() => fail(Error('The archived viewport could not render.')), 30000)
  const style = { ...initialStyle, mode: 'Temperature' as const, ...view.style, nodeLocation: view.annotation }
  try {
    const request: FrameRequest = {
      id: 'report-' + crypto.randomUUID(),
      index: field.frame,
      accept(frame) {
        if (!frame.png || !manifest) {
          fail(Error('The archived frame did not produce an image.'))
          return
        }
        void exportPlotFigure(frame.png, manifest, frame, {
          title: fieldTitle(layer.source),
          fixedLimits: Array.isArray(style.limits),
          axes: style.axes,
          volumeCrop: style.volumeStyle?.crop,
          annotation: view.annotation,
        }).then(accept, fail)
      },
    }
    flushSync(() => root.render(
      <Viewport client={client} layer={layer} current={layer.revision} selected={[]} epoch={{ current: 0 }}
        onScene={value => { manifest = value }} onRenderFailure={message => fail(Error(message))}
        requestFrame={request} style={style} setStyle={ignore} camera={{ current: view.camera }} setCamera={ignore}
        onPick={ignore} inspectOwner={ignore} describeOwner={id => id} geometry={ignore} />,
    ))
    return await pending
  } finally {
    clearTimeout(timer)
    signal.removeEventListener('abort', abort)
    root.unmount()
    mount.remove()
  }
}
