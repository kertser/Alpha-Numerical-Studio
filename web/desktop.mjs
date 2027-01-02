// Desktop policy belongs to the launcher. Store placement only, outside the disposable profile.
import { chromium } from 'playwright'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { mkdir, readFile, rename, writeFile, lstat, unlink } from 'node:fs/promises'
import { randomUUID } from 'node:crypto'

export function placement(value) {
  if (!value || !['normal', 'maximized'].includes(value.windowState)) return
  const { left, top, width, height, windowState } = value
  if (
    ![left, top, width, height].every(Number.isSafeInteger) ||
    Math.max(Math.abs(left), Math.abs(top)) > 65536 ||
    width < 640 ||
    height < 430 ||
    width > 32768 ||
    height > 32768
  )
    return
  return { left, top, width, height, windowState }
}
export function accessible(b, s) {
  return (
    b.left >= s.left - 12 &&
    b.top >= s.top - 12 &&
    b.left + b.width <= s.left + s.width + 12 &&
    b.top + b.height <= s.top + s.height + 12
  )
}
export async function desktop({
  software = false,
  browserMode = false,
  directory = join(homedir(), '.alpha-numerical-studio'),
} = {}) {
  const path = join(directory, 'workbench-window.json')
  let saved
  try {
    const stat = await lstat(path)
    if (stat.isFile() && stat.size <= 1024) saved = placement(JSON.parse(await readFile(path, 'utf8')))
  } catch {}
  const args = software ? ['--use-angle=swiftshader'] : []
  if (!browserMode)
    args.push(
      '--app=data:text/html,%3Ctitle%3EAlpha-Numerical%20Studio%3C/title%3E',
      '--class=alpha-numerical-studio',
    )
  if (saved)
    args.push(
      '--window-position=' + saved.left + ',' + saved.top,
      '--window-size=' + saved.width + ',' + saved.height,
    )
  if (saved?.windowState !== 'normal') args.push('--start-maximized')
  const app = await chromium.launchPersistentContext('', {
    headless: false,
    chromiumSandbox: true,
    viewport: null,
    serviceWorkers: 'block',
    ignoreDefaultArgs: browserMode ? [] : ['about:blank'],
    args,
  })
  const page = app.pages()[0] ?? (await app.waitForEvent('page'))
  const cdp = await app.newCDPSession(page)
  const { windowId } = await cdp.send('Browser.getWindowForTarget')
  const bounds = async () => (await cdp.send('Browser.getWindowBounds', { windowId })).bounds
  const set = (bounds) => cdp.send('Browser.setWindowBounds', { windowId, bounds })
  try {
    if (saved?.windowState === 'normal') {
      const { left, top, width, height } = saved
      if ((await bounds()).windowState !== 'normal') await set({ windowState: 'normal' })
      await set({ left, top, width, height })
      await page.waitForTimeout(160)
    }
    const area = await page.evaluate(() => ({
      left: screen.availLeft,
      top: screen.availTop,
      width: screen.availWidth,
      height: screen.availHeight,
    }))
    if (saved?.windowState !== 'normal' || !accessible(saved, area)) {
      if (saved && !accessible(saved, area)) {
        if ((await bounds()).windowState !== 'normal') await set({ windowState: 'normal' })
        await set({
          left: area.left + 24,
          top: area.top + 24,
          width: Math.max(640, area.width - 48),
          height: Math.max(430, area.height - 48),
        })
      }
      await set({ windowState: 'maximized' })
    }
  } catch {
    console.warn('The window manager controls placement on this desktop.')
  }
  let previous = '',
    writing = false
  async function remember() {
    if (browserMode || writing || page.isClosed()) return
    writing = true
    const tmp = path + '.' + randomUUID()
    try {
      const b = placement(await bounds())
      if (!b || previous === JSON.stringify(b)) return
      await mkdir(directory, { recursive: true, mode: 0o700 })
      if (!(await lstat(directory)).isDirectory()) throw Error()
      await writeFile(tmp, JSON.stringify(b), { flag: 'wx', mode: 0o600 })
      await rename(tmp, path)
      previous = JSON.stringify(b)
    } catch {
      await unlink(tmp).catch(() => {})
    } finally {
      writing = false
    }
  }
  const timer = setInterval(remember, 800)
  timer.unref()
  page.once('close', () => clearInterval(timer))
  return { app, page, remember, bounds }
}

export async function startup(page, remote, error = false) {
  if (page.url() !== 'about:blank') await page.goto('about:blank')
  // Static, network-free launcher surface. No project identifiers or server diagnostics enter this document.
  const title = error
    ? 'Unable to open Studio'
    : remote
      ? 'Connecting to Studio Remote'
      : 'Opening your workspace'
  const message = error
    ? remote
      ? 'Check your verified host, unlocked SSH key, server installation and project lock.'
      : 'Check the Studio installation, project permissions and writer lock.'
    : remote
      ? 'Verifying the SSH host and requesting the project service…'
      : 'Starting the local project service…'
  const icon = 'data:image/png;base64,' + await readFile(new URL('../studio/identity/studio.png', import.meta.url), 'base64')
  await page.setContent(`<!doctype html><html lang="en"><meta charset="utf-8"><title>Alpha-Numerical Studio</title>
 <link rel="icon" type="image/png" href="${icon}">
 <style>body{margin:0;background:#eff3f8;color:#18304e;display:grid;place-content:center;min-height:100vh;font:15px/1.6 system-ui}main{max-width:480px;padding:40px}b{font-size:18px}img{vertical-align:middle;margin-right:14px}h1{font-size:25px;margin:42px 0 5px}p{color:#4a627c;margin:5px 0 22px}progress{width:100%;height:6px;accent-color:#00786e}small{color:#526c88}</style>
 <main><b><img alt="" width="46" height="46" src="${icon}">Alpha-Numerical Studio</b><h1>${title}</h1><p>${message}</p>${error ? '<small>Close this window to return to the launcher and retry.</small>' : '<progress aria-label="Connecting"></progress>'}</main></html>`)
}
