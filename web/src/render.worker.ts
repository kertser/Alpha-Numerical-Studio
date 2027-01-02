import { isQuality } from './meshQuality'
import { flowLines, sectionFlow } from './flowLines'
import { isolines } from './isolines'
import { sectionFill, type Fill } from './caps'
import { clippedCells, side, sampleSurface, candidates, detailHits, boxHits, projectPoints, fitParallel, fitScale, eligible } from './selection'
import { loadAsync } from '@kitware/vtk-wasm'
import { matchesStreamlines, readScene } from './scene'
import { transfer, rgba, colorLimits, qualityStops } from './colors'
import { edgeSymbolAnchors, symbolAnchors, symbolColors, symbolLines } from './physicsSymbols'
import type { Layer, Style, Gesture, Camera, Frame } from './scene'
import { overlapsVolume } from './volumeCropBounds'

// The upstream JS proxy resolves C++ methods at runtime. Keep it behind this worker.
let session: any, runtime: any, vtk: any, win: any, renderer: any, camera: any, picker: any
let canvas: OffscreenCanvas,
  gl: WebGL2RenderingContext,
  driver = '',
  vendor = '',
  initMs = 0,
  glVersion = '',
  windowClass = '',
  draws = 0
let plane: any
const transparent = new Map<number, ReturnType<typeof layer>>()
let scalar: Frame['scalar']
let opaqueCount = 0
let main: any,
  edges: any,
  flowOverlay: any,
  contours: any,
  reference: any,
  mark: any,
  cutter: any,
  points: any,
  owned: any[] = []
let scene: Awaited<ReturnType<typeof readScene>> | undefined
let volume: { actor: any; mapper: any; color: any; opacity: any; appearance?: string; crop?: string } | undefined
let style: Style,
  selection: number[] = [],
  lost = false

function fail(reason: unknown) {
  lost = true
  self.postMessage({ error: String(reason) })
}
function layer(pickable: boolean, ...color: number[]) {
  const actor = vtk.vtkActor(),
    mapper = vtk.vtkPolyDataMapper(),
    prop = actor.getProperty()
  actor.setMapper(mapper)
  actor.setPickable(+pickable)
  prop.setColor(...color)
  prop.setLighting(false)
  mapper.setScalarVisibility(0)
  renderer.addActor(actor)
  actor.setVisibility(0)
  return { actor, mapper, prop }
}
function setTable(lut: any, stops: ReturnType<typeof transfer>['stops']) {
  const table = session.typedArrayInterface.toVTKAoSArray(rgba(stops), 4, 'RGBA')
  lut.setTable(table)
  table.$delete()
}
async function init(target: OffscreenCanvas) {
  const start = performance.now()
  canvas = target
  canvas.addEventListener('webglcontextlost', () => fail('WebGL2 context lost'))
  runtime = await loadAsync({
    url: location.origin,
    urlIsGzip: false,
    wasmBaseName: 'vtk',
    rendering: 'webgl',
  })
  session = runtime.createStandaloneSession()
  vtk = session.vtk
  win = vtk.vtkRenderWindow()
  if (!win.$state.className.includes('OpenGL')) throw Error('Unqualified render window')
  win.setCanvasSelector(session.registerCanvas('!studio', canvas))
  win.setMultiSamples(0)
  win.setSize(canvas.width, canvas.height)
  renderer = vtk.vtkRenderer()
  win.addRenderer(renderer)
  renderer.setBackground(0.918, 0.937, 0.957)
  camera = renderer.getActiveCamera()
  picker = vtk.vtkCellPicker()
  picker.setTolerance(0.00001)
  main = layer(true, 0.91, 0.56, 0.34)
  edges = layer(false, 0.16, 0.215, 0.29)
  flowOverlay = layer(false, 1, 1, 1)
  flowOverlay.mapper.setRelativeCoincidentTopologyLineOffsetParameters(-4, -4)
  contours = layer(false, 1, 1, 1)
  contours.mapper.setRelativeCoincidentTopologyLineOffsetParameters(-3, -3)
  reference = layer(false, 0.44, 0.49, 0.55)
  reference.prop.setOpacity(0.55)
  mark = layer(false, 0.04, 0.72, 0.94)
  mark.mapper.setRelativeCoincidentTopologyPolygonOffsetParameters(-3, -3)
  const lut = vtk.vtkLookupTable()
  setTable(lut, transfer('Viridis', undefined, 0, 1).stops)
  main.mapper.setLookupTable(lut)
  main.lut = lut
  // Capability probe before requesting any project arrays.
  await win.render()
  const context = canvas.getContext('webgl2')
  if (!context || context.isContextLost()) throw Error('No working WebGL2 context')
  gl = context
  const pixel = new Uint8Array(4)
  gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel)
  if (
    gl.getError() !== gl.NO_ERROR ||
    pixel.slice(0, 3).some((x, i) => Math.abs(x - [234, 239, 244][i]) > 3)
  )
    throw Error('WebGL2 background readback failed')
  const dbg = gl.getExtension('WEBGL_debug_renderer_info')
  driver = dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : 'undisclosed'
  vendor = dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR)
  glVersion = gl.getParameter(gl.VERSION)
  windowClass = win.$state.className
  initMs = performance.now() - start
  self.postMessage({ ready: true })
}
function keep(obj: any) {
  owned.push(obj)
  return obj
}
function array(v: ArrayBufferView, n = 1, name = '') {
  return keep(session.typedArrayInterface.toVTKAoSArray(v, n, name))
}
function poly(indices: Int32Array, n: number, coordinates = points) {
  const mesh = keep(vtk.vtkPolyData()),
    cells = keep(vtk.vtkCellArray())
  const offsets = Int32Array.from({ length: indices.length / n + 1 }, (_, i) => i * n)
  if (!cells.setData(array(offsets), array(indices))) throw Error('Invalid VTK cells')
  mesh.setPoints(coordinates)
  if (n === 1) mesh.setVerts(cells)
  else if (n === 2) mesh.setLines(cells)
  else mesh.setPolys(cells)
  return mesh
}
let curveCount = 0
let hiddenKey = '',
  activeFaces: Int32Array,
  activeLines: Int32Array,
  activeCurves: Int32Array | undefined,
  activeTri: Int32Array
type Surface = NonNullable<typeof scene>
const contextPoints: any[] = []
const contextLayers: ReturnType<typeof layer>[] = []
let surfaces: Surface[] = []
let contextVisible = false
async function resolveLayers(packets: { layer: Layer; raw: ArrayBuffer | true }[]) {
  if (packets.length > 3) throw Error('Too many context layers')
  const next = await Promise.all(
    packets.map(async ({ raw, layer }) => {
      if (raw !== true) return readScene(raw, layer)
      const previous = surfaces.find(
        (x) =>
          x.m.build === layer.build &&
          x.m.topology === layer.topology &&
          x.m.project === layer.project &&
          x.m.revision === layer.revision &&
          x.m.component === layer.component &&
          layer.packet === x.m.packet,
      )
      if (!previous) throw Error('Stale layer. Rebuild view.')
      return previous
    }),
  )
  if (
    next.length > 1 &&
    (new Set(next.map((x) => x.m.component)).size !== next.length ||
      next.some(
        (x) =>
          !x.m.cad ||
          x.m.surface !== 'boundary' ||
          x.m.project !== next[0].m.project ||
          x.m.revision !== next[0].m.revision,
      ))
  )
    throw Error('Incompatible context')
  for (const [i, entry] of next.entries()) entry.m.packet = packets[i].layer.packet
  surfaces = next
  load(next[0])
}
function load(data: Surface) {
  if (volume) {
    renderer.removeVolume(volume.actor)
    volume = undefined
  }
  for (const o of owned.reverse()) o.$delete()
  owned = []
  scene = data
  contextPoints.length = 0
  for (const a of contextLayers) a.actor.setVisibility(0)
  for (const [i, other] of surfaces.slice(1).entries()) {
    if (!contextLayers[i]) {
      const a = layer(false, ...(i ? [0.39, 0.65, 0.55] : [0.34, 0.56, 0.76]))
      a.prop.setLighting(true)
      a.prop.setAmbient(0.36)
      a.prop.setOpacity(0.62)
      contextLayers.push(a)
    }
    points = keep(vtk.vtkPoints())
    points.setData(array(other.xyz, 3))
    contextPoints.push(points)
  }
  hiddenKey = ''
  capKey = 'reload'
  symbolKey = anchorKey = ''
  symbolCount = 0
  for (const part of symbolActors.values()) part.actor.setVisibility(0)
  pathLayer?.actor.setVisibility(0)
  particleMarker?.actor.setVisibility(0)
  surfaceProbe = lineStart = undefined
  pathKey = markerKey = ''
  activeFaces = data.faces
  const lineMesh = data.m.elementFamily === 'line2'
  opaqueCount = lineMesh ? data.lines.length : data.tri.length
  activeTri = data.tri
  const referenceLength = (data.m.referenceLines ?? 0) * 2
  activeLines = data.lines.subarray(0, data.lines.length - referenceLength)
  activeCurves = data.curves
  points = keep(vtk.vtkPoints())
  points.setData(array(data.xyz, 3))
  const skin = lineMesh ? poly(activeLines, 2) : poly(data.tri, 3)
  if (skin.getNumberOfCells() !== (lineMesh ? activeLines.length / 2 : data.m.triangles)) throw Error('Cell count mismatch')
  scalar = undefined
  if (data.temp) {
    const t = array(data.temp, 1, 'T')
    skin.getPointData().setScalars(t)
    // The level itself is constant. Use the whole nodal range for its colour.
    const range = (data.m.cut?.level != null || data.volume) && data.m.volumeRange ? data.m.volumeRange : t.getRange(0)
    scalar = { dataMin: range[0], dataMax: range[1], ...colorLimits(range[0], range[1]) }
    main.mapper.setScalarRange(...range)
    main.lut.setTableRange(range)
  }
  main.mapper.setInputData(skin)
  if (data.volume) loadVolume(data.volume)
  if (activeLines.length) edges.mapper.setInputData(poly(activeLines, 2))
  if (referenceLength) reference.mapper.setInputData(poly(data.lines.subarray(activeLines.length), 2))
  selection = []
  if (cutter) cutter.actor.setVisibility(0)
  style = undefined!
  mark.actor.setVisibility(0)
}

function loadVolume(data: NonNullable<Surface['volume']>) {
  const { grid, scalar: samples, mask } = data
  function image(values: Float32Array | Uint8Array, name: string) {
    const input = keep(vtk.vtkImageData())
    input.setDimensions(...grid.dimensions)
    input.setOrigin(...grid.origin)
    input.setSpacing(...grid.spacing)
    input.getPointData().setScalars(array(values, 1, name))
    return input
  }
  const mapper = keep(vtk.vtkGPUVolumeRayCastMapper())
  mapper.setInputData(image(samples, 'Quantity'))
  mapper.setMaskInput(image(mask, 'Included'))
  mapper.setMaskTypeToBinary()
  mapper.autoAdjustSampleDistancesOff()
  const distance = Math.min(...grid.spacing)
  mapper.setSampleDistance(.8*distance)
  const actor = keep(vtk.vtkVolume())
  actor.setMapper(mapper)
  const property = actor.getProperty()
  const color = keep(vtk.vtkColorTransferFunction())
  const opacity = keep(vtk.vtkPiecewiseFunction())
  property.shadeOff()
  property.setInterpolationTypeToNearest()
  property.setColor(color)
  property.setScalarOpacity(opacity)
  property.setScalarOpacityUnitDistance(6*distance)
  if (!mapper.isRenderSupported(win, property)) throw Error('Volume rendering is unavailable on this graphics device.')
  actor.setVisibility(0)
  renderer.addVolume(actor)
  volume = { actor, mapper, color, opacity }
}

function displayVolume(next: Style) {
  const grid = scene?.volume?.grid
  if (!volume || !grid || !scalar) return
  const crop = next.volumeStyle?.crop
  const cropKey = crop?.join(',')
  volume.actor.setVisibility(+(next.visible && (!crop || overlapsVolume(crop, grid))))
  if (volume.crop !== cropKey) {
    volume.crop = cropKey
    if (crop) {
      volume.mapper.setCroppingRegionPlanes(...crop)
      volume.mapper.setCroppingRegionFlagsToSubVolume()
      volume.mapper.croppingOn()
    } else volume.mapper.croppingOff()
  }
  const { minimum, maximum, palette, center } = scalar
  const { opacity, floor } = next.volumeStyle ?? { opacity: .65, floor: 0 }
  const key = JSON.stringify([minimum, maximum, palette, center, opacity, floor])
  if (key === volume.appearance) return
  volume.appearance = key
  const width = grid.maximum-grid.minimum
  const normalize = (value: number) => width ? (value-grid.minimum)/width :
    .5 + (value-grid.minimum)/(maximum-minimum)
  volume.color.removeAllPoints()
  for (const { t, color } of transfer(palette, center, minimum, maximum).stops) {
    const rgb = [1, 3, 5].map(i => parseInt(color.slice(i, i+2), 16)/255)
    volume.color.addRGBPoint(normalize(minimum + t*(maximum-minimum)), ...rgb)
  }
  const first = normalize(minimum + floor*(maximum-minimum))
  const last = normalize(maximum)
  volume.opacity.removeAllPoints()
  volume.opacity.addPoint(first, 0)
  volume.opacity.addPoint(first + .15*(last-first), .35*opacity)
  volume.opacity.addPoint(last, opacity)
}
// Display-only meshes have no cell-to-boundary mapping or picker registration.
const caps = new Map<string, ReturnType<typeof layer>>()
let capKey = '',
  capState: Frame['cap'],
  capTriangles: Fill[] = []
function displayCaps(next: Style) {
  const p = next.plane
  const enabled = p && !p.open && next.visible && next.mode !== 'Wire'
  const key = enabled
    ? JSON.stringify([p.normal, p.offset, p.flip, next.shells, next.muted, next.edges, next.mode])
    : ''
  if (key === capKey) return
  capKey = key
  for (const a of caps.values()) a.actor.setVisibility(0)
  capTriangles = []
  capState = undefined
  if (!enabled) return
  const groups = new Map<string, { color: number[]; alpha: number; parts: Fill[] }>()
  const areas: number[] = []
  try {
    for (const [i, b] of surfaces.entries()) {
      if (next.muted?.includes(b.m.component!)) continue
      const shells = next.shells?.[b.m.build!]
      if (!shells) throw Error('Missing shell membership')
      for (const part of sectionFill(b.xyz, b.tri, b.faces, shells, p)) {
        const tone = next.mode === 'Surface' ? 0 : part.domain % 3,
          k = i + '-' + tone + '-' + part.alpha
        const color = i
          ? [0.38, 0.72, 0.78]
          : [
              [0.98, 0.78, 0.48],
              [1, 0.69, 0.34],
              [0.89, 0.52, 0.26],
            ][tone]
        if (!groups.has(k)) groups.set(k, { color, alpha: part.alpha, parts: [] })
        groups.get(k)!.parts.push(part)
        if (next.edges && next.mode !== 'Surface') {
          const rim = 'edge-' + part.alpha
          if (!groups.has(rim)) groups.set(rim, { color: [0.28, 0.2, 0.17], alpha: part.alpha, parts: [] })
          groups.get(rim)!.parts.push(part)
        }
        areas.push(part.area)
        if (!i) capTriangles.push(part)
      }
    }
  } catch {
    capTriangles = []
    capState = { areas: [], fallback: true }
    return
  }
  for (const [key, { color, alpha, parts }] of groups) {
    if (!caps.has(key)) caps.set(key, layer(false, ...color))
    const a = caps.get(key)!,
      start = owned.length
    const lines = key.startsWith('edge-')
    const buffer = lines ? 'contour' : 'xyz'
    if (!lines) a.mapper.setRelativeCoincidentTopologyPolygonOffsetParameters(1, 1)
    const coords = new Float64Array(parts.reduce((n, t) => n + t[buffer].length, 0))
    let at = 0
    for (const part of parts) {
      coords.set(part[buffer], at)
      at += part[buffer].length
    }
    const positions = keep(vtk.vtkPoints())
    positions.setData(array(coords, 3))
    a.mapper.setInputData(
      poly(
        Int32Array.from({ length: at / 3 }, (_, i) => i),
        lines ? 2 : 3,
        positions,
      ),
    )
    a.prop.setOpacity(alpha / 100)
    a.actor.setVisibility(1)
    for (const o of owned.splice(start).reverse()) o.$delete()
  }
  capState = { areas, fallback: false }
}
function setSegments(target: ReturnType<typeof layer>, coordinates: Float64Array, samples?: number[]) {
  const start = owned.length
  const vertices = keep(vtk.vtkPoints())
  vertices.setData(array(coordinates, 3))
  const ids = Int32Array.from({ length: coordinates.length / 3 }, (_, i) => i)
  const lines = poly(ids, 2, vertices)
  if (samples && scalar) {
    // Keep direction markers legible over both ends of the scalar palette.
    const {minimum, maximum, center, palette} = scalar
    const table = rgba(transfer(palette, center, minimum, maximum).stops)
    const colors = new Uint8Array(samples.length * 3)
    samples.forEach((value,i) => {
      const index = 4 * Math.round(Math.max(0,Math.min(1,(value-minimum)/(maximum-minimum))) * 1023)
      const luma = table[index]*.213 + table[index+1]*.715 + table[index+2]*.072
      colors.set(luma > 142 ? [20,40,60] : [255,255,255], i*3)
    })
    lines.getCellData().setScalars(array(colors, 3, 'Contrast'))
    target.mapper.setScalarVisibility(1)
    target.mapper.setScalarModeToUseCellData()
    target.mapper.setColorModeToDirectScalars()
  }
  target.mapper.setInputData(lines)
  for (const obj of owned.splice(start).reverse()) obj.$delete()
}

let flow: Frame['flow']
function displayFlow(surface: Surface, next: Style, field: boolean) {
  if (!style || next.mode !== style.mode || next.palette !== style.palette || next.centerK !== style.centerK ||
      String(next.limits) !== String(style.limits) || JSON.stringify(next.flow) !== JSON.stringify(style.flow)) {
    flow = undefined
    if (surface.velocity && surface.temp && field && next.flow) {
      const result = surface.m.cut
        ? sectionFlow(surface.xyz, surface.tri, surface.velocity, next.flow, surface.temp, surface.m.cut.normal)
        : flowLines(surface.xyz, surface.tri, surface.velocity, next.flow, surface.temp)
      flow = result ? { count: result.count, plane: result.plane, peak: result.peak, mode: next.flow.mode, axis: next.flow.axis } : null
      if (result?.coordinates.length) setSegments(flowOverlay, result.coordinates, result.samples)
    }
  }
  flowOverlay.actor.setVisibility(+(next.visible && !!flow?.count))
}

let contourLevels: Frame['contourLevels']
function displayContours(surface: Surface, next: Style, field: boolean) {
  if (next.divisions !== style?.divisions || next.mode !== style?.mode ||
      String(next.contourLevels) !== String(style?.contourLevels) ||
      String(next.limits) !== String(style?.limits)) {
    contourLevels = undefined
    const cut = surface.m.cut
    const planar = !cut && surface.m.surface === 'domain' && surface.m.fluidDomain === undefined && surface.m.domain3D === undefined
    const specification = planar ? next.contourLevels ?? next.divisions :
      cut && cut.level == null && !cut.contours ? next.contourLevels : undefined
    if (field && surface.temp && surface.m.source && specification && scalar) {
      const result = isolines(surface.xyz, surface.tri, surface.temp, scalar.minimum, scalar.maximum, specification)
      contourLevels = result?.levels ?? null
      if (result?.coordinates.length) setSegments(contours, result.coordinates)
    }
  }
  contours.actor.setVisibility(+(next.visible && !!contourLevels?.length))
}

function display(next: Style, selected: number[]) {
  if (!scene) return
  const key = JSON.stringify([next.hidden, next.invisibleCurves, next.opacity])
  const visibilityChanged = scene.m.cad && key !== hiddenKey
  if (!style || visibilityChanged) for (const a of transparent.values()) a.actor.setVisibility(0)
  if (visibilityChanged) {
    hiddenKey = key
    const excluded = new Set(next.hidden)
    activeFaces = excluded.size ? scene.faces.filter((id) => !excluded.has(id)) : scene.faces
    activeTri = excluded.size
      ? scene.tri.filter((_, i) => !excluded.has(scene!.faces[Math.floor(i / 3)]))
      : scene.tri
    const start = owned.length
    // Empty vtkCellArrays must never be uploaded. Keep the last input dormant.
    const alpha = next.opacity || {}
    const opaque = !next.opacity
      ? activeTri
      : activeTri.filter((_, i) => !alpha[activeFaces[Math.floor(i / 3)]])
    opaqueCount = opaque.length
    if (opaqueCount) main.mapper.setInputData(poly(opaque, 3))
    // Bounded opacity bins share the original VTK point buffer.
    for (const value of new Set(Object.values(alpha))) {
      if (![20, 40, 60, 80].includes(value)) throw Error('Unsupported opacity')
      const cells = activeTri.filter((_, i) => alpha[activeFaces[Math.floor(i / 3)]] === value)
      if (!cells.length) continue
      if (!transparent.has(value)) {
        const a = layer(false, 0.96, 0.61, 0.37)
        a.prop.setLighting(true)
        a.prop.setAmbient(0.28)
        a.prop.setOpacity(value / 100)
        transparent.set(value, a)
      }
      const a = transparent.get(value)!
      a.mapper.setInputData(poly(cells, 3))
      a.actor.setVisibility(1)
    }
    const absent = new Set(next.invisibleCurves)
    activeCurves = absent.size ? scene.curves!.filter((id) => !absent.has(id)) : scene.curves!
    curveCount = new Set(activeCurves).size
    activeLines = absent.size
      ? scene.lines.filter((_, i) => !absent.has(scene!.curves![i >> 1]))
      : scene.lines
    if (activeLines.length) edges.mapper.setInputData(poly(activeLines, 2))
    for (const obj of owned.splice(start).reverse()) obj.$delete()
  }
  const field = next.mode === 'Temperature' && !!scene.temp
  if (
    field &&
    scalar &&
    (style?.mode !== next.mode ||
      style?.palette !== next.palette ||
      style?.centerK !== next.centerK ||
      String(style?.qualityFocus) !== String(next.qualityFocus) ||
      String(style?.limits) !== String(next.limits))
  ) {
    const { dataMin, dataMax } = scalar
    scalar = {
      dataMin,
      dataMax,
      ...colorLimits(dataMin, dataMax, next.limits),
      palette: next.palette,
      center: next.centerK,
    }
    const { minimum, maximum } = isQuality(scene.m.metric) ? { minimum: 0, maximum: 12 } : scalar
    main.mapper.setScalarRange(minimum, maximum)
    main.lut.setTableRange([minimum, maximum])
    const range = next.qualityFocus
    setTable(
      main.lut,
      isQuality(scene.m.metric)
        ? qualityStops.map((stop, category) =>
            range && (category < range[0] || category > range[1]) ? { ...stop, color: '#c8d1d9' } : stop,
          )
        : transfer(next.palette, next.centerK, minimum, maximum).stops,
    )
  }
  const nativeEdges = !!(scene.m.nativePlanarEdges || scene.m.nativeHexEdges || scene.m.nativeShellEdges)
  const wire = next.mode === 'Wire'
  main.actor.setVisibility(+(next.visible && !!opaqueCount && !volume && (!nativeEdges || !wire)))
  // A single level has uniform colour. Light only this constant-value
  // surface to reveal its depth without shading quantitative field maps.
  const isosurface = field && scene.m.cut?.level != null
  const lineMesh = scene.m.elementFamily === 'line2'
  main.prop.setLineWidth(lineMesh ? 4 : 1)
  main.prop.setLighting(!lineMesh && (!field || isosurface))
  main.prop.setAmbient(isosurface ? 0.52 : 0.28)
  main.prop.setDiffuse(isosurface ? 0.48 : 0.73)
  main.prop.setColor(...(scene.m.run ? [0.64, 0.75, 0.84] : [0.64, 0.76, 0.82]))
  main.mapper.setScalarVisibility(+field)
  main.prop.setRepresentation(wire && !nativeEdges ? 1 : 2)
  main.prop.setEdgeVisibility(+(next.mode === 'Mesh' && !nativeEdges))
  main.prop.setEdgeColor(0.15, 0.24, 0.34)
  displayContours(scene, next, field)
  displayFlow(scene, next, field)
  displayVolume(next)
  edges.actor.setVisibility(+(next.visible && activeLines.length > 0 &&
    (!lineMesh && (next.edges || nativeEdges && (wire || next.mode === 'Mesh')))))
  reference.prop.setLineWidth(lineMesh ? 2 : 1)
  reference.prop.setOpacity(lineMesh ? 1 : 0.55)
  reference.actor.setVisibility(+(next.visible && !!scene.m.referenceLines))
  if (visibilityChanged || style?.highlight !== next.highlight || selection.join() !== selected.join()) {
    selection = selected
    const cells: number[] = [],
      set = new Set(selected)
    const arity = next.highlight === 'point' ? 1 : next.highlight === 'curve' ? 2 : 3
    if (arity === 1)
      for (const id of set) {
        if (!next.invisiblePoints?.includes(id)) cells.push(scene.m.points - scene.m.vertices! + id - 1)
      }
    else if (arity === 2)
      activeCurves!.forEach((id, i) => {
        if (set.has(id)) cells.push(...activeLines.subarray(i * 2, i * 2 + 2))
      })
    else
      activeFaces.forEach((id, i) => {
        if (set.has(id)) cells.push(...activeTri.subarray(i * 3, i * 3 + 3))
      })
    const start = owned.length
    if (cells.length) mark.mapper.setInputData(poly(Int32Array.from(cells), arity))
    for (const o of owned.splice(start).reverse()) o.$delete()
    if (!cells.length) selection = []
  }
  if (scene.m.cad) {
    // The tool overlay shares the existing VTK points and never participates in picking.
    if (next.toolFaces?.length && !cutter) {
      cutter = layer(false, 0.97, 0.34, 0.12)
      cutter.mapper.setRelativeCoincidentTopologyPolygonOffsetParameters(-4, -4)
    }
    if (cutter) {
      if (visibilityChanged || style?.toolFaces?.join() !== next.toolFaces?.join()) {
        const ids = new Set(next.toolFaces),
          cells: number[] = []
        if (ids.size)
          activeFaces.forEach((id, i) => {
            if (ids.has(id)) cells.push(...activeTri.subarray(i * 3, i * 3 + 3))
          })
        const first = owned.length
        if (cells.length) cutter.mapper.setInputData(poly(Int32Array.from(cells), 3))
        for (const o of owned.splice(first).reverse()) o.$delete()
        cutter.count = cells.length
      }
      cutter.actor.setVisibility(+(next.visible && !!cutter.count && !!next.toolFaces?.length))
    }
    if (next.highlight === 'point') mark.prop.setColor(0.02, 0.92, 1)
    else if (next.highlight === 'curve') mark.prop.setColor(0.02, 0.92, 1)
    else if (next.toolFaces) mark.prop.setColor(0.01, 0.64, 0.6)
    else mark.prop.setColor(0.04, 0.72, 0.94)
    mark.prop.setLighting(next.highlight === 'face')
    mark.prop.setAmbient(0.36)
    mark.prop.setDiffuse(0.67)
  }
  mark.prop.setRepresentation(field ? 1 : 2)
  mark.actor.setVisibility(+(next.visible && selection.length > 0))
  for (const a of transparent.values()) {
    a.prop.setRepresentation(next.mode === 'Wire' ? 1 : 2)
    a.prop.setEdgeVisibility(+(next.mode === 'Mesh'))
  }
  contextVisible = false
  for (const [i, context] of surfaces.slice(1).entries()) {
    const mask = next.masks?.[context.m.build]
    if (!style || mask?.join() !== style.masks?.[context.m.build]?.join()) {
      const skip = new Set(mask)
      const tri = skip.size
        ? context.tri.filter((_, k) => !skip.has(context.faces[Math.floor(k / 3)]))
        : context.tri
      const first = owned.length
      if (tri.length) contextLayers[i].mapper.setInputData(poly(tri, 3, contextPoints[i]))
      for (const o of owned.splice(first).reverse()) o.$delete()
    }
    const visible =
      !next.muted?.includes(context.m.component) && (!mask || mask.length < context.m.boundaries)
    contextVisible ||= visible
    contextLayers[i].actor.setVisibility(+visible)
    contextLayers[i].prop.setRepresentation(next.mode === 'Wire' ? 1 : 2)
  }
  if (scene.m.cad && (next.plane || plane)) {
    if (!plane) plane = vtk.vtkPlane()
    if (next.plane) {
      const { normal, offset, flip } = next.plane
      plane.setOrigin(...normal.map((x) => x * offset))
      plane.setNormal(...normal.map((x) => (flip ? -x : x)))
    }
    for (const a of [main, edges, mark, cutter, ...contextLayers, ...transparent.values()]) {
      if (!a || a.clipped === !!next.plane) continue
      if (next.plane) a.mapper.addClippingPlane(plane)
      else a.mapper.removeAllClippingPlanes()
      a.clipped = !!next.plane
    }
  }
  displayCaps(next)
  style = next
}
function vector(a: number[], b: number[]) {
  return a.map((v, i) => v - b[i])
}
function project(pt: number[]) {
  renderer.setWorldPoint(...pt, 1)
  renderer.worldToDisplay()
  return renderer.getDisplayPoint()
}
let fitSpan: Camera['fitSpan']
function resizeFit() {
  const scale = fitScale(fitSpan, canvas.width / canvas.height)
  if (scale) camera.setParallelScale(scale)
}
function adjust(g: Gesture) {
  const c = camera
  if (g.direction || g.orient) fitSpan = undefined
  if (g.direction) {
    const delta = vector(c.getPosition(), c.getFocalPoint()),
      distance = Math.hypot(...delta)
    c.setPosition(...g.direction.map((x, i) => c.getFocalPoint()[i] + x * distance))
    c.setViewUp(...(Math.abs(g.direction[2]) > 0.99 ? [0, 1, 0] : [0, 0, 1]))
    c.orthogonalizeViewUp()
  }
  if (g.orient) {
    const bendsPlate = scene?.m.deformation && (scene.m.deformationField === 'deflection' || scene.m.deformationField === 'plate_mode')
    const orient = g.orient === 'Default' ? (scene?.m.surface === 'domain' && scene.m.fluidDomain === undefined && scene.m.domain3D === undefined &&
      !bendsPlate ? 'XY' : 'Iso') : g.orient
    if (orient !== 'Fit') {
      const pos = ({ XY: [0, 0, 1], YZ: [1, 0, 0], ZX: [0, -1, 0] } as Record<string, number[]>)[
        orient
      ] || [0.95, -1.55, -0.93]
      c.setFocalPoint(0, 0, 0)
      c.setPosition(...pos)
      c.setViewUp(...(orient === 'XY' ? [0, 1, 0] : [0, 0, 1]))
    }
    renderer.resetCamera()
    if (surfaces.length === 1 && scene && !style.hidden?.length && !style.invisibleCurves?.length && !style.plane) {
      const view = state()
      const fit = fitParallel(scene.xyz, { ...view, parallel: g.project ?? view.parallel },
        canvas.width / canvas.height)
      if (fit) {
        c.setFocalPoint(...fit.target)
        c.setPosition(...fit.position)
        c.setParallelScale(fit.scale)
        fitSpan = fit.fitSpan
      }
    }
  }
  if (g.bounds) {
    const b = g.bounds,
      center = b.slice(0, 3).map((v, i) => (v + b[i + 3]) / 2)
    const old = vector(c.getPosition(), c.getFocalPoint())
    const length = Math.hypot(...old) || 1
    const radius = Math.hypot(...center.map((v, i) => v - b[i]))
    const half =
      (radius > 1e-11 ? 1.18 * radius : c.getParallelScale() * 0.2) *
      Math.max(1, canvas.height / canvas.width)
    const distance = half / Math.sin((c.getViewAngle() * Math.PI) / 360)
    c.setFocalPoint(...center)
    c.setPosition(...center.map((v, i) => v + (old[i] * distance) / length))
    c.setParallelScale(half)
  }
  if (g.restore) {
    const a = g.restore
    c.setPosition(...a.position)
    c.setFocalPoint(...a.target)
    c.setViewUp(...a.up)
    c.setParallelScale(a.scale)
    c.setViewAngle(a.angle)
    c.setParallelProjection(+a.parallel)
    fitSpan = a.parallel ? a.fitSpan : undefined
    resizeFit()
  }
  if (g.project !== undefined) c.setParallelProjection(+g.project)
  if (g.bounds || g.orbit || g.zoom || g.pan || g.project === false) fitSpan = undefined
  if (g.orbit) {
    c.azimuth(g.orbit[0])
    c.elevation(g.orbit[1])
    c.orthogonalizeViewUp()
  }
  if (g.zoom) c.zoom(g.zoom)
  if (g.pan) {
    const p = project(c.getFocalPoint())
    renderer.setDisplayPoint(p[0] - g.pan[0] * canvas.width, p[1] + g.pan[1] * canvas.height, p[2])
    renderer.displayToWorld()
    const w = renderer.getWorldPoint(),
      delta = vector(
        w.slice(0, 3).map((v: number) => v / w[3]),
        c.getFocalPoint(),
      )
    c.setPosition(
      ...vector(
        c.getPosition(),
        delta.map((v) => -v),
      ),
    )
    c.setFocalPoint(
      ...vector(
        c.getFocalPoint(),
        delta.map((v) => -v),
      ),
    )
  }
}
function state(): Camera {
  return {
    position: camera.getPosition(),
    target: camera.getFocalPoint(),
    up: camera.getViewUp(),
    scale: camera.getParallelScale(),
    fitSpan,
    angle: camera.getViewAngle(),
    parallel: !!camera.getParallelProjection(),
  }
}
const symbolActors = new Map<string, ReturnType<typeof layer>>()
let symbolOverlay: any
let symbolOverlayActive = false
let symbolCount = 0
let symbolKey = '',
  anchorKey = ''
let anchors: ReturnType<typeof symbolAnchors> = new Map()
let symbolStyle: Style | undefined
let symbolModelKey = ''
let pathLayer: ReturnType<typeof layer> | undefined
let particleMarker: ReturnType<typeof layer> | undefined
let lineStart: Frame['lineStart']
let surfaceProbe: Frame['surfaceProbe']
let pathKey = '',
  markerKey = ''

function overlayRenderer() {
  if (!symbolOverlay) {
    symbolOverlay = vtk.vtkRenderer()
    win.setNumberOfLayers(2)
    symbolOverlay.setLayer(1)
    symbolOverlay.setActiveCamera(camera)
    symbolOverlay.setInteractive(false)
    win.addRenderer(symbolOverlay)
  }
  return symbolOverlay
}

function displayPath(pixelScale: number) {
  const trajectory = style.particlePath
  const valid = trajectory && scene?.m.run === trajectory.run && !scene.m.cut && style.visible
  if (!valid) {
    pathLayer?.actor.setVisibility(0)
    particleMarker?.actor.setVisibility(0)
    return 0
  }
  const count = trajectory.points.length
  if (
    !count ||
    count > 16384 ||
    !trajectory.points.every((p) => p.length === 3 && p.every(Number.isFinite))
  )
    return 0
  if (!pathLayer || !particleMarker) {
    pathLayer = layer(false, 0.99, 0.63, 0.15)
    particleMarker = layer(false, 1, 0.98, 0.87)
    for (const item of [pathLayer, particleMarker]) {
      renderer.removeActor(item.actor)
      overlayRenderer().addActor(item.actor)
    }
  }
  const key = `${trajectory.run}/${trajectory.particle}`
  if (key !== pathKey) {
    pathKey = key
    const start = owned.length
    const coordinates = keep(vtk.vtkPoints())
    coordinates.setData(array(new Float64Array(trajectory.points.flat()), 3))
    const line = Int32Array.from({ length: 2 * (count - 1) }, (_, i) => (i >> 1) + (i % 2))
    if (line.length) pathLayer.mapper.setInputData(poly(line, 2, coordinates))
    for (const obj of owned.splice(start).reverse()) obj.$delete()
  }
  const sample = Math.min(count - 1, Math.max(0, trajectory.sample))
  if (markerKey !== `${key}/${sample}`) {
    markerKey = `${key}/${sample}`
    const start = owned.length
    const coordinates = keep(vtk.vtkPoints())
    coordinates.setData(array(new Float64Array(trajectory.points[sample]), 3))
    particleMarker.mapper.setInputData(poly(new Int32Array([0]), 1, coordinates))
    for (const obj of owned.splice(start).reverse()) obj.$delete()
  }
  pathLayer.prop.setLineWidth(3 * pixelScale)
  particleMarker.prop.setPointSize(9 * pixelScale)
  pathLayer.actor.setVisibility(+(count > 1))
  particleMarker.actor.setVisibility(1)
  return count
}

let streamlineActors: { selected: ReturnType<typeof layer>; context: ReturnType<typeof layer>
  seeds: ReturnType<typeof layer>; probe: ReturnType<typeof layer> } | undefined
let streamlineKey = '', streamlineProbeKey = ''
function displayStreamlines(pixelScale: number) {
  function hide() {
    if (streamlineActors) for (const item of Object.values(streamlineActors)) item.actor.setVisibility(0)
    main.prop.setOpacity(1)
    return 0
  }
  const overlay = style.streamlines
  if (!overlay || !matchesStreamlines(overlay, scene?.m.source) || scene?.m.cut || volume || !style.visible) return hide()
  const key = overlay.hash + '/' + overlay.active
  if (key !== streamlineKey) {
    const validPoint = (point: number[]) => point.length === 3 && point.every(Number.isFinite)
    if (!overlay.paths.length || overlay.paths.length > 8 || overlay.active < 0 || overlay.active >= overlay.paths.length ||
        overlay.paths.length !== overlay.seeds.length || !overlay.seeds.every(validPoint) ||
        !overlay.paths.every(path => path.length > 0 && path.length <= 2049 && path.every(validPoint))) return hide()
    streamlineActors ??= {
      selected: layer(false, .025, .17, .36),
      context: layer(false, .02, .41, .48),
      seeds: layer(false, .72, .25, .04),
      probe: layer(false, 1, .67, .09),
    }
    function segments(paths: number[][][]) {
      const coordinates: number[] = []
      for (const path of paths) for (let i = 1; i < path.length; i++)
        coordinates.push(...path[i - 1], ...path[i])
      return new Float64Array(coordinates)
    }
    const selected = segments([overlay.paths[overlay.active]])
    const context = segments(overlay.paths.filter((_, index) => index !== overlay.active))
    if (selected.length) setSegments(streamlineActors.selected, selected)
    if (context.length) setSegments(streamlineActors.context, context)
    const start = owned.length
    const coordinates = keep(vtk.vtkPoints())
    coordinates.setData(array(new Float64Array(overlay.seeds.flat()), 3))
    streamlineActors.seeds.mapper.setInputData(poly(Int32Array.from(overlay.seeds.keys()), 1, coordinates))
    for (const obj of owned.splice(start).reverse()) obj.$delete()
    streamlineKey = key
  }
  const actors = streamlineActors!
  const probePoint = overlay.paths[overlay.active][overlay.sample]
  const probeKey = key + '/' + overlay.sample
  if (probePoint && probeKey !== streamlineProbeKey) {
    const start = owned.length
    const coordinates = keep(vtk.vtkPoints())
    coordinates.setData(array(new Float64Array(probePoint), 3))
    actors.probe.mapper.setInputData(poly(new Int32Array([0]), 1, coordinates))
    for (const obj of owned.splice(start).reverse()) obj.$delete()
    streamlineProbeKey = probeKey
  }
  actors.selected.prop.setLineWidth(3 * pixelScale)
  actors.context.prop.setLineWidth(2 * pixelScale)
  actors.seeds.prop.setPointSize(7 * pixelScale)
  actors.probe.prop.setPointSize(8 * pixelScale)
  actors.selected.actor.setVisibility(+(overlay.paths[overlay.active].length > 1))
  actors.context.actor.setVisibility(+overlay.paths.some((path, index) => index !== overlay.active && path.length > 1))
  actors.seeds.actor.setVisibility(1)
  actors.probe.actor.setVisibility(+!!probePoint)
  main.prop.setOpacity(.22)
  return overlay.paths.length
}

function displaySymbols(pixelScale: number) {
  if (!scene?.m.cad || !style.visible || style.plane || !style.symbols?.length) {
    if (symbolKey) {
      for (const a of symbolActors.values()) a.actor.setVisibility(0)
      symbolKey = ''
      symbolCount = 0
    }
    return
  }
  if (style.symbolsThrough) overlayRenderer()
  if (!!style.symbolsThrough !== symbolOverlayActive) {
    for (const item of symbolActors.values()) {
      ;(symbolOverlayActive ? symbolOverlay : renderer).removeActor(item.actor)
      ;(style.symbolsThrough ? symbolOverlay : renderer).addActor(item.actor)
    }
    symbolOverlayActive = !!style.symbolsThrough
  }
  if (symbolStyle !== style) {
    symbolStyle = style
    const hidden = new Set(scene.m.surface === 'domain' ? style.invisibleCurves : style.hidden)
    const wanted = new Set(style.symbols.flatMap((symbol) => symbol.ids).filter((id) => !hidden.has(id)))
    const density = style.symbolDensity || 1
    const target = density + ':' + [...wanted].sort((a, b) => a - b).join(',')
    if (target !== anchorKey) {
      anchors =
        scene.m.surface === 'domain' && scene.curves
          ? edgeSymbolAnchors(scene.xyz, scene.lines, scene.curves, wanted, density)
          : symbolAnchors(scene.xyz, scene.tri, scene.faces, wanted, density)
      anchorKey = target
    }
    symbolModelKey = JSON.stringify([target, style.symbolSizing, style.symbols])
  }
  const c = state()
  const viewScale = c.parallel
    ? c.scale
    : Math.hypot(...vector(c.position, c.target)) * Math.tan((c.angle * Math.PI) / 360)
  const world = (2 * viewScale * pixelScale * (style.symbolScale || 1)) / canvas.height
  const bucket = Math.round(Math.log(world) / Math.log(1.12))
  const key = [symbolModelKey, bucket, pixelScale].join(':')
  if (key === symbolKey) return
  symbolKey = key
  symbolCount = 0
  for (const a of symbolActors.values()) a.actor.setVisibility(0)
  const size = 9 * Math.pow(1.12, bucket)
  const batches = new Map<string, number[]>()
  const magnitudes = new Map<string, number>()
  if (style.symbolSizing === 'magnitude') {
    for (const { magnitude, magnitudeKey } of style.symbols) {
      if (magnitudeKey && magnitude)
        magnitudes.set(magnitudeKey, Math.max(magnitudes.get(magnitudeKey) || 0, magnitude))
    }
  }
  for (const symbol of style.symbols) {
    const group = symbol.family + ':' + Number(symbol.selected)
    const coords = batches.get(group) || []
    const maximum = symbol.magnitudeKey && magnitudes.get(symbol.magnitudeKey)
    const glyphSize =
      maximum && symbol.magnitude ? size * Math.max(0.35, Math.sqrt(symbol.magnitude / maximum)) : size
    for (const id of symbol.ids) {
      for (const anchor of anchors.get(id) || []) {
        symbolCount++
        for (const [a, b] of symbolLines(symbol, id, anchor, glyphSize)) coords.push(...a, ...b)
      }
    }
    batches.set(group, coords)
  }
  for (const [group, coords] of batches) {
    if (!coords.length) continue
    const [family, active] = group.split(':')
    let actor = symbolActors.get(group)
    if (!actor) {
      actor = layer(false, ...symbolColors[family])
      if (symbolOverlayActive) {
        renderer.removeActor(actor.actor)
        symbolOverlay.addActor(actor.actor)
      }
      symbolActors.set(group, actor)
    }
    const start = owned.length
    const vertices = keep(vtk.vtkPoints())
    vertices.setData(array(new Float64Array(coords), 3))
    const lines = Int32Array.from({ length: coords.length / 3 }, (_, i) => i)
    actor.mapper.setInputData(poly(lines, 2, vertices))
    actor.mapper.setRelativeCoincidentTopologyLineOffsetParameters(-4, -4)
    for (const obj of owned.splice(start).reverse()) obj.$delete()
    actor.prop.setLineWidth((active === '1' ? 3 : 2) * pixelScale)
    actor.actor.setVisibility(1)
  }
}

async function update(data: any) {
  if (data.canvas) return init(data.canvas)
  if (data.lose) {
    gl.getExtension('WEBGL_lose_context')?.loseContext()
    return
  }
  if (data.dispose) {
    if (!lost) win?.finalize()
    session?.dispose()
    runtime?.dispose()
    self.close()
    return
  }
  if (lost) return
  const start = performance.now()
  if (data.size) {
    win.setSize(...data.size)
    resizeFit()
  }
  if (data.raw) await resolveLayers([{ raw: data.raw, layer: data.layer }, ...data.extra])
  if (!scene) return
  if (scene.m.cad && (data.size || data.raw)) {
    mark.prop.setPointSize(10 * data.pixelScale)
    mark.prop.setLineWidth(3 * data.pixelScale)
  }
  if (data.style) display(data.style, data.selected)
  let png: Blob | undefined
  const picks = []
  for (const g of data.gestures as Gesture[]) {
    adjust(g)
    if (g.anchor !== undefined) lineStart = g.anchor ? { xyz_m: g.anchor } : undefined
    if (g.probe !== undefined) {
      surfaceProbe = undefined
      if (g.probe && scene.temp && style.visible && style.mode === 'Temperature') {
        try {
          surfaceProbe = sampleSurface(scene.xyz, activeTri, activeFaces, scene.temp, state(),
            canvas.width / canvas.height, g.probe)
        } catch (error) {
          self.postMessage({ selectionError: String(error) })
        }
      }
    }
    if (g.query && style.visible) {
      const { point, box, intent, filter } = g.query,
        valid = new Set(eligible(scene.m, filter))
      let ids: number[] = []
      const detail = style.highlight === 'point' || style.highlight === 'curve'
      if (scene.m.cad && (detail || ((g.query.through || style.plane || style.opacity) && point))) {
        try {
          const cut =
            style.plane && style.highlight === 'curve'
              ? clippedCells(scene.xyz, activeLines, activeCurves!, 2, style.plane)
              : null
          const uv = projectPoints(cut?.xyz || scene.xyz, state(), canvas.width / canvas.height)
          const depths = new Map<number, number>()
          ids = detail
            ? detailHits(
                uv,
                cut?.cells || activeLines,
                cut?.ids || activeCurves!,
                scene.m.vertices!,
                style.highlight === 'point',
                g.query,
                canvas.width / data.pixelScale,
                canvas.height / data.pixelScale,
              )
            : candidates(uv, scene.xyz, activeTri, activeFaces, state(), point!, style.plane, depths)
          if (!detail && !g.query.through && ids.length && capTriangles.length) {
            // A click on the cut must not select a wall behind it. Through mode
            // still enumerates original native candidates, never cap triangles.
            for (const part of capTriangles) {
              const projected = projectPoints(part.xyz, state(), canvas.width / canvas.height)
              const indices = Int32Array.from({ length: part.xyz.length / 3 }, (_, i) => i)
              candidates(
                projected,
                part.xyz,
                indices,
                new Int32Array(indices.length / 3),
                state(),
                point!,
                undefined,
                depths,
              )
              if ((depths.get(0) ?? Infinity) < depths.get(ids[0])!) {
                ids = []
                break
              }
            }
          }
          if (!detail && !g.query.through) ids = ids.slice(0, 1)
          if (style.plane && style.highlight === 'point')
            ids = ids.filter(
              (id) => side(scene!.xyz, scene!.m.points - scene!.m.vertices! + id - 1, style.plane!) >= 0,
            )
        } catch (error) {
          self.postMessage({ selectionError: String(error) })
          return
        }
      } else if (point) {
        const ok = picker.pick([point[0] * canvas.width, (1 - point[1]) * canvas.height, 0], renderer)
        if (ok) ids = [activeFaces[Number(picker.getCellId())]]
      } else if (box) {
        try {
          const cut = style.plane ? clippedCells(scene.xyz, activeTri, activeFaces, 3, style.plane) : null
          const uv = projectPoints(cut?.xyz || scene.xyz, state(), canvas.width / canvas.height)
          ids = boxHits(uv, cut?.cells || activeTri, cut?.ids || activeFaces, box)
        } catch (error) {
          self.postMessage({ selectionError: String(error) })
          return
        }
      }
      picks.push({
        ids: detail
          ? ids.filter((id) => style.highlight !== 'point' || !style.invisiblePoints?.includes(id))
          : ids.filter((n) => valid.has(n)),
        box: !!box,
        window: !!box && box[0] <= box[2],
        intent,
        epoch: g.epoch,
        hover: g.query.hover,
      })
    }
  }
  if (
    !data.raw &&
    !data.style &&
    !data.size &&
    data.gestures.length &&
    data.gestures.every((g: Gesture) => g.query)
  ) {
    self.postMessage({ picks })
    return
  }
  displaySymbols(data.pixelScale)
  const pathPoints = displayPath(data.pixelScale)
  const streamlineCount = displayStreamlines(data.pixelScale)
  if (contourLevels?.length) {
    // Resolve coplanar depth ties in the cut overlay, including with an oblique camera.
    const offset = scene.m.cut ? vector(camera.getPosition(), camera.getFocalPoint()).map(value => value * 1e-5) : [0, 0, 0]
    contours.actor.setPosition(...offset)
  }
  if (contextVisible || (style.visible && (activeTri.length || activeLines.length)))
    renderer.resetCameraClippingRange()
  await win.render()
  if (scene.m.cad && !contextVisible && !activeTri.length && !activeLines.length) {
    // A frame with no actors still needs an opaque background on an OffscreenCanvas.
    const color = gl.getParameter(gl.COLOR_CLEAR_VALUE)
    gl.clearColor(0.918, 0.937, 0.957, 1)
    gl.clear(gl.COLOR_BUFFER_BIT)
    gl.clearColor(...(Array.from(color) as [number, number, number, number]))
  }
  if (gl.isContextLost()) throw Error('Context lost')
  if (data.gestures.some((g: Gesture) => g.snapshot)) png = await canvas.convertToBlob()
  let thumbnail: Blob | undefined
  if (data.gestures.some((g: Gesture) => g.thumbnail)) {
    const small = new OffscreenCanvas(176, 96)
    const ctx = small.getContext('2d')
    if (ctx) {
      const scale = Math.min(small.width / canvas.width, small.height / canvas.height)
      const width = canvas.width * scale
      const height = canvas.height * scale
      ctx.fillStyle = '#eaf0f5'
      ctx.fillRect(0, 0, small.width, small.height)
      ctx.drawImage(canvas, (small.width - width) / 2, (small.height - height) / 2, width, height)
      thumbnail = await small.convertToBlob()
    }
  }
  const c = state(),
    origin = project(c.target)
  const axis = [0, 1, 2].map((i) =>
    vector(project(c.target.map((v, j) => v + (i === j ? 0.001 : 0))), origin),
  )
  const disk = scene.m.terminals.map(({ bounds_m: b }) => {
    const p = project(b.slice(0, 3).map((v, j) => (v + b[j + 3]) / 2))
    return [p[0] / canvas.width, 1 - p[1] / canvas.height]
  })
  const pathPoint = pathPoints && style.particlePath?.points[style.particlePath.sample]
  const cursor = pathPoint ? project(pathPoint) : undefined
  const node = style.visible && style.mode === 'Temperature' && style.nodeLocation
  const location = node && project(node.xyz_m)
  const screen = (xyz: number[]): [number, number] | undefined => {
    const hit = project(xyz)
    if (hit[2] >= 0 && hit[2] <= 1) return [hit[0] / canvas.width, 1 - hit[1] / canvas.height]
  }
  let nodeAxis: Frame['nodeAxis']
  if (node && node.principal_axis && location) {
    const direction = node.principal_axis
    const scale = c.parallel ? c.scale : Math.hypot(...vector(c.position, node.xyz_m)) * Math.tan(c.angle * Math.PI / 360)
    const step = .10 * scale
    const a = screen(node.xyz_m.map((value, i) => value - step*direction[i]))
    const b = screen(node.xyz_m.map((value, i) => value + step*direction[i]))
    if (a && b && Math.hypot((a[0]-b[0])*canvas.width, (a[1]-b[1])*canvas.height) >= 3) nodeAxis = [...a, ...b]
  }
  const frame: Frame = {
    camera: c,
    surfaceProbe: surfaceProbe && { ...surfaceProbe, cursor: screen(surfaceProbe.xyz_m) },
    lineStart: lineStart && { ...lineStart, cursor: screen(lineStart.xyz_m) },
    nodeCursor: node && location && location[2] >= 0 && location[2] <= 1
      ? [location[0] / canvas.width, 1 - location[1] / canvas.height, node.node] : undefined,
    nodeAxis,
    axis,
    disk,
    heap: runtime.module.HEAPU8.byteLength,
    gl: glVersion,
    vendor,
    initMs,
    driver,
    window: windowClass,
    ms: performance.now() - start,
    png,
    captureId: data.gestures.find((g: Gesture) => g.captureId)?.captureId,
    thumbnail,
    pixels: [canvas.width, canvas.height],
    cap: capState,
    contourLevels,
    flow,
    scalar,
    draws: ++draws,
    highlights: selection.length,
    symbolCount,
    pathPoints,
    streamlineCount,
    streamlineSample: streamlineCount && style.streamlines ? style.streamlines.sample : undefined,
    pathSelection: pathPoint && style.particlePath
      ? [style.particlePath.particle, style.particlePath.sample] : undefined,
    pathCursor: cursor && cursor[2] >= 0 && cursor[2] <= 1
      ? [cursor[0] / canvas.width, 1 - cursor[1] / canvas.height] : undefined,
    curveCount: scene.m.cad ? curveCount : undefined,
  }
  self.postMessage({ frame, picks, manifest: data.raw ? scene.m : undefined })
}
let queue = Promise.resolve()
self.onmessage = (e) => {
  queue = queue.then(() => update(e.data)).catch(fail)
}
