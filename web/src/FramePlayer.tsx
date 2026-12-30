import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, Repeat2, Download, Square } from 'lucide-react'
import { playback, selectedFrames, type SavedFrame } from './seriesPlayback'
import { fieldTitle, type FieldSource, type FrameRequest, type Layer, type Style } from './scene'
import { animatedPng, labelledFrame } from './animationPng'
import { download } from './api'

type Props = {
  frames: SavedFrame[]
  active: FieldSource
  layer: Layer
  style: Style
  capture: (request?: FrameRequest) => void
  loaded: boolean
  fixed: boolean
  limits: (range: [number, number] | undefined) => void
  change: (source: FieldSource) => void
}

export function FramePlayer({
  frames: raw,
  active,
  loaded,
  fixed,
  limits,
  change,
  capture,
  layer,
  style,
}: Props) {
  const [playing, play] = useState(false)
  const [repeat, loop] = useState(false)
  const [delay, pace] = useState(500)
  const frames = useMemo(() => selectedFrames(raw, active), [raw, active])
  const series = useMemo(() => playback(frames, active), [frames, active])
  const index = active.quantity.frame
  const last = frames.length - 1
  useEffect(() => {
    if (!playing || !series || !loaded) return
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
    start: number
    signature: string
    camera?: string
    size: number
  }>()
  const [failure, fail] = useState('')
  const signature = JSON.stringify([
    active.run,
    layer.cut,
    layer.deformation,
    style.visible,
    style.edges,
    style.mode,
    style.axes,
    style.palette,
    style.centerK,
  ])
  useEffect(() => {
    if (!batch) return
    if (!series || batch.images.length !== index || signature !== batch.signature) {
      record(undefined)
      fail('The view changed. Start the export again.')
      return
    }
    let live = true
    function stop(message: string) {
      fail(message)
      record(undefined)
      change(frames[batch!.start].source)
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
            const image = await labelledFrame(
              frame,
              fieldTitle(active),
              active.quantity.unit,
              series.labels[index],
            )
            if (!live) return
            const size = batch.size + image.length
            if (size > 96 * 1024 * 1024)
              throw Error('Export exceeds 96 MiB. Reduce the view size and try again.')
            const images = [...batch.images, image]
            if (index === last) {
              const source = JSON.stringify({
                run: active.run,
                revision: active.revision,
                artifact: active.artifact,
                frames: frames.map((f) => ({ field: f.source.field_hash, quantity: f.source.quantity })),
                palette: scalar?.palette,
                center: scalar?.center,
                limits: fixed && [scalar?.minimum, scalar?.maximum],
                camera: frame.camera,
                cut: layer.cut,
                deformation: layer.deformation,
              })
              download(
                animatedPng(images, delay, repeat, source),
                'studio-r' + active.revision + '-' + active.run + '.png',
              )
              record(undefined)
              change(frames[batch.start].source)
            } else {
              record({ ...batch, images, camera, size })
              change(frames[index + 1].source)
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
  }, [batch, index, loaded, fixed, signature, series, frames, active, change, capture, delay, repeat, last])
  if (!series) return null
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
          title={batch ? 'Cancel export' : 'Export all saved frames as animated PNG'}
          aria-label={batch ? 'Cancel export' : 'Export animation'}
          disabled={!batch && (!loaded || !style.visible || layer.deformation?.scale === 'auto')}
          onClick={() => {
            play(false)
            fail('')
            if (batch) {
              record(undefined)
              change(frames[batch.start].source)
            } else {
              if (!fixed && series.limits) limits(series.limits)
              record({ start: index, signature, size: 0, images: [] })
              change(frames[0].source)
            }
          }}
        >
          {batch ? <Square /> : <Download />}
        </button>
      </div>
      {failure && <p role="alert">{failure}</p>}
    </>
  )
}
