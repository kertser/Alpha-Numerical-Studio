// From empty project to a ready static study. Use only a fresh review directory and private HOME.
import { chromium } from 'playwright'
import { existsSync } from 'node:fs'
import { start, localPage } from './launch.mjs'

const root = process.argv[2]
if (!root || existsSync(root)) throw Error('Use an unused directory')
const browser = await chromium.launch({
  chromiumSandbox: true,
  headless: true,
  args: ['--use-angle=swiftshader'],
})
const host = await start([root, '--cad'])
let page
try {
  page = await localPage(browser, host, { software: true, viewport: { width: 1440, height: 900 } })
  page.setDefaultTimeout(15000)
  page.on('pageerror', (e) => console.error(e.message))
  await page.goto(host.origin)
  const panel = page.locator('.scientificInputs')
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const menu = async (group, command) => {
    await page.locator('[data-main="' + group + '"]').click()
    await page.locator('.commandMenu [data-command="' + command + '"]').click()
  }
  let rev = 1
  const saved = async () => {
    await page
      .locator('footer')
      .getByText('r' + ++rev + ' saved', { exact: false })
      .waitFor()
  }
  await menu('Physics', 'add-solid')
  await saved()
  await page.locator('[data-tag=geom1]').click()
  await page.locator('[data-kind="geom.block"]').click()
  for (const [k, v] of Object.entries({ w: '40[mm]', d: '10[mm]', h: '10[mm]' }))
    await page.locator('#cad-' + k).fill(v)
  await button('Add feature').click()
  await saved()
  await button('Build all · F8').click()
  await page.locator('.caption').filter({ hasText: 'r3 ' }).waitFor({ timeout: 90000 })
  await menu('Physics', 'physics')
  await button('Use final geometry').click()
  await saved()
  await menu('Materials', 'input-material')
  await panel.getByLabel('Native targets').fill('1')
  await panel.getByText(/Browse material library/).click()
  const library = page.getByRole('dialog', { name: 'Material Library' })
  await library.getByLabel('Search materials').fill('1.0503')
  await library.getByText('1C45', { exact: true }).first().click()
  await library.getByRole('checkbox').last().check()
  await library.locator('.mlFooter .primary').click()
  await saved()
  for (const [kind, id, values] of [
    ['solid.fixed', '1', {}],
    ['solid.bload', '6', { Fx: '1[MPa]' }],
    ['mesh.size', '', { hmax: '2[mm]', hmin: '1[mm]' }],
  ]) {
    await menu(kind.startsWith('mesh') ? 'Mesh' : 'Physics', 'input-' + kind)
    if (id) await panel.getByLabel('Native targets').fill(id)
    for (const [k, v] of Object.entries(values))
      await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
    await button('Apply input').click()
    await saved()
  }
  await menu('Study', 'add-stationary')
  await saved()
  await page.locator('[data-tag=std1]').first().click()
  await panel.getByText('Preflight', { exact: true }).waitFor()
  console.log('Authored static study through revision', rev, (await panel.innerText()).slice(0, 210))
} catch (error) {
  if (page) console.error((await page.locator('body').innerText()).slice(-640))
  throw error
} finally {
  await browser.close()
  host.close()
}
