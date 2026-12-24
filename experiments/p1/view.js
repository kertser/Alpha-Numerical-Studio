/* Isolated VTK C++ / Wasm experiment. Only the fixture's two cell types are supported. */
const clock = () => performance.now()
const frame = () => new Promise(requestAnimationFrame)
const hex = bytes => Array.from(new Uint8Array(bytes), x => x.toString(16).padStart(2, '0')).join('')

class View {
  constructor(canvas, manifest, lost) {
    this.canvas = canvas
    this.manifest = manifest
    this.stats = {dpr: devicePixelRatio, js: navigator.userAgent, loads: [], filters: [], cacheHits: 0}
    this.cache = new Map()
    canvas.addEventListener('webglcontextlost', e => {
      e.preventDefault()
      this.lost = true
      lost()
    })
  }

  async init(rendering) {
    const adapter = await navigator.gpu?.requestAdapter()
    const info = adapter?.info
    this.stats.gpu = info ? [info.vendor, info.architecture, info.device, info.description, info.isFallbackAdapter] : null
    if (rendering === 'webgpu' && !adapter) throw Error('WebGPU adapter unavailable')
    const start = clock()
    this.runtime = await vtkwasm.loadAsync({url:'vtk.tar.gz', rendering})
    this.stats.runtimeMs = clock() - start
    this.session = this.runtime.createStandaloneSession()
    const vtk = this.session.vtk
    const target = this.session.registerCanvas('!field', this.canvas)
    const win = this.win = vtk.vtkRenderWindow()
    this.stats.window = win.$state.className
    if (rendering === 'webgpu') {
      if (!this.stats.window.includes('WebGPU')) throw Error('WebGPU not selected by VTK')
      const hardware = vtk.vtkWebAssemblyHardwareWindow()
      hardware.setCanvasSelector(target)
      win.setHardwareWindow(hardware)
    } else win.setCanvasSelector(target)
    const renderer = this.renderer = vtk.vtkRenderer()
    win.addRenderer(renderer)
    renderer.setBackground(243/255, 246/255, 247/255)
    win.setMultiSamples(0)
    this.resize()
    const mapper = this.mapper = vtk.vtkPolyDataMapper()
    const actor = this.actor = vtk.vtkActor()
    actor.setMapper(mapper)
    renderer.addActor(actor)
    this.camera = renderer.getActiveCamera()
    this.picker = vtk.vtkCellPicker()
    this.picker.setTolerance(0.00001)
    const lut = this.lut = vtk.vtkLookupTable()
    // Keep the temperature array unchanged. A 256-entry table indexed *before*
    // the cube root gave visible bands near the cold end of the conductor.
    const colors = new Uint8Array(16384 * 4)
    for (let i=0; i<16384; i++) {
      const rgb = this.manifest.lut[Math.round(Math.cbrt(i/16383)*255)]
      colors.set([...rgb, 255], 4*i)
    }
    lut.setTable(this.session.typedArrayInterface.toVTKAoSArray(colors,4,'RGBA'))
    if (lut.getNumberOfTableValues() !== 16384) throw Error('Incorrect colour table')
    this.outline = vtk.vtkActor()
    this.outline.setPickable(0)
    this.outline.getProperty().setColor(0.06,0.16,0.21)
    this.outline.getProperty().setLighting(false)
    this.edgeMap = vtk.vtkPolyDataMapper()
    this.edgeMap.setScalarVisibility(0)
    this.outline.setMapper(this.edgeMap)
    renderer.addActor(this.outline)
    mapper.setLookupTable(lut)
    this.highlight = vtk.vtkActor()
    this.highlight.setPickable(0)
    this.highlight.getProperty().setColor(0.98, 0.32, 0.09)
    this.highlight.getProperty().setLighting(false)
    this.overlay = vtk.vtkPolyDataMapper()
    this.overlay.setScalarVisibility(0)
    this.overlay.setRelativeCoincidentTopologyPolygonOffsetParameters(-2, -2)
    this.highlight.setMapper(this.overlay)
    this.highlight.setVisibility(0)
    renderer.addActor(this.highlight)
  }

  resize() {
    const {width, height} = this.canvas.getBoundingClientRect()
    this.stats.viewport = [Math.round(width*devicePixelRatio), Math.round(height*devicePixelRatio)]
    this.win.setSize(...this.stats.viewport)
  }

  async read(scene) {
    if (this.cache.has(scene.buffer)) {
      this.stats.cacheHits++
      return this.cache.get(scene.buffer)
    }
    if (scene.bytes > 32*1024*1024) throw Error('Exceeds lab limit. Use the native viewer.')
    const response = await fetch(scene.buffer+'.bin')
    if (!response.ok) throw Error('Missing scene')
    const raw = await response.arrayBuffer()
    if (raw.byteLength !== scene.bytes || hex(await crypto.subtle.digest('SHA-256', raw)) !== scene.buffer)
      throw Error('Damaged scene')
    if (this.cache.size === 2) this.cache.delete(this.cache.keys().next().value)
    this.cache.set(scene.buffer, raw)
    return raw
  }

  array(values, size = 1, name = '') {
    return this.keep(this.session.typedArrayInterface.toVTKAoSArray(values, size, name))
  }

  keep(obj) {
    this.owned.push(obj)
    return obj
  }

  cells(indices, size) {
    const offsets = Int32Array.from({length: indices.length/size+1}, (_, i) => i*size)
    const cells = this.keep(this.session.vtk.vtkCellArray())
    if (!cells.setData(this.array(offsets), this.array(indices))) throw Error('VTK rejected connectivity')
    return cells
  }

  release() {
    if (this.owned) for (const obj of this.owned.reverse()) obj.$delete()
    this.owned = []
  }

  async load(index, mode = 'field') {
    const scene = this.manifest.scenes[index], row = this.manifest.records[index]
    if (scene.run !== row.run || scene.frame !== row.frame || scene.field.id !== 'T'
        || scene.field.association !== 'point' || scene.field.unit !== 'K'
        || scene.mesh !== row.input['mesh.npz']) throw Error('Incompatible source, unit or association')
    const start = clock(), raw = await this.read(scene), ready = clock()
    const get = key => {
      const {type, offset, length} = scene.arrays[key]
      const ArrayType = {'<f8':Float64Array, '<i4':Int32Array}[type]
      return new ArrayType(raw, offset, length)
    }
    const vtk = this.session.vtk
    this.release()
    this.highlight.setVisibility(0)
    this.scene = scene
    this.xyz = get('xyz')
    this.face = get('face')
    this.tri = get('tri')
    this.T = get('T')
    if (this.T.length !== row.nodes || this.xyz.length !== 3*row.nodes ||
        this.face.length !== scene.triangles || this.tri.length !== 3*scene.triangles ||
        get('tet10').length !== 10*scene.cells) throw Error('Unexpected topology')
    const points = this.points = this.keep(vtk.vtkPoints())
    points.setData(this.array(this.xyz, 3))
    const T = this.array(this.T, 1, 'T')
    const skin = this.skin = this.keep(vtk.vtkPolyData())
    skin.setPoints(points)
    skin.setPolys(this.cells(this.tri, 3))
    skin.getPointData().setScalars(T)
    const grid = this.grid = this.keep(vtk.vtkUnstructuredGrid())
    grid.setPoints(points)
    grid.setCells(24, this.cells(get('tet10'), 10))
    grid.getPointData().setScalars(T)
    grid.getCellData().addArray(this.array(get('domain'), 1, 'dom'))
    if (grid.getNumberOfCells() !== scene.cells || skin.getNumberOfCells() !== scene.triangles)
      throw Error('VTK topology mismatch')
    const edges = this.keep(vtk.vtkPolyData())
    edges.setPoints(points)
    edges.setLines(this.cells(get('lines'),2))
    this.edgeMap.setInputData(edges)
    this.mapper.setScalarRange(...scene.field.range)
    this.lut.setTableRange(scene.field.range)
    this.derived = {}
    const built = clock()
    await this.show(mode, true)
    const stop = clock()
    this.stats.loads.push({index, fetchHash: ready-start, copyBuild:built-ready, display:stop-built,
                           heap:this.heap(), total:stop-start})
    if (this.stats.window.includes('OpenGL')) {
      const gl = this.canvas.getContext('webgl2')
      if (!gl) throw Error('No WebGL2')
      this.stats.gl = gl.getParameter(gl.VERSION)
      const dbg = gl.getExtension('WEBGL_debug_renderer_info')
      this.stats.renderer = dbg && gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)
    }
  }

  heap() { return this.runtime.module.HEAPU8.byteLength }

  filter(mode) {
    if (this.derived[mode]) return this.derived[mode]
    const start = clock(), vtk = this.session.vtk
    const alg = this.keep(mode === 'section' ? vtk.vtkCutter() : vtk.vtkContourFilter())
    if (mode === 'section') {
      const plane = this.keep(vtk.vtkPlane())
      plane.setOrigin(0, this.scene.sectionY, 0)
      plane.setNormal(0, 1, 0)
      alg.setCutFunction(plane)
    } else alg.setValue(0, this.scene.iso)
    alg.setInputData(this.grid)
    alg.update()
    const out = this.keep(alg.getOutput())
    const cells = out.getNumberOfCells(), points = out.getNumberOfPoints()
    const bounds = out.getBounds(), range = out.getPointData().getScalars().getRange(0)
    this.stats.filters.push({mode, cells, points, bounds, range, ms:clock()-start})
    const ref = this.scene.native[mode]
    const near = (a,b) => a.length===b.length && a.every((v,i)=>Math.abs(v-b[i])<1e-9)
    if (!cells || cells !== ref.cells || points !== ref.points || !near(bounds,ref.bounds) || !near(range,ref.range))
      throw Error('Filter disagrees with native reference')
    return this.derived[mode] = out
  }

  async show(mode, reset = false) {
    const derived = ['section','iso'].includes(mode)
    const source = derived ? this.filter(mode) : this.skin
    this.mapper.setInputData(source)
    this.mapper.setScalarVisibility(+['field','section','iso'].includes(mode))
    const prop = this.actor.getProperty()
    prop.setLighting(mode === 'solid' || mode === 'mesh')
    prop.setColor(0.73, 0.81, 0.86)
    prop.setEdgeVisibility(+(mode === "mesh"))
    prop.setEdgeColor(0.17, 0.28, 0.36)
    this.outline.setVisibility(+!derived)
    this.mode = mode
    this.highlight.setVisibility(0)
    if (reset || derived || this.wasDerived) this.fit()
    this.wasDerived = derived
    await this.draw()
  }

  fit() {
    const cam = this.camera
    cam.setFocalPoint(0,0,0)
    cam.setPosition(...(this.mode === 'section' ? [0,-1,0] : [0.86,-1.4,-0.8]))
    cam.setViewUp(0,0,1)
    cam.setParallelProjection(1)
    this.renderer.resetCamera()
    this.camera.zoom(0.98)
  }

  async draw() {
    if (this.lost) throw Error('Graphics device lost')
    this.renderer.resetCameraClippingRange()
    await this.win.render()
  }

  pick(x,y) {
    if (this.lost || this.wasDerived) return null
    const [w,h] = this.stats.viewport
    const rect = this.canvas.getBoundingClientRect()
    const ok = this.picker.pick([x*w/rect.width,h-y*h/rect.height,0], this.renderer)
    if (!ok) return null
    const cell = Number(this.picker.getCellId())
    if (!Number.isInteger(cell) || this.face[cell] === undefined) return null
    return {face:this.face[cell], cell, point:this.picker.getPickPosition(),
            topology:this.scene.topology, run:this.scene.run}
  }

  async mark(face) {
    this.highlight.setVisibility(0)
    if (face && !this.wasDerived) {
      const cells = []
      for (let i=0;i<this.face.length;i++)
        if (this.face[i] === face) cells.push(...this.tri.subarray(i*3,i*3+3))
      if (!cells.length) throw Error('Unknown boundary')
      const previous = this.owned
      this.owned = []
      const subset = this.keep(this.session.vtk.vtkPolyData())
      subset.setPoints(this.points)
      subset.setPolys(this.cells(Int32Array.from(cells),3))
      this.overlay.setInputData(subset)
      this.release()
      this.owned = previous
      this.highlight.setVisibility(1)
    }
    await this.draw()
  }

  dispose() {
    if (!this.session && !this.runtime) return
    this.cache.clear()
    if (this.session) {
      if (!this.lost) this.win?.finalize()
      this.release()
      this.session.dispose()
      this.runtime.dispose()
      // The 3.0.6 declaration advertises runtime.disposed but the UMD runtime
      // does not expose that getter. Test observable invalidation instead.
      this.stats.disposed = this.session.disposed && this.runtime.module == null
      for (const key of Object.keys(this)) {
        if (!['stats','cache','lost'].includes(key)) delete this[key]
      }
    } else this.runtime?.dispose()
  }
}
