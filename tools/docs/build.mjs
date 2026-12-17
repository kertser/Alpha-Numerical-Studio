import { cpSync, mkdirSync, rmSync } from 'node:fs'
import { execFileSync, spawnSync } from 'node:child_process'
import { join } from 'node:path'

const { status, error } = spawnSync(
  process.execPath,
  ['node_modules/@antora/cli/bin/antora', 'antora-playbook.yml', ...process.argv.slice(2)],
  { stdio: 'inherit' },
)
if (error) throw error
if (status !== 0) process.exit(status ?? 1)

const output = 'build/site'
const math = join(output, '_/mathjax')
rmSync(math, { recursive: true, force: true })
mkdirSync(math, { recursive: true })
const mathSource = 'node_modules/mathjax/es5'
cpSync(join(mathSource, 'tex-svg.js'), join(math, 'tex-svg.js'))
for (const folder of ['input/tex/extensions', 'a11y', 'ui']) {
  cpSync(join(mathSource, folder), join(math, folder), { recursive: true })
}
cpSync('node_modules/mathjax/LICENSE', join(math, 'LICENSE'))
const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3')
execFileSync(python, ['-m', 'tools.docs.manifest', output], { stdio: 'inherit' })
