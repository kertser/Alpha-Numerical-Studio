import assert from 'node:assert/strict'
import {test} from 'node:test'
import {tutorialAnalysis, tutorialAnalyses} from './tutorialAnalysis.ts'

test('lined silencer power presets use uniquely named archived impedance boundaries', () => {
  const pressure = {name: 'acoustic_phasor', association: 'point', components: ['Real', 'Imaginary'],
    unit: 'Pa', dimension: 2, hash: 'pressure', mesh: 'mesh', frame: 2, axes: {frequency_Hz: 560}}
  const intensity = {...pressure, name: 'active_intensity', unit: 'W/m^2', hash: 'intensity',
    layout: 'Recovered nodal pressure gradient · X radial, Y axial, no azimuthal velocity', components: ['x', 'y', 'z']}
  const boundary_impedance = [{label: 'Liner', boundaries: [8]}, {label: 'Outlet load', boundaries: [3]}]
  const lessons = data => tutorialAnalyses('lined-silencer', data, 'run', 'archive', 12, 'frequency')
  const data = {fields: [pressure, intensity], boundary_impedance}
  const [profile, liner, outlet] = lessons(data)
  assert.deepEqual(profile.spec.end_m, [0, .38, 0])
  for (const [lesson, id] of [[liner, 8], [outlet, 3]]) {
    assert.deepEqual(lesson.spec.entities, [id])
    assert.equal(lesson.spec.source.checksum, 'intensity')
    assert.equal(lesson.spec.source.frame, 2)
    assert.equal(lesson.spec.revolved, true)
    assert.equal(lesson.spec.reduction, 'outward')
  }
  assert.deepEqual(lessons({...data, boundary_impedance: [...boundary_impedance, {label: 'Liner', boundaries: [4]}]})
    .map(lesson => lesson.title), ['Axial pressure', 'Outlet transmitted power'])
})

test('a tutorial plot takes its source only from a compatible selected solution', () => {
  const native = {name: 'displacement', association: 'point', components: ['x', 'y'], hash: 'checksum', mesh: 'mesh'}
  const lesson = (overrides, axis) => tutorialAnalysis('bracket', {fields:[{...native, ...overrides}]}, 'run', 'archive', 42, axis)
  assert.deepEqual(lesson().spec.source, {run: 'run', artifact: 'archive', revision: 42, field: 'displacement',
    mesh: 'mesh', checksum: 'checksum', name: 'y', derived: false, frame: undefined})
  assert.equal(lesson({association: 'cell'}), undefined)
  assert.equal(lesson({name: 'stress'}), undefined)
  assert.equal(lesson({components: ['x']}), undefined)
  assert.equal(lesson({}, 'time'), undefined)
  assert.equal(tutorialAnalysis('__proto__', {}, 'run', 'archive', 42), undefined)
})

test('electrostatics lessons distinguish a unit terminal mode from the imposed field', () => {
  const lesson = (id, name) => tutorialAnalysis(id, {fields: [{association:'point', name, components:[]}]}, 'run', 'archive', 1)
  assert.equal(lesson('capacitor', 'terminal_potential').spec.source.field, 'terminal_potential')
  assert.equal(lesson('bushing', 'terminal_potential'), undefined)
  const spec = lesson('bushing', 'potential').spec
  assert.equal(spec.count, 61)
  assert.deepEqual(spec.start_m, [.01, 0, 0])
  assert.deepEqual(spec.end_m, [.04, 0, 0])
})

test('linked analyses use the chosen archive and reject a different PDE dimension', () => {
  const solve = (id, field) => tutorialAnalyses(id, {fields: [{association: 'point', mesh: 'grid', hash: 'hash', ...field}]}, 'solve', 'vtu', 9)
  const scalar = {name: 'u', unit: '1', dimension: 2}
  const [integral, arc] = solve('drive-shaft', scalar)
  assert.equal(integral.spec.kind, 'integral')
  assert.equal(arc.spec.arc.radius_m, .0085)
  assert.equal(arc.spec.source.checksum, 'hash')
  assert.deepEqual(solve('drive-shaft', {...scalar, dimension: 3}), [])
  const [upper, lower] = solve('splitter', {name: 'velocity', components: ['x', 'y']})
  assert.equal(upper.spec.source.name, 'x')
  assert.equal(upper.spec.start_m[1], -lower.spec.end_m[1])
  assert.equal(upper.spec.end_m[1], -lower.spec.start_m[1])
})

test('flow lessons select native cells and signed recovered curl only on a compatible archive', () => {
  const fields = [{ name: 'velocity', mesh: 'grid', hash: 'vx', association: 'point', unit: 'm/s',
    dimension: 3, components: ['x','y','z'] }]
  const load = (id, extra) => tutorialAnalyses(id, { fields, ...extra }, 'run', 'archive', 42)
  assert.deepEqual(load('flow-cell'), [])
  const [water] = load('flow-cell', { foam: { cell_hash: 'cells' } })
  assert.equal(water.spec.view.normal, 2)
  assert.equal(water.spec.view.percent, 50)
  assert.equal(water.spec.source.run, 'run')
  assert.equal(water.spec.expressions[0], 'speed')
  fields.push({ ...fields[0], name: 'vorticity', unit: '1/s', hash: 'curl', mesh: 'other' })
  assert.equal(load('offset-bend').length, 1)
  fields[1].mesh = 'grid'
  const [axial, signed] = load('offset-bend')
  assert.deepEqual(axial.spec.start_m, signed.spec.start_m)
  assert.equal(signed.spec.source.checksum, 'curl')
  assert.equal(signed.spec.source.name, 'z')
  assert.equal(signed.spec.source.derived, true)
})

test('the pin insert resolves the centre wall from the selected archive', () => {
  const fields = [{name:'velocity', unit:'m/s', dimension:3}]
  const centre = {boundary:12, label:'Renamed pin', measure:.000046,
    shear_Pa:{maximum_at_m:[.0202,.0009,.003]}}
  const upstream = {boundary:10, label:'Centre pin', measure:.000046,
    shear_Pa:{maximum_at_m:[.012,.003,.003]}}
  const load = (boundaries) => tutorialAnalyses('pin-insert', {fields, foam:{cell_hash:'cells',
    wall:{status:'available', measure_unit:'m^2', boundaries}}}, 'run', 'archive', 13)
  const [section, friction] = load([upstream, centre])
  assert.equal(section.spec.view.percent, 50)
  assert.deepEqual(friction.spec, {kind:'wall', source:{ run:'run', artifact:'archive', revision:13 },
    boundary:12, quantity:'skin_friction', reference_speed_m_s:.006})
  assert.equal(load([upstream]).length, 1)
  assert.equal(load([centre, {...centre, boundary:13}]).length, 1)
})

test('the square duct uses the same developed range for pressure and original wall faces', () => {
  const source = { run: 'run', artifact: 'archive', revision: 15 }
  const fields = [{ name: 'velocity', unit: 'm/s', dimension: 3 },
    { name: 'pressure', unit: 'Pa', association: 'point', mesh: 'grid', hash: 'pressure-hash', frame: 0 }]
  const [section, pressure, wall] = tutorialAnalyses('square-duct-rans', {
    fields, foam: { cell_hash: 'cells', wall: { status: 'available', measure_unit: 'm^2', boundaries: [{ boundary: 4 }] } },
  }, source.run, source.artifact, source.revision)
  assert.deepEqual(section.spec.source, source)
  assert.deepEqual(pressure.spec.source, { ...source, field: 'pressure', name: 'pressure', mesh: 'grid',
    checksum: 'pressure-hash', derived: false })
  assert.deepEqual(wall.spec.source, source)
  assert.equal(wall.spec.boundary, 4)
  assert.deepEqual(wall.spec.band, { axis: 'x', lower_m: pressure.spec.start_m[0], upper_m: pressure.spec.end_m[0] })
})

test('the instrument mount binds acceleration, displacement and stress to the selected harmonic frame', () => {
  const common = { dimension: 3, association: 'point', mesh: 'grid', frame: 4, axes: { frequency_Hz: 485 } }
  const acceleration = { ...common, name: 'solid_acceleration_phasor', hash: 'acceleration', unit: 'm/s^2',
    components: ['Re x', 'Re y', 'Re z', 'Im x', 'Im y', 'Im z'] }
  const displacement = { ...common, name: 'displacement_phasor', hash: 'displacement', unit: 'm' }
  const stress = { ...common, name: 'elastic_stress_phasor', hash: 'stress', unit: 'Pa' }
  const load = (fields, axis = 'frequency') => tutorialAnalyses('instrument-fork', {fields}, 'run', 'archive', 7, axis)
  const [pad, motion, rail] = load([acceleration, displacement, stress])
  assert.equal(pad.spec.phasor_axis, 'z')
  assert.equal(pad.spec.phasor_view, 'polar')
  assert.equal(pad.spec.source.name, 'z amplitude')
  assert.equal(pad.spec.source.frame, 4)
  assert.deepEqual(pad.spec.start_m, motion.spec.start_m)
  assert.equal(motion.spec.source.checksum, 'displacement')
  assert.equal(rail.spec.source.checksum, 'stress')
  assert.equal(rail.spec.source.name, 'Peak elastic von Mises stress')
  assert.equal(rail.spec.history_axis, undefined)
  assert.equal(load([acceleration, {...stress, frame: 3}]).length, 1)
  assert.deepEqual(load([acceleration], 'time'), [])
})

test('metering sleeve pairs the axial component with pressure on the selected mesh', () => {
  const fields = [{name: 'velocity', mesh: 'grid', hash: 'v', dimension: 2, association: 'point',
    components: ['x', 'y'], unit: 'm/s'}]
  const load = () => tutorialAnalyses('metering-sleeve', {fields}, 'run', 'archive', 42)
  fields.push({...fields[0], name: 'pressure', components: [], unit: 'Pa', mesh: 'other', hash: 'p'})
  assert.equal(load().length, 1)
  fields[1].mesh = 'grid'
  const [gap, land] = load()
  assert.equal(gap.spec.source.name, 'y')
  assert.equal(land.spec.source.checksum, 'p')
  assert.deepEqual(land.spec.end_m, [.0045,.036,0])
  assert.equal(land.spec.count, 109)
})

test('the adapter reads hoop stress only from a cylindrical stress record', () => {
  const fields = [{name: 'stress', mesh: 'grid', hash: 's', dimension: 2, association: 'point',
    components: ['xx','yy','zz','xy'], unit: 'Pa'}]
  const load = () => tutorialAnalyses('pressure-adapter', {fields}, 'run', 'archive', 42)
  assert.deepEqual(load(), [])
  fields[0].components = ['Radial','Axial','Hoop','Radial–axial shear']
  fields.push({...fields[0], name: 'displacement', components: ['x','y','z'], unit: 'm', hash: 'u'})
  const [barrel, bore] = load()
  assert.equal(barrel.spec.source.name, 'Hoop')
  assert.equal(barrel.spec.source.derived, false)
  assert.equal(bore.spec.source.name, 'x')
  assert.equal(bore.spec.source.checksum, 'u')
})

test('preheater profiles use the same saved temperature along the cartridge and across the return', () => {
  const fields = [{name: 'temperature', mesh: 'fluid', hash: 'T', dimension: 2, association: 'point', components: [], unit: 'K'}]
  const [film, outlet] = tutorialAnalyses('oil-heater', {fields}, 'run', 'archive', 42)
  assert.deepEqual(film.spec.source, outlet.spec.source)
  assert.equal(film.spec.source.checksum, 'T')
  assert.deepEqual(film.spec.end_m, [.006, .038, 0])
  assert.deepEqual(outlet.spec.start_m, [.005, .048, 0])
  assert.deepEqual(outlet.spec.end_m, [.0085, .048, 0])
})

test('preheater startup compares two fixed places on the sealed transient field', () => {
  const temperature = {name: 'temperature', mesh: 'fluid', hash: 'T', dimension: 2,
    association: 'point', components: [], unit: 'K', axes: {time_s: 20}, frame: 1}
  const [history] = tutorialAnalyses('oil-heater', {fields: [temperature]}, 'run', 'archive', 40, 'time')
  assert.equal(history.title, 'Startup temperatures')
  assert.equal(history.spec.source.checksum, 'T')
  assert.equal(history.spec.source.frame, 1)
  assert.equal(history.spec.history_axis, 'time')
  assert.deepEqual(history.spec.start_m, [.00615, .024, 0])
  assert.deepEqual(history.spec.probes_m, [[.007, .046, 0]])
})

test('rail comparison follows the solid bridge with a verified x displacement', () => {
  const load = components => tutorialAnalyses('thermal-flexure', {fields: [
    {name:'displacement', association:'point', components, mesh:'grid', hash:'seal'},
  ]}, 'run', 'archive', 1)
  const [hot, rails, tip] = load(['x', 'y'])
  assert.equal(rails.spec.source.name, 'x')
  assert.equal(rails.spec.source.checksum, 'seal')
  assert.equal(hot.spec.source.name, 'y')
  assert.deepEqual(rails.spec.via_m, [[.027,.003,.001],[.030,0,.001],[.027,-.003,.001]])
  assert.deepEqual(load(['y']), [hot, tip])
})

test('hourglass cell uses signed Y flux on the matching concentration mesh', () => {
  const sol = { name:'concentration', mesh:'mesh', unit:'mol/m^3', association:'point', hash:'c', dimension:2 }
  const flux = { ...sol, name:'ion_flux', hash:'j', unit:'mol/(m^2*s)', components:['x','y','z'] }
  const load = changes => tutorialAnalyses('ion-throat', {fields:[sol, {...flux, ...changes}]}, 'run', 'archive', 3)
  const [main, total] = load()
  assert.equal(total.spec.source.name, 'y')
  assert.equal(total.spec.source.checksum, 'j')
  assert.equal(total.spec.source.derived, true)
  assert.deepEqual(total.spec.end_m, [0,.0024,0])
  for (const mismatch of [{mesh:'old'}, {components:['x']}, {unit:'V'}, {dimension:3}])
    assert.deepEqual(load(mismatch), [main])
})

test('jacket lesson locates each clearance and reads the separate heat field on the same mesh', () => {
  const bath = {name:'temperature', dimension:2, unit:'K', association:'point', components:[], hash:'T', mesh:'m'}
  const q = {...bath, name:'electrolyte_heat', unit:'W/m^3', hash:'q'}
  const plots = (...fields) => tutorialAnalyses('sleeve-cell', {fields}, 'run', 'archive', 3)
  const [line, land, waist, losses] = plots(bath, q)
  assert.deepEqual(land.spec.start_m, [.0038,.004,0])
  assert.deepEqual(waist.spec.start_m, [.0024,.008,0])
  assert.deepEqual(losses.spec.start_m, line.spec.start_m)
  assert.equal(losses.spec.source.derived, true)
  assert.equal(losses.spec.source.checksum, 'q')
  assert.equal(plots(bath, {...q, mesh:'other'}).length, 3)
  assert.equal(plots({...bath, dimension:3}, q).length, 0)
})

test('only archived electrical fields on the same mesh supply derived tutorial plots', () => {
  const v = { name:'potential', unit:'V', mesh:'m', hash:'v', association:'point', components:[] }
  const e = { ...v, name:'electric_field', unit:'V/m', components:['x','y','z'], hash:'e' }
  const energy = { ...v, name:'electric_energy', unit:'J/m^3', hash:'w' }
  const plots = fields => tutorialAnalyses('bushing', {fields}, 'r', 'a', 5)
  const [, line, stored] = plots([v, e, energy])
  assert.equal(line.spec.source.name,'x')
  assert.equal(line.spec.source.derived,true)
  assert.equal(stored.spec.source.checksum,'w')
  assert.equal(stored.spec.revolved,true)
  assert.equal(plots([v, {...energy,mesh:'other'}]).length,1)
})

test('vent panel bending follows the archived mid-surface and excludes modes and other meshes', () => {
  const field = { dimension: 2, name: 'deflection', association: 'point', unit: 'm', components: [], hash: 'w', mesh: 'sheet' }
  const moment = { ...field, name: 'plate_moment', unit: 'N', components: ['xx', 'yy', 'xy'], hash: 'M' }
  const energy = { ...field, name: 'plate_bending_energy', unit: 'J/m^2', hash: 'E' }
  const list = (...fields) => tutorialAnalyses('vent-panel', { fields }, 'run', 'archive', 5)
  assert.equal(list({...field, axes: { mode: 1 }}, moment).length, 0)
  assert.equal(list(field, {...moment, mesh: 'other'}).length, 1)
  const [,m,e] = list(field, moment, energy)
  assert.equal(m.spec.source.name, 'yy')
  assert.equal(m.spec.source.checksum, 'M')
  assert.equal(m.spec.source.derived, true)
  assert.equal(e.spec.kind, 'integral')
  assert.equal(e.spec.revolved, false)
})

test('foil heater readings retain the selected thermal frame and its own loss field', () => {
  const heat = { name: 'temperature', association: 'point', unit: 'K', dimension: 2, frame: 5,
    mesh: 'foil', hash: 'T5', axes: { time_s: 1.2 } }
  const loss = { ...heat, name: 'ohmic_loss', unit: 'W/m^3', hash: 'loss5' }
  const plots = (...fields) => tutorialAnalyses('foil-heater', {fields}, 'r', 'a', 5, 'time')
  const all = plots(heat, loss)
  assert.equal(all.length, 5)
  assert.ok(all.every(({spec}) => spec.source.frame === 5))
  assert.equal(all[0].spec.probe_index, 1)
  assert.deepEqual(all[0].spec.probes_m, [[.046,.0055,0], [.003,.003,0]])
  assert.equal(all[1].spec.history_axis, 'time')
  assert.equal(all[3].spec.history_axis, undefined)
  assert.equal(all[4].spec.source.checksum, 'loss5')
  assert.equal(plots(heat, { ...loss, frame: 4 }).length, 3)
  assert.deepEqual(plots({ ...heat, axes: undefined }), [])
})

test('gas mixer traces only signed fluxes from the selected stationary solution', () => {
  const sol = { name:'concentration', mesh:'mesh', unit:'mol/m^3', association:'point', hash:'c', dimension:3 }
  const flow = {...sol, name:'velocity', hash:'v', unit:'m/s', components:['x','y','z']}
  const flux = {...flow, name:'species_flux', hash:'f', unit:'mol/(m^2*s)'}
  const load = changes => tutorialAnalyses('gas-mixer', {fields:[sol, flow, {...flux, ...changes}]}, 'run', 'archive', 3)
  const [main, outlet, integral, total] = load()
  assert.equal(total.spec.source.name, 'y')
  assert.equal(total.spec.source.checksum, 'f')
  assert.equal(total.spec.source.derived, true)
  assert.deepEqual(total.spec.end_m, main.spec.end_m)
  for (const mismatch of [{mesh:'old'}, {components:['x']}, {unit:'V'}, {dimension:2}, {axes:{time_s:1}}])
    assert.deepEqual(load(mismatch), [main, outlet, integral])
})
