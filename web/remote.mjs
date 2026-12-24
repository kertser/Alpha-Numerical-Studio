// Bind an exact pair of loopback ports. The remote owner trusts no proxy headers.
import { randomInt } from 'node:crypto'
import { spawn } from 'node:child_process'
import { createServer } from 'node:net'
import { once } from 'node:events'
import { homedir } from 'node:os'
import { join } from 'node:path'
import { writeFile } from 'node:fs/promises'
import { control, review } from './launch.mjs'

export function sshArgs(target, checkout, project, port, remote = port) {
  if (
    !/^(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9_.-]*$/.test(target) ||
    ![checkout, project].every((s) => /^\/[a-zA-Z0-9_./+ -]+$/.test(s)) ||
    !Number.isInteger(port) ||
    port < 1024 ||
    port > 65535 ||
    !Number.isInteger(remote) ||
    remote < 1024 ||
    remote > 65535
  )
    throw Error('Expected SSH alias and two absolute Linux paths')
  const address = '127.0.0.1:' + port
  return [
    '-T',
    '-a',
    '-x',
    '-o',
    'StrictHostKeyChecking=yes',
    '-o',
    'BatchMode=yes',
    '-o',
    'ConnectTimeout=15',
    '-o',
    'ExitOnForwardFailure=yes',
    '-o',
    'ControlMaster=no',
    '-o',
    'ControlPath=none',
    '-o',
    'ServerAliveInterval=15',
    '-o',
    'ServerAliveCountMax=3',
    '-L',
    address + ':127.0.0.1:' + remote,
    target,
    "exec '" +
      checkout +
      "/review-studio.sh' --server-only '" +
      project +
      "' --forward-port " +
      remote +
      ' --client-port ' +
      port,
  ]
}
export async function tunnel(target, checkout, project) {
  const listener = createServer()
  listener.listen(0, '127.0.0.1')
  await once(listener, 'listening')
  const { port } = listener.address()
  await new Promise((done) => listener.close(done))
  const remote = port < 49152 ? randomInt(49152, 65536) : randomInt(32768, 49152)
  const child = spawn('ssh', sshArgs(target, checkout, project, port, remote), {
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'inherit'],
  })
  return control(child, 'http://127.0.0.1:' + port)
}

async function benchmark(page, browser, software, transfers) {
  const cdp = await browser.newBrowserCDPSession()
  const { gpu } = await cdp.send('SystemInfo.getInfo')
  await cdp.detach()
  const report = {
    browser: browser.version(),
    platform: process.platform,
    requested: software ? 'SwiftShader' : 'browser default',
    devices: gpu.devices.map(({ vendorId, deviceId, driverVendor, driverVersion, deviceString }) => ({
      vendorId,
      deviceId,
      driverVendor,
      driverVersion,
      deviceString,
    })),
    webgl: gpu.featureStatus.webgl,
    webgl2: gpu.featureStatus.webgl2,
    transfers,
    frames: [],
  }
  await page.locator('.cover b,.caption b').first().waitFor({ timeout: 125000 })
  report.readyMs = await page.evaluate(() => performance.now())
  if (await page.locator('.cover b').count()) report.failure = await page.locator('.cover').innerText()
  else {
    const canvas = page.locator('canvas')
    await page.getByTitle('Graphics diagnostics').click()
    report.diagnostics = await page.locator('.gfx').innerText()
    await page.getByTitle('Graphics diagnostics').click()
    for (let i = 0; i < 40; i++) {
      const draw = await canvas.getAttribute('data-draws')
      const t = performance.now()
      await canvas.press(i < 20 ? 'ArrowRight' : 'ArrowLeft')
      await page.waitForFunction(
        (n) => Number(document.querySelector('canvas').dataset.draws) > Number(n),
        draw,
      )
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
      )
      report.frames.push({
        actionMs: performance.now() - t,
        workerMs: Number(await canvas.getAttribute('data-render-ms')),
      })
    }
    for (const key of ['actionMs', 'workerMs']) {
      const sorted = report.frames.map((f) => f[key]).sort((a, b) => a - b)
      report[key] = { p50: sorted[19], p95: sorted[37] }
    }
  }
  const file = join(homedir(), 'studio-gpu-' + Date.now() + '.json')
  await writeFile(file, JSON.stringify(report, null, 2), { mode: 0o600, flag: 'wx' })
  console.log('Client benchmark saved to', file)
  if (report.failure) process.exitCode = 2
}

if (import.meta.main) {
  const [target, checkout, project, ...options] = process.argv.slice(2)
  if (options.some((s) => !['--software', '--benchmark', '--browser'].includes(s)))
    throw Error('Unknown option')
  console.log('Verifying SSH host, connecting and starting the project service…')
  await review(
    () => tunnel(target, checkout, project),
    join(homedir(), '.alpha-numerical-studio'),
    options.includes('--software'),
    options.includes('--benchmark') ? benchmark : undefined,
    { remote: true, browserMode: options.includes('--browser') },
  )
}
