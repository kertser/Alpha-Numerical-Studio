import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

function studioIdentity() {
  const icons = new Map([
    ['studio.png', 'image/png'],
    ['studio.ico', 'image/x-icon'],
  ])
  const icon = name => readFileSync(new URL('../studio/identity/' + name, import.meta.url))
  return {
    name: 'studio-identity',
    generateBundle() {
      for (const name of icons.keys()) {
        this.emitFile({ type: 'asset', fileName: 'identity/' + name, source: icon(name) })
      }
    },
    configureServer(server) {
      server.middlewares.use('/identity', (request, response, next) => {
        const name = request.url?.split('?')[0].slice(1)
        if (!icons.has(name)) return next()
        response.setHeader('Content-Type', icons.get(name))
        response.end(icon(name))
      })
    },
  }
}
// Kitware bundles a window-only tar reader in its runtime. The host has already
// verified and unpacked the distribution. Exclude this browser-only initializer.
function fixedAssets() {
  return {
    name: 'studio-static-vtk',
    transform(code, id) {
      if (!id.includes('@kitware/vtk-wasm/dist/esm/runtime-')) return
      if (
        createHash('sha256').update(code).digest('hex') !==
        '2fb05c8245ce42b275034667a89aa4d85951b9d8b882df6c333c60c61b173a01'
      )
        throw Error('Review new VTK binding before use')
      return code.replace('var Le = We();', 'var Le = () => { throw Error("Archives disabled") };')
    },
  }
}
export default { plugins: [studioIdentity()], worker: { format: 'es', plugins: () => [fixedAssets()] } }
