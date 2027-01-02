// Reopen the two native test_routes projects and exercise the editable study and actual VTK scene.
import { chromium } from 'playwright'
import { readFile } from 'node:fs/promises'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'

const [solid, flow, out, mode] = process.argv.slice(2)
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
      await panel.getByText('Solution fields', { exact: true }).waitFor()
      await panel.getByText('Probe node', { exact: true }).first().click()
      await panel.getByText(/Node 0 · x_m/).waitFor()
      if (kind === 'spf') await panel.getByText('Particle 1 · outlet').waitFor()
      const extrema = panel.getByRole('region', {
        name: (kind === 'solid' ? 'stress' : 'velocity') + ' extrema',
      })
      await extrema.getByText('Locate extrema').click()
      const choice = extrema.getByLabel('Quantity')
      await choice.waitFor()
      assert.equal(await choice.inputValue(), kind === 'solid' ? 'von Mises stress' : 'Magnitude')
      await extrema
        .getByText(/XYZ \(m\)/)
        .first()
        .waitFor()
      const download = page.waitForEvent('download')
      await extrema.getByText('Export all extrema (CSV)').click()
      const csv = await readFile(await (await download).path(), 'utf8')
      assert.ok(csv.includes('field_checksum'))
      const maximum = csv.split('\n')[2].split(',')
      assert.equal(maximum[9], 'maximum')
      if (kind === 'solid') {
        assert.ok(Math.abs(Number(maximum[10]) - 1e6) < 100)
        await choice.selectOption('Maximum principal stress')
      } else assert.ok(Math.abs(Number(maximum[10]) - 0.002096) < 0.002096 * 0.08)
      await extrema.getByText('Plot quantity').click()
      const controls = page.locator('.plotControls')
      await controls
        .getByText(kind === 'solid' ? 'Maximum principal stress' : 'velocity · Magnitude', { exact: true })
        .waitFor()
      const evaluatedLegend = page.locator('.legend')
      await evaluatedLegend.waitFor({ timeout: 90000 })
      assert.ok((await evaluatedLegend.innerText()).includes(kind === 'solid' ? 'Pa' : 'm/s'))
      if (mode === 'reopen') {
        await controls.getByText('Open plot', { exact: true }).click()
        const reopened = controls.locator('output').filter({ hasText: 'Area mean' })
        await reopened.waitFor({ timeout: 90000 })
        if (kind === 'solid') {
          assert.match(await reopened.innerText(), /Area mean 1000000 Pa/)
          await evaluatedLegend.getByText('1100000', { exact: true }).waitFor()
        } else assert.match(await reopened.innerText(), /m\/s/)
        await page.screenshot({ path: join(out, kind + '-reopened.png') })
        console.log('Project plot reopened', kind, await reopened.innerText())
        continue
      }
      if (kind === 'solid') {
        await page
          .getByText(/Nearly uniform/)
          .first()
          .waitFor()
        const limits = page.getByRole('dialog', { name: 'Color limits' })
        await page.getByRole('button', { name: 'Color limits', exact: true }).click()
        await limits.getByLabel('Lower limit').fill('1200000')
        await limits.getByLabel('Upper limit').fill('1100000')
        await limits.getByText('Apply limits').click()
        await limits.getByRole('alert').waitFor()
        await limits.getByLabel('Lower limit').fill('900000')
        await limits.getByText('Apply limits').click()
        await evaluatedLegend.getByText('1100000', { exact: true }).waitFor()
      }
      await extrema.scrollIntoViewIfNeeded()
      await page.screenshot({ path: join(out, kind + '-extrema.png') })
      await controls.getByText('Cut plane', { exact: true }).click()
      const cut = controls.locator('output').filter({ hasText: 'Area mean' })
      await cut.waitFor({ timeout: 90000 })
      if (kind === 'solid') {
        assert.match(await cut.innerText(), /Area mean 1000000 Pa/)
        await evaluatedLegend.getByText('1100000', { exact: true }).waitFor()
      }
      await page
        .getByText(
          'Cut plane · ' + (kind === 'solid' ? 'Maximum principal stress' : 'velocity · Magnitude'),
          { exact: true },
        )
        .waitFor()
      await page.screenshot({ path: join(out, kind + '-section.png') })
      const plotOptions = controls.getByRole('button', { name: 'Plot options', exact: true })
      const closeOptions = controls.getByRole('button', { name: 'Close Plot options' })
      await plotOptions.click()
      await controls.getByText('Save plot to project').click()
      await controls.getByText(/Saved plot v[0-9]+ in project/).waitFor()
      await closeOptions.click()
      await controls.getByText('Save cut', { exact: true }).click()
      await controls.getByText(/Plane and color scale saved/).waitFor()
      await panel.getByText('View ' + label, { exact: true }).click()
      const legend = page.locator('.legend')
      await legend.waitFor({ timeout: 90000 })
      assert.ok((await legend.innerText()).includes(unit))
      await page.screenshot({ path: join(out, kind + '.png') })
      await plotOptions.click()
      await controls.getByText('Restore cut').click()
      await controls.getByText(/No cut saved for this quantity/).waitFor()
      await closeOptions.click()
      await extrema.getByText('Plot quantity').click()
      await plotOptions.click()
      await controls.getByText('Restore cut').click()
      await cut.waitFor({ timeout: 90000 })
      if (kind === 'solid') await evaluatedLegend.getByText('1100000', { exact: true }).waitFor()
      await closeOptions.click()
      await controls.getByText('Surface', { exact: true }).click()
      await plotOptions.click()
      await controls.getByText('Open plot', { exact: true }).click()
      await cut.waitFor({ timeout: 90000 })
      await closeOptions.click()
      if (kind === 'solid') await evaluatedLegend.getByText('1100000', { exact: true }).waitFor()
      console.log('Reopened', kind, (await legend.innerText()).slice(0, 110))
    } catch (e) {
      if (page)
        console.error(
          await page.locator('.plotControls').allInnerTexts(),
          (await page.locator('body').innerText()).slice(-520),
        )
      throw e
    } finally {
      await page?.close()
      host.close()
    }
  }
} finally {
  await browser.close()
}
