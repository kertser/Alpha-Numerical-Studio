import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, Repeat2, Download, Square } from 'lucide-react'
import type { playback, SavedFrame } from './seriesPlayback'
import { fieldTitle, plotQuantity, type FieldSource, type FrameRequest, type Layer, type Style } from './scene'
import { animatedPng, animationPlan, labelledFrame, type AnimationSettings } from './animationPng'
import { chartScale } from './fieldCatalogue'
import { EngineeringDialog, EngineeringField } from './EngineeringForm'
import { download } from './api'

type Props = {
  frames: SavedFrame[]
  series: NonNullable<ReturnType<typeof playback>>
  active: FieldSource
  layer: Layer
  style: Style
  capture: (request?: FrameRequest) => void
  loaded: boolean
  fixed: boolean
  limits: (range: [number, number] | undefined) => void
  change: (source: FieldSource) => void
  options?: AnimationSettings
  remember: (settings: AnimationSettings) => void
}

export function FramePlayer({
  frames,
  series,
  active,
  loaded,
  fixed,
  limits,
  change,
  capture,
  layer,
  style,
  options,
  remember,
}: Props) {
  const [playing, play] = useState(false)
  const [repeat, loop] = useState(false)
  const [delay, pace] = useState(500)
  const index = active.quantity.frame
  const last = frames.length - 1
  useEffect(() => {
    if (!playing || !loaded) return
    if (index === last && !repeat) {
      play(false)
      return
    }
    const timer = setTimeout(() => change(frames[index === last ? 0 : index + 1].source), delay)
    return () => clearTimeout(timer)
  }, [series, index, last, frames, loaded, playing, repeat, delay, change])
  useEffect(() => {
    const pause = () => {
      if (document.hidden) play(false)
    }
    document.addEventListener('visibilitychange', pause)
    return () => document.removeEventListener('visibilitychange', pause)
  }, [])
  const [batch, record] = useState<{
    images: Uint8Array[]
    returnTo: number
    signature: string
    camera?: string
    size: number
    plan: ReturnType<typeof animationPlan>
    options: AnimationSettings
  }>()
  const [draft, configure] = useState<AnimationSettings>()
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!draft || !dialog.current || dialog.current.open) return
    dialog.current.showModal()
  }, [!!draft])
  const [failure, fail] = useState('')
  const bounds = Array.isArray(style.limits) ? style.limits : series.limits
  const signature = JSON.stringify([
    active.run,
    plotQuantity(active),
    layer.cut,
    layer.deformation,
    style.visible,
    style.edges,
    style.mode,
    style.axes,
    style.palette,
    style.centerK,
    style.divisions,
    style.contourLevels,
    style.flow,
    bounds,
  ])
  useEffect(() => {
    if (!batch) return
    if (batch.plan.frames[batch.images.length] !== index || signature !== batch.signature) {
      record(undefined)
      fail('The view changed. Start the export again.')
      return
    }
    let live = true
    function stop(message: string) {
      fail(message)
      record(undefined)
      change(frames[batch!.returnTo].source)
    }
    const timer = setTimeout(
      () => stop('Frame unavailable. Check the graphics view before retrying.'),
      60000,
    )
    if (loaded) {
      capture({
        index,
        id: crypto.randomUUID(),
        accept: async (frame) => {
          if (!live) return
          try {
            const scalar = frame.scalar
            const camera = JSON.stringify(
              [
                frame.camera,
                frame.pixels,
                scalar?.palette,
                scalar?.center,
                fixed && scalar?.minimum,
                fixed && scalar?.maximum,
                fixed,
              ],
              (_, v) => (typeof v === 'number' ? Number(v.toPrecision(9)) : v),
            )
            if ((batch.camera && batch.camera !== camera) || frame.highlights || frame.pathPoints)
              throw Error('Keep the same camera and clear highlights and trajectories before exporting.')
            const peak = bounds ? Math.max(...bounds.map(Math.abs)) : 0
            const scale = chartScale(active.quantity.unit, peak, active.evaluation?.field)
            const image = await labelledFrame(
              frame,
              fieldTitle(active),
              scale,
              series.labels[index],
            )
            if (!live) return
            const size = batch.size + image.length
            if (size > 96 * 1024 * 1024)
              throw Error('Export exceeds 96 MiB. Reduce the view size and try again.')
            const images = [...batch.images, image]
            if (images.length === batch.plan.frames.length) {
              const source = JSON.stringify({
                run: active.run,
                revision: active.revision,
                artifact: active.artifact,
                frames: batch.plan.frames.map(i => ({ field: frames[i].source.field_hash, quantity: frames[i].source.quantity })),
                frame_dwell_ms: batch.plan.delays,
                timing: batch.options.timing,
                palette: scalar?.palette,
                center: scalar?.center,
                limits: fixed && [scalar?.minimum, scalar?.maximum],
                legend: {unit: scale[0], scale_from_si: scale[1]},
                camera: frame.camera,
                cut: layer.cut,
                contour_levels: style.contourLevels,
                contour_divisions: style.divisions,
                deformation: layer.deformation,
              })
              download(
                animatedPng(images, batch.plan.delays, batch.options.repeat, source),
                'studio-r' + active.revision + '-' + active.run + '.png',
              )
              record(undefined)
              change(frames[batch.returnTo].source)
            } else {
              record({ ...batch, images, camera, size })
              change(frames[batch.plan.frames[images.length]].source)
            }
          } catch (error) {
            if (live) stop(error instanceof Error ? error.message : 'Animation export failed.')
          }
        },
      })
    }
    return () => {
      live = false
      clearTimeout(timer)
      capture(undefined)
    }
  }, [batch, index, loaded, fixed, signature, series, frames, active, change, capture])
  const simulationTime = active.quantity.study === 'time'
  function closeExport() {
    dialog.current?.close()
    configure(undefined)
    fail('')
  }
  function beginExport(settings: AnimationSettings) {
    try {
      const plan = animationPlan(settings, frames.map(({ source }) =>
        source.quantity.study === 'time' ? source.quantity.time_s : undefined))
      if (!fixed && series.limits) limits(series.limits)
      remember(settings)
      closeExport()
      record({ returnTo: index, signature, size: 0, images: [], plan, options: settings })
      change(frames[plan.frames[0]].source)
    } catch (error) {
      fail(error instanceof Error ? error.message : 'Check the animation range and timing.')
    }
  }
  function seek(i: number) {
    play(false)
    change(frames[i].source)
  }
  const action = playing ? 'Pause' : index === last ? 'Replay saved frames' : 'Play saved frames'
  return (
    <>
      <div className="frame-player" role="group" aria-label="Saved frames">
        <fieldset disabled={!!batch}>
          <button
            aria-label="Previous frame"
            title="Previous frame"
            disabled={!index}
            onClick={() => seek(index - 1)}
          >
            <ChevronLeft />
          </button>
          <button
            aria-label={action}
            title={action}
            className="primary"
            disabled={!loaded && !playing}
            onClick={() => {
              if (!playing && !fixed && series.limits) limits(series.limits)
              if (!playing && index === last) change(frames[0].source)
              play(!playing)
            }}
          >
            {playing ? <Pause /> : <Play />}
          </button>
          <button
            aria-label="Next frame"
            title="Next frame"
            disabled={index === last}
            onClick={() => seek(index + 1)}
          >
            <ChevronRight />
          </button>
          <input
            type="range"
            min={0}
            max={last}
            value={index}
            aria-label="Saved frame"
            aria-valuetext={series.labels[index]}
            onChange={(e) => seek(e.target.valueAsNumber)}
          />
          <output>
            {!loaded && '→ '}
            {series.labels[index]} · {index + 1}/{frames.length}
          </output>
          <button
            aria-label="Loop playback"
            title="Loop playback"
            aria-pressed={repeat}
            onClick={() => loop(!repeat)}
          >
            <Repeat2 />
          </button>
          <select
            aria-label="Hold each saved frame"
            title="Minimum display time per saved frame"
            value={delay}
            onChange={(e) => pace(Number(e.target.value))}
          >
            {[250, 500, 1000, 2000].map((ms) => (
              <option key={ms} value={ms}>
                {ms / 1000} s/frame
              </option>
            ))}
          </select>
          {series.limits && (
            <button
              title="Use a common range from the saved extrema or component bounds"
              onClick={() => limits(series.limits)}
            >
              Series range
            </button>
          )}
        </fieldset>
        <small>{fixed ? 'Fixed scale' : 'Scale per frame'}</small>
        <button
          title={batch ? 'Cancel export' : 'Choose frames and export an animated PNG'}
          aria-label={batch ? 'Cancel export' : 'Export animation'}
          disabled={!batch && (!loaded || !style.visible || layer.deformation?.scale === 'auto')}
          onClick={() => {
            play(false)
            fail('')
            if (batch) {
              record(undefined)
              change(frames[batch.returnTo].source)
            } else {
              configure(options && options.last <= last && (simulationTime || options.timing === 'uniform')
                ? options : { first: 0, last, stride: 1, timing: 'uniform', dwellMs: delay, repeat })
            }
          }}
        >
          {batch ? <Square /> : <Download />}
        </button>
        {batch && <output role="status">Exporting frame {batch.images.length+1} of {batch.plan.frames.length}</output>}
      </div>
      {draft && <EngineeringDialog ref={dialog} className="engineeringDialog" aria-label="Export animation"
        onCancel={event => { event.preventDefault(); closeExport() }}>
        <header><h2>Export animation</h2><button type="button" onClick={closeExport}>Cancel</button></header>
        <form className="review-content engineering-form" onSubmit={event => { event.preventDefault(); beginExport(draft) }}>
          <EngineeringField label="First frame" stacked>
            <select value={draft.first} onChange={event => configure({ ...draft, first: Number(event.target.value) })}>
              {series.labels.map((label, i) => <option key={i} value={i} disabled={i >= draft.last}>{label}</option>)}
            </select>
          </EngineeringField>
          <EngineeringField label="Last frame" stacked>
            <select value={draft.last} onChange={event => configure({ ...draft, last: Number(event.target.value) })}>
              {series.labels.map((label, i) => <option key={i} value={i} disabled={i <= draft.first}>{label}</option>)}
            </select>
          </EngineeringField>
          <EngineeringField label="Frame stride" hint="Includes the first and last frames." stacked>
            <input type="number" required min={1} max={last} step={1}
              value={Number.isFinite(draft.stride) ? draft.stride : ''}
              onChange={event => configure({ ...draft, stride: event.target.valueAsNumber })} />
          </EngineeringField>
          {simulationTime && <EngineeringField label="Timing" stacked>
            <select value={draft.timing} onChange={event => configure({ ...draft, timing: event.target.value as AnimationSettings['timing'] })}>
              <option value="uniform">Same hold for each frame</option>
              <option value="simulation">Proportional to simulation time</option>
            </select>
          </EngineeringField>}
          <EngineeringField label={draft.timing === 'simulation' ? 'Mean frame hold' : 'Frame hold'} stacked>
            <select value={draft.dwellMs} onChange={event => configure({ ...draft, dwellMs: Number(event.target.value) })}>
              {[250, 500, 1000, 2000].map(ms => <option key={ms} value={ms}>{ms/1000} s</option>)}
            </select>
          </EngineeringField>
          <label><input type="checkbox" checked={draft.repeat}
            onChange={event => configure({ ...draft, repeat: event.target.checked })} /> Loop animation</label>
          {failure && <p role="alert">{failure}</p>}
          <div className="engineering-actions"><button type="submit" className="primary">Export APNG</button></div>
        </form>
      </EngineeringDialog>}
      {!draft && failure && <p role="alert">{failure}</p>}
    </>
  )
}
