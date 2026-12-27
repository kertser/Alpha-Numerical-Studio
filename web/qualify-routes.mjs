// Reopen the two native test_routes projects and exercise the editable study and actual VTK scene.
import { chromium } from 'playwright'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'

const [solid, flow, out] = process.argv.slice(2)
const browser = await chromium.launch({
  chromiumSandbox: true,
  headless: true,
  args: ['--use-angle=swiftshader'],
})
try {
  for (const [path, kind, label, unit] of [
    [solid, 'solid', 'displacement magnitude', 'm'],
    [flow, 'spf', 'pressure', 'Pa'],
  ]) {
    const host = await start([path])
    let page
    try {
      page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 900 } })
      page.setDefaultTimeout(30000)
      page.on('pageerror', (e) => console.error(e.message))
      await page.goto(host.origin)
      await page.locator('[data-tag=std1]').first().click()
      const panel = page.locator('.scientificInputs')
      if (kind === 'spf') {
        await panel.getByText('Passive particle', { exact: false }).first().click()
        assert.equal(await panel.locator('input[name=x]').inputValue(), '0.01')
      }
      await panel.getByLabel('Attempt').selectOption({ index: 0 })
      await panel.getByText('Native fields', { exact: true }).waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
      if (kind === 'spf') await panel.getByText('Particle 1 · outlet').waitFor()
      await panel.getByText('View ' + label, { exact: true }).click()
      const legend = page.locator('.legend')
      await legend.waitFor({ timeout: 90000 })
      assert.ok((await legend.innerText()).includes(unit))
      await page.screenshot({ path: join(out, kind + '.png') })
      console.log('Reopened', kind, (await legend.innerText()).slice(0, 110))
    } catch (e) {
      if (page) console.error((await page.locator('body').innerText()).slice(-520))
      throw e
    } finally {
      await page?.close()
      host.close()
    }
  }
} finally {
  await browser.close()
}
