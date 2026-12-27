// Run in web/ against a fresh project and evidence directory.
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
  page = await localPage(browser, host, { software: true, viewport: { width: 1100, height: 900 } })
  page.setDefaultTimeout(60000)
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
  const targets = panel.getByLabel('Native targets')
  await (await command('@Project', 'wizard')).click()
  await shot('wizard-blank')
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
  await shot('wizard-ready')
  await commit('Create model settings')
  await tree('std1').click()
  await panel.getByText('Preflight', { exact: true }).waitFor()
  await shot('incomplete')
  await (await command('materials', 'input-material')).click()
  await panel
    .getByText(/Missing · required/)
    .first()
    .waitFor()
  await page.locator('canvas').click()
  await page.waitForFunction(() => document.querySelector('[aria-label="Native targets"]')?.value === '1')
  assert.doesNotMatch(await panel.innerText(), /Default · Thermal Insulation/)
  await panel.getByText(/Browse material library/).click()
  const search = panel.getByLabel('Search materials')
  await search.fill('Silver')
  await click('Ag · Silver')
  await panel.getByText(/λ \(µm\), n, k/).click()
  await panel.getByText(/0.1879 1.07/).waitFor()
  await shot('spectrum')
  await search.fill('beta-21S')
  await click('Titanium beta-21S')
  await click('Use Titanium beta-21S')
  await field('k').fill('10[W/(m*K)]')
  await shot('override')
  await commit('Apply input')
  await tree('geom1').click()
  await tree('init1').click()
  await field('T0').fill('25[degC]')
  await commit('Apply input')
  await (await command('ht', 'input-ht.heatflux')).click()
  await shot('convection')
  await tree('mesh1').click()
  await (await command('mesh1', 'input-mesh.size')).click()
  await field('hmax').fill('0.005[m]')
  await field('hmin').fill('1[mm]')
  await commit('Apply input')
  await (await command('mesh1', 'input-local.size')).click()
  await page.locator('canvas').click()
  await page.waitForFunction(() => document.querySelector('[aria-label="Native targets"]')?.value === '1')
  await field('hmax').fill('3[mm]')
  const move = page.getByLabel('Move Properties', { exact: true })
  await move.selectOption('float')
  await page.locator('.float .scientificInputs').waitFor()
  await shot('floating')
  await move.selectOption('home')
  assert.equal(await field('hmax').inputValue(), '3[mm]')
  assert.equal(await targets.inputValue(), '1')
  await shot('local-size')
  await commit('Apply input')
  await (await command('mesh1', 'generate')).click()
  await panel.getByRole('button', { name: 'Inspect mesh quality', exact: true }).waitFor({ timeout: 180000 })
  await (await command('mesh1', 'view-mesh')).click()
  await page.locator('.caption').filter({ hasText: 'Quadratic mesh' }).waitFor({ timeout: 120000 })
  await panel.getByText(/Lowest minSICN/).click()
  await panel
    .getByRole('button', { name: /· cell/ })
    .first()
    .click()
  await page.setViewportSize({ width: 1850, height: 1050 })
  await shot('cell')
  await (await command('mesh1', 'input-mesh.size')).click()
  await field('hmax').fill('4[mm]')
  await commit('Apply input')
  await tree('mesh1').click()
  await panel.getByText(/No matching mesh/).waitFor()
  await shot('stale')
  record('Stale mesh retained in attempts')
  assert.equal(await page.getByText('Back to CAD', { exact: true }).count(), 0)
  await page.locator('.menu [data-command=generate]').click()
  await page.locator('.menu [data-command=stop]').click()
  // The attempt option can update before the visible job status. Check both.
  await panel
    .locator('p')
    .filter({ hasText: /^cancelled\b/ })
    .waitFor({ timeout: 180000 })
  await panel
    .locator('option:checked')
    .filter({ hasText: /cancelled/ })
    .waitFor({ state: 'attached', timeout: 30000 })
  await shot('cancelled')
  record('Cancelled real mesh')
} catch (e) {
  if (page) {
    await shot('failed')
    console.error(await page.locator('.scientificInputs').allInnerTexts())
  }
  throw e
} finally {
  writeFileSync(join(out, 'owner.json'), JSON.stringify(log, null, 2))
  await browser?.close()
  host.close()
}
