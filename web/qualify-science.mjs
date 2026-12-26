import assert from 'node:assert/strict'

// Continue the existing blank-project CAD replay through the same visible controls as the owner.
export async function qualifyScience({ page, profile, edit, shot, click, log }) {
  const panel = page.locator('.scientificInputs')
  const action = (name) => panel.getByRole('button', { name, exact: true })
  const back = async () => {
    await panel.getByText(/domains · .* exterior faces/).waitFor()
    if (await action('Back').count()) await action('Back').click()
  }
  async function input(kind, targets, fields = {}, library) {
    await back()
    await panel.locator('[data-input="' + kind + '"]').click()
    if (library) await panel.getByLabel('Material source').selectOption(library)
    if (targets) await panel.getByLabel('Native targets').fill(targets)
    for (const [k, v] of Object.entries(fields)) await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
    await edit('Apply input')
    console.log('input', kind, targets)
  }
  await click('Science')
  await edit('Use final geometry')
  for (const kind of profile === 'heat' ? ['ht'] : ['ec', 'ht', 'mp.jh']) {
    await back()
    const button = panel.locator('[data-interface="' + kind + '"]')
    await edit((await button.innerText()).trim())
  }
  if (profile === 'heat') {
    await input('material', '1', { k: '10[W/(m*K)]', rho: '1000[kg/m^3]', Cp: '800[J/(kg*K)]' })
    await input('ht.temperature', '1', { T0: '310[K]' })
    await input('ht.temperature', '6', { T0: '290[K]' })
    await input('mesh.size', null, { hmax: '5[mm]', hmin: '2.5[mm]' })
  } else {
    await input('material', '1', {}, 'Copper')
    await input('material', '2-7', {}, 'Titanium beta-21S')
    await input('ec.pot', '43', { V0: 'Vtot' })
    await input('ec.ground', '7,14')
    await input('ht.heatflux', '1-6,10,11,13,17,18,20,22,24,26,28-32,37,39-42', {
      h: 'htc',
      Text: '293.15[K]',
    })
    await input('mesh.size', null, { hmax: 'mh', hmin: 'mh-mh/3' })
  }
  await back()
  await shot('assignments')
  await action('Study').click()
  await action('Generate mesh').click()
  await action('Inspect mesh').waitFor({ timeout: 120000 })
  await action('Inspect mesh').click()
  await page.locator('.caption').filter({ hasText: 'Quadratic mesh' }).waitFor({ timeout: 90000 })
  await shot('mesh')
  await edit('Create stationary study')
  await action('Study').click()
  await action('Solve').click()
  await action('View temperature').waitFor({ timeout: 600000 })
  await action('View temperature').click()
  await page.locator('.legend').waitFor({ timeout: 90000 })
  log.result = await panel.innerText()
  assert.match(log.result, /converged/)
  assert.match(log.result, profile === 'heat' ? /volume mean\s*300 K/ : /volume mean\s*322\.750/)
  const canvas = page.locator('canvas')
  log.heapBytes = Number(await canvas.getAttribute('data-heap'))
  for (let i = 0; i < 4; i++) {
    const before = await canvas.getAttribute('data-draws')
    const t = performance.now()
    await canvas.press('ArrowRight')
    await page.waitForFunction((n) => document.querySelector('canvas').dataset.draws !== n, before)
    log.frames.push(performance.now() - t)
  }
  await shot('temperature')
}
