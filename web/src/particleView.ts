// Persist only presentation choices. Coordinates come from the checked run.
export type ParticleView = {
  run: string; artifact: string; particle: number; sample: number; axis: string; plane: string; shown: boolean
}

export function restoreParticleView(saved: ParticleView | undefined, run: string, artifact: string,
  lengths: number[]): ParticleView | undefined {
  if (!saved || saved.run !== run || saved.artifact !== artifact ||
      !Number.isInteger(saved.particle) || saved.particle < 0 || saved.particle >= lengths.length ||
      !Number.isInteger(saved.sample) || saved.sample < 0 || saved.sample >= lengths[saved.particle]) return
  return {
    run, artifact, particle: saved.particle, sample: saved.sample,
    axis: ['X', 'Y', 'Z'].includes(saved.axis) ? saved.axis : 'Speed',
    plane: ['XZ', 'YZ'].includes(saved.plane) ? saved.plane : 'XY',
    shown: saved.shown === true,
  }
}
