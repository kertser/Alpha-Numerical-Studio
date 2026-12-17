/* Optional end-to-end check. Install Playwright and its pinned browser in an isolated tooling directory. */
const assert = require('node:assert/strict')
const { mkdirSync, writeFileSync } = require('node:fs')
const { resolve } = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')

const site = resolve(process.argv[2] || 'build/site')
const output = process.argv[3]
const pageURL = (name) => pathToFileURL(resolve(site, name)).href

async function verifyEquations(page) {
  const cases = [
    { heading: 'beer-lambert', text: 'Pᵢ(x)=Pᵢ(0)e^(−μᵢx)', glyphs: ['2212', '1D707'] },
    { heading: 'channel', text: 'Δp=(12μLU)/(H^2)', glyphs: ['394', '1D707'] },
    { heading: 'exposure', text: 'D=∫_0^(t_exit) E(t) dt', glyphs: ['222B', '64'] },
  ]
  const actual = []
  for (const { heading, text, glyphs } of cases) {
    const section = page.locator('#' + heading).locator('..')
    await section.locator('mjx-container svg').first().waitFor()
    const formula = await section.locator('mjx-container').evaluateAll((containers, expected) => {
      const compact = (s) => (s || '').replace(/\s/g, '')
      for (const container of containers) {
        const math = container.querySelector('mjx-assistive-mml math')
        const svg = container.querySelector('svg')
        if (!math || !svg || math.querySelector('merror')) continue
        let matched = false
        if (expected === 'beer-lambert') {
          const power = math.querySelector('msup')
          const bands = [...math.children].filter((node) => node.localName === 'msub')
          matched = bands.map((node) => compact(node.textContent)).join(',') === 'Pi,Pi' &&
            compact(power?.children[0]?.textContent) === 'e' &&
            compact(power?.children[1]?.textContent) === '−μix' &&
            compact(power?.querySelector('msub')?.textContent) === 'μi' &&
            compact(math.textContent) === 'Pi(x)=Pi(0)e−μix'
        } else if (expected === 'channel') {
          const fraction = math.querySelector('mfrac')
          const denominator = fraction?.children[1]
          matched = compact(math.textContent).startsWith('Δp=') &&
            compact(fraction?.children[0]?.textContent) === '12μLU' &&
            denominator?.localName === 'msup' &&
            compact(denominator.children[0]?.textContent) === 'H' &&
            compact(denominator.children[1]?.textContent) === '2'
        } else {
          const integral = math.querySelector('msubsup')
          matched = compact(integral?.children[0]?.textContent) === '∫' &&
            compact(integral?.children[1]?.textContent) === '0' &&
            compact(integral?.children[2]?.querySelector('msub')?.textContent) === 'texit' &&
            compact(math.textContent) === 'D=∫0texitE(t)dt'
        }
        if (matched) return {
          mathml: math.outerHTML,
          glyphs: [...svg.querySelectorAll('use[data-c]')].map((node) => node.getAttribute('data-c')),
        }
      }
      return null
    }, heading)
    assert.ok(formula, 'Rendered equation structure is incorrect: ' + text)
    for (const glyph of glyphs) assert.ok(formula.glyphs.includes(glyph), 'Missing rendered glyph for ' + text)
    actual.push({ equation: text, ...formula })
  }
  return actual
}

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
    await page.waitForFunction(() => Boolean(window.MathJax?.startup?.promise))
    await page.evaluate(() => window.MathJax.startup.promise.then(() => null))
    const equations = await verifyEquations(page)
    if (output) writeFileSync(resolve(output, 'rendered-equations.json'), JSON.stringify(equations, null, 2) + '\n')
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
    console.log('Offline browser checks passed for search, equation glyphs and structure, calculators, model links and two viewports.')
  } finally {
    await browser.close()
  }
}
verify().catch((error) => { console.error(error); process.exitCode = 1 })
