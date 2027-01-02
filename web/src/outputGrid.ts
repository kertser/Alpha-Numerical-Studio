// Redistribute the existing solver steps without rounding the final time or
// evaluating a parameter-dependent interval on the client.
export function outputGrids(interval: string, frames: number, substeps: number) {
  const total = frames * substeps
  const grids = new Map<number, { interval: string; frames: number; substeps: number; label: string }>()
  for (const [label, limit] of [['Standard', 24], ['Compact', 8], ['Dense', 64]] as const) {
    const stride = Array.from({ length: 32 }, (_, i) => i + 1)
      .find(n => total / n <= limit && total % n === 0)
    if (!stride || grids.has(stride)) continue
    const expression = stride === substeps ? interval : '(' + interval + ')*' + stride + '/' + substeps
    grids.set(stride, { label, interval: expression, frames: total / stride, substeps: stride })
  }
  return [...grids.values()]
}
