import { useEffect, useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play, Repeat2 } from 'lucide-react'
import { playback, type SavedFrame } from './seriesPlayback'
import type { FieldSource } from './scene'

type Props = {
  frames: SavedFrame[]
  active: FieldSource
  loaded: boolean
  fixed: boolean
  limits: (range: [number, number] | undefined) => void
  change: (source: FieldSource) => void
}

export function FramePlayer({ frames, active, loaded, fixed, limits, change }: Props) {
  const [playing, play] = useState(false)
  const [repeat, loop] = useState(false)
  const [delay, pace] = useState(500)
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
    const pause = () => { if (document.hidden) play(false) }
    document.addEventListener('visibilitychange', pause)
    return () => document.removeEventListener('visibilitychange', pause)
  }, [])
  if (!series) return null
  function seek(i: number) {
    play(false)
    change(frames[i].source)
  }
  const action = playing ? 'Pause' : index === last ? 'Replay saved frames' : 'Play saved frames'
  return (
    <div className="frame-player" role="group" aria-label="Saved frames">
      <button aria-label="Previous frame" title="Previous frame" disabled={!index} onClick={() => seek(index - 1)}>
        <ChevronLeft />
      </button>
      <button aria-label={action} title={action} className="primary" disabled={!loaded && !playing}
        onClick={() => {
          if (!playing && !fixed && series.limits) limits(series.limits)
          if (!playing && index === last) change(frames[0].source)
          play(!playing)
        }}>
        {playing ? <Pause /> : <Play />}
      </button>
      <button aria-label="Next frame" title="Next frame" disabled={index === last} onClick={() => seek(index + 1)}>
        <ChevronRight />
      </button>
      <input type="range" min={0} max={last} value={index} aria-label="Saved frame"
        aria-valuetext={series.labels[index]} onChange={e => seek(e.target.valueAsNumber)} />
      <output>{!loaded && '→ '}{series.labels[index]} · {index + 1}/{frames.length}</output>
      <button aria-label="Loop playback" title="Loop playback" aria-pressed={repeat} onClick={() => loop(!repeat)}>
        <Repeat2 />
      </button>
      <select aria-label="Hold each saved frame" title="Minimum display time per saved frame" value={delay}
        onChange={e => pace(Number(e.target.value))}>
        {[250, 500, 1000, 2000].map(ms => <option key={ms} value={ms}>{ms / 1000} s/frame</option>)}
      </select>
      {series.limits && <button title="Use a common range from the saved extrema or component bounds"
        onClick={() => limits(series.limits)}>Series range</button>}
      <small>{fixed ? 'Fixed scale' : 'Scale per frame'}</small>
    </div>
  )
}
