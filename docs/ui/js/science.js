/* Analytical teaching models. Inputs and outputs use SI units. */
'use strict'

function requireNumber(value, minimum, label, strict = false) {
  if (!Number.isFinite(value) || value < minimum || (strict && value === minimum)) {
    throw new RangeError(label + (strict ? ' must be positive.' : ' must be non-negative.'))
  }
}
function beer({ power, fraction, mu254, mu320, distance, time, volume }) {
  requireNumber(power, 0, 'Incident power')
  requireNumber(fraction, 0, 'Fraction at 254 nm')
  if (fraction > 1) throw new RangeError('Fraction at 254 nm must be at most 1.')
  requireNumber(mu254, 0, 'Absorption at 254 nm')
  requireNumber(mu320, 0, 'Absorption at 320 nm')
  requireNumber(distance, 0, 'Path length', true)
  requireNumber(time, 0, 'Exposure time')
  requireNumber(volume, 0, 'Averaging volume', true)
  const absorptionAt = (x) => -power * (
    fraction * Math.expm1(-mu254 * x) + (1 - fraction) * Math.expm1(-mu320 * x)
  )
  const transmittedAt = (x) => power * (
    fraction * Math.exp(-mu254 * x) + (1 - fraction) * Math.exp(-mu320 * x)
  )
  const absorbed = absorptionAt(distance)
  return {
    absorbed, transmitted: transmittedAt(distance), meanDose: absorbed * time / volume,
    trace: power ? (s) => transmittedAt(distance * s) / power : null,
  }
}
function channel({ gap, length, viscosity, density, velocity }) {
  requireNumber(gap, 0, 'Plate spacing', true)
  requireNumber(length, 0, 'Channel length', true)
  requireNumber(viscosity, 0, 'Dynamic viscosity', true)
  requireNumber(density, 0, 'Density', true)
  requireNumber(velocity, 0, 'Mean velocity')
  return {
    pressure: 12 * viscosity * length * velocity / gap ** 2,
    centerline: 1.5 * velocity,
    reynolds: density * velocity * 2 * gap / viscosity,
    flowPerWidth: velocity * gap,
    trace: velocity ? (s) => 4 * s * (1 - s) : null,
  }
}
function exposure({ fluence, residence }) {
  requireNumber(fluence, 0, 'Fluence rate')
  requireNumber(residence, 0, 'Residence time')
  const dose = fluence * residence
  return { dose, trace: dose ? (s) => s : null }
}
const models = {
  beer: { calculate: beer, x: 'x / L', y: 'P(x) / P(0)', series: [
    ['absorbed', 'Absorbed power', 'W'], ['transmitted', 'Transmitted power', 'W'],
    ['meanDose', 'Mean absorbed energy density', 'J/m³'],
  ] },
  channel: { calculate: channel, x: 'y / H', y: 'u / uₘₐₓ', series: [
    ['pressure', 'Pressure drop', 'Pa'], ['centerline', 'Centreline velocity', 'm/s'],
    ['reynolds', 'Reynolds number based on 2H', ''], ['flowPerWidth', 'Flow per unit width', 'm²/s'],
  ] },
  exposure: { calculate: exposure, x: 't / tₑₓᵢₜ', y: 'D / Dₑₓᵢₜ', series: [
    ['dose', 'Integrated fluence', 'J/m²'],
  ] },
}

function plot(figure, model, trace) {
  const ns = 'http://www.w3.org/2000/svg'
  const create = (tag, attributes, label = '') => {
    const el = document.createElementNS(ns, tag)
    for (const [name, value] of Object.entries(attributes)) el.setAttribute(name, value)
    el.textContent = label
    return el
  }
  const svg = create('svg', { viewBox: '0 0 390 190', 'aria-hidden': 'true', focusable: 'false' })
  svg.append(create('line', { x1: 46, y1: 153, x2: 367, y2: 153 }),
    create('line', { x1: 46, y1: 22, x2: 46, y2: 153 }),
    create('text', { x: 16, y: 16 }, model.y),
    create('text', { x: 300, y: 183 }, model.x),
    create('text', { x: 32, y: 28 }, '1'),
    create('text', { x: 30, y: 157 }, '0'),
    create('text', { x: 363, y: 171 }, '1'))
  const points = Array.from({ length: 81 }, (_, i) => {
    const s = i / 80
    return (46 + 321 * s).toFixed(1) + ',' + (153 - 131 * trace(s)).toFixed(1)
  })
  svg.append(create('polyline', { points: points.join(' ') }))
  figure.replaceChildren(svg)
}
function setup(section) {
  const model = models[section.dataset.science]
  const form = section.querySelector('form')
  const output = section.querySelector('output')
  const chart = section.querySelector('.science-plot')
  const format = new Intl.NumberFormat(document.documentElement.lang || 'en', {
    maximumSignificantDigits: 7,
  })

  function render() {
    try {
      const inputs = [...form.querySelectorAll('input')].map((input) => [input.name, input.valueAsNumber])
      const result = model.calculate(Object.fromEntries(inputs))
      const values = model.series.map(([key, title, unit]) => {
        if (!Number.isFinite(result[key])) throw new RangeError('These inputs exceed the calculation range.')
        return title + ' ' + format.format(result[key]) + (unit ? ' ' + unit : '')
      })
      output.textContent = values.join(' · ')
      if (section.dataset.science === 'channel' && result.reynolds > 1000) {
        output.textContent += '. Check that the fully developed laminar assumption is appropriate.'
      }
      if (result.trace) plot(chart, model, result.trace)
      else chart.textContent = "The normalized curve is undefined for zero input."
    } catch (err) {
      output.textContent = err.message
      chart.replaceChildren()
    }
  }
  form.addEventListener('input', render)
  form.addEventListener('submit', (event) => { event.preventDefault(); render() })
  form.addEventListener('reset', () => setTimeout(render, 0))
  render()
}

if (typeof module !== 'undefined') module.exports = { beer, channel, exposure }
if (typeof document !== 'undefined') document.querySelectorAll('[data-science]').forEach(setup)
