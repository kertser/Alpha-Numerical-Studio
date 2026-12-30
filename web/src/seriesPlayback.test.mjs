import assert from 'node:assert/strict'
import test from 'node:test'
import { playback } from './seriesPlayback.ts'

function frame(i) {
  return {
    source: {
      project: 'P',
      run: 'A',
      revision: 1,
      artifact: 'a',
      field_hash: 'field' + i,
      quantity: {
        frame: i,
        study: 'time',
        time_s: [0.03, 0.05, 0.3][i],
        unit: 'K',
        field: 'T',
        selection: 'all domains',
      },
    },
    statistics: { temperature: { temperature: { minimum: 300 - i, maximum: 312 + i } } },
  }
}
test('playback follows actual output times and the extrema over the entire series', () => {
  const frames = [0, 1, 2].map(frame)
  assert.deepEqual(playback(frames, frames[2].source), {
    labels: ['0.03 s', '0.05 s', '0.3 s'],
    limits: [298, 314],
  })
  delete frames[1].statistics
  assert.equal(playback(frames, frames[2].source).limits, undefined)
})
test('playback does not mix evaluations, runs, incomplete sequences or nonincreasing axes', () => {
  const a = frame(0),
    b = frame(1)
  assert.equal(playback([a, b], { ...a.source, evaluation: { field: 'temperature' } }), undefined)
  assert.equal(playback([a, frame(2)], a.source), undefined)
  b.source.run = 'other'
  assert.equal(playback([a, b], a.source), undefined)
  b.source.run = 'A'
  b.source.quantity.time_s = 0.03
  assert.equal(playback([a, b], a.source), undefined)
})
test('acoustic bounds enclose the complex amplitude at every frequency', () => {
  const frames = [0, 1].map((i) => {
    const f = frame(i)
    Object.assign(f.source.quantity, {
      study: 'freq',
      frequency_Hz: 100 + 20 * i,
      field: 'pressure_amplitude',
      unit: 'Pa',
    })
    f.statistics = {
      acoustic_phasor: { Real: { minimum: -3, maximum: 1 }, Imaginary: { minimum: -1, maximum: 4 } },
    }
    return f
  })
  assert.deepEqual(playback(frames, frames[0].source), { labels: ['100 Hz', '120 Hz'], limits: [0, 5] })
})
