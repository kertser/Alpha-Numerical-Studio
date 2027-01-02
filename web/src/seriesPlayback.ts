import type { Dataset } from './Dataset'
import type { FieldSource } from './scene'
import { chartScale } from './fieldCatalogue.ts'

export type SavedFrame = Dataset & {
  source: FieldSource
  projections?: Record<string, Record<string, {hash: string; derived: boolean; minimum: number; maximum: number}>>
}

// The frame checksum belongs to a specific array. Resolve both the array
// and its plotted column again for every step, even on a fixed mesh.
export function selectedFrames(frames: SavedFrame[], active?: FieldSource | null): SavedFrame[] {
  const selection = active?.evaluation
  if (!active || !selection) return frames
  const { study, configuration } = active.quantity
  if ((study !== 'freq' && study !== 'time') || configuration !== 'undeformed') return []
  const resolved: SavedFrame[] = []
  for (const frame of frames) {
    const field = frame.fields?.find(f => f.name === selection.field)
    const projection = frame.projections?.[selection.field]?.[selection.name]
    if (!field || !projection || projection.derived !== selection.derived ||
        field.unit !== active.quantity.unit || field.frame !== frame.source.quantity.frame ||
        field.mesh !== frame.source.mesh_hash || field.mesh !== active.mesh_hash ||
        frame.source.run !== active.run || frame.source.revision !== active.revision ||
        frame.source.project !== active.project || frame.source.quantity.selection !== active.quantity.selection ||
        frame.source.artifact !== active.artifact || frame.source.quantity.study !== study ||
        frame.source.quantity.configuration !== configuration || active.quantity.field !== 'nodal' ||
        active.quantity.selection !== 'all domains') return []
    const source = {
      ...frame.source,
      quantity: {...frame.source.quantity, field: 'nodal', unit: field.unit},
      field_hash: projection.hash,
      evaluation: {...selection, checksum: field.hash},
    } as FieldSource
    resolved.push({...frame, source})
  }
  const anchor = resolved[active.quantity.frame]?.source
  return anchor?.evaluation?.checksum === selection.checksum && anchor?.field_hash === active.field_hash ? resolved : []
}

// Only use archived component extrema. For a norm, the component envelope
// bounds every saved node even if component maxima occur at different nodes.
function bounds(frame: SavedFrame): [number, number] | undefined {
  const evaluation = frame.source.evaluation
  if (evaluation) {
    const range = frame.projections?.[evaluation.field]?.[evaluation.name]
    return range && [range.minimum, range.maximum]
  }
  const field = frame.source.quantity.field
  const stats = frame.statistics
  if (!stats) return
  const scalar = field === 'T' ? 'temperature' : field
  const direct = stats[scalar]?.[scalar]
  if (direct) return [direct.minimum, direct.maximum]
  const components = {
    pressure_amplitude: 'acoustic_phasor',
    displacement_norm: 'displacement',
    displacement_amplitude: 'displacement_phasor',
    beam_displacement_amplitude: 'beam_displacement_phasor',
    shell_displacement_amplitude: 'shell_displacement_phasor',
    shell_displacement_norm: 'shell_displacement',
    beam_displacement_norm: 'beam_displacement',
    az_amplitude: 'az_phasor',
  }[field as string]
  if (!components || !stats[components]) return
  const extrema = Object.values(stats[components])
  if (!extrema.length) return
  return [
    0,
    Math.hypot(...extrema.map(({ minimum, maximum }) => Math.max(Math.abs(minimum), Math.abs(maximum)))),
  ]
}

export function playback(frames: SavedFrame[], active: FieldSource) {
  const q = active.quantity
  if (
    (active.evaluation && !frames[q.frame]?.source.evaluation) ||
    frames.length < 2 ||
    !['time', 'freq'].includes(q.study) ||
    active.field_hash !== frames[q.frame]?.source.field_hash
  )
    return
  let previous = -Infinity,
    minimum = Infinity,
    maximum = -Infinity
  const coordinates: number[] = []
  for (const [index, frame] of frames.entries()) {
    const source = frame.source
    const quantity = source.quantity
    const axis =
      quantity.study === 'time' ? quantity.time_s : quantity.study === 'freq' ? quantity.frequency_Hz : NaN
    if (
      source.evaluation?.field !== active.evaluation?.field ||
      source.evaluation?.name !== active.evaluation?.name ||
      source.evaluation?.derived !== active.evaluation?.derived ||
      source.run !== active.run ||
      source.artifact !== active.artifact ||
      source.project !== active.project ||
      source.revision !== active.revision ||
      quantity.frame !== index ||
      quantity.study !== q.study ||
      quantity.unit !== q.unit ||
      quantity.field !== q.field ||
      quantity.selection !== q.selection ||
      !Number.isFinite(axis) ||
      axis <= previous
    )
      return
    previous = axis
    coordinates.push(axis)
    const range = bounds(frame)
    if (!range || range[0] > range[1]) minimum = NaN
    else {
      minimum = Math.min(minimum, range[0])
      maximum = Math.max(maximum, range[1])
    }
  }
  const limits: [number, number] | undefined =
    minimum < maximum && Number.isFinite(maximum - minimum) ? [minimum, maximum] : undefined
  const [unit, gain] = q.study === 'time' ? chartScale('s', previous) : ['Hz', 1] as const
  const labels = coordinates.map(value => `${Number((value * gain).toPrecision(10))} ${unit}`)
  return { labels, limits }
}
