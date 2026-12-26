// Requires an explicitly configured SSH target and a disposable new project.
import { chromium } from 'playwright'
import { once } from 'node:events'
import assert from 'node:assert/strict'
import { tunnel } from './remote.mjs'
import { localPage } from './launch.mjs'
const [server, checkout, root] = process.argv.slice(2)
const project = root + '/ssh-check-' + Date.now()
const browser = await chromium.launch({
  headless: process.env.STUDIO_HEADLESS === '1',
  chromiumSandbox: true,
  args: ['--use-angle=swiftshader'],
})
let host
async function connect() {
  host = await tunnel(server, checkout, project)
  const page = await localPage(browser, host, { viewport: { width: 1480, height: 980 } })
  await page.goto(host.origin)
  await page.locator('#field-Vtot').waitFor({ timeout: 60000 })
  await page.locator('.caption').waitFor({ timeout: 60000 })
  await page.getByText('Remote · SSH', { exact: true }).waitFor()
  return page
}
try {
  const page = await connect()
  await page.locator('.menu').getByText('Solve').click()
  await page.locator('.live').filter({ hasText: 'solving' }).waitFor({ timeout: 120000 })
  const job = await page.locator('.jobs tbody tr .link').first().innerText()
  const ended = once(host.child, 'exit')
  host.child.kill('SIGKILL')
  await ended
  await page.close()
  await new Promise((done) => setTimeout(done, 3000))
  const again = await connect()
  const rows = again.locator('.jobs tbody tr')
  assert.equal(await rows.count(), 1)
  assert.equal(await rows.locator('.link').first().innerText(), job)
  await rows.getByText('completed', { exact: true }).waitFor({ timeout: 480000 })
  await rows.getByText('Open result').click()
  await again.locator('.legend').waitFor({ timeout: 60000 })
  await again.getByText('pass', { exact: true }).waitFor()
  assert.equal(await rows.count(), 1)
  await again.locator('.caption').filter({ hasText: 'Current model r1' }).waitFor()
  await again.locator('#field-Vtot').fill('21[mV]')
  await again.getByText('Preview changes', { exact: true }).click()
  await again.getByText('Commit revision', { exact: true }).click()
  await again.getByText('r2 · saved', { exact: true }).waitFor()
  await again.getByRole('button', { name: 'Studies', exact: true }).click()
  await rows.getByText('Open result').click()
  const historical = 'Historical result r1 · current model r2'
  await again.locator('.caption').filter({ hasText: historical }).waitFor()
  await again.locator('.resulthead').filter({ hasText: historical }).waitFor()
  if (process.argv[5]) await again.screenshot({ path: process.argv[5] })
  console.log(
    JSON.stringify({
      historical,
      remoteIndicator: true,
      check: 'forced tunnel loss during solving',
      sameRunPrefix: job,
      jobCount: 1,
      completed: true,
      verification: 'pass',
      fieldOpened: true,
      client: browser.version(),
    }),
  )
} finally {
  host?.close()
  await browser.close()
}
