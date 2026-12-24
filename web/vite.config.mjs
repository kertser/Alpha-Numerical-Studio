import { createHash } from 'node:crypto'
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
export default { worker: { format: 'es', plugins: () => [fixedAssets()] } }
