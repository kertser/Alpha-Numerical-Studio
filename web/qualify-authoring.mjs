// From empty project to a ready static study. Use only a fresh review directory and private HOME.
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { existsSync } from 'node:fs'
import { start, localPage } from './launch.mjs'

const root = process.argv[2]
const scenario = process.argv[3] || 'solid'
const rotating = scenario === 'rotation'
const spring = scenario === 'spring'
const forced = scenario === 'advected-heat'
const radiation = scenario === 'radiation'
const sectionHeat = ['radial-heat', 'plane-heat'].includes(scenario)
const average = scenario === 'average'
const concentration = scenario === 'concentration'
const polarization = scenario === 'polarization'
const competing = scenario === 'competing'
const film = scenario === 'film'
const galvanostatic = scenario === 'galvanostatic'
const heated = scenario === 'heated-stack'
const stack = heated || scenario === 'stack'
const polish = scenario === 'polishing'
const moving = polish || galvanostatic || scenario === 'motion'
const mapped = polish || scenario === 'mapped-layer'
const wavy = mapped || scenario === 'levelling'
const layer = (!polish && wavy) || scenario === 'diffusion-layer'
const openFlow = scenario === 'open-flow'
const isolated = scenario === 'isolated-sphere'
const prescribed = {
  'surface-charge': ['es.scd', '4', { rs: '8.8541878128e-10[C/m^2]' }],
  'space-charge': ['es.scharge', '1', { rv: '4.4270939064e-8[C/m^3]' }],
  'fixed-voltage': ['es.pot', '4', { V0: '1[V]' }],
  'inward-current': ['ec.ncd', '4', { Jn: '50[A/m^2]' }],
}[scenario]
const graded = scenario === 'graded-plates'
const planarES = graded || scenario === 'plane-es'
const joule = scenario === 'radial-joule' || scenario === 'plane-joule'
const ech = heated || scenario === 'ech'
const winding = scenario === 'winding'
const axial = [
  'coaxial',
  'annular-current',
  'radial-joule',
  'winding',
  'radial-heat',
  'radial-pde',
  'radial-species',
].includes(scenario)
const physics =
  {
    average: 'current',
    concentration: 'faraday',
    polarization: 'cd',
    competing: 'cd',
    film: 'cd',
    galvanostatic: 'cd',
    'heated-stack': 'cd',
    stack: 'cd',
    polishing: 'cd',
    motion: 'cd',
    ech: 'cd',
    spring: 'solid',
    rotation: 'plane-stress',
    'advected-heat': 'ht',
    radiation: 'ht',
    'radial-heat': 'ht',
    'plane-heat': 'ht',
    winding: 'mf',
    coaxial: 'es',
    'open-flow': 'spf',
    'isolated-sphere': 'es',
    'surface-charge': 'es',
    'space-charge': 'es',
    'fixed-voltage': 'es',
    'inward-current': 'ec',
    'graded-plates': 'es',
    'plane-es': 'es',
    'annular-current': 'ec',
    'radial-joule': 'ec',
    'plane-joule': 'ec',
    'radial-pde': 'pde',
    'plane-pde': 'pde',
    'radial-species': 'tds',
    'mapped-layer': 'tds',
    levelling: 'tds',
    'diffusion-layer': 'tds',
    'plane-species': 'tds',
  }[scenario] || scenario
if (!root || existsSync(root)) throw Error('Use an unused directory')
const browser = await chromium.launch({
  chromiumSandbox: true,
  headless: true,
  args: ['--use-angle=swiftshader'],
})
const host = await start([root, '--cad'])
let page
try {
  page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(15000)
  page.on('pageerror', (e) => console.error(e.message))
  await page.goto(host.origin)
  const panel = page.locator('.scientificInputs')
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const menu = async (group, command) => {
    if (group === 'Physics' && command.startsWith('input-')) {
      await page.keyboard.press('Control+k')
      await page.locator('.commandMenu input').fill(command)
    } else {
      await page.locator('[data-main="' + group + '"]').click()
    }
    if (group === 'Physics' && command.startsWith('add-')) {
      const coupling = command.startsWith('add-mp.')
      await page
        .locator('.commandMenu [data-command="add-' + (coupling ? 'coupling' : 'physics') + '-picker"]')
        .click()
      const picker = page.getByRole('dialog', {
        name: coupling ? 'Add Multiphysics Coupling' : 'Add Physics',
      })
      const row = picker.locator('[data-physics="' + command.slice(4) + '"]').locator('..')
      await row.getByRole('checkbox').check()
      await picker
        .getByRole('button', { name: coupling ? 'Add coupling' : 'Add interface', exact: true })
        .click()
    } else await page.locator('.commandMenu [data-command="' + command + '"]').click()
  }
  let rev = 1
  const saved = async () => {
    await page
      .locator('footer')
      .getByText('r' + ++rev + ' saved', { exact: false })
      .waitFor()
  }
  const patch = physics === 'plane-stress' || physics === 'plane-strain'
  const bendingModes = physics === 'plate-modes'
  const plate = bendingModes || physics === 'plate'
  const skin = physics === 'skin'
  const ac = physics === 'circuit-ac'
  const rl = physics === 'circuit-rl'
  const massive = physics === 'massive'
  const circuit = massive || ac || rl || physics === 'circuit'
  const magnet = circuit || skin || physics === 'mf'
  const ras = physics === 'sst' || physics === 'foam-ke'
  const foam = ras || physics === 'openfoam'
  const ke = physics === 'k-epsilon' || foam
  const planar =
    stack ||
    layer ||
    !!prescribed ||
    planarES ||
    joule ||
    moving ||
    ech ||
    scenario === 'plane-pde' ||
    scenario === 'plane-species' ||
    forced ||
    sectionHeat ||
    axial ||
    ke ||
    magnet ||
    plate ||
    patch ||
    physics === 'duct2d'
  const acoustic = physics === 'duct2d' || physics === 'acpr'
  const controlled = physics === 'current'
  const electrode = controlled || physics === 'cd'
  const buoyancy = physics === 'buoyancy'
  const cell = physics === 'faraday'
  const ions = cell || physics === 'ions'
  const transport = physics === 'transport'
  const convection = buoyancy || physics === 'convection'
  const expansion = physics === 'expansion'
  const pulse = physics === 'pulse'
  const decay = physics === 'decay'
  const dynamic = physics === 'dynamics'
  const harmonic = physics === 'freq'
  const finite = physics === 'stretch'
  const loaded = ['prestress', 'buckling'].includes(physics)
  const modal = bendingModes || physics === 'eigen' || loaded
  const findPhysics = async (query, command) => {
    await menu('Physics', 'physics')
    await panel.getByLabel('Find physics').fill(query)
    const item = panel.locator('.physicsBrowser [data-command="' + command + '"]')
    await item.scrollIntoViewIfNeeded()
    if (command === 'add-cd') await page.screenshot({ path: root + '-search.png' })
    await item.click()
  }
  if (magnet && !axial) await menu('Physics', 'add-mf')
  else if (plate) await menu('Physics', 'add-plate')
  else if (planar) {
    await button(axial ? 'Axisymmetric component' : '2D component').click()
    await saved()
    await menu(
      'Physics',
      ['ec', 'es', 'cd', 'pde', 'tds'].includes(physics) || forced || axial || joule || sectionHeat
        ? 'add-' + physics
        : ke
          ? 'add-spf'
          : patch
            ? 'add-solid'
            : 'add-acpr',
    )
  } else if (ions) await menu('Physics', 'add-cd')
  else if (controlled) await findPhysics('Butler', 'add-cd')
  else
    await menu(
      'Physics',
      'add-' +
        (electrode
          ? 'cd'
          : expansion
            ? 'solid'
            : pulse || convection || transport
              ? 'spf'
              : decay
                ? 'tds'
                : dynamic || harmonic || modal || finite
                  ? 'solid'
                  : physics),
    )
  await saved()
  if (circuit) {
    await findPhysics('Electrical Circuit', 'add-cir')
    await saved()
  }
  await page.locator('[data-tag=geom1]').click()
  if (isolated) {
    for (const radius of ['0.2[m]', '0.1[m]']) {
      await page.locator('[data-tag=geom1]').click()
      await page.locator('[data-kind="geom.sphere"]').click()
      await page.locator('#cad-r').fill(radius)
      await button('Add feature').click()
      await saved()
    }
    await page.locator('[data-tag=geom1]').click()
    await page.locator('[data-kind="geom.difference"]').click()
    await page.locator('.operandBox.input').getByRole('checkbox').first().check()
    await page.locator('.operandBox.tools').getByRole('checkbox').last().check()
    await button('Add feature').click()
    await saved()
  } else if (stack) {
    for (const [h, y] of [
      ['1[mm]', '-1[mm]'],
      ['5[mm]', '0'],
    ]) {
      await page.locator('[data-tag=geom1]').click()
      await page.locator('[data-kind="geom.rectangle"]').click()
      for (const [key, value] of Object.entries({ w: '10[mm]', h, y }))
        await page.locator('#cad-' + key).fill(value)
      await button('Add feature').click()
      await saved()
    }
    await page.locator('[data-tag=geom1]').click()
    await page.locator('[data-kind="geom.union"]').click()
    const inputs = page.locator('.operandBox.input').getByRole('checkbox')
    for (let i = 0; i < 2; i++) await inputs.nth(i).check()
    await button('Add feature').click()
    await saved()
  } else if (wavy) {
    for (const kind of ['paramcurve', 'polygon', 'tosolid']) {
      await page.locator('[data-tag=geom1]').click()
      await page.locator('[data-kind="geom.' + kind + '"]').click()
      if (kind === 'paramcurve') {
        await page.locator('#cad-xexpr').fill('200[um]*s')
        await page.locator('#cad-yexpr').fill(polish ? '5[um]*cos(2*pi*s)' : '1[um]*cos(2*pi*s)')
        await page.locator('#cad-npts').fill(polish ? '61' : '121')
      } else if (kind === 'polygon') {
        await page.locator('#cad-ptype').selectOption('open')
        await page.locator('#cad-xs').fill('200[um] 200[um] 0 0')
        await page
          .locator('#cad-ys')
          .fill(polish ? '5[um] 300[um] 300[um] 5[um]' : '1[um] 50[um] 50[um] 1[um]')
      } else {
        const inputs = page.locator('.cadField').filter({ hasText: 'Input objects' }).getByRole('checkbox')
        for (let i = 0; i < 2; i++) await inputs.nth(i).check()
      }
      await button('Add feature').click()
      await saved()
    }
  } else {
    await page.locator(planar ? '[data-kind="geom.rectangle"]' : '[data-kind="geom.block"]').click()
    for (const [k, v] of Object.entries({
      ...(axial ? { x: '10[mm]' } : {}),
      w:
        joule || (axial && physics !== 'pde') || sectionHeat
          ? '10[mm]'
          : ras
            ? '800[mm]'
            : ke
              ? '100[mm]'
              : cell
                ? '2[um]'
                : ions
                  ? '1[mm]'
                  : acoustic
                    ? '1[m]'
                    : electrode
                      ? '200[um]'
                      : buoyancy
                        ? '10[mm]'
                        : '40[mm]',
      d: cell ? '2[um]' : ions ? '40[um]' : acoustic ? '50[mm]' : electrode ? '100[um]' : '10[mm]',
      h: cell
        ? '2[um]'
        : ions
          ? '40[um]'
          : acoustic
            ? '50[mm]'
            : electrode
              ? '100[um]'
              : buoyancy
                ? '40[mm]'
                : '10[mm]',
    }))
      if (!planar || k !== 'd')
        await page
          .locator('#cad-' + k)
          .fill(
            layer
              ? k === 'w'
                ? '200[um]'
                : '50[um]'
              : moving
                ? k === 'w'
                  ? '200[um]'
                  : '300[um]'
                : ech
                  ? k === 'w'
                    ? '5[mm]'
                    : '10[mm]'
                  : winding
                    ? v
                    : circuit
                      ? '20[mm]'
                      : magnet
                        ? skin || k === 'w'
                          ? '100[mm]'
                          : '50[mm]'
                        : plate
                          ? '1[m]'
                          : v,
          )
    await button('Add feature').click()
    await saved()
  }
  await button('Build all · F8').click()
  await page
    .locator('.caption')
    .filter({ hasText: 'r' + rev + ' ' })
    .waitFor({ timeout: 90000 })
  if (ions || transport) {
    await menu('Physics', 'add-tds')
    await saved()
  }
  if (joule || ech || expansion || convection) {
    for (const action of [
      'add-ht',
      joule ? 'add-mp.jh' : ech ? 'add-mp.ech' : convection ? 'add-mp.nitf' : 'add-mp.te',
    ]) {
      await menu('Physics', action)
      await saved()
    }
  }
  if (ech) {
    await menu('Physics', 'input-mp.ech')
    await panel.getByLabel('Feature formulation').selectOption('electrolyte')
    await button('Apply input').click()
    await saved()
  }
  if (buoyancy) {
    await menu('Physics', 'input-mp.nitf')
    await panel.getByLabel('Feature formulation').selectOption('boussinesq')
    await panel.getByLabel('Value Tref', { exact: true }).fill('300[K]')
    await button('Apply input').click()
    await saved()
  }
  const pde = physics === 'pde'
  const species = decay || physics === 'tds'
  if (pde) await menu('Physics', 'input-pde.cfeq')
  else if (species) await menu('Physics', 'input-tds.tp')
  else {
    await menu('Materials', 'input-material')
    if (!stack && (await panel.getByLabel('Native targets').inputValue()) !== '1')
      throw Error('Expected sole domain')
  }
  const library = page.getByRole('dialog', { name: 'Material Library' })
  if (
    expansion ||
    ions ||
    transport ||
    convection ||
    pulse ||
    pde ||
    species ||
    dynamic ||
    harmonic ||
    magnet ||
    plate ||
    patch ||
    spring ||
    finite ||
    modal ||
    ke ||
    ['duct2d', 'acpr', 'current', 'cd', 'es', 'ec', 'spf', 'ht'].includes(physics)
  ) {
    if (species) await panel.getByLabel('Feature formulation').selectOption('galerkin')
    else if (polish) {
      const bath = 'Phosphoric-sulfuric acid (EP, typical)'
      await library.getByLabel('Search materials').fill('Phosphoric')
      await library.getByRole('button', { name: bath, exact: true }).click()
      await library.getByRole('button', { name: 'Use ' + bath, exact: true }).click()
    } else if (!pde) await library.getByLabel('Close material library').click()
    if (stack) {
      await panel.getByLabel('Native targets').fill('1')
      await panel.getByLabel('Value sigma', { exact: true }).fill(heated ? '10[S/m]' : '1[S/m]')
      if (heated)
        for (const [key, value] of Object.entries({ k: '1', rho: '1000', Cp: '4180' }))
          await panel.getByLabel('Value ' + key, { exact: true }).fill(value)
      await button('Apply input').click()
      await saved()
      await menu('Materials', 'input-material')
      await library.getByLabel('Close material library').click()
      await panel.getByLabel('Native targets').fill('2')
    }
    const electrostatic = physics === 'es'
    const flow = ke || transport || convection || pulse || physics === 'spf'
    const transient = physics === 'ht' && !radiation && !forced
    const material = joule
      ? { sigma: '80[S/m]', k: '1', rho: '1000', Cp: '1000' }
      : moving
        ? { sigma: '10[S/m]' }
        : ech
          ? { sigma: '20[S/m]', k: heated ? '1' : '0.6', rho: '1000', Cp: '4180' }
          : ke
            ? { rho: '998.2', mu: '1.002e-3' }
            : cell
              ? { sigma: '20[S/m]' }
              : ions
                ? { sigma: '1[S/m]' }
                : acoustic
                  ? { rho: '1.204', c: '343.2[m/s]' }
                  : pde
                    ? {
                        c: '1e-3[m^2/s]',
                        a: '0',
                        f: '0',
                        da: '1',
                        bx: '0',
                        by: '0',
                        ...(planar ? {} : { bz: '0' }),
                      }
                    : convection
                      ? {
                          rho: '1000',
                          mu: '0.01',
                          Cp: '1000',
                          k: '10',
                          ...(buoyancy ? { alpha: '1e-4[1/K]' } : {}),
                        }
                      : expansion
                        ? { E: '200[GPa]', nu: '0.25', rho: '7850', k: '50', Cp: '480', alpha: '1e-5[1/K]' }
                        : species
                          ? {
                              D: layer ? '1e-9[m^2/s]' : '1e-6[m^2/s]',
                              ux: '0',
                              uy: '0',
                              ...(planar ? {} : { uz: '0' }),
                            }
                          : dynamic || harmonic
                            ? { E: '200[GPa]', nu: '0', rho: '7850' }
                            : finite
                              ? { E: '1[MPa]', nu: '0', rho: '1000' }
                              : modal
                                ? { E: '200[GPa]', nu: '0.3', rho: '7850' }
                                : forced || transient || radiation
                                  ? { rho: '1000', Cp: '1000', k: '10' }
                                  : flow
                                    ? { rho: '1000', mu: '0.01' }
                                    : electrostatic
                                      ? { epsr: isolated ? '1' : '4' }
                                      : { sigma: electrode ? '20[S/m]' : '2[S/m]' }
    const elastic = { E: '200[GPa]', nu: '0.25', rho: '7850' }
    for (const [k, v] of Object.entries(
      polish
        ? {}
        : spring || rotating
          ? { E: spring ? '40[GPa]' : '200[GPa]', nu: '0', rho: '7850' }
          : magnet
            ? { mur: '1', sigma: '5.998e7[S/m]' }
            : plate
              ? { E: '70[GPa]', nu: '0.3', rho: '2700' }
              : patch
                ? elastic
                : material,
    ))
      await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
    await button('Apply input').click()
    await saved()
    if (flow && !foam) {
      await page.locator('[data-tag=spf]').click()
      await panel.getByLabel('Flow formulation', { exact: true }).selectOption(ke ? 'k_epsilon' : 'stokes')
      await button('Apply formulation').click()
      await saved()
    }
    if (finite) {
      await page.locator('[data-tag=lemm1]').click()
      await panel.getByLabel('Structural kinematics').selectOption('finite-deformation')
      await saved()
      await page.locator('[data-tag=lemm1]').click()
      await panel.getByText(/Saint Venant–Kirchhoff elasticity uses/).waitFor()
    }
    if (patch) {
      await page.locator('[data-tag=lemm1]').click()
      const formulation = panel.getByLabel('Structural kinematics')
      if ((await formulation.inputValue()) !== 'plane-strain') throw Error('Incorrect planar default')
      if (physics === 'plane-stress') {
        await formulation.selectOption(physics)
        await saved()
      }
    }
    const coil = winding
      ? [['mf.ecd', '1', { Jz: '5[A/mm^2]' }]]
      : circuit
        ? [
            [
              'mf.coil',
              '1',
              massive ? { cross_section: '4[cm^2]' } : { N: '100', cross_section: '4[cm^2]' },
            ],
            ['cir.resistor', '', { R: massive ? '0.001[ohm]' : '10[ohm]' }],
            ['cir.vsource', '1', { V0: '1[V]' }],
          ]
        : skin
          ? [['mf.pot', '1', { A0: '1[Wb/m]' }]]
          : [['mf.coil', '1', { I: '5[A]', N: '100', cross_section: '1[cm^2]' }]]
    const midsurface = [
      ['plate.lemm', '', { h: '10[mm]' }],
      [bendingModes ? 'plate.simple' : 'plate.clamped', '1 2 3 4', {}],
      ...(bendingModes ? [] : [['plate.load', '1', { q: '1[kPa]' }]]),
    ]
    const supports = rotating
      ? [
          ['solid.roller', '1 2', {}],
          ['solid.rotframe', '1', { omega: '1000[rad/s]', x0: '0', y0: '0' }],
        ]
      : spring
        ? [
            ['solid.disp', '1', { ux: '1[um]', uy: '0', uz: '0' }],
            ['solid.spring', '6', { k: '1e12[N/m^3]' }],
          ]
        : [
            ['solid.disp', '1', { ux: '0' }],
            ['solid.disp', '2', { uy: '0' }],
            ['solid.bload', '4', { Fx: '1[MPa]', Fy: '0' }],
          ]
    const bulk = concentration ? '100[mol/m^3]' : '665.7120454728689[mol/m^3]'
    const reaction = [
      ['cd.pot', '6', { phil0: '0[V]' }],
      [
        'cd.es',
        '1',
        concentration
          ? {
              phis: '0.04[V]',
              Eeq: '0',
              aa: '.5',
              ac: '.5',
              T: '298.15[K]',
              i0: '50[A/m^2]',
              CO: '2.5',
              CR: 'c/100[mol/m^3]',
            }
          : {
              phis: '0.02[V]',
              Eeq: '0',
              aa: '0.5',
              ac: '0.5',
              T: '298.15[K]',
              i0: '34256.77216199163[A/m^2]',
            },
      ],
      ['tds.tp', '', { D: '1e-9[m^2/s]', ux: '0', uy: '0', uz: '0' }],
      ['tds.init', '', { c0: bulk }],
      ['tds.conc', '6', { c0: bulk }],
      ['tds.esc', '1', concentration ? { nu: '1', nel: '2' } : { nel: '2', cb: bulk }],
    ]
    const assignments = stack
      ? [
          ...(heated ? [['ht.temperature', '2 5', { T0: '293.15[K]' }]] : []),
          ['cd.electrode', '1', {}],
          ['cd.epot', '2', { phis0: heated ? '1.5[V]' : '0.5[V]' }],
          ['cd.pot', '5', { phil0: '0' }],
          ['cd.ies', '4', { Eeq: '0', i0: '20[A/m^2]', aa: '.5', ac: '.5', T: '298.15[K]' }],
        ]
      : ions
        ? [
            ['cd.pot', '1', { phil0: '0[V]' }],
            ['cd.pot', '6', { phil0: '50[mV]' }],
            ['tds.tp', '', { D: '1e-9[m^2/s]', z: '-2', Tm: '298.15[K]' }],
            ['tds.conc', '1', { c0: '1' }],
            ['tds.conc', '6', { c0: '2' }],
          ]
        : acoustic
          ? [
              ['acpr.pressure', '1', { p0: '1[Pa]' }],
              ['acpr.soft', planar ? '4' : '6', {}],
            ]
          : moving
            ? [
                ['cd.pot', '3', { phil0: polish || galvanostatic ? '0' : '-0.05[V]' }],
                ['cd.sym', polish ? '2 4' : '1 4', {}],
                [
                  'cd.es',
                  polish ? '1' : '2',
                  {
                    ...(polish
                      ? { phis: '.05[V]', iavg: '2000[A/m^2]' }
                      : galvanostatic
                        ? {
                            phis: '.03[V]',
                            iavg: '1000[A/m^2]',
                            i_after: '200[A/m^2]',
                            pulse_end: '100[s]',
                          }
                        : { phis: '0' }),
                    Eeq: '0',
                    M: '55.845[g/mol]',
                    nel: '2',
                    rhom: polish ? '7930[kg/m^3]' : '7870[kg/m^3]',
                    eff: '1',
                  },
                ],
              ]
            : ech
              ? [
                  ['cd.pot', '3', { phil0: '0' }],
                  [
                    'cd.es',
                    '2',
                    { phis: '2[V]', Eeq: '0', aa: '.5', ac: '.5', i0: '50[A/m^2]', T: '298.15[K]' },
                  ],
                  ['ht.temperature', '2 3', { T0: '293.15[K]' }],
                ]
              : electrode
                ? [
                    ['cd.pot', '6', { phil0: '0[V]' }],
                    [
                      'cd.es',
                      '1',
                      polarization
                        ? { phis: '.3[V]', Eeq: '0', iexpr: '100[A/m^2]*sinh(eta/0.05[V])' }
                        : {
                            ...(film
                              ? { phis: '.25[V]', Rfilm: '2e-5[ohm*m^2]' }
                              : controlled
                                ? average
                                  ? { iavg: '400[A/m^2]', phis: '0[V]' }
                                  : { Iset: '4e-6[A]', phis: '0[V]' }
                                : { phis: competing ? '0.2[V]' : '0.1[V]' }),
                            Eeq: '0[V]',
                            aa: '0.5',
                            ac: '0.5',
                            i0: '50[A/m^2]',
                            T: '298.15[K]',
                          },
                    ],
                  ]
                : pde
                  ? [
                      ['pde.dir', '1', { r: '0' }],
                      [
                        'pde.flux',
                        planar ? '4' : '6',
                        {
                          g: axial ? String(0.01 + 0.001 / (0.05 * Math.log(5))) + '[m/s]' : '0.035[m/s]',
                          q: '0.01[m/s]',
                        },
                      ],
                    ]
                  : expansion
                    ? [
                        ['mp.te', '', { Tref: '303.15[K]' }],
                        ['solid.disp', '1 2 3 4 5 6', { ux: '1e-6[m]', uy: '0', uz: '0' }],
                        ['ht.temperature', '1', { T0: '313.15[K]' }],
                      ]
                    : decay
                      ? [
                          ['tds.init', '', { c0: '1[mol/m^3]' }],
                          ['tds.reac', '1', { k: '1[1/s]', R0: '0' }],
                        ]
                      : layer
                        ? [
                            ['tds.conc', wavy ? '1' : '2', { c0: '1000[mol/m^3]' }],
                            ['tds.conc', '3', { c0: '0' }],
                            ['tds.sym', wavy ? '2 4' : '1 4', {}],
                          ]
                        : species
                          ? [
                              ['tds.conc', '1', { c0: '1[mol/m^3]' }],
                              ['tds.conc', planar ? '4' : '6', { c0: '1[mol/m^3]' }],
                              ['tds.reac', '1', { k: '0.01[1/s]', R0: '0.01[mol/(m^3*s)]' }],
                            ]
                          : dynamic || harmonic
                            ? [
                                ['solid.fixed', '1', {}],
                                ['solid.bload', '6', { Fx: '1[MPa]' }],
                                ['solid.damp', '1', { alpha: '10[1/s]', beta: '0.000001[s]' }],
                              ]
                            : finite
                              ? [
                                  ['solid.fixed', '1', {}],
                                  ['solid.bload', '6', { Fx: '115500[Pa]' }],
                                ]
                              : modal
                                ? [
                                    ['solid.fixed', '1', {}],
                                    ...(loaded ? [['solid.bload', '6', { Fx: '-1[MPa]' }]] : []),
                                  ]
                                : forced
                                  ? [
                                      ['ht.temperature', '1', { T0: '300[K]' }],
                                      ['ht.temperature', '4', { T0: '400[K]' }],
                                      ['ht.fluid', '1', { ux: '1[mm/s]', uy: '0' }],
                                    ]
                                  : radiation
                                    ? [
                                        ['ht.heatflux', '1', { q0: '313.28818664975[W/m^2]' }],
                                        ['ht.radiation', '6', { eps: '0.8', Tamb: '300[K]' }],
                                      ]
                                    : transient
                                      ? [
                                          ['ht.init', '', { T0: '300[K]' }],
                                          ['ht.source', '1', { Q0: '2e6[W/m^3]' }],
                                        ]
                                      : pulse || convection || transport
                                        ? [
                                            ['spf.inlet', buoyancy ? '3' : '1', { U0: '0.001[m/s]' }],
                                            ['spf.outlet', buoyancy ? '4' : '6', { p0: '1[Pa]' }],
                                            ['spf.wall', buoyancy ? '1,2,5,6' : '2,3,4,5', {}],
                                          ]
                                        : openFlow
                                          ? [
                                              ['spf.symmetry', '2 3 4 5', {}],
                                              ['spf.inlet', '1', { volume_rate: '1e-7[m^3/s]' }],
                                              ['spf.open', '6', {}],
                                            ]
                                          : flow
                                            ? [
                                                [
                                                  'spf.gravity',
                                                  '1',
                                                  { gx: '-9.81[m/s^2]', gy: '0', gz: '0' },
                                                ],
                                                ['spf.outlet', '6', { p0: '1[Pa]' }],
                                              ]
                                            : [
                                                [physics + '.ground', '1', {}],
                                                [
                                                  electrostatic ? 'es.terminal' : 'ec.pot',
                                                  planarES || axial || joule ? '4' : '6',
                                                  joule ? { V0: '1[V]' } : {},
                                                ],
                                              ]
    if (isolated)
      assignments.splice(
        0,
        assignments.length,
        ['es.terminal', '2', { V0: '1[V]' }],
        ['es.infinity', '1', {}],
      )
    if (prescribed) assignments.splice(1, 1, prescribed)
    if (joule) assignments.push(['ht.temperature', '1 4', { T0: '300[K]' }])
    if (transport)
      assignments.push(
        ['tds.tp', '', { D: '1e-5[m^2/s]' }],
        ['tds.conc', '1', { c0: '1' }],
        ['tds.conc', '6', { c0: '0' }],
        ['tds.reac', '1', { k: '0', R0: '-0.025[mol/(m^3*s)]' }],
      )
    if (competing) assignments.push(['cd.er', '', { Eeq: '.04[V]', i0: '20[A/m^2]', Aa: '.1[V]' }])
    if (buoyancy) assignments.push(['ht.temperature', '3', { T0: '310[K]' }])
    else if (convection)
      assignments.push(
        ['ht.temperature', '1', { T0: '300[K]' }],
        ['ht.source', '1', { Q0: '1e5[W/m^3]' }],
        ['ht.heatflux', '6', { q0: '1000[W/m^2]' }],
      )
    for (const [kind, id, fields] of [
      ...(foam
        ? [
            [
              'spf.inlet',
              '1',
              { U0: ras ? String((40000 * 1.002e-3) / 998.2 / 0.01) + '[m/s]' : '0.001[m/s]' },
            ],
            ['spf.outlet', '4', { p0: '0[Pa]' }],
          ]
        : ke
          ? [
              [
                'spf.init',
                '',
                {
                  ux: '0',
                  uy: '0',
                  p0: '0',
                  k0: '0.375[m^2/s^2]',
                  ep0: String((0.09 ** 0.75 * 0.375 ** 1.5) / 0.005) + '[m^2/s^3]',
                },
              ],
              ['spf.inlet', '1', { U0: '10[m/s]', turb_I: '0.05', turb_L: '5[mm]' }],
              ['spf.outlet', '4', { p0: '0[Pa]' }],
              ['spf.wall', '2 3', { delta_w: '0.2[mm]' }],
            ]
          : magnet
            ? coil
            : plate
              ? midsurface
              : patch || spring
                ? supports
                : cell
                  ? reaction
                  : assignments),
      [
        'mesh.size',
        '',
        layer
          ? { hmax: '10[um]', hmin: '5[um]', hcurve: '0.2' }
          : forced
            ? { hmax: '1[mm]', hmin: '0.5[mm]', hcurve: '0.2' }
            : axial
              ? { hmax: '0.5[mm]', hmin: '0.25[mm]', hcurve: '0.2' }
              : ke
                ? { hmax: '1.5[mm]', hmin: '0.3[mm]', hcurve: '0.3' }
                : {},
      ],
    ]) {
      if ((foam || mapped) && kind === 'mesh.size') continue
      if (controlled && kind === 'cd.es')
        await findPhysics(average ? 'Average current density' : 'Total current', 'input-cd.es')
      else await menu(kind === 'mesh.size' ? 'Mesh' : 'Physics', 'input-' + kind)
      if (massive && kind === 'mf.coil')
        await panel.getByLabel('Feature formulation').selectOption('massive')
      if (kind === 'cd.ies')
        await panel.getByLabel('Feature formulation').selectOption(heated ? 'bv' : 'linear')
      if (kind === 'cd.es')
        await panel
          .getByLabel('Feature formulation')
          .selectOption(
            concentration
              ? 'bv_conc'
              : polarization
                ? 'expr'
                : film
                  ? 'film_bv'
                  : moving
                    ? polish
                      ? 'moving_avg_primary'
                      : galvanostatic
                        ? 'moving_pulse_primary'
                        : 'moving_primary'
                    : competing || ech
                      ? 'bv'
                      : controlled
                        ? average
                          ? 'avg_bv'
                          : 'current_bv'
                        : 'linear',
          )
      if (isolated && kind === 'mesh.size') {
        await panel.getByLabel('Value hmin', { exact: true }).fill('12.5[mm]')
        await panel.getByLabel('Value hmax', { exact: true }).fill('25[mm]')
        await panel.getByLabel('Value hcurve', { exact: true }).fill('0.2')
      }
      if (ions && kind === 'mesh.size') {
        await panel.getByLabel('Value hmin', { exact: true }).fill(cell ? '0.25[um]' : '8[um]')
        await panel.getByLabel('Value hmax', { exact: true }).fill(cell ? '0.5[um]' : '16[um]')
      }
      if (magnet && !winding && kind === 'mesh.size') {
        await panel.getByLabel('Value hmax', { exact: true }).fill('5[mm]')
        await panel.getByLabel('Value hmin', { exact: true }).fill('2.5[mm]')
      }
      if (plate && kind === 'mesh.size') {
        await panel.getByLabel('Value hmax', { exact: true }).fill('25[mm]')
        await panel.getByLabel('Value hmin', { exact: true }).fill('12.5[mm]')
      }
      if (acoustic && kind === 'mesh.size') {
        await panel.getByLabel('Value hmax', { exact: true }).fill('30[mm]')
        await panel.getByLabel('Value hmin', { exact: true }).fill('15[mm]')
      }
      if (electrode && kind === 'mesh.size') {
        await panel
          .getByLabel('Value hmin', { exact: true })
          .fill(moving ? '12.5[um]' : stack || ech ? '0.25[mm]' : '25[um]')
        await panel
          .getByLabel('Value hmax', { exact: true })
          .fill(moving ? '25[um]' : stack || ech ? '0.5[mm]' : '50[um]')
      }
      if (kind === 'solid.disp')
        await panel.getByLabel('Feature formulation').selectOption(patch ? (id === '1' ? 'x' : 'y') : 'xyz')
      if (kind === 'ht.heatflux') await panel.getByLabel('Feature formulation').selectOption('general')
      if (kind === 'tds.tp')
        await panel
          .getByLabel('Feature formulation')
          .selectOption(cell ? 'galerkin' : ions ? 'migration' : 'flow_supg')
      if (kind === 'tds.esc')
        await panel.getByLabel('Feature formulation').selectOption(concentration ? 'faraday' : 'nernst')
      if (openFlow && kind === 'spf.inlet')
        await panel.getByLabel('Feature formulation').selectOption('volume_rate')
      if (!ke && kind === 'spf.wall') await panel.getByLabel('Feature formulation').selectOption('slip')
      if (id) await panel.getByLabel('Native targets').fill(id)
      for (const [k, v] of Object.entries(fields))
        await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
      await button('Apply input').click()
      await saved()
    }
    if (mapped) {
      await menu('Mesh', 'input-mesh.mapped')
      await button('Apply input').click()
      await saved()
      for (const [edges, count] of [
        ['1 3', polish ? '20' : '40'],
        ['2 4', polish ? '16' : '24'],
      ]) {
        await menu('Mesh', 'input-mesh.distribution')
        await panel.getByLabel('Native targets').fill(edges)
        await panel.getByLabel('Value n', { exact: true }).fill(count)
        await panel.getByLabel('Value ratio', { exact: true }).fill('1')
        await button('Apply input').click()
        await saved()
      }
    }
    if (graded) {
      await menu('Mesh', 'input-mesh.distribution')
      await panel.getByLabel('Feature formulation').selectOption('reverse_geometric')
      await panel.getByLabel('Native targets').fill('2 3')
      await panel.getByLabel('Value n', { exact: true }).fill('20')
      await panel.getByLabel('Value ratio', { exact: true }).fill('2')
      await button('Apply input').click()
      await saved()
    }
    await menu(
      'Study',
      ac || skin || acoustic || harmonic
        ? 'add-freq'
        : modal
          ? 'add-eigen'
          : layer || moving || rl || transient || dynamic || decay
            ? 'add-time'
            : 'add-stationary',
    )
    await saved()
    if (heated) {
      await menu('Study', 'solver-settings')
      await panel.getByText(/Stationary coupling ·/).click()
      await panel.getByLabel('Maximum coupling iterations').fill('80')
      await panel.getByLabel('Coupling tolerance').fill('1e-9')
      await panel.getByLabel('Coupling relaxation').fill('1')
      await button('Apply coupling').click()
      await saved()
      await menu('Study', 'solver-settings')
      const cd = panel
        .locator('details')
        .filter({ has: page.locator('summary').filter({ hasText: /Current Distribution/ }) })
        .last()
      const summary = cd.locator(':scope > summary')
      if (!(await cd.evaluate((el) => el.open))) await summary.click()
      await cd.getByText('Nonlinear convergence').click()
      await cd.locator('details').getByLabel('Relative tolerance').fill('1e-11')
      await cd.getByText('Apply solver').click()
      await saved()
    }
    if (pulse) {
      await page.locator('[data-tag=std1]').first().click()
      await panel.getByText('Passive particle · off', { exact: true }).click()
      const mode = panel.getByLabel('Release from')
      const input = (name) => panel.locator('input[name="' + name + '"]')
      await mode.selectOption('line')
      await input('x').fill('0.0125')
      await input('yEnd').fill('0.0075')
      await input('count').fill('5')
      await panel.getByLabel('Sampling').selectOption('random')
      await mode.selectOption('point')
      await input('x').fill('0.0001')
      await mode.selectOption('region')
      await input('x').fill('0.0015')
      await mode.selectOption('line')
      assert.equal(await input('x').inputValue(), '0.0125')
      assert.equal(await input('yEnd').inputValue(), '0.0075')
      assert.equal(await input('count').inputValue(), '5')
      assert.equal(await panel.getByLabel('Sampling').inputValue(), 'random')
      await mode.selectOption('point')
      assert.equal(await input('x').inputValue(), '0.0001')
      await mode.selectOption('inlet')
      for (const [name, v] of Object.entries({
        count: '6',
        pulses: '2',
        period: '5',
        seed: '42',
        duration: '45',
        step: '0.5',
      }))
        await panel.locator('input[name="' + name + '"]').fill(v)
      await panel.getByLabel('Integrate pressure over time').check()
      await panel.getByText(/1080 of 8192/).waitFor()
      await button('Save release').click()
      await saved()
    }
    if (ac || skin || acoustic || harmonic) {
      await page.locator('[data-tag=std1]').first().click()
      await panel
        .getByLabel('Frequencies (Hz)')
        .fill(
          ac
            ? '50[Hz]\n100[Hz]'
            : skin
              ? '50[Hz]\n500[Hz]'
              : acoustic
                ? '100[Hz]\n200[Hz]'
                : '1[Hz]\n1[kHz]',
        )
      await button('Apply frequencies').click()
      await saved()
    }
    if (modal) {
      await page.locator('[data-tag=std1]').first().click()
      if (loaded) await panel.getByRole('combobox', { name: 'Analysis' }).selectOption(physics)
      await panel.getByLabel('Number of modes').fill('4')
      await button('Apply modal settings').click()
      await saved()
    }
    if (dynamic) {
      await page.locator('[data-tag=std1]').first().click()
      await panel.getByLabel('Output interval').fill('1e-5[s]')
      await panel.getByLabel('Sinusoidal drive (Hz)').fill('2[kHz]')
      await panel.getByLabel('Substeps').fill('2')
      await button('Apply time settings').click()
      await saved()
    }
    if (rl) {
      await page.locator('[data-tag=std1]').first().click()
      await panel.getByLabel('Output interval').fill('50[us]')
      await panel.getByLabel('Number of intervals').fill('10')
      await button('Apply time settings').click()
      await saved()
    }
    if (layer) {
      for (const [edge, law] of [
        [wavy ? '1' : '2', 'flux_speed'],
        ['3', 'mean_speed'],
      ]) {
        await menu('Physics', 'input-dg.pnmv')
        await panel.getByLabel('Feature formulation').selectOption(law)
        await panel.getByLabel('Native targets').fill(edge)
        if (law === 'flux_speed')
          await panel.getByLabel('Value Vm', { exact: true }).fill('7.1e-6[m^3/mol]')
        await button('Apply input').click()
        await saved()
      }
      for (const shortcut of ['Control+z', 'Control+z', 'Control+Shift+z', 'Control+y']) {
        await page.locator('[data-tag=std1]').first().click()
        await page.keyboard.press(shortcut)
        await saved()
      }
      await page.locator('[data-tag=std1]').first().click()
      await panel.getByLabel('Boundary motion', { exact: true }).waitFor()
      await panel.getByLabel('Output interval').fill('10[s]')
      await panel.getByLabel('Number of intervals').fill('2')
      await panel.getByLabel('Substeps').fill('1')
      await button('Apply time settings').click()
      await saved()
    }
    if (moving) {
      await page.locator('[data-tag=std1]').first().click()
      if (galvanostatic) await panel.getByLabel('Boundary motion', { exact: true }).selectOption('euler')
      await panel
        .getByLabel('Output interval')
        .fill(polish ? '60[s]' : galvanostatic ? '100[s]' : '65.26689777357186[s]')
      await panel.getByLabel('Number of intervals').fill(polish ? '3' : galvanostatic ? '2' : '5')
      await panel.getByLabel('Substeps').fill('1')
      await button('Apply time settings').click()
      await saved()
    }
    if (transient || decay) {
      await page.locator('[data-tag=std1]').first().click()
      await panel.getByLabel('Output interval').fill('50[ms]')
      await panel.getByLabel('Substeps').fill('2')
      await button('Apply time settings').click()
      await saved()
    }
    if (foam) {
      await page.locator('[data-tag=std1]').first().click()
      if (!ras && process.env.OPENFOAM_REVIEW_VERSION)
        await panel.getByLabel('Foundation version').selectOption(process.env.OPENFOAM_REVIEW_VERSION)
      if (ras) {
        await page.locator('[data-tag=spf]').click()
        await panel
          .getByLabel('Flow formulation')
          .selectOption('rans')
        await panel.getByLabel('Turbulence model').selectOption(physics === 'sst' ? 'k_omega_sst' : 'k_epsilon')
        await button('Apply formulation').click()
        await saved()
        await page.locator('[data-tag=std1]').first().click()
        if (process.env.OPENFOAM_REVIEW_VERSION)
          await panel.getByLabel('Foundation version').selectOption(process.env.OPENFOAM_REVIEW_VERSION)
        await panel.getByLabel('Specify cell counts').check()
        await panel.getByLabel('X cells').fill('200')
        await panel.getByLabel('Y cells').fill('20')
        await panel.getByLabel('Y expansion ratio').fill('1.2')
      } else await panel.getByLabel('Maximum cell size (m)').fill('0.0005')
      const savedVersion = await panel.getByLabel('Foundation version').inputValue()
      await button('Save OpenFOAM configuration').click()
      await saved()
      await page.reload()
      await page.locator('[data-tag=std1]').first().click()
      const foundation = panel.getByLabel('Foundation version')
      await foundation.waitFor()
      assert.equal(await foundation.inputValue(), savedVersion)
      assert.equal(await button('Discard solver draft').count(), 0)
    } else {
      await page.locator('[data-tag=mesh1]').click()
      await button('Build mesh').click()
      await panel.getByText('Show mesh', { exact: true }).waitFor({ timeout: 90000 })
    }
    await page.locator('[data-tag=std1]').first().click()
    await panel.getByText('Solve', { exact: true }).click()
    const view = panel.getByText(
      magnet
        ? skin || ac
          ? 'View magnetic potential amplitude'
          : 'View magnetic flux density'
        : plate && !modal
          ? 'View plate deflection'
          : acoustic
            ? 'View acoustic pressure amplitude'
            : ech
              ? 'View temperature'
              : electrode
                ? 'View electrolyte potential'
                : pde
                  ? 'View dependent variable u'
                  : species || transport || ions
                    ? 'View concentration'
                    : harmonic
                      ? 'View displacement amplitude'
                      : spring || patch || finite || dynamic
                        ? 'View displacement magnitude'
                        : modal
                          ? 'View mode shape'
                          : joule || ech || forced || radiation || transient || expansion || convection
                            ? 'View temperature'
                            : flow
                              ? 'View pressure'
                              : electrostatic && !prescribed
                                ? 'View unit terminal potential'
                                : 'View electric potential',
      { exact: true },
    )
    const dataset = panel.getByLabel('Dataset', { exact: true })
    await view.or(dataset).first().waitFor({ timeout: polish || ke || isolated ? 240000 : 90000 })
    if (controlled) {
      const text = await panel.getByText(/solved potential/).innerText()
      if (average && !text.includes('target 400 A/m²')) throw Error(text)
      const potential = Number(text.match(/solved potential ([0-9.]+) V/)?.[1])
      if (!Number.isFinite(potential) || Math.abs(potential - 0.111637135714583) > 1e-6) throw Error(text)
    } else if (moving) {
      await panel
        .getByText(
          polish ? /target 2000 A/ : galvanostatic ? /maximum motion 4.412650/ : /maximum motion 19.37439/,
        )
        .waitFor()
    } else if (polarization) {
      await panel.getByText(/current into electrolyte 6.033970e-5 A/).waitFor()
    } else if (competing) {
      await panel.getByText(/current into electrolyte 2.112644e-5 A/).waitFor()
      await panel.getByText(/Current efficiency · 76.8293/).waitFor()
      await panel.getByText(/Dissolution rate · 5.96858e-8/).waitFor()
    } else if (film) {
      await panel.getByText(/current into electrolyte 2.007449e-5 A/).waitFor()
      await panel.getByText(/film drop 0.0401490/).waitFor()
    } else if (heated) {
      await panel.getByText(/current into electrolyte 3.526342e\+1 A\/m/).waitFor()
    } else if (ech) {
      await panel.getByText('306.3633 K', { exact: true }).waitFor()
      await panel.getByText(/6.3424e\+5 … 6.3424e\+5/).waitFor()
      await panel.getByText(/current into electrolyte 1.780784e\+1 A/).waitFor()
    } else if (stack) {
      await panel.getByText(/current into electrolyte 1.972675e\+0 A\/m/).waitFor()
    } else if (electrode) await panel.getByText(/current into electrolyte 1.908938e-6 A/).waitFor()
    if (concentration) await panel.getByText(/current into electrolyte 9.942677e-10 A/).waitFor()
    else if (cell) await panel.getByText(/current into electrolyte 7.619048e-8 A/).waitFor()
    if (isolated) await panel.getByText(/Terminal capacitance · 1\.11[0-9]+e-11 F/).waitFor()
    else if (prescribed) {
      await panel.getByText('Locate extrema').first().click()
      await panel.getByText('1.000000 V', { exact: true }).first().waitFor()
    } else if (planarES) await panel.getByText(/Capacitance per depth · 8.854188e-12 F/).waitFor()
    else if (axial && electrostatic) {
      await panel.getByText(/Full revolution/).waitFor()
      await panel.getByText('Terminal capacitance · 3.210429e-12 F').waitFor()
    } else if (electrostatic) await panel.getByText(/Terminal capacitance · 8.854188e-14 F/).waitFor()
    if (await view.isVisible()) await view.click()
    await page
      .locator('.legend')
      .getByText(
        foam
          ? /^(?:mPa|Pa)$/
          : magnet
          ? skin || ac
            ? 'Wb/m'
            : 'T'
          : acoustic
            ? 'Pa'
            : pde
              ? '1'
              : species || transport || ions
                ? 'mol/m³'
                : (plate && !modal) || spring || patch || dynamic || harmonic || finite
                  ? 'm'
                  : modal
                    ? 'a.u.'
                    : joule || ech || forced || radiation || transient || expansion || convection
                      ? 'K'
                      : flow
                        ? 'Pa'
                        : 'V',
        {
          exact: true,
        },
      )
      .and(page.locator('b'))
      .waitFor({ timeout: 60000 })
    if (heated) {
      const heat = panel.getByLabel('electrolyte_heat extrema')
      await heat.getByText('Locate extrema').click()
      await heat.getByText(/Derived at native nodes/).waitFor()
      await heat.getByText('Plot quantity').click()
      await page.locator('.plotControls').getByText('Electrolyte Joule heating', { exact: true }).waitFor()
      await page.locator('.legend').getByText('W/m^3', { exact: true }).waitFor()
    } else if (stack) {
      const solid = panel.getByLabel('phis extrema')
      await solid.getByText('Locate extrema').click()
      await solid.getByText(/Minimum · /).waitFor()
      await solid.getByText('Plot quantity').click()
      await page.locator('.plotControls').getByText('Electrode potential', { exact: true }).waitFor()
      await page
        .locator('.legend')
        .getByText(/^0\.3027/)
        .waitFor()
    }
    if (moving) {
      const output = panel.getByLabel('Output time')
      await output.selectOption('0')
      await panel.getByText(/maximum motion 0.000000/).waitFor()
      await page.locator('.plotControls').getByText('t = 0 s', { exact: true }).waitFor()
      if (galvanostatic) await panel.getByText(/target 1000 A/).waitFor()
      if (polish) await panel.getByText(/Detrended profile · Ra 3\.1/).waitFor()
      await output.selectOption(polish ? '3' : galvanostatic ? '2' : '5')
      if (polish) await panel.getByText(/peak \/ mean/).waitFor()
      if (galvanostatic) await panel.getByText(/target 200 A/).waitFor()
      await panel
        .getByText(
          polish ? /target 2000 A/ : galvanostatic ? /maximum motion 4.412650/ : /maximum motion 19.37439/,
        )
        .waitFor()
    }
    if (pulse) {
      const results = panel.getByLabel('Particle analysis')
      await results.getByText(/12 released · 100% recovered/).waitFor()
      await results.getByText(/Outlet mean 40 s/).waitFor()
      await results.getByText(/Nominal V.Q · 40 s/).waitFor()
      await results.getByLabel('Trajectory', { exact: true }).selectOption('11')
      await results.getByText('Particle 12 · outlet').waitFor()
      await results.getByText('History · 5.00000 s').waitFor()
      await results.scrollIntoViewIfNeeded()
    }
    if (species || transport || ions) {
      if (layer) {
        for (const i of [0, 2]) {
          await panel.getByLabel('Output time').selectOption(String(i))
          await page
            .locator('.plotControls')
            .getByText('t = ' + 10 * i + ' s', { exact: true })
            .waitFor()
        }
      }
      if (decay) {
        await panel.getByLabel('Output time').selectOption('0')
        await page.locator('.plotControls').getByText('t = 0.05 s', { exact: true }).waitFor()
      }
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(
          layer
            ? /Maximum · 1000.000 mol/
            : concentration
              ? /Maximum · 102.5762/
              : cell
                ? /Minimum · 665.7120 mol/
                : transport
                  ? /Maximum · 1.000000 mol/
                  : decay
                    ? /Minimum · 0.95[0-9]+ mol/
                    : /Minimum · 1.000000 mol/,
        )
        .first()
        .waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
    }
    if (dynamic) {
      const output = panel.getByLabel('Output time')
      if ((await output.inputValue()) !== '9') throw Error('Expected final displacement')
      await output.selectOption('0')
      await page.locator('.plotControls').getByText('t = 0.00001 s', { exact: true }).waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Maximum · .* m/)
        .first()
        .waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
    }
    if (acoustic) {
      if (planar && (await page.getByText('Cut plane', { exact: true }).count()))
        throw Error('Volume controls on planar field')
      await panel.getByLabel('Frequency', { exact: true }).selectOption('1')
      await page.locator('.plotControls').getByText('f = 200 Hz', { exact: true }).waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Maximum · .* Pa/)
        .first()
        .waitFor()
      const level = panel
        .locator('details')
        .filter({ has: page.locator('summary').filter({ hasText: 'Sound pressure level' }) })
        .last()
      await level.getByText('Locate extrema').click()
      await level.getByText(/Maximum · .* dB/).waitFor()
      await level.getByText('Plot quantity').click()
      await page.locator('.legend').getByText('dB', { exact: true }).waitFor()
    }
    if (harmonic) {
      await panel.getByLabel('Frequency', { exact: true }).selectOption('1')
      await page.locator('.plotControls').getByText('f = 1000 Hz', { exact: true }).waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Maximum · .* m/)
        .first()
        .waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
    }
    if (foam) {
      if (process.env.OPENFOAM_REVIEW_VERSION)
        await panel.getByText(new RegExp('OpenFOAM ' + process.env.OPENFOAM_REVIEW_VERSION + ' · 4000 cells')).waitFor()
      await panel
        .getByLabel('OpenFOAM cell results')
        .getByText(/4000 cells/)
        .waitFor()
      if (ras)
        await panel
          .getByText(physics === 'sst' ? /Specific dissipation/ : /Dissipation \(m/)
          .first()
          .waitFor()
    } else if (ke) {
      for (const [field, unit] of [
        ['kinetic_energy', 'm^2/s^2'],
        ['dissipation_rate', 'm^2/s^3'],
      ]) {
        const result = panel.getByLabel(field + ' extrema')
        await result.getByText('Locate extrema').click()
        await result.getByText(/Maximum · /).waitFor()
        await result.getByText('Plot quantity').click()
        await page.locator('.legend').getByText(unit, { exact: true }).waitFor()
      }
    }
    if (skin) {
      await panel.getByLabel('Frequency', { exact: true }).selectOption('1')
      await page.locator('.plotControls').getByText('f = 500 Hz', { exact: true }).waitFor()
      const loss = panel.getByLabel('eddy_loss extrema')
      await loss.getByText('Locate extrema').click()
      await loss.getByText(/Maximum · .* W/).waitFor()
      await loss.getByText('Plot quantity').click()
      await page.locator('.legend').getByText('W/m^3', { exact: true }).waitFor()
    } else if (circuit) {
      const loop = panel.getByLabel('Series circuit results')
      if (ac) {
        await panel.getByLabel('Frequency', { exact: true }).selectOption('1')
        await page.locator('.plotControls').getByText('f = 100 Hz', { exact: true }).waitFor()
        await loop.getByText(/Loop current · .* − j/).waitFor()
      } else if (rl) {
        const current = loop.getByText(/Loop current/)
        const last = await current.innerText()
        await panel.getByLabel('Output time').selectOption('0')
        await page.locator('.plotControls').getByText('t = 0.00005 s', { exact: true }).waitFor()
        if ((await current.innerText()) === last) throw Error('Current did not change with time')
      } else {
        await loop
          .getByText(massive ? /Loop current · 959.9872 A/ : /Loop current · 0.09599872 A/)
          .waitFor()
        await loop.getByText(/winding loss/).scrollIntoViewIfNeeded()
      }
      await loop.scrollIntoViewIfNeeded()
    } else if (magnet) {
      await panel
        .getByText(
          winding ? /Magnetic energy · full revolution · .* J/ : /Magnetic energy per unit depth · .* J.m/,
        )
        .waitFor()
      const current = panel.getByLabel('current_density extrema')
      await current.getByText('Locate extrema').click()
      await current.getByText(/Maximum · 5000000 A/).waitFor()
      await current.scrollIntoViewIfNeeded()
    }
    if (plate && !modal) {
      const displacement = panel.getByLabel('deflection extrema')
      await displacement.getByText('Locate extrema').click()
      await displacement.getByText(/Maximum · .* m/).waitFor()
      const text = await displacement.innerText()
      const peak = Number(text.match(/Maximum · ([0-9.e+-]+) m/)?.[1])
      if (!Number.isFinite(peak) || Math.abs(peak / 0.00019734 - 1) > 0.015) throw Error(text)
      const rotation = panel.getByLabel('rotation_x extrema')
      await rotation.getByText('Locate extrema').click()
      await rotation.getByText(/Maximum · .* rad/).waitFor()
      await displacement.scrollIntoViewIfNeeded()
    }
    if (rotating || spring) {
      const field = panel.getByLabel('displacement extrema')
      await field.getByText('Locate extrema').click()
      await field.getByLabel('Quantity').selectOption('x')
      const label = spring ? /Minimum · ([0-9.e+-]+) m/ : /Maximum · ([0-9.e+-]+) m/
      await field.getByText(label).waitFor()
      const value = Number((await field.innerText()).match(label)?.[1])
      const expected = spring ? 5e-7 : (7850 * 1000 ** 2 * 0.04 ** 3) / (3 * 200e9)
      if (!Number.isFinite(value) || Math.abs(value / expected - 1) > (spring ? 1e-5 : 0.01))
        throw Error(await field.innerText())
      await field.scrollIntoViewIfNeeded()
    } else if (patch) {
      const displacement = panel.getByLabel('displacement extrema')
      await displacement.getByText('Locate extrema').click()
      await displacement.getByLabel('Quantity').selectOption('x')
      await displacement
        .getByText(physics === 'plane-stress' ? /Maximum · 2.000000e-7 m/ : /Maximum · 1.875000e-7 m/)
        .waitFor()
      const stress = panel.getByLabel('stress extrema')
      await stress.getByText('Locate extrema').click()
      await stress.getByLabel('Quantity').selectOption('von Mises stress')
      await stress
        .getByText(physics === 'plane-stress' ? /Maximum · 1000000 Pa/ : /Maximum · 901387.8 Pa/)
        .waitFor()
      await stress.getByText('Plot quantity').click()
      await page.locator('.legend').getByText('Pa', { exact: true }).waitFor()
    }
    if (finite) {
      await panel
        .getByText(/… 0.0040000/)
        .first()
        .waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Maximum · 0.004000000 m/)
        .first()
        .waitFor()
    }
    if (modal) {
      const output = panel.getByLabel('Eigenmode')
      if ((await output.inputValue()) !== '0' || (await output.locator('option').count()) !== 4)
        throw Error('Mode index')
      if (bendingModes) {
        const labels = await output.locator('option').allTextContents()
        const first = Number(labels[0].match(/([0-9.]+) Hz/)?.[1])
        if (!Number.isFinite(first) || Math.abs(first / 48.41 - 1) > 0.01) throw Error(labels.join())
      }
      await output.selectOption('2')
      await page
        .locator('.plotControls')
        .getByText(physics === 'buckling' ? /Mode 3 · Load factor / : /Mode 3 · .* Hz/)
        .waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Maximum · .* a.u./)
        .first()
        .waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
    }
    if (pde && planar) {
      const field = panel.getByLabel('u extrema')
      await field.getByText('Locate extrema').click()
      const label = /Maximum · ([0-9.e+-]+) /
      await field.getByText(label).waitFor()
      const value = Number((await field.innerText()).match(label)?.[1])
      if (!Number.isFinite(value) || Math.abs(value - 1) > 1e-5) throw Error(await field.innerText())
      await field.scrollIntoViewIfNeeded()
    }
    if (forced) {
      const mean = panel.locator('.inputRow').filter({ hasText: 'volume mean' }).locator('b')
      await mean.waitFor()
      const T = Number.parseFloat(await mean.innerText())
      if (!Number.isFinite(T) || Math.abs(T - 323.13426396) > 0.01)
        throw Error('Incorrect advective mean ' + T)
    }
    if (radiation) {
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Minimum · 350.0000 K/)
        .first()
        .waitFor()
      await panel
        .getByText(/Maximum · 351.2532 K/)
        .first()
        .waitFor()
    }
    if (joule) {
      await panel
        .getByText(axial ? 'Revolved volume · 2πr weighting' : 'Planar area · uniform depth', {
          exact: true,
        })
        .waitFor()
      await panel
        .getByText(/^30(?:9\.99)|^310\.00/)
        .first()
        .waitFor()
    }
    if (transient) {
      if (sectionHeat)
        await panel
          .getByText(axial ? 'Revolved volume · 2πr weighting' : 'Planar area · uniform depth', {
            exact: true,
          })
          .waitFor()
      const output = panel.getByLabel('Output time')
      if ((await output.inputValue()) !== '9') throw Error('Expected the last thermal frame')
      await output.selectOption('0')
      await page.locator('.plotControls').getByText('t = 0.05 s', { exact: true }).waitFor()
      await panel.getByText('Locate extrema').first().click()
      await panel
        .getByText(/Minimum · 300.1000 K/)
        .first()
        .waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
    }
    await page.screenshot({ path: root + '.png' })
    console.log('Solved', physics, rev)
  } else {
    await library.getByLabel('Search materials').fill('1.0503')
    await library.getByText('1C45', { exact: true }).first().click()
    if (process.env.P3D_SCREEN) await page.screenshot({ path: process.env.P3D_SCREEN })
    await library.locator('.mlFooter .primary').click()
    await saved()
    for (const [kind, id, values] of [
      ['solid.fixed', '1', {}],
      ['solid.bload', '6', { Fx: '1[MPa]' }],
      ['mesh.size', '', { hmax: '2[mm]', hmin: '1[mm]' }],
    ]) {
      await menu(kind.startsWith('mesh') ? 'Mesh' : 'Physics', 'input-' + kind)
      if (id) await panel.getByLabel('Native targets').fill(id)
      for (const [k, v] of Object.entries(values))
        await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
      await button('Apply input').click()
      await saved()
    }
    if (process.env.P3D_BOUNDARIES) {
      await page.locator('[data-tag=bndl1]').click()
      await page.waitForFunction(() => Number(document.querySelector('canvas')?.dataset.symbolCount) >= 2)
      await page.locator('.physics-symbol-options summary').click()
      await page.getByLabel('Show through geometry', { exact: true }).check()
      await page.waitForTimeout(500)
      await page.screenshot({ path: process.env.P3D_BOUNDARIES })
      await page.getByLabel('Show symbols', { exact: true }).uncheck()
      await page.waitForFunction(() => Number(document.querySelector('canvas')?.dataset.symbolCount) === 0)
      await page.getByLabel('Show symbols', { exact: true }).check()
      await page.waitForFunction(() => Number(document.querySelector('canvas')?.dataset.symbolCount) >= 2)
      await page.locator('.physics-symbol-options summary').click()
    }
    for (const [tag, text] of [
      ['lemm1', 'Young’s modulus'],
      ['init1', 'Zero initial displacement'],
      ['free1', 'Effective exterior faces · 2, 3, 4, 5'],
    ]) {
      await page.locator('[data-tag="' + tag + '"]').click()
      await panel.getByLabel('Default condition').getByText(text, { exact: false }).waitFor()
    }
    await button('Select effective faces').click()
    await page.getByText('Selection · 4', { exact: true }).first().waitFor()
    if (process.env.P3D_DEFAULT) await page.screenshot({ path: process.env.P3D_DEFAULT })
    for (const [variant, key, value] of [
      ['total', 'Ftx', '100[N]'],
      ['pressure', 'p', '1[MPa]'],
    ]) {
      await page.locator('[data-tag=bndl1]').click()
      await panel.getByLabel('Feature formulation').selectOption(variant)
      await panel.getByLabel('Value ' + key, { exact: true }).fill(value)
      await button('Apply input').click()
      await saved()
      await page.locator('[data-tag=fix1]').click()
      await page.locator('[data-tag=bndl1]').click()
      await panel.getByLabel('Value ' + key, { exact: true }).waitFor()
      if ((await panel.getByLabel('Feature formulation').inputValue()) !== variant)
        throw Error('Load variant lost')
      if ((await panel.getByLabel('Native targets').inputValue()) !== '6') throw Error('Face changed')
    }
    if (process.env.P3D_LOAD) await page.screenshot({ path: process.env.P3D_LOAD })
    await menu('Study', 'add-stationary')
    await saved()
    await page.locator('[data-tag=std1]').first().click()
    await panel.getByText('Preflight', { exact: true }).waitFor()
    console.log('Authored static study through revision', rev, (await panel.innerText()).slice(0, 210))
  }
} catch (error) {
  if (page) console.error((await page.locator('body').innerText()).slice(-640))
  throw error
} finally {
  await browser.close()
  host.close()
}
