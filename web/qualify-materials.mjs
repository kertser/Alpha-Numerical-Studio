// Run from the repository root against a fresh project and evidence directory.
import { chromium } from 'playwright'
import { existsSync, mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'

const [root, out] = process.argv.slice(2)
if (!root || !out || existsSync(root)) throw Error('Choose a new private project and evidence path')
mkdirSync(out, { recursive: true })
const host = await start([root, '--cad'])
let page, browser
const started = performance.now(),
  log = []
function record(check) {
  console.log(check)
  log.push({ check, after_ms: Math.round(performance.now() - started) })
}
const shot = (name) => page.screenshot({ path: join(out, name + '.png') })
try {
  browser = await chromium.launch({
    chromiumSandbox: true,
    headless: true,
    args: ['--use-angle=swiftshader'],
  })
  page = await localPage(browser, host, { software: true, viewport: { width: 1360, height: 920 } })
  page.setDefaultTimeout(60000)
  page.on('pageerror', console.error)
  await page.goto(host.origin)
  const panel = page.locator('.scientificInputs')
  const tree = (t) => page.locator('[data-tag="' + t + '"]')
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const click = (name) => button(name).click()
  const command = async (tag, id) => {
    if (tag.startsWith('@'))
      await page.locator('.mainCommands').getByText(tag.slice(1), { exact: true }).click()
    else await tree(tag).click({ button: 'right' })
    const option = page.locator('.commandMenu [data-command="' + id + '"]')
    await option.waitFor()
    return option
  }
  let rev = 1
  const commit = async (label) => {
    await click(label)
    await page
      .locator('footer')
      .getByText('r' + ++rev + ' saved', { exact: false })
      .waitFor()
    record(label + ' r' + rev)
  }
  const field = (k) => panel.getByLabel('Value ' + k, { exact: true })
  await (await command('@Project', 'wizard')).click()
  await commit('Add 3D component')
  await tree('geom1').click()
  await page.locator('[data-kind="geom.block"]').click()
  for (const [k, v] of Object.entries({ w: '0.1[m]', d: '20[mm]', h: '10[mm]' }))
    await page.locator('#cad-' + k).fill(v)
  await commit('Add feature')
  await click('Build all · F8')
  await page.locator('.caption').filter({ hasText: 'r3 ' }).waitFor({ timeout: 120000 })
  await (await command('@Project', 'wizard')).click()
  await panel.getByLabel('Physics route').selectOption('heat')
  await commit('Create model settings')
  await tree('std1').click()
  await panel.getByText('Preflight', { exact: true }).waitFor()
  await page.getByLabel('Pick level').selectOption('domain')
  await page.locator('canvas').click()
  await page.locator('canvas').click({ button: 'right' })
  await page.locator('.commandMenu [data-command=input-material]').click()
  const library = page.getByRole('dialog', { name: 'Material Library' })
  await library.getByLabel('Search materials').fill('Aluminum')
  await library.getByRole('button', { name: 'Aluminum', exact: true }).click()
  await library.getByRole('button', { name: 'Use Aluminum', exact: true }).click()
  assert.equal(await panel.getByLabel('Native targets').inputValue(), '1')
  await commit('Apply input')
  await tree('mat1').click()
  assert.equal(await field('k').inputValue(), '238')
  await click('Clear material values')
  await panel
    .getByText(/Missing · required/)
    .first()
    .waitFor()
  await page.waitForFunction(() => document.querySelector('[aria-label="Native targets"]')?.value === '1')
  assert.doesNotMatch(await panel.innerText(), /Default · Thermal Insulation/)
  await panel.getByText(/Browse material library/).click()
  await library.getByLabel('Search materials').fill('Aluminum')
  await library.getByRole('button', { name: 'Aluminum', exact: true }).click()
  await library.getByRole('button', { name: 'Use Aluminum', exact: true }).click()
  for (const [k, v] of Object.entries({
    rho: '2700',
    k: '238',
    Cp: '900',
    sigma: '3.774e7',
    E: '70e9',
    nu: '0.33',
    alpha: '23e-6',
  })) {
    assert.equal(await field(k).inputValue(), v)
  }
  record('Aluminum populated native fields')
  const dialog = page.getByRole('dialog', { name: 'Material Library' })
  const browse = () => panel.getByText(/Browse material library/).click()
  const option = (name) => dialog.getByRole('button', { name, exact: true })
  await browse()
  const search = panel.getByLabel('Search materials')
  await dialog.getByText(/1,[5-9]\d{2} records/).waitFor()
  assert.ok((await dialog.locator('.mlResults button').count()) < 40)
  await option('Aluminum').click()
  await option('Add favorite').click()
  await shot('material-library')
  await page.setViewportSize({ width: 980, height: 720 })
  await dialog.getByLabel('Filter materials').selectOption('Ready for route')
  await dialog.getByText(/\d+ matches/).waitFor()
  await dialog.getByLabel('Sort materials').selectOption('Thermal k ↓')
  await shot('compact')
  assert.ok(
    await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight),
  )
  await page.setViewportSize({ width: 1360, height: 920 })
  await option('Favorites').click()
  await option('Aluminum').waitFor()
  await option('Hide').click()
  await option('Hidden').click()
  await option('Restore').click()
  await option('All materials').click()
  await option('Aluminum').press('End')
  await page.waitForFunction(() => document.documentElement.querySelector('.mlResults').scrollTop > 60000)
  await page.keyboard.press('Home')
  await page.waitForFunction(() => document.documentElement.querySelector('.mlResults').scrollTop === 0)
  record('Keyboard reached the last row and returned to the first')
  record('Virtualized catalogue, favorite, hide and restore')
  await search.fill('Silver')
  await click('Ag · Silver')
  const samples = dialog.getByLabel('Optical samples')
  await samples.getByText('0.1879 µm · n = 1.07 · k = 1.212').waitFor()
  await samples.getByLabel('Optical property').selectOption('2')
  await samples.getByLabel('Source sample').press('ArrowRight')
  await samples.getByText('0.1916 µm · n = 1.1 · k = 1.232').waitFor()
  await samples.getByRole('img', { name: /Extinction coefficient/ }).waitFor()
  const chart = await samples.locator('svg').boundingBox()
  assert.ok(chart && chart.width >= 300 && chart.height >= 130, 'Unreadable optical chart')
  await shot('silver-samples')
  await samples.getByRole('button', { name: 'Table', exact: true }).click()
  await samples.getByRole('cell', { name: '0.1879', exact: true }).waitFor()
  await search.fill('Fused silica')
  await option('Fused silica').click()
  const fit = dialog.getByLabel('Optical samples')
  await fit.getByRole('img', { name: 'Refractive index n by wavelength (nm)' }).waitFor()
  await fit.getByText('210 nm · n = 1.5384').waitFor()
  await fit.getByRole('button', { name: 'Zoom in' }).click()
  await fit.getByRole('button', { name: 'Reset view' }).click()
  await shot('fused-silica')
  await search.fill('HEOS Methane')
  await option('Methane · HEOS').click()
  assert.equal(await option('Apply').count(), 0)
  await search.fill('Liesberg')
  await option('Limestone from Liesberg (Northern Jura, Switzerland)').click()
  assert.ok(await option('Apply').isEnabled())
  await search.fill('beta-21S')
  await click('Titanium beta-21S')
  await click('Use Titanium beta-21S')
  assert.equal(await field('k').inputValue(), '7.5')
  await field('k').fill('10[W/(m*K)]')
  await panel.getByText(/Project override/).waitFor()
  await commit('Apply input')
  await tree('mat1').click()
  await field('k').waitFor()
  assert.equal(await field('k').inputValue(), '10[W/(m*K)]')
  await browse()
  await option('Recently used').click()
  await option('Titanium beta-21S').waitFor()
  await option('All materials').click()
  await search.fill('6061-T6')
  await option('Aluminium 6061-T6 · NIST').click()
  await dialog.getByRole('img', { name: /Thermal Conductivity.*temperature/ }).waitFor()
  await dialog.getByText(/Displayed range 4–300 K/).waitFor()
  await dialog.getByLabel('Compare with').selectOption('nist:al-6063-t5:0')
  await dialog
    .locator('.mlSpectrumLegend')
    .getByText(/Aluminium 6063-T5/)
    .waitFor()
  await shot('cryogenic-fit')
  await option('Recently used').click()
  await option('Titanium beta-21S').click()
  if (process.argv.includes('--read-only-library')) {
    await option('Cancel').click()
    process.exitCode = 0
  } else {
    await option('Duplicate').click()
    await dialog.getByLabel('Custom k', { exact: true }).fill('12.5')
    await option('Save draft').click()
    const saving = page.waitForEvent('download')
    await option('Export (1)').click()
    const file = await (await saving).path()
    page.on('dialog', (d) => d.accept())
    await option('Delete').click()
    await dialog.and(page.locator('[data-library-version="2"]')).waitFor()
    await option('Titanium beta-21S copy').waitFor({ state: 'detached' })
    await dialog.getByLabel('Import solid materials').setInputFiles(file)
    await dialog.and(page.locator('[data-library-version="3"]')).waitFor()
    await option('Titanium beta-21S copy').waitFor()
    assert.ok(await option('Apply').isEnabled())
    await option('Apply').click()
    await page.locator('footer').getByText('r7 saved', { exact: false }).waitFor()
    await tree('mat1').click()
    assert.equal(await field('k').inputValue(), '12.5[W/(m*K)]')
    await browse()
    await option('My materials').click()
    assert.ok(await option('Delete').isDisabled())
    await option('Edit').click()
    await dialog.getByLabel('Custom k', { exact: true }).fill('13.5')
    await option('Save draft').click()
    await dialog.and(page.locator('[data-library-version="4"]')).waitFor()
    await option('Cancel').click()
    assert.equal(await field('k').inputValue(), '12.5[W/(m*K)]')
    record('Assigned r7 through the library, blocked deletion, preserved immutable custom values')
  }
} catch (e) {
  if (page && !page.isClosed()) {
    await shot('failed')
    console.error(await page.locator('.scientificInputs').allInnerTexts())
  }
  throw e
} finally {
  writeFileSync(join(out, 'material-checks.json'), JSON.stringify(log, null, 2))
  await browser?.close()
  host.close()
}
