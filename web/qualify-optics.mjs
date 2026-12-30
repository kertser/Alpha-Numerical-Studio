// Native CPU two-line optical benchmark from an empty project.
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { existsSync } from 'node:fs'
import { start, localPage } from './launch.mjs'

const root = process.argv[2]
const dose = process.argv[3] === 'dose'
const loss = process.argv[3] === 'loss'
const bands = process.argv[3] === 'bands'
const tabulated = process.argv[3] === 'table'
const glass = tabulated || process.argv[3] === 'glass'
const film = process.argv[3] === 'film'
const fileSource = process.argv[3] === 'rays'
const region = process.argv[3] === 'region'
const mirror = process.argv[3] === 'mirror'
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
  await menu('Physics', 'add-optics')
  await saved()
  await page.locator('[data-tag=geom1]').click()
  await page.locator('[data-kind="geom.block"]').click()
  for (const k of ['w', 'h', 'd']) await page.locator('#cad-' + k).fill(k === 'w' ? '100[mm]' : '20[mm]')
  await button('Add feature').click()
  await saved()
  await button('Build all · F8').click()
  await page
    .locator('.caption')
    .filter({ hasText: 'r' + rev + ' ' })
    .waitFor({ timeout: 90000 })
  for (const [kind, id, fields, variant] of [
    [
      'medium',
      '',
      glass ? { scattering: '0[1/m]', g: '0' } : { n: film ? '1.5' : '1', scattering: '0[1/m]', g: '0' },
    ],
    ...(glass
      ? [
          ['raysrc', '', { scale: '1' }],
          ['detector', '1', {}, 'entered'],
        ]
      : film
        ? [
            ['raysrc', '', { scale: '1' }],
            ['finish', '1', { specular: '0', diffuse: '0', absorption: '0' }, 'coating'],
            ['detector', '1', {}, 'entered'],
            ['detector', '6', {}],
          ]
        : fileSource
          ? [
              ['raysrc', '', { scale: '2' }],
              ['detector', '6', {}],
            ]
          : region
            ? [
                [
                  'regsrc',
                  '',
                  {
                    power: '1[W]',
                    position_x: '50[mm]',
                    position_y: '5[mm]',
                    position_z: '5[mm]',
                    edge_u_y: '10[mm]',
                    edge_v_z: '10[mm]',
                    edge_w_x: '20[mm]',
                    direction_x: '-1',
                  },
                  'collimated',
                ],
                ['detector', '1', {}],
              ]
            : mirror
              ? [
                  ['surfsrc', '1', { exitance: '2500[W/m^2]' }, 'exitance'],
                  ['finish', '6', { R: '0.75' }, 'mirror'],
                  ['detector', '6', {}, 'incident'],
                ]
              : [
                  ['surfsrc', '1', { power: '1000[mW]' }],
                  ['detector', '6', {}],
                ]),
  ]) {
    await menu('Physics', 'input-optics.' + kind)
    if (glass && kind === 'medium') {
      await panel.getByRole('button', { name: 'Browse material library' }).click()
      const library = page.getByRole('dialog', { name: 'Material Library' })
      const medium = tabulated ? 'Calibration specimen' : 'N-BK7'
      if (tabulated) {
        await library.getByRole('button', { name: 'Add custom material' }).click()
        await library.getByLabel('Name', { exact: true }).fill(medium)
        await library.getByLabel('Source', { exact: true }).fill('Synthetic Fresnel test')
        const rows = library.getByLabel('Refractive index table')
        await rows.fill('500,1.8\n500,1.6')
        await library.getByRole('button', { name: 'Save draft' }).click()
        await library.getByText(/Row 2 must have/).waitFor()
        assert.equal(await rows.inputValue(), '500,1.8\n500,1.6')
        await rows.fill('500\t1.8\n550\t1.7\n600\t1.6')
        await library.getByRole('button', { name: 'Save draft' }).click()
        await library.getByText(/Source samples connected/).waitFor()
      } else {
        await library.getByLabel('Search materials').fill(medium)
        await library.getByRole('button', { name: medium, exact: true }).click()
      }
      await library.getByRole('img', { name: /Refractive index/ }).waitFor()
      if (!tabulated && process.env.P3D_OPTICAL_LIBRARY) await page.screenshot({ path: process.env.P3D_OPTICAL_LIBRARY })
      await library.getByRole('button', { name: 'Use ' + medium, exact: true }).click()
      await panel
        .getByText(tabulated ? /Synthetic Fresnel test/ : /SCHOTT N-BK7/)
        .first()
        .waitFor()
      if (tabulated) {
        await panel.getByRole('button', { name: 'Browse material library' }).click()
        await library.getByRole('button', { name: 'My materials', exact: true }).click()
        await library.getByRole('button', { name: medium, exact: true }).click()
        await library.getByRole('button', { name: 'Edit', exact: true }).click()
        await library.getByLabel('Refractive index table').fill('500 1.59\n550 1.55\n600 1.50')
        await library.getByRole('button', { name: 'Save draft' }).click()
        await library.getByText(/500 nm · n = 1.59/).waitFor()
        await library.getByRole('button', { name: 'Project materials', exact: true }).click()
        await library.getByRole('button', { name: medium + ' · Project', exact: true }).click()
        await library.getByLabel('Compare with').selectOption('custom:' + medium)
        if (process.env.P3D_OPTICAL_LIBRARY) await page.screenshot({ path: process.env.P3D_OPTICAL_LIBRARY })
        await library.getByRole('button', { name: 'Assign', exact: true }).click()
        await saved()
        continue
      }
    }
    if (kind === 'raysrc') {
      await panel.getByLabel('Exterior medium').selectOption('ambient')
      const previous = '0,0,0,1,0,0,0.25'
      const table = panel.getByLabel('Ray table', { exact: true })
      await table.fill(previous)
      const file = panel.getByLabel('Import rays')
      await file.setInputFiles({name:'oversize.csv',mimeType:'text/csv',buffer:Buffer.alloc(131073)})
      await panel.getByText(/no larger than 128 KiB/).waitFor()
      assert.equal(await table.inputValue(), previous)
      await file.setInputFiles({name:'bad.csv',mimeType:'text/csv',buffer:Buffer.from([255])})
      await panel.getByText(/readable UTF-8/).waitFor()
      assert.equal(await table.inputValue(), previous)
      await file.setInputFiles({name:'other.csv',mimeType:'text/csv',buffer:Buffer.from('0,1,0,1,0,0,1')})
      await button('Restore table before import').click()
      assert.equal(await table.inputValue(),previous)
      if (process.env.P3D_RAY_EDITOR) await page.screenshot({ path: process.env.P3D_RAY_EDITOR })
      const csv =
        film || glass
          ? '-10,10,10,1,0,0,1'
          : 'x,y,z,dx,dy,dz,power,wavelength_nm\n-5,7,7,1,0,0,0.3,450\n-5,13,13,1,0,0,0.2,650'
      await panel
        .getByLabel('Import rays')
        .setInputFiles({ name: 'measured.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) })
      await page.waitForFunction(
        (value) => Array.from(document.querySelectorAll('textarea')).some((el) => el.value === value),
        csv,
      )
    }
    if (variant) await panel.getByLabel('Feature formulation').selectOption(variant)
    if (variant === 'coating') {
      await button('Add film layer').click()
      await panel.getByLabel('Refractive index n').fill(String(Math.sqrt(1.5)))
      await panel.getByLabel('Thickness (nm)').fill(String(500 / (4 * Math.sqrt(1.5))))
    }
    if (id) await panel.getByLabel('Native targets').fill(id)
    for (const [k, v] of Object.entries(fields))
      await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
    await button('Apply input').click()
    await saved()
  }
  await menu('Study', 'add-raytrace')
  await saved()
  await page.locator('[data-tag=std1]').first().click()
  if (!film && !glass) await button('Add spectral line').click()
  if (dose) {
    await panel.getByLabel('Exposure scoring').selectOption('detectors')
    await panel.getByLabel('Irradiation duration').fill('2')
  }
  if (bands) await panel.getByLabel('Automatic wavelength bands').check()
  for (const [key, value] of Object.entries(
    bands
      ? {
          wave0: 400,
          wave1: 700,
          weight0: 1,
          weight1: 1,
          abs0: 0,
          abs1: 0,
          minimum_nm: 450,
          maximum_nm: 650,
          width_nm: 80,
          y: 1,
          z: 1,
        }
      : glass
        ? { wave0: tabulated ? 550 : 587.6, packets: 40000, y: 1, z: 1 }
        : film
          ? { wave0: 500, y: 1, z: 1 }
          : {
              wave0: 450,
              weight0: 0.6,
              abs0: mirror || region ? 0 : 10,
              wave1: 650,
              weight1: 0.4,
              abs1: 0,
              y: 1,
              z: 1,
            },
  ))
    await panel.locator('input[name="' + key + '"]').fill(String(value))
  if (loss) {
    const mode = panel.getByLabel('Medium absorption')
    await mode.selectOption('absorption_per_m')
    await panel.getByLabel('Data source').fill('Synthetic slab test')
    const table = panel.getByLabel('Wavelength (nm), μₐ')
    await table.fill('400,15\n500,5\n600,0')
    await button('Apply ray settings').click()
    await panel.getByText(/must cover 450–650 nm/).waitFor()
    await mode.selectOption('kappa')
    await mode.selectOption('absorption_per_m')
    assert.equal(await table.inputValue(), '400,15\n500,5\n600,0')
    await table.fill('400,15\n500,5\n600,0\n700,0')
    await panel.getByLabel('Bulk loss spectrum').scrollIntoViewIfNeeded()
    if (process.env.P3D_LOSS) await page.screenshot({ path: process.env.P3D_LOSS })
  }
  await button('Apply ray settings').click()
  await saved()
  await panel.getByText('Solve', { exact: true }).click()
  const report = panel.getByLabel('Optical power balance')
  await report
    .getByText(
      tabulated ? /power entering from the ambient · 0.93/ : glass
        ? /power entering from the ambient · 0.95/
        : bands
          ? /escaped power · 0.66666667 W/
          : film
            ? /power entering from the ambient · 1.0000000 W/
            : region
              ? /escaped power · 1.0000000 W/
              : mirror
                ? /incident crossings · 1.0000000 W/
                : fileSource
                  ? /escaped power · 0.62072766 W/
                  : /escaped power · 0.62072767 W/,
    )
    .waitFor({ timeout: 90000 })
  await report
    .getByText(
      bands || film || region || glass
        ? /Absorbed in medium · 0.0000000 W/
        : mirror
          ? /Absorbed at surfaces · 0.25000000 W/
          : fileSource
            ? /Absorbed in medium · 0.37927234 W/
            : /Absorbed in medium · 0.37927233 W/,
    )
    .waitFor()
  if (loss) {
    await report.getByText(/Bulk loss from μₐ · Synthetic slab test/).waitFor()
    await report.getByText(/450 nm .*μₐ 10.0000/).waitFor()
  }
  if (bands) await report.getByText(/610–650 nm · centre 630 nm · 0.1333333 W emitted/).waitFor()
  if (dose) {
    await report.getByText(/Mean 3103.638 J\/m\^2/).waitFor()
    await report.getByText('Weighted distribution').click()
    await report.locator('tbody tr').first().waitFor()
  }
  await report.scrollIntoViewIfNeeded()
  await page.screenshot({ path: root + '.png' })
  console.log('Solved optical slab', rev)
} catch (error) {
  if (page && !page.isClosed()) console.error((await page.locator('body').innerText()).slice(-850))
  throw error
} finally {
  await browser.close()
  host.close()
}
