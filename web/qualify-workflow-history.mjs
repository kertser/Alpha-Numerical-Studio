// Only for the disposable heat project produced by STUDIO_WORKFLOW=1.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { start, localPage } from './launch.mjs'

const [root, out, approval] = process.argv.slice(2)
const prior = JSON.parse(readFileSync(join(out, 'heat.json'), 'utf8'))
assert.equal(approval, 'resume-disposable-replay')
assert.equal(prior.revision, 15)
assert.equal(prior.profile, 'heat')
assert.ok(prior.quarter.includes('305 K'))
const host = await start([root])
const checks = []
let browser, page
try {
  browser = await chromium.launch({
    headless: true,
    chromiumSandbox: true,
    args: ['--use-angle=swiftshader'],
  })
  page = await localPage(browser, host, { software: true, viewport: { width: 1536, height: 990 } })
  page.setDefaultTimeout(30000)
  const tree = (t) => page.locator('[data-tag="' + t + '"]')
  const panel = page.locator('.scientificInputs')
  const button = (name, scope = panel) => scope.getByRole('button', { name, exact: true })
  const menu = async (group, id) => {
    await page.locator('.mainCommands').getByText(group, { exact: true }).click()
    await page.locator('.commandMenu [data-command="' + id + '"]').click()
  }
  const saved = (n) =>
    page
      .locator('footer')
      .getByText('r' + n + ' saved', { exact: false })
      .waitFor()
  const check = (v) => {
    console.log(v)
    checks.push(v)
  }
  await page.goto(host.origin)
  await saved(15)
  await menu('Study', 'monitor')
  await button('View temperature').click()
  await page.locator('.legend').waitFor()
  const plot = page.locator('.plotControls')
  await button('Cut plane', plot).click()
  const mean = (text) =>
    plot
      .locator('output')
      .filter({ hasText: 'Area mean ' + text + ' K' })
      .waitFor()
  await mean(300)
  await plot.getByLabel('Normal Y').fill('1')
  await button('Orient', plot).click()
  await mean(300)
  const downloading = page.waitForEvent('download')
  await button('Export cut', plot).click()
  const plane = await (await downloading).path()
  await button('Surface', plot).click()
  await plot.getByLabel('Open saved cut').setInputFiles(plane)
  await mean(300)
  assert.equal(await plot.getByLabel('Normal Y').inputValue(), '1')
  check('Reopened solution, oriented oblique cut and restored a dataset-bound export')
  await panel.locator('.solverMonitor').scrollIntoViewIfNeeded()
  await panel.locator('.solverMonitor svg').first().waitFor()
  assert.ok((await panel.locator('.solverMonitor svg').first().boundingBox()).width > 150)
  await page.screenshot({ path: join(out, 'monitor.png') })
  await menu('Results', 'results')
  await button('View temperature').click()
  await button('Cut plane', plot).click()
  await button('XZ', plot).click()
  await plot.getByLabel('Contours').check()
  await plot.getByLabel('Original outline').check()
  await mean(300)
  await page.locator('.legend').waitFor()
  await page.screenshot({ path: join(out, 'cut-review.png') })
  await menu('Study', 'solve')
  await page.locator('.menu [data-command=stop]').click()
  await panel
    .locator('p')
    .filter({ hasText: /^cancelled\b/ })
    .waitFor({ timeout: 120000 })
  await panel
    .locator('option:checked')
    .filter({ hasText: /cancelled/ })
    .waitFor({ state: 'attached' })
  check('Separate solve cancelled through supervisor')
  await tree('init1').click()
  assert.ok((await panel.getByLabel('Value T0', { exact: true }).inputValue()).includes('293'))
  await tree('temp2').click()
  const value = panel.getByLabel('Value T0', { exact: true })
  await value.fill('warm(1)')
  await button('Apply input').click()
  await saved(16)
  assert.equal(await value.inputValue(), 'warm(1)')
  await button('Remove').click()
  await saved(17)
  assert.equal(await tree('temp2').count(), 0)
  check('Inspected initial value, edited a face to warm(1) and removed its condition')
  page.once('dialog', async (d) => {
    assert.equal(d.type(), 'confirm')
    await d.accept()
  })
  await tree('size2').press('Delete')
  await saved(18)
  assert.equal(await tree('size2').count(), 0)
  await tree('mesh1').click()
  await panel.getByText(/No matching mesh/).waitFor()
  check('Keyboard removal invalidated mesh reuse')
  await menu('Results', 'results')
  await panel.getByLabel('Attempt').selectOption({ index: 1 })
  await button('View temperature').click()
  await panel.getByText(/Historical · completed/).waitFor()
  await page.locator('.legend').waitFor()
  assert.match(await panel.innerText(), /volume mean\s*300 K/)
  check('Historical temperature reopened at r18 with original 300 K volume mean')
  writeFileSync(join(out, 'history.json'), JSON.stringify(checks, null, 2) + '\n')
} catch (e) {
  if (page) {
    console.error(
      (
        await page
          .locator('.scientificInputs')
          .innerText({ timeout: 3000 })
          .catch(() => '')
      ).slice(0, 500),
    )
    await page.screenshot({ path: join(out, 'history-failure.png') })
  }
  throw e
} finally {
  await browser?.close()
  host.close()
}
