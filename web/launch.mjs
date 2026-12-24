import { chromium } from 'playwright'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { once } from 'node:events'
import { constants } from 'node:fs'
import { mkdir, lstat, copyFile } from 'node:fs/promises'
import { join } from 'node:path'
import { randomUUID } from 'node:crypto'

// Managed Chromium removes downloads on context close. Persist an intentional
// export inside this project's private directory without trusting a supplied path.
export async function publishDownload(download, root) {
  const name = download.suggestedFilename()
  if (!/^[a-zA-Z0-9_-]{1,100}[.](esm|csv|json|png|step|stp|iges|igs|brep)$/.test(name))
    throw Error('Unsupported filename')
  const folder = join(root, 'exports')
  await mkdir(folder, { recursive: true, mode: 0o700 })
  const stat = await lstat(folder)
  if (
    !stat.isDirectory() ||
    stat.isSymbolicLink() ||
    (process.platform !== 'win32' && (stat.uid !== process.getuid() || stat.mode & 0o077))
  )
    throw Error('Private export folder required')
  const destination = join(folder, randomUUID().slice(0, 8) + '-' + name)
  await copyFile(await download.path(), destination, constants.COPYFILE_EXCL)
  return destination
}

export async function start(args) {
  const child = spawn('python3', ['-m', 'web.host', ...args], { stdio: ['pipe', 'pipe', 'inherit'] })
  return control(child)
}

export async function control(child, expected) {
  if (!child.pid) await once(child, 'spawn')
  child.stdin.on('error', () => child.kill())
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]()
  const origin = (await lines.next()).value
  if ((expected && origin !== expected) || !origin || !/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)) {
    child.stdin.end()
    child.kill()
    throw Error('Project could not be opened. Check owner lock, SSH and port availability.')
  }
  let first = true
  return {
    origin,
    child,
    close: () => child.stdin.end(),
    async pair(page, adapter) {
      if (page.url() !== origin + '/') throw Error('Unexpected origin')
      if (!first) child.stdin.write('\n')
      first = false
      const invite = (await lines.next()).value
      if (!invite || !/^[A-Za-z0-9_-]{43}$/.test(invite)) throw Error('Pairing failed')
      await page.evaluate(
        ([origin, key, adapter]) => {
          if (location.origin !== origin) throw Error('Unexpected page')
          const input = document.querySelector('input[name=pair]')
          if (input) {
            document.documentElement.dataset.adapter = adapter
            input.value = key
            input.form.requestSubmit()
          }
        },
        [origin, invite, adapter],
      )
    },
  }
}

export async function localPage(browser, host, options = {}) {
  const { software = false, app, ...settings } = options
  const context =
    app ?? (await browser.newContext({ viewport: null, serviceWorkers: 'block', ...settings }))
  let adapter = 'Adapter details unavailable'
  const cdp = await browser.newBrowserCDPSession()
  try {
    const { gpu } = await cdp.send('SystemInfo.getInfo')
    const devices = gpu.devices
      .map((d) =>
        [d.driverVendor, d.driverVersion, d.vendorId.toString(16) + '/' + d.deviceId.toString(16)].join(
          ' ',
        ),
      )
      .join(', ')
    adapter = (software ? 'Software requested' : 'Browser default') + ' · ' + devices
  } catch {
  } finally {
    await cdp.detach()
  }
  await context.route('**/*', (route) =>
    new URL(route.request().url()).origin === host.origin ? route.continue() : route.abort(),
  )
  const page = app ? (context.pages()[0] ?? (await context.waitForEvent('page'))) : await context.newPage()
  page.on('domcontentloaded', async () => {
    if (page.url() === host.origin + '/') {
      try {
        await page.waitForSelector('input[name=pair]', { timeout: 5000 })
        await host.pair(page, adapter)
      } catch {
        if (!page.isClosed()) console.error('Could not pair. Reload to retry.')
      }
    }
  })
  return page
}
if (import.meta.main) {
  const args = process.argv.slice(2)
  const software = !args.includes('--browser-default')
  console.log('Opening local Studio project…')
  const host = await start(args.filter((a) => a !== '--browser-default'))
  await review(host, args[0], software)
}

export async function review(host, root, software, benchmark) {
  let browser
  try {
    console.log('Project open. Starting sandboxed Chromium…')
    // Fresh disposable profile, blank app window. Attach routing and private
    // pairing before navigating to the assigned loopback origin.
    const app = await chromium.launchPersistentContext('', {
      headless: false,
      chromiumSandbox: true,
      viewport: null,
      serviceWorkers: 'block',
      ignoreDefaultArgs: ['about:blank'],
      args: ['--app=about:blank', ...(software ? ['--use-angle=swiftshader'] : [])],
    })
    browser = app.browser()
    const page = await localPage(browser, host, { software, app })
    if (host.child.exitCode !== null || host.child.signalCode) throw Error('Connection closed')
    const ended = once(host.child, 'exit').then(() => {
      if (!page.isClosed()) {
        console.error('Studio connection lost. Reconnect to the same project to recover existing jobs.')
        process.exitCode = 1
        return browser.close()
      }
    })
    const pending = new Set()
    page.on('download', (download) => {
      const task = publishDownload(download, root)
        .then((path) => console.log('Saved', path))
        .catch((error) => console.error('Export failed', error.message))
        .finally(() => pending.delete(task))
      pending.add(task)
    })
    const transfers = []
    if (benchmark) {
      const wasm = (r) => new URL(r.url()).pathname === '/vtkWebAssembly.wasm'
      page.on('requestfailed', (r) => {
        if (wasm(r)) transfers.push({ failure: r.failure()?.errorText })
      })
      page.on('response', (r) => {
        if (wasm(r))
          transfers.push({
            status: r.status(),
            encoding: r.headers()['content-encoding'] || 'identity',
            bytes: Number(r.headers()['content-length']),
          })
      })
      page.on('requestfinished', (r) => {
        if (wasm(r)) transfers.push({ received: true })
      })
    }
    console.log('Pairing workbench…')
    await page.goto(host.origin)
    await page.locator('.studio').waitFor({ timeout: 60000 })
    if (benchmark) {
      await benchmark(page, browser, software, transfers)
      return
    }
    console.log(
      'Studio is running. Close the workbench window to release the project. Jobs continue independently.',
    )
    await Promise.race([once(page, 'close'), once(browser, 'disconnected'), ended])
    await Promise.all(pending)
  } finally {
    host.close()
    await browser?.close()
  }
}
