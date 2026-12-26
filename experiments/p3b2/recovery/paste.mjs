import { chromium } from '../../../web/node_modules/playwright/index.mjs'
import { localPage, start } from '../../../web/launch.mjs'
import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
const root = process.argv[2]
if (!root || existsSync(root)) throw Error('New disposable project required')
const host = await start([root, '--cad'])
let browser, page
try {
  browser = await chromium.launch({
    chromiumSandbox: true,
    headless: true,
    args: ['--use-angle=swiftshader'],
  })
  page = await localPage(browser, host, {
    software: true,
    viewport: { width: 1320, height: 930 },
  })
  page.setDefaultTimeout(60000)
  await page.goto(host.origin)
  const button = (name) =>
    page.getByRole('button', { name, exact: true }).first()
  await button('Parameters').click()
  await button('Add parameter').click()
  const tsv = Array.from({ length: 64 }, (_, i) =>
    ['width' + i, i + 1 + '[mm]', 'Specimen ' + i].join('\t'),
  ).join('\n')
  await page
    .context()
    .grantPermissions(['clipboard-write'], { origin: host.origin })
  await page.evaluate((s) => navigator.clipboard.writeText(s), tsv)
  await page.locator('#p-name-0').press('Control+v')
  await page.locator('#p-name-63').waitFor()
  assert.equal(await page.locator('#p-name-63').inputValue(), 'width63')
  await page.getByLabel('Filter parameters').fill('Specimen 63')
  assert.equal(await page.locator('.paramGrid tbody tr:visible').count(), 1)
  await page.screenshot({ path: root + '-filter.png' })
  await page.getByLabel('Filter parameters').fill('')
  await button('Apply parameters').click()
  await page
    .locator('footer')
    .getByText(/r2 saved/)
    .waitFor()
  await button('Parameters').click()
  await page.locator('#p-expr-1').fill('16[mm]')
  await button('Apply parameters').click()
  await page
    .locator('footer')
    .getByText(/r3 saved/)
    .waitFor()
  await page.keyboard.press('Control+z')
  await page
    .locator('footer')
    .getByText(/r4 saved/)
    .waitFor()
  await button('Parameters').click()
  assert.equal(await page.locator('#p-expr-1').inputValue(), '2[mm]')
  await page.screenshot({ path: root + '-undo.png' })
  console.log(
    '64-row paste, description filter, edit and revision Undo passed.',
  )
} catch (e) {
  await page?.screenshot({ path: root + '-failure.png' })
  throw e
} finally {
  await browser?.close()
  host.close()
}
