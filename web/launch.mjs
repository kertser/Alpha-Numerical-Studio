import { desktop, startup } from './desktop.mjs'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { once } from 'node:events'
import { constants } from 'node:fs'
import { mkdir, lstat, copyFile, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { createHash, randomUUID } from 'node:crypto'

// Managed Chromium removes downloads on context close. Persist an intentional
// export inside this project's private directory without trusting a supplied path.
export async function publishDownload(download, root) {
  const name = download.suggestedFilename()
  const mesh = /^[0-9a-f]{32}-([0-9a-f]{64})[.]npz$/.exec(name)
  const report = /^studio-report-[\p{L}\p{N}_-]{1,52}[.]html$/u.test(name)
  if (!mesh && !report && !/^[a-zA-Z0-9_-]{1,100}[.](esm|csv|json|png|step|stp|iges|igs|brep)$/.test(name))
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
  if (mesh) {
    // Persist only the bytes whose digest matches the sealed job artifact.
    const file = await download.path()
    const info = await lstat(file)
    if (!info.isFile() || info.size < 1 || info.size > 64 * 1024 ** 2) throw Error('Invalid mesh size')
    const bytes = await readFile(file)
    if (createHash('sha256').update(bytes).digest('hex') !== mesh[1])
      throw Error('Mesh integrity check failed')
    await writeFile(destination, bytes, { flag: 'wx', mode: 0o600 })
  } else {
    await copyFile(await download.path(), destination, constants.COPYFILE_EXCL)
  }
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
          if (location.href !== origin + '/' || document.documentElement.dataset.launch !== 'ready')
            throw Error('Unexpected page')
          delete document.documentElement.dataset.launch
          document.documentElement.dataset.adapter = adapter
          window.dispatchEvent(new CustomEvent('studio:launch', { detail: key }))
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
        await page.waitForSelector('html[data-launch=ready]', { state: 'attached', timeout: 15000 })
        await host.pair(page, adapter)
      } catch {
        if (!page.isClosed()) console.error('Could not pair. Reload to retry.')
      }
    }
  })
  const title = process.env.STUDIO_MANAGER_TITLE
  if (title) {
    await page.addInitScript(
      ({ title, connection, tutorial, lesson }) => {
        if (window.self !== window.top) return
        const apply = () => {
          document.documentElement.dataset.manager = 'true'
          document.documentElement.dataset.projectTitle = title
          if (tutorial) document.documentElement.dataset.tutorial = tutorial
          if (tutorial && lesson) document.documentElement.dataset.lesson = lesson
          document.documentElement.dataset.connection = connection
        }
        if (document.documentElement) apply()
        else {
          const observer = new MutationObserver(() => {
            if (document.documentElement) {
              apply()
              observer.disconnect()
            }
          })
          observer.observe(document, { childList: true })
        }
      },
      { title, tutorial: process.env.STUDIO_TUTORIAL, lesson: process.env.STUDIO_LESSON, connection: process.env.STUDIO_CONNECTION || 'Local workstation' },
    )
  }
  return page
}
if (import.meta.main) {
  const args = process.argv.slice(2)
  const software = !args.includes('--browser-default')
  console.log('Opening local Studio project…')
  const flags = ['--browser-default', '--browser', '--desktop']
  await review(() => start(args.filter((a) => !flags.includes(a))), args[0], software, undefined, {
    browserMode: args.includes('--browser'),
  })
}

export async function review(open, root, software, benchmark, options = {}) {
  let browser, host, surface
  try {
    console.log('Preparing the Studio application window…')
    const { app, page: initial } = await desktop({ software, ...options })
    surface = initial
    browser = app.browser()
    await startup(surface, options.remote)
    host = await open()
    const page = await localPage(browser, host, { software, app })
    if (host.child.exitCode !== null || host.child.signalCode) throw Error('Connection closed')
    const ended = once(host.child, 'exit').then(() => {
      if (!page.isClosed()) {
        console.error('Studio connection lost. Reconnect to the same project to recover existing jobs.')
        process.exitCode = 1
        return browser.close()
      }
    })
    const title = process.env.STUDIO_MANAGER_TITLE
    // A top-level Chromium app with navigation history can reject window.close().
    // Only the paired main frame may close its own window. No paths or host actions.
    await page.exposeBinding('studioCloseProject', async ({ frame }, action) => {
      if (frame !== page.mainFrame() || frame.url() !== host.origin + '/') throw Error('Unexpected origin')
      if (title && action != null) {
        if (!['new', 'open', 'save', 'saveAs', 'rename', 'projects'].includes(action))
          throw Error('Unknown project action')
        // A hint only. The native manager confirms all mutations after the host exits.
        console.log('studio-manager ' + action)
      }
      await page.close()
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
  } catch (error) {
    if (surface && !surface.isClosed()) {
      if (!host) {
        await startup(surface, options.remote, true)
        await once(surface, 'close')
      }
      throw Error('Studio could not connect. Check authentication, installation and project ownership.')
    }
    if (!surface) throw error
  } finally {
    host?.close()
    await browser?.close()
    if (host && host.child.exitCode === null && !host.child.signalCode)
      await Promise.race([once(host.child, 'exit'), new Promise((done) => setTimeout(done, 5000).unref())])
  }
}
