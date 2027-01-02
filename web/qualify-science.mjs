import assert from 'node:assert/strict'
import { publishDownload } from './launch.mjs'
import { stat } from 'node:fs/promises'

// Continue the existing blank-project CAD replay through the same visible controls as the owner.
export async function qualifyScience({ page, profile, edit, shot, click, log, out }) {
  const workflow = profile === 'heat' && !!process.env.STUDIO_WORKFLOW
  const panel = page.locator('.scientificInputs')
  const action = (name) => panel.getByRole('button', { name, exact: true })
  async function command(group, id, tag) {
    if (tag) await page.locator('[data-tag="' + tag + '"]').click({ button: 'right' })
    else if (group === 'Physics' && id.startsWith('input-')) {
      await page.keyboard.press('Control+k')
      await page.locator('.commandMenu input').fill(id)
    } else await page.locator('.mainCommands').getByText(group, { exact: true }).click()
    const option = page.locator('.commandMenu [data-command="' + id + '"]')
    await option.waitFor()
    return option
  }
  async function input(kind, targets, fields = {}, library) {
    const heat = profile === 'heat'
    const group = kind === 'material' ? 'Materials' : kind.endsWith('size') ? 'Mesh' : 'Physics'
    const context = kind.startsWith('ht.') ? 'ht' : group === 'Mesh' ? 'mesh1' : undefined
    const graphical = workflow && kind === 'ht.temperature'
    if (!graphical) await (await command(group, 'input-' + kind, context)).click()
    else await page.getByLabel('Pick level').selectOption('boundary')
    if (kind === 'material' && !library)
      await page
        .getByRole('dialog', { name: 'Material Library' })
        .getByRole('button', { name: 'Cancel', exact: true })
        .click()
    if (library) {
      await panel.getByLabel('Search materials').fill(library)
      await action(library).click()
      if (library === 'Copper') await shot('copper')
      await action('Use ' + library).click()
    }
    if (targets && heat && kind !== 'material') {
      const canvas = page.locator('canvas')
      if (kind === 'ht.temperature') {
        await click('Camera views')
        await click(targets === '1' ? '−X' : '+X')
        await click('Close view controls')
        await page.waitForFunction(
          (sign) => {
            const c = JSON.parse(document.querySelector('canvas').dataset.camera)
            return sign * (c.position[0] - c.target[0]) > 0 && Math.abs(c.position[1] - c.target[1]) < 1e-7
          },
          targets === '1' ? -1 : 1,
        )
      }
      if (graphical) {
        if (targets === '1') await canvas.click()
        await canvas.click({ button: 'right' })
        await page.locator('.commandMenu [data-command="input-ht.temperature"]').click()
      } else await canvas.click()
      await page.waitForFunction(
        (value) => document.querySelector('input[aria-label="Native targets"]')?.value === value,
        targets,
      )
    } else if (targets) await panel.getByLabel('Native targets').fill(targets)
    for (const [k, v] of Object.entries(fields))
      await panel.getByLabel('Value ' + k, { exact: true }).fill(v)
    if (fields.T0 === '310') {
      const unit = panel.getByLabel('Unit T0')
      for (const [display, expected] of [
        ['degC', 36.85],
        ['K', 310],
      ]) {
        await unit.selectOption(display)
        await page.waitForFunction(
          ([display, expected]) =>
            document.querySelector('[aria-label="Unit T0"]').value === display &&
            Math.abs(Number(document.querySelector('#input-T0').value) - expected) < 1e-10,
          [display, expected],
        )
      }
    }
    if (graphical && targets === '1') await shot('physics')
    await edit('Apply input')
    if (graphical) {
      const expected = targets === '1' ? 1 : 2
      await page.locator('[data-tag=temp' + expected + ']').waitFor()
      assert.equal(await page.locator('[data-tag^=temp]').count(), expected)
    }
    console.log('input', kind, targets)
  }
  await (await command('Physics', 'physics')).click()
  if (workflow) {
    await (await command('Definitions', 'input-define')).click()
    await panel.getByLabel('Definition type').selectOption('func.analytic')
    await panel.getByLabel('Name', { exact: true }).fill('warm')
    await panel.getByLabel('Expression', { exact: true }).fill('310[K]+0[K]*')
    await panel.getByLabel('Insert symbol for Expression').click()
    await shot('functions')
    await page.getByLabel('Find symbol').fill('circle')
    await page.getByLabel('Find symbol').press('Enter')
    assert.equal(await panel.getByLabel('Expression', { exact: true }).inputValue(), '310[K]+0[K]*pi')
    await panel.getByLabel('Expression', { exact: true }).fill('300[K]+5[K]*x')
    await edit('Apply input')
    await action('Plot values').click()
    await panel.locator('.definition-plot canvas').press('End')
    assert.match(await panel.locator('.definition-plot output').innerText(), /305 K/)
    log.function = 'warm(1) = 305 K'
    await (await command('Physics', 'physics')).click()
    await panel.getByLabel('Availability').selectOption('all')
    assert.ok(await panel.getByText('Geomechanics', { exact: true }).count())
    await panel.getByLabel('Availability').selectOption('available')
  }
  for (const kind of profile === 'heat' ? ['ht'] : ['ec', 'ht', 'mp.jh']) {
    await panel.getByText(/domains? · .* exterior faces/).waitFor()
    await (await command('Physics', 'physics')).click()
    const button = panel.locator('[data-command="add-' + kind + '"]')
    await edit(await button.getAttribute('aria-label'))
  }
  if (profile === 'heat') {
    await input('material', '1', { k: '10[W/(m*K)]', rho: '1000[kg/m^3]', Cp: '800[J/(kg*K)]' })
    await input('ht.temperature', '1', { T0: '310' })
    await input('ht.temperature', '6', { T0: '290[K]' })
    await input('mesh.size', null, { hmax: '5[mm]', hmin: '2.5[mm]' })
    if (workflow) {
      await page.getByLabel('Pick level').selectOption('boundary')
      await page.locator('canvas').click()
      await page.locator('canvas').click({ button: 'right' })
      await page.locator('.commandMenu [data-command="input-local.size"]').click()
      assert.equal(await panel.getByLabel('Native targets').inputValue(), '6')
      const size = panel.getByLabel('Value hmax', { exact: true })
      await size.fill('3[mm]')
      const pick = action('Pick boundary')
      const bar = panel.getByRole('region', { name: 'Pick assignment targets' })
      await pick.click()
      await bar.getByRole('button', { name: 'Clear' }).click()
      assert(await bar.getByRole('button', { name: 'Done' }).isDisabled())
      await page.keyboard.press('Escape')
      await page.waitForFunction(() => document.activeElement?.hasAttribute('data-pick-input'))
      assert.equal(await panel.getByLabel('Native targets').inputValue(), '6')
      assert.equal(await size.inputValue(), '3[mm]')
      await pick.click()
      await bar.getByRole('button', { name: 'Clear' }).click()
      await page.locator('canvas').click()
      await bar.getByRole('button', { name: 'Done' }).click()
      assert.equal(await panel.getByLabel('Native targets').inputValue(), '6')
      assert.equal(await size.inputValue(), '3[mm]')
      await action('Cancel').click()
      await panel.getByLabel('Native targets').waitFor({ state: 'hidden' })
      await (await command('Mesh', 'input-local.size')).click()
      await panel.getByLabel('Value hmax', { exact: true }).fill('3[mm]')
      await panel.getByLabel('Native targets').fill('6')
      await edit('Apply input')
      await panel.getByLabel('Value hmax', { exact: true }).fill('2.8[mm]')
      await edit('Apply input')
      log.local = 'Face 6 · cancelled, created and edited'
    }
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
  await shot('assignments')
  await page.locator('[data-tag=mesh1]').click()
  await action('Build mesh').click()
  await action('Show mesh').waitFor({ timeout: 120000 })
  await action('Show mesh').click()
  await page.locator('.caption').filter({ hasText: 'Quadratic mesh' }).waitFor({ timeout: 90000 })
  if (workflow) {
    const select = page.getByLabel('Mesh display', { exact: true })
    for (const mode of ['size', 'quality']) {
      await select.selectOption(mode)
      if (mode === 'quality') {
        const bins = page.getByLabel('Quality histogram').locator('button')
        await bins.last().waitFor()
        const palette = await bins.evaluateAll(items => items.map(button => {
          const key = getComputedStyle(button.querySelector('span'))
          return parseFloat(key.borderTopWidth) > 0 &&
            key.borderTopColor === getComputedStyle(button.querySelector('i')).backgroundColor
        }))
        assert.equal(palette.length, 13)
        assert(palette.every(Boolean))
        await page.locator('.viewport-source').filter({ hasText: 'minSICN' }).waitFor()
      } else await page.locator('.legend').waitFor()
    }
    log.metrics = await page.locator('.plotControls').innerText()
  }
  await shot('mesh')
  const saved = page.waitForEvent('download')
  await action('Export mesh · NPZ').click()
  const file = await saved
  assert.match(file.suggestedFilename(), /^[0-9a-f]{32}-[0-9a-f]{64}[.]npz$/)
  log.meshBytes = (await stat(await publishDownload(file, out))).size
  assert.ok(log.meshBytes > 0)
  await (await command('Study', 'preflight')).click()
  await edit('Create stationary study')
  if (workflow) {
    await (await command('Study', 'solver-settings')).click()
    await panel.getByLabel('Linear system').selectOption('direct')
    await edit('Apply solver')
  }
  if (profile === 'heat') {
    const solve = await command('Study', 'solve', 'std1')
    await shot('study-menu')
    await solve.click()
  } else await action('Solve').click()
  const dataset = panel.getByRole('region', { name: 'Source', exact: true }).getByLabel('Dataset')
  await dataset.waitFor({ timeout: 600000 })
  assert.match(await dataset.locator('option:checked').innerText(), /Solution.*(?:Completed|converged)/i)
  // The completed attempt and the mesh legend can precede the verified run
  // response. Wait for both the values and the new field before inspecting them.
  await panel.getByRole('region', { name: 'Derived values', exact: true }).waitFor({ timeout: 90000 })
  await page.locator('.viewport-source').filter({ hasText: 'Temperature' }).waitFor({ timeout: 90000 })
  if (workflow) {
    if (
      !(await panel
        .locator('.solverMonitor')
        .first()
        .evaluate((d) => d.open))
    )
      await panel.locator('.solverMonitor summary').first().click()
    await panel.locator('.solverMonitor').first().scrollIntoViewIfNeeded()
    await shot('monitor')
  }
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
  if (workflow) {
    const controls = page.locator('.plotControls')
    const cut = (name) => controls.getByRole('button', { name, exact: true }).click()
    await cut('Cut plane')
    const read = async (temp) => {
      await controls
        .locator('output')
        .filter({ hasText: 'Area mean ' + temp + ' K' })
        .waitFor()
      return controls.locator('output').innerText()
    }
    log.mid = await read(300)
    await controls.getByLabel('Plane offset').fill('25')
    await cut('Move')
    log.quarter = await read(305)
    await cut('XZ')
    await read(300)
    await controls.getByLabel('Contours').check()
    await controls.getByLabel('Original outline').check()
    await read(300)
    await cut('Save cut')
    await cut('Surface')
    await cut('Plot options')
    await cut('Restore cut')
    await read(300)
    await controls.getByRole('button', {name: 'Restore cut', exact: true}).waitFor({state: 'hidden'})
    await page.locator('.legend').waitFor()
    await shot('cut')
    const table = page.waitForEvent('download')
    await cut('Cut CSV')
    log.cutBytes = (await stat(await publishDownload(await table, out))).size
    await action('Pin for comparison').click()
    await page.locator('[data-tag=mesh1]').click()
    const mesh = panel.getByLabel('Attempt', { exact: true })
    const meshOption = mesh.locator('option').filter({ hasText: /^Mesh/ }).first()
    await mesh.selectOption(await meshOption.getAttribute('value'))
    await page.getByRole('button', { name: 'Show mesh', exact: true }).first().click()
    await page.getByRole('tree').getByText('Results', { exact: true }).click()
    await panel.getByText(/Δ volume mean/).waitFor()
  }
}

// Repeat the 60 mm point from a completed, disposable 50 mm browser replay.
export async function qualifyHistory({ page, tree, params, build, edit, shot, click, log }) {
  const panel = page.locator('.scientificInputs')
  const action = (name) => panel.getByRole('button', { name, exact: true })
  await params(
    'L = 9[cm]\nrad_1 = 6[mm]\ntbb = 5[mm]\nwbb = 60[mm]\nmh = 3[mm]\nhtc = 5[W/(m^2*K)]\nVtot = 20[mV]',
  )
  for (const [before, feature] of [
    ['dif1', 'fil1'],
    ['fil1', 'fil2'],
    ['ext1', 'wp2'],
    ['ext2', 'wp3'],
  ]) {
    console.log('Review', feature)
    await tree(before)
    await build()
    await tree(feature)
    await edit('Apply changes')
  }
  await build(true)
  await page.locator('.mainCommands').getByText('Physics', { exact: true }).click()
  await page.locator('.commandMenu [data-command="physics"]').click()
  await panel.getByText(/domains? · .* exterior faces/).waitFor()
  await shot('review')
  for (const [tag, ids] of [
    ['mat1', '1'],
    ['mat2', '2-7'],
    ['pot1', '43'],
    ['gnd1', '7,14'],
    ['hf1', '1-6,10,11,13,17,18,20,22,24,26,28-32,37,39-42'],
  ]) {
    console.log('Reassign', tag)
    await tree(tag)
    await panel.getByText(/Review previous IDs/).waitFor()
    await panel.getByLabel('Native targets').fill(ids)
    await edit('Apply input')
  }
  await page.locator('[data-tag=mesh1]').click()
  await action('Build mesh').click()
  await action('Show mesh').waitFor({ timeout: 120000 })
  await page.locator('.menu [data-command=solve]').click()
  await panel
    .getByText(/volume mean/)
    .filter({ hasText: /318\.514/ })
    .first()
    .waitFor({ timeout: 600000 })
  await page.getByRole('tree').getByText('Results', { exact: true }).click()
  const select = panel.getByLabel('Dataset', { exact: true })
  const next = await select.inputValue()
  const historical = select.locator('option').filter({ hasText: /Solution.*Historical/ }).first()
  await select.selectOption(await historical.getAttribute('value'))
  await panel
    .getByText(/volume mean/)
    .filter({ hasText: /322\.750/ })
    .first()
    .waitFor()
  await action('Pin for comparison').click()
  await select.selectOption(next)
  await panel
    .getByText(/Δ volume mean/)
    .filter({ hasText: /4\.235/ })
    .waitFor()
  await page.locator('.legend').waitFor({ timeout: 90000 })
  log.result = await panel.innerText()
  assert.match(log.result, /converged/)
  await shot('comparison')
}
