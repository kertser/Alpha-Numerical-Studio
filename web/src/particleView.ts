import { readRecovery, type RecoveryView } from './recovery.ts'
// Persist only presentation choices. Coordinates come from the checked run.
export type ParticleView = {
  recovery?: RecoveryView
  run: string; artifact: string; particle: number; sample: number; axis: string; plane: string; shown: boolean
}

export function restoreParticleView(saved: ParticleView | undefined, run: string, artifact: string,
  lengths: number[]): ParticleView | undefined {
  if (!saved || saved.run !== run || saved.artifact !== artifact ||
      !Number.isInteger(saved.particle) || saved.particle < 0 || saved.particle >= lengths.length ||
      !Number.isInteger(saved.sample) || saved.sample < 0 || saved.sample >= lengths[saved.particle]) return
  const recovery = readRecovery(saved.recovery)
  return {
    ...(recovery && { recovery }),
    run, artifact, particle: saved.particle, sample: saved.sample,
    axis: ['X', 'Y', 'Z'].includes(saved.axis) ? saved.axis : 'Speed',
    plane: ['XZ', 'YZ'].includes(saved.plane) ? saved.plane : 'XY',
    shown: saved.shown === true,
  }
}

// Adaptive integration gives each particle its own physical time grid.
export function pathPosition(track: { time_s: number[]; position_m: number[][] }, time: number) {
  const { time_s: times, position_m: points } = track
  let left = 0, right = times.length - 1
  if (!times.length || !Number.isFinite(time) || time < times[0] || time > times[right]) return
  while (right - left > 1) {
    const i = (left + right) >>> 1
    if (times[i] <= time) left = i
    else right = i
  }
  if (time === times[left]) return points[left]
  if (time === times[right]) return points[right]
  const f = (time - times[left]) / (times[right] - times[left])
  return points[left].map((v,i) => v + f * (points[right][i] - v))
}
