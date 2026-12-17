import { cpSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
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
const source = readFileSync('elmerstudio/__init__.py', 'utf8')
const [, packageVersion] = source.match(/^PACKAGE_VERSION = "([^"]+)"/m) ?? []
if (!packageVersion) throw new Error('Application package version is missing.')
writeFileSync(join(output, 'studio-docs.json'), JSON.stringify({
  schema: 1, product: 'Alpha-Numerical Studio', package_version: packageVersion, entry: 'index.html',
}, null, 2) + '\n')
