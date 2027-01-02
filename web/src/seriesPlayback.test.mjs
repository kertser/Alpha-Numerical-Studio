import assert from 'node:assert/strict'
import test from 'node:test'
import { playback, selectedFrames } from './seriesPlayback.ts'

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
        configuration: 'undeformed',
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
test('short output histories use one engineering time unit without changing the source coordinates', () => {
  const frames = [0, 1, 2].map(frame)
  frames.forEach((row, i) => { row.source.quantity.time_s = [0.0005, 0.003, 0.012][i] })
  assert.deepEqual(playback(frames, frames[0].source).labels, ['0.5 ms', '3 ms', '12 ms'])
  assert.equal(frames[0].source.quantity.time_s, .0005)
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
test('harmonic playback resolves the same component with each frame’s own array and column checksums', () => {
  const frames = [0, 1].map(i => {
    const row = frame(i)
    row.source.mesh_hash = 'mesh'
    Object.assign(row.source.quantity, { study: 'freq', frequency_Hz: 50*(i+1), field: 'az_amplitude', unit: 'Wb/m' })
    row.fields = [{ frame: i, name: 'flux_density_phasor', hash: 'array'+i, mesh: 'mesh', unit: 'T' }]
    row.projections = {flux_density_phasor: {'Re x': {derived: false, hash: 'column'+i, minimum: -i, maximum: 1+i}}}
    return row
  })
  const active = {...frames[0].source, quantity: {...frames[0].source.quantity, field: 'nodal', unit: 'T'},
    field_hash: 'column0', evaluation: {field:'flux_density_phasor', name:'Re x', derived:false, checksum:'array0'}}
  const series = selectedFrames(frames, active)
  assert.equal(series[1].source.evaluation.checksum, 'array1')
  assert.equal(series[1].source.field_hash, 'column1')
  assert.deepEqual(playback(series, active).limits, [-1,2])
  assert.deepEqual(selectedFrames(frames, {...active, field_hash: 'stale'}), [])
  frames[1].fields[0].mesh = 'other'
  assert.deepEqual(selectedFrames(frames, active), [])
})

test('transient projections retain the original coordinates of a fixed mesh series', () => {
  const frames = [0, 1, 2].map(i => {
    const row = frame(i)
    row.source.mesh_hash = 'mesh'
    row.fields = [{name: 'solid_acceleration', hash: 'array'+i, frame: i, mesh: 'mesh', unit: 'm/s^2'}]
    row.projections = {solid_acceleration: {x: {derived: true, hash: 'column'+i, minimum: -i, maximum: i+2}}}
    return row
  })
  const active = {...frames[1].source, quantity: {...frames[1].source.quantity, field: 'nodal', unit: 'm/s^2'},
    field_hash: 'column1', evaluation: {field:'solid_acceleration', name:'x', derived:true, checksum:'array1'}}
  const sequence = selectedFrames(frames, active)
  assert.equal(sequence[0].source.evaluation.checksum, 'array0')
  assert.equal(sequence[2].source.field_hash, 'column2')
  assert.deepEqual(playback(sequence, active), {labels: ['0.03 s', '0.05 s', '0.3 s'], limits: [-2,4]})
  frames[1].source.quantity.configuration = 'moving'
  assert.deepEqual(selectedFrames(frames, active), [])
})
