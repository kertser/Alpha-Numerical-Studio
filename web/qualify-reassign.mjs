// Start with the named 30 mm beam from experiments.p3d.reassign.
import { chromium } from 'playwright'
import { start, localPage } from './launch.mjs'
import { join } from 'node:path'
const [root, out] = process.argv.slice(2)
const browser = await chromium.launch({
  chromiumSandbox: true,
  headless: true,
  args: ['--use-angle=swiftshader'],
})
const host = await start([root])
const page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 950 } })
const panel = page.locator('.scientificInputs')
const button = (name) => page.getByRole('button', { name, exact: true }).first()
const saved = (rev) =>
  page
    .locator('footer')
    .filter({ hasText: 'r' + rev + ' saved' })
    .waitFor()
const canvas = page.locator('canvas')
page.setDefaultTimeout(14000)
page.on('pageerror', (e) => console.error(e.message))
try {
  await page.goto(host.origin)
  if (process.argv[4] === 'split') {
    await page.locator('[data-tag=geom1]').click()
    await button('Build all · F8').click()
    await button('Review assignments (3)').waitFor({ timeout: 60000 })
    await button('Review assignments (3)').click()
    let revision = 11
    await page.locator('[data-tag=std1]').first().click()
    await panel.locator('p.warning').filter({ hasText: /Reassign .*load/i })
      .getByRole('button', { name: 'Fix', exact: true }).click()
    await page.waitForFunction(() => document.activeElement?.id === 'input-selection')
    for (const [tag, level, ids] of [
      ['mat1', 'domain', '1, 2'],
      ['fix1', 'boundary', '1'],
      ['bndl1', 'boundary', '11'],
    ]) {
      await page.locator('[data-tag="' + tag + '"]').click()
      const input = panel.getByLabel('Native targets')
      if ((await input.inputValue()) !== '') throw Error('Stale targets')
      await button('Preview ' + level + ' IDs · ' + ids).click()
      await panel
        .getByText(new RegExp(ids.split(',').length + ' highlighted'))
        .first()
        .waitFor()
      if ((await input.inputValue()) !== ids) throw Error('Incorrect preview')
      if (tag === 'bndl1') {
        await panel.getByRole('checkbox', { name: /Replace named set/ }).check()
        await page.screenshot({ path: join(out, 'split.png') })
      }
      await button('Apply input').click()
      await saved(++revision)
    }
  } else if (process.argv[4] === 'mixed') {
    await page.locator('[data-tag=geom1]').click()
    await button('Build all · F8').click()
    await button('Review assignments (2)').waitFor({ timeout: 60000 })
    await button('Review assignments (2)').click()
    let revision = 12
    for (const [tag, level] of [
      ['mat1', 'domain'],
      ['temp1', 'boundary'],
    ]) {
      await page.locator('[data-tag="' + tag + '"]').click()
      const input = panel.getByLabel('Native targets')
      if ((await input.inputValue()) !== '') throw Error('Unconfirmed targets')
      await button('Include unchanged ' + level + ' IDs · 1').click()
      await panel
        .getByText(/1 highlighted/)
        .first()
        .waitFor()
      if ((await input.inputValue()) !== '1') throw Error('Wrong remapping')
      await panel.getByRole('checkbox', { name: /Replace named set/ }).check()
      if (tag === 'temp1') await page.screenshot({ path: join(out, 'mixed.png') })
      await button('Apply input').click()
      await saved(++revision)
    }
  } else {
    await page.locator('[data-tag=blk1]').click()
    await page.locator('#cad-w').fill('40[mm]')
    await button('Apply changes').click()
    await saved(11)
    await button('Build all · F8').click()
    await button('Review assignments (3)').waitFor({ timeout: 60000 })
    await button('Review assignments (3)').click()
    let rev = 11
    for (const [tag, id] of [
      ['mat1', '1'],
      ['fix1', '1'],
      ['bndl1', '6'],
    ]) {
      await page.locator('[data-tag="' + tag + '"]').click()
      const input = panel.getByLabel('Native targets')
      await input.waitFor()
      await page.locator('canvas[data-camera]').waitFor()
      if ((await input.inputValue()) !== '') throw Error('Stale selection')
      if (tag !== 'mat1') {
        await button('Iso').click()
        const axis = page
          .locator('svg g')
          .filter({ has: page.locator('title', { hasText: 'View along X' }) })
          .last()
        await axis.locator('text').click({ modifiers: tag === 'fix1' ? ['Shift'] : [] })
        await page.waitForFunction(() => {
          const c = JSON.parse(document.querySelector('canvas').dataset.camera)
          return Math.abs(c.position[1] - c.target[1]) < 1e-6
        })
      }
      for (let attempt = 0; attempt < 4; attempt++) {
        await canvas.click()
        try {
          await page.waitForFunction(
            (id) => document.querySelector('[aria-label="Native targets"]')?.value === id,
            id,
            { timeout: 2000 },
          )
          break
        } catch (e) {
          if (attempt === 3) throw e
        }
      }
      if (tag === 'bndl1') {
        await panel.getByRole('checkbox', { name: /Replace named set/ }).check()
        await page.screenshot({ path: join(out, 'reassignment.png') })
      }
      await button('Apply input').click()
      await saved(++rev)
      console.log('Reassigned', tag, rev)
    }
  }
  await page.locator('[data-tag=std1]').first().click()
  await panel.getByText('Preflight', { exact: true }).waitFor()
  await panel.getByLabel('Assignment review').waitFor({ state: 'detached' })
} catch (error) {
  console.error((await page.locator('body').innerText()).slice(-900))
  await page.screenshot({ path: join(out, 'failed.png') })
  throw error
} finally {
  await browser.close()
  host.close()
}
