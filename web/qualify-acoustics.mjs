// Start with the prepared air domain from experiments.p3d.test_sphere.
import { chromium } from 'playwright'
import { start, localPage } from './launch.mjs'
const [root, base, inner, outer] = process.argv.slice(2)
const host = await start([root])
const browser = await chromium.launch({ chromiumSandbox: true, args: ['--use-angle=swiftshader'] })
try {
  const page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 950 } })
  await page.goto(host.origin)
  page.on('pageerror', (e) => console.log(e.message))
  const panel = page.locator('.scientificInputs')
  let rev = Number(base)
  for (const [kind, face, key, value] of [
    ['nacc', inner, 'an', '1[m/s^2]'],
    ['swr', outer, 'x0', '0[m]'],
    ['efc', outer, 'px', '2[m]'],
  ]) {
    await page.keyboard.press('Control+k')
    await page.locator('.commandMenu input').fill('input-acpr.' + kind)
    await page.locator('.commandMenu [data-command="input-acpr.' + kind + '"]').click()
    await panel.getByLabel('Native targets').fill(face)
    await panel.getByLabel('Value ' + key, { exact: true }).fill(value)
    await panel.getByText('Apply input', { exact: true }).click()
    await page
      .locator('footer')
      .getByText('r' + ++rev + ' saved', { exact: false })
      .waitFor()
  }
  await page.locator('[data-tag=mesh1]').click()
  await panel.getByText('Build mesh', { exact: true }).first().click()
  await panel.getByText('Show mesh', { exact: true }).waitFor({ timeout: 90000 })
  await page.locator('[data-tag=std1]').first().click()
  await panel.getByText('Solve', { exact: true }).click()
  const pressure = panel.getByText(/Exterior pressure ·/)
  await pressure.waitFor({ timeout: 180000 })
  const text = await pressure.innerText()
  console.log(text)
  const match = text.match(/· ([0-9.e+-]+) \+ ([0-9.e+-]+) i Pa/)
  if (!match || Math.hypot(Number(match[1]) - 0.00336807, Number(match[2]) - 0.00286933) > 0.02 * 0.004424)
    throw Error('Monopole mismatch')
  await panel.getByText('View acoustic pressure amplitude', { exact: true }).click()
  await page.locator('.legend').getByText('Pa', { exact: true }).waitFor({ timeout: 60000 })
  await pressure.scrollIntoViewIfNeeded()
  await page.screenshot({ path: root + '.png' })
  await panel.getByText('Plot exterior pattern').click()
  const analysis = page.getByRole('region', { name: 'Engineering Analysis', exact: true })
  const evaluate = analysis.getByRole('button', { name: 'Evaluate', exact: true })
  const radius = analysis.getByLabel('Radius (m)', { exact: true })
  await radius.fill('0.25')
  await evaluate.click()
  await analysis.getByText(/Place every sample outside/).waitFor()
  await radius.fill('2')
  await evaluate.click()
  await analysis.locator('.polar-response').waitFor()
  await analysis.getByRole('button', { name: 'Save analysis', exact: true }).click()
  await analysis.getByText('Analysis saved.').waitFor()
} finally {
  await browser.close()
  host.close()
}
