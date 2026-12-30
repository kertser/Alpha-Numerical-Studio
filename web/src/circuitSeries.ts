import type { FieldSource } from './scene'

export type Branch = {
  tag: string
  label: string
  current_A: number
  voltage_V: number
  imag_current_A?: number
  imag_voltage_V?: number
  loss_W?: number
}
export type CircuitView = {run: string; artifact: string; branch: string; metric: string}
export type CircuitFrame = { source: FieldSource; circuit?: Branch[] }

function phasor(row: Branch) {
  const {current_A: i, voltage_V: u, imag_current_A: j, imag_voltage_V: v} = row
  if (j === undefined || v === undefined) return
  const current = Math.hypot(i, j)
  const voltage = Math.hypot(u, v)
  // Divide U by I using the unit direction of I to avoid squaring |I|.
  // Zero drive has no defined impedance or phase.
  const resistance = current ? (u * (i/current) + v * (j/current)) / current : null
  const reactance = current ? (v * (i/current) - u * (j/current)) / current : null
  return {
    current, voltage, resistance, reactance,
    impedance: current ? voltage / current : null,
    phase: voltage && resistance !== null && reactance !== null ? Math.atan2(reactance, resistance) * 180 / Math.PI : null,
  }
}

export const harmonicMetrics = [
  ['current', 'Current magnitude', 'A'], ['voltage', 'Voltage magnitude', 'V'],
  ['impedance', 'Impedance magnitude', 'Ω'], ['phase', 'Voltage phase relative to current', '°'],
  ['resistance', 'Resistance', 'Ω'], ['reactance', 'Reactance', 'Ω'],
] as const
export const timeMetrics = [['current', 'Current', 'A'], ['voltage', 'Voltage', 'V']] as const

export function circuitSeries(frames: CircuitFrame[], tag: string) {
  const study = frames[0]?.source.quantity.study
  if (frames.length < 2 || (study !== 'time' && study !== 'freq')) return
  const samples = []
  let previous = -Infinity
  for (const {source, circuit} of frames) {
    const q = source.quantity
    const row = circuit?.find(branch => branch.tag === tag)
    if (!row || q.study !== study) return
    const coordinate = q.study === 'freq' ? q.frequency_Hz : q.time_s
    if (!Number.isFinite(coordinate) || coordinate <= previous) return
    previous = coordinate
    const values = study === 'freq' ? phasor(row) : {
      current: row.current_A, voltage: row.voltage_V,
      impedance: null, phase: null, resistance: null, reactance: null,
    }
    if (!values || Object.values(values).some(v => v !== null && !Number.isFinite(v))) return
    samples.push({coordinate, ...values})
  }
  return study === 'freq'
    ? {argument: 'Frequency', unit: 'Hz', metrics: harmonicMetrics, samples}
    : {argument: 'Time', unit: 's', metrics: timeMetrics, samples}
}
