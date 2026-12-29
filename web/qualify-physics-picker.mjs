// Add two interfaces before geometry, retain selections through search, and undo them together.
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { start, localPage } from './launch.mjs'

const host = await start([process.argv[2], '--cad'])
const browser = await chromium.launch({ chromiumSandbox: true, headless: true })
try {
  const page = await localPage(browser, host, { software: true, viewport: { width: 1366, height: 768 } })
  await page.goto(host.origin)
  await page.locator('[data-main="Physics"]').click()
  await page.locator('[data-command="add-physics-picker"]').click()
  const dialog = page.getByRole('dialog', { name: 'Add Physics', exact: true })
  const find = dialog.getByRole('searchbox')
  const option = (id) =>
    dialog
      .locator('[data-physics="' + id + '"]')
      .locator('..')
      .getByRole('checkbox')
  await find.fill('velocity')
  await option('spf').check()
  await find.fill('electrostatic')
  assert.ok(await option('es').isDisabled())
  await find.fill('thermal conduction')
  await option('ht').check()
  await find.clear()
  await dialog.locator('[data-physics="spf"]').click()
  assert.ok(await option('spf').isChecked())
  assert.ok(await option('ht').isChecked())
  if (process.argv[3]) await page.screenshot({ path: process.argv[3] })
  await dialog.getByRole('button', { name: 'Add 2 interfaces' }).click()
  await page.locator('footer').getByText('r2 saved', { exact: false }).waitFor()
  for (const tag of ['ht', 'spf']) await page.locator('[data-tag="' + tag + '"]').waitFor()
  await page.keyboard.press('Control+z')
  await page.locator('footer').getByText('r3 saved', { exact: false }).waitFor()
  for (const tag of ['ht', 'spf']) assert.equal(await page.locator('[data-tag="' + tag + '"]').count(), 0)
  await page.keyboard.press('Control+Shift+z')
  await page.locator('footer').getByText('r4 saved', { exact: false }).waitFor()
  await page.locator('[data-main="Physics"]').click()
  await page.locator('[data-command="add-coupling-picker"]').click()
  const coupling = page.getByRole('dialog', { name: 'Add Multiphysics Coupling', exact: true })
  await coupling.getByRole('checkbox', { name: /Nonisothermal/i }).check()
  await coupling.getByRole('button', { name: 'Add coupling', exact: true }).click()
  await page.locator('footer').getByText('r5 saved', { exact: false }).waitFor()
} finally {
  await browser.close()
  host.close()
}
