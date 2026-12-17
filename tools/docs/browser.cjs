/* Optional end-to-end check. Install Playwright and its pinned browser in an isolated tooling directory. */
const assert = require('node:assert/strict')
const { mkdirSync } = require('node:fs')
const { resolve } = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')

const site = resolve(process.argv[2] || 'build/site')
const output = process.argv[3]
const pageURL = (name) => pathToFileURL(resolve(site, name)).href

async function verify() {
  const browser = await chromium.launch()
  try {
    const context = await browser.newContext({ offline: true, viewport: { width: 1440, height: 1000 } })
    const network = []
    await context.route(/^https?:/, (route) => {
      network.push(route.request().url())
      return route.abort()
    })
    const page = await context.newPage()
    const failures = []
    page.on('pageerror', (error) => failures.push(error.message))
    await page.goto(pageURL('index.html'))
    assert.match(await page.title(), /Alpha-Numerical Studio/)
    await page.getByRole('searchbox', { name: 'Search documentation' }).pressSequentially('Euler')
    await page.locator('.search-result-item a').first().waitFor()
    if (output) {
      mkdirSync(output, { recursive: true })
      await page.getByRole('searchbox').fill('')
      await page.screenshot({ path: resolve(output, 'home-desktop.png'), fullPage: true })
    }
    await page.goto(pageURL('science-lab.html'))
    await page.locator('mjx-container svg').first().waitFor()
    const beer = page.locator('[data-science="beer"]')
    await beer.locator('output').waitFor()
    assert.match(await beer.locator('output').textContent(), /0\.8262261 W/)
    await beer.locator('[name="mu254"]').fill('0')
    assert.match(await beer.locator('output').textContent(), /0\.6196695 W/)
    await beer.locator('[name="volume"]').fill('0')
    assert.match(await beer.locator('output').textContent(), /must be positive/)
    await beer.locator('[name="volume"]').fill('1')
    await page.locator('[data-science="channel"] [name="viscosity"]').fill('0.01')
    assert.match(await page.locator('[data-science="channel"] output').textContent(), /0\.24 Pa/)
    await page.locator('[data-science="exposure"] [name="residence"]').fill('4')
    assert.match(await page.locator('[data-science="exposure"] output').textContent(), /28 J\/m²/)
    if (output) await page.screenshot({ path: resolve(output, 'science-desktop.png'), fullPage: true })

    const mobile = await context.newPage()
    await mobile.setViewportSize({ width: 390, height: 844 })
    await mobile.goto(pageURL('index.html'))
    await mobile.getByRole('button', { name: 'Toggle main menu' }).click()
    await mobile.getByRole('navigation', { name: 'Documentation' }).getByRole('link', { name: 'Models' }).click()
    await mobile.getByRole('link', { name: 'Download heat-sink.esm' }).waitFor()
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    if (output) await mobile.screenshot({ path: resolve(output, 'gallery-mobile.png'), fullPage: true })
    await mobile.goto(pageURL('science-lab.html'))
    await mobile.locator('[data-science="beer"] output').waitFor()
    assert.ok(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert.deepEqual(network, [])
    assert.deepEqual(failures, [])
    console.log('Offline browser checks passed for search, equations, calculators, model links and two viewport sizes.')
  } finally {
    await browser.close()
  }
}
verify().catch((error) => { console.error(error); process.exitCode = 1 })
