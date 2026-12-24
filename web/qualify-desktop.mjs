import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { once } from 'node:events'
import { desktop, startup } from './desktop.mjs'
import { start, localPage } from './launch.mjs'
import { tunnel } from './remote.mjs'
const [root, out, server, checkout] = process.argv.slice(2)
if (!root || !out) throw Error('Pass a disposable project and fresh output directory')
mkdirSync(out, { recursive: true })
const result = { remote: !!server }
const directory = join(out, 'settings')
let previous
for (const stage of ['initial', 'restore', 'recover', 'browser']) {
  const { app, page, bounds, remember } = await desktop({
    software: true,
    directory,
    browserMode: stage === 'browser',
  })
  let host
  try {
    await startup(page, !!server)
    await page.waitForTimeout(600)
    const b = await bounds()
    result[stage] = {
      ...b,
      ...(await page.evaluate(() => ({
        chrome: outerHeight - innerHeight,
        widthInset: outerWidth - innerWidth,
        dpr: devicePixelRatio,
      }))),
    }
    console.log(stage, result[stage])
    if (stage === 'initial') {
      await page.screenshot({ path: join(out, 'startup.png') })
      assert.equal(b.windowState, 'maximized')
      if (server) {
        await assert.rejects(tunnel(server, checkout + '/missing-review-install', root))
        await startup(page, true, true)
        await page.screenshot({ path: join(out, 'connection-error.png') })
        await startup(page, true)
      }
      host = server ? await tunnel(server, checkout, root) : await start([root, '--cad'])
      await localPage(app.browser(), host, { app, software: true })
      const original = host.pair
      let seen = 0
      host.pair = async (page, ...args) => {
        assert.equal(await page.locator('input[type=password]').count(), 0)
        seen++
        return original(page, ...args)
      }
      // Deliberately reject one session exchange, then let the real host pair on retry.
      await page.route('**/v1/session', (route) => route.fulfill({ status: 403, body: '{}' }), { times: 1 })
      await page.goto(host.origin)
      await page.getByRole('alert').waitFor()
      await page.screenshot({ path: join(out, 'reconnect.png') })
      await page.getByText('Reconnect').click()
      await page.locator('.studio').waitFor({ timeout: 45000 })
      await page.reload()
      await page.locator('.studio').waitFor({ timeout: 45000 })
      assert.equal(seen, 3)
      result.workbenchInset = await page.evaluate(() => outerHeight - innerHeight)
      assert.ok(result.workbenchInset <= result.initial.chrome + 6, 'Unexpected browser controls in Studio')
      assert.equal(page.url(), host.origin + '/')
      result.auth = 'No password field during pairing. Reload acquired a fresh session at the bare origin.'
      await page.screenshot({ path: join(out, 'opened.png') })
      const c = await app.newCDPSession(page)
      const { windowId } = await c.send('Browser.getWindowForTarget')
      await c.send('Browser.setWindowBounds', { windowId, bounds: { windowState: 'normal' } })
      await page.waitForTimeout(400)
      await c.send('Browser.setWindowBounds', {
        windowId,
        bounds: { left: 90, top: 70, width: 1100, height: 740 },
      })
      await page.waitForTimeout(900)
      await remember()
      previous = JSON.parse(readFileSync(join(directory, 'workbench-window.json')))
      assert.equal(previous.windowState, 'normal')
    } else if (stage === 'restore') {
      for (const key of ['left', 'top', 'width', 'height'])
        assert.ok(Math.abs(b[key] - previous[key]) < 20, key)
    } else if (stage === 'recover') assert.equal(b.windowState, 'maximized')
    else assert.ok(result.browser.chrome > result.initial.chrome + 30)
  } finally {
    await app.close()
    if (host) {
      host.close()
      if (host.child.exitCode === null && !host.child.signalCode) await once(host.child, 'exit')
    }
  }
  if (stage === 'restore')
    writeFileSync(join(directory, 'workbench-window.json'), JSON.stringify({ ...previous, left: -12000 }))
}
writeFileSync(join(out, 'desktop.json'), JSON.stringify(result, null, 2) + '\n')
