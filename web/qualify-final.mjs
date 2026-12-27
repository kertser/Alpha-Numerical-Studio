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
  page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(15000)
  await page.goto(host.origin)
  const shell = async (p) => {
    await p.locator('.mainCommands').waitFor()
    const titles = await p.locator('.mainCommands button').allTextContents()
    await p.getByTitle('Project actions', { exact: true }).click()
    assert.equal(await p.locator('.commandMenu [data-command="properties"]').count(), 1)
    assert.equal(await p.locator('.commandMenu [data-command="close-project"]').count(), 0)
    await p.keyboard.press('Escape')
    await p.locator('[data-main="Project"]').click()
    await p.keyboard.press('ArrowRight')
    await p.locator('.commandMenu[aria-label="Edit"]').waitFor()
    await p.keyboard.press('Escape')
    assert.equal(await p.evaluate(() => document.activeElement.dataset.main), 'Edit')
    assert.equal(
      await p
        .locator('.studio')
        .evaluate((e) =>
          e.dispatchEvent(new MouseEvent('contextmenu', { cancelable: true, bubbles: true })),
        ),
      false,
    )
    return titles
  }
  const titles = await shell(page)
  const tutorial = await start([root + '-busbar'])
  try {
    const shared = await localPage(browser, tutorial, {
      software: true,
      viewport: { width: 1440, height: 900 },
    })
    shared.setDefaultTimeout(20000)
    await shared.goto(tutorial.origin)
    assert.deepEqual(await shell(shared), titles)
    await shared.locator('[data-main="Physics"]').click()
    await shared.locator('.commandMenu [role="option"]').first().waitFor()
    await shared.screenshot({ path: join(out, 'busbar.png') })
    await shared.keyboard.press('Escape')
    await shared.locator('.node[title*="init2 ·"]').click()
    const temperature = shared.getByLabel('T0 literal unit')
    await temperature.selectOption('degC')
    await shared.waitForFunction(
      () => document.querySelector('[aria-label="T0 literal unit"]')?.value === 'degC',
    )
    assert.ok(
      Number.isFinite(Number(await shared.getByRole('textbox', { name: 'T0', exact: true }).inputValue())),
    )
    await shared.close()
    record('Shared menus, keyboard focus, title and native context suppression')
  } finally {
    tutorial.close()
  }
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
  await page.locator('.mainCommands').getByText('Mesh', { exact: true }).click()
  await page.locator('.mainCommands').getByText('Physics', { exact: true }).click()
  await page.locator('.commandMenu [data-command="physics"]').click()
  await panel.getByLabel('Availability').selectOption('all')
  await shot('physics')
  await (await command('materials', 'input-material')).waitFor()
  await shot('materials')
  await page.keyboard.press('Escape')
  await tree('mesh1').click()
  await (await command('mesh1', 'input-mesh.size')).click()
  await click('Coarse')
  for (const [unit, expected] of [
    ['cm', '1.5'],
    ['mm', '15'],
    ['m', '0.015'],
  ]) {
    await panel.getByLabel('Unit hmax').selectOption(unit)
    await page.waitForFunction((value) => document.querySelector('#input-hmax').value === value, expected)
  }
  await commit('Apply input')
  await (await command('mesh1', 'input-local.size')).click()
  await targets.fill('1')
  await field('hmax').fill('3[mm]')
  await commit('Apply input')
  await tree('mesh1').click()
  await shot('mesh')
  const local = page.locator('.modelRow').filter({ hasText: 'Local size' }).last()
  await local.click()
  await field('hmax').fill('2[mm]')
  await commit('Apply input')
  await field('hmax').fill('4[mm]')
  await panel.getByRole('button', { name: 'Cancel', exact: true }).click()
  await (await command('mesh1', 'input-local.size')).click()
  await field('hmax').fill('5[mm]')
  await panel.getByRole('button', { name: 'Cancel', exact: true }).click()
  assert.equal(await page.locator('.modelRow').filter({ hasText: 'Local size' }).count(), 1)
  await local.click({ button: 'right' })
  await page.locator('.commandMenu [data-command="toggle-size"]').first().click()
  await page
    .locator('footer')
    .getByText('r' + ++rev + ' saved', { exact: false })
    .waitFor()
  await local.click({ button: 'right' })
  await page.locator('.commandMenu [data-command="remove-science"]').click()
  await commit('Confirm removal')
  await local.waitFor({ state: 'detached' })
  await (await command('@Edit', 'undo')).click()
  await local.waitFor()
  record('Refinement cancel, disable, delete and undo')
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
