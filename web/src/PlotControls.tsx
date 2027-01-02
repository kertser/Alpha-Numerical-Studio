import { useMeshReference } from './useMeshReference'
import { isQuality, qualityAxis, qualityBin, qualityDescription, type MeshComparisonReference, type QualityMetric } from './meshQuality'
import { chartScale, displayUnit } from './fieldCatalogue'
import { FlowControls } from './FlowControls'
import { VolumeCrop } from './VolumeCrop'
import type { FlowStyle } from './flowLines'
import { intervals, maxContourLevels, parseContourLevels } from './isolines'
import { colorLimits, qualityColors } from './colors'
import { ProjectPlot } from './ProjectPlot'
import { cutKey, legacyKey, saveView, readView, sectionPosition, type Scale } from './cutView'
import { fieldTitle, fixedSnapshot } from './scene'
import { useEffect, useState, useRef, type ReactNode } from 'react'
import { type Camera, type Cut, type Layer, type Manifest, type Metric, type Style, metricNames, readScene } from './scene'
import type { ResultView } from './resultView'
import { type Client, download } from './api'
import { useDisplay } from './Display'
import { ToolOptions } from './EngineeringForm'
import { ChartColumn } from 'lucide-react'
import './plot.css'

const initial: Cut = { normal: [1, 0, 0], position: 0.5, contours: 0, outline: false }
const planes: Record<string, number[]> = { XY: [0, 0, 1], XZ: [0, 1, 0], YZ: [1, 0, 0] }
function short(x: number) {
  return Number(x.toPrecision(5))
}
export function PlotControls({
  playback,
  client,
  layer,
  manifest,
  style,
  camera,
  openSavedPlot,
  savedPlotChanged,
  update,
  highlightQuality,
  divisions,
  contourLevels,
  setContours,
  flow,
  setFlow,
  volumeStyle,
  setVolumeStyle,
  geometry,
  meshRuns,
  meshReference,
  pinMesh,
}: {
  meshRuns?: import("./api").Row[]
  meshReference?: MeshComparisonReference
  pinMesh?: (reference?: MeshComparisonReference) => void
  playback?: ReactNode
  client: Client
  layer: Layer
  manifest?: Manifest
  flow?: FlowStyle
  setFlow: (value?: FlowStyle) => void
  divisions?: number
  contourLevels?: number[]
  setContours: (divisions?: number, levels?: number[]) => void
  style: Scale & Pick<Style, 'axes' | 'edges' | 'nodeLocation'>
  volumeStyle?: Style['volumeStyle']
  setVolumeStyle: (style: NonNullable<Style['volumeStyle']>) => void
  camera?: Camera
  openSavedPlot: (view: ResultView) => void
  savedPlotChanged: () => void
  highlightQuality: (range?: Layer['qualityBins']) => void
  geometry: () => void
  update: (options: {
    cut?: Cut
    volume?: Layer['volume']
    metric?: Metric
    qualityBins?: Layer['qualityBins']
    mirrored?: boolean
    deformation?: Layer['deformation']
    scale?: Scale
  }) => void
}) {
  const [draft, change] = useState(layer.cut ?? initial)
  const [message, notify] = useState('')
  const displayUnits = useDisplay()
  const field = layer.source?.quantity
  const thermal = !layer.source?.difference && layer.source?.temporal?.statistic !== 'fluctuation' &&
    (!field || field.field === 'T' || field.unit === 'K')
  const title = fieldTitle(layer.source)
  const unit = thermal ? displayUnits.unit : field?.unit ?? 'K'
  const temperature = thermal ? displayUnits.temperature : (x: number) => String(Number(x.toPrecision(6)))
  const picker = useRef<HTMLInputElement>(null)
  const shellSurface = !!(manifest?.curvedShell || manifest?.flatShell)
  const planar = !shellSurface && manifest?.surface === 'domain' && manifest.fluidDomain === undefined && manifest.domain3D === undefined
  const lineMesh = manifest?.elementFamily === 'line2'
  const quadrilateral = !!manifest?.elementFamily && !lineMesh && manifest.elementFamily !== 'hex8'
  const mixedPlanar = manifest?.elementFamily === 'triQuad4' || manifest?.elementFamily === 'triQuad9'
  const cutCells = manifest?.elementFamily === 'hex8' ? 'Linearized hexahedra' :
    manifest?.elementOrder === 1 ? 'Linear tetrahedra' : 'Linear subcells through quadratic nodes'
  const plotField = layer.mirrored || layer.source?.difference || layer.source?.temporal ? undefined : layer.source?.evaluation ?? manifest?.plotEvaluation
  const m = manifest?.metrics
  const [range, setRange] = useState<Layer['qualityBins']>()
  const anchor = useRef<number | null>(null)
  const rememberedBins = useRef<Partial<Record<QualityMetric, Layer['qualityBins']>>>({})
  const measure = isQuality(layer.metric) ? layer.metric : undefined
  const signed = measure === 'quality' || measure === 'scaledJacobian'
  const population = m?.sectionElements ?? m?.elements ?? 0
  const selection = range || layer.qualityBins
  const selected = selection && m ? m.histogram.slice(Math.min(...selection), Math.max(...selection)+1)
    .reduce((sum, count) => sum+count, 0) : undefined
  const skipClick = useRef(false)
  const [histogram, showHistogram] = useState(true)
  const [logCounts, setLogCounts] = useState(false)
  const [share, setShare] = useState(!!meshReference && meshReference.run !== layer.run)
  const compare = useMeshReference(client, meshRuns, layer, manifest, meshReference)
  const ref = compare.baseline?.metrics
  const otherCount = ref?.sectionElements ?? ref?.elements ?? 0
  const refSelected = selection && ref?.histogram.slice(Math.min(...selection), Math.max(...selection)+1)
    .reduce((sum, count) => sum+count, 0)
  const top = Math.max(1e-12,
    qualityAxis(Math.max(0, ...(m?.histogram ?? [])), population, share),
    qualityAxis(Math.max(0, ...(ref?.histogram ?? [])), otherCount, share))
  const axisValue = (value: number) => share ? short(value) + '%' : Math.round(value).toLocaleString()
  const barHeight = (count: number, total: number) => {
    const value = qualityAxis(count, total, share)
    return 100 * (logCounts ? Math.log1p(value) / Math.log1p(top) : value / top)
  }
  function isolate(first: number, last: number) {
    const bins: [number, number] = [Math.min(first, last), Math.max(first, last)]
    if (!m?.histogram.slice(bins[0], bins[1] + 1).some(Boolean)) return
    update({ metric: measure, qualityBins: bins, cut: layer.cut })
  }
  const s = manifest?.section
  const volume = manifest?.volumeGrid
  const volumeAppearance = volumeStyle ?? { opacity: .65, floor: 0 }
  const volumeRange = volume && colorLimits(volume.minimum, volume.maximum, style.limits)
  const threshold = volumeRange && volumeRange.minimum + volumeAppearance.floor*(volumeRange.maximum-volumeRange.minimum)
  const [volumeUnit, volumeGain] = chartScale(unit, volumeRange ? Math.max(Math.abs(volumeRange.minimum), Math.abs(volumeRange.maximum)) : 0)
  const sectionVector = manifest?.sectionVelocity ?? manifest?.sectionFlux
  const defaultCut = draft === initial && sectionVector
    ? { ...draft, normal: [planes.YZ, planes.XZ, planes.XY][sectionVector.axis] }
    : draft
  const iso = layer.cut?.level
  const contourPlane = !!layer.cut && iso == null
  const showContours = !lineMesh && !layer.volume && (planar || contourPlane)
  const [contourText, editContours] = useState<string>()
  const [contourError, reportContourError] = useState(false)
  useEffect(() => {
    editContours(undefined)
    reportContourError(false)
  }, [contourLevels])
  const explicitContours = contourText !== undefined || !!contourLevels
  const contourMode = explicitContours ? 'explicit' : contourPlane ? layer.cut?.contours ?? 0 : divisions ?? 0

  function selectContours(mode: string, levels?: number[]) {
    reportContourError(false)
    if (mode === 'explicit') {
      editContours(contourLevels?.join(', ') ?? '')
      return
    }
    editContours(undefined)
    if (contourPlane && layer.cut) {
      const contours = Number(mode)
      if (layer.cut.contours !== contours) {
        change({ ...draft, contours })
        update({ cut: { ...layer.cut, contours } })
      }
    }
    setContours(levels ? undefined : planar ? Number(mode) || undefined : divisions, levels)
  }
  function drawContours() {
    const levels = parseContourLevels(contourText ?? contourLevels?.join(', ') ?? '')
    if (!levels) return reportContourError(true)
    selectContours('0', levels)
  }
  const additional = draft.additional ?? []
  const sections = manifest?.sections
  const [sectionOffsets, enterSectionOffsets] = useState<Record<number, string>>({})
  const canAddSection = fixedSnapshot(layer.source)
  function addSection() {
    const ends = [0, draft.position, ...additional, 1].sort((a, b) => a-b)
    const largest = ends.slice(1).reduce((index, end, i) => end - ends[i] > ends[index+1] - ends[index] ? i : index, 0)
    apply({ ...draft, additional: [...additional, (ends[largest] + ends[largest+1]) / 2],
      additionalNormals: draft.additionalNormals ? [...draft.additionalNormals, null] : undefined })
  }
  function editSectionNormal(index: number, normal: number[] | null) {
    const normals = (draft.additionalNormals ?? additional.map(() => null)).slice()
    normals[index] = normal
    change({ ...draft, additionalNormals: normals.some(Boolean) ? normals : undefined })
    clearSectionOffset(index)
  }
  function clearSectionOffset(index: number) {
    enterSectionOffsets(current => {
      const next = { ...current }
      delete next[index]
      return next
    })
  }
  function additionalSpan(index: number) {
    const original = manifest?.cut
    const normal = draft.additionalNormals?.[index] ?? draft.normal
    const rendered = original?.additionalNormals?.[index] ?? original?.normal
    if (normal.join() === rendered?.join()) return sections?.[index+1]?.span_m
  }
  function applySections() {
    const positions = additional.slice()
    for (const [key, value] of Object.entries(sectionOffsets)) {
      const index = Number(key)
      const span = additionalSpan(index)
      const position = span && sectionPosition(span, value.trim() ? Number(value) : NaN)
      if (position === undefined)
        return notify('Enter an interior distance for section ' + (index+2) + (span ? ' (' + span.map(short).join(' to ') + ' m).' : '.'))
      positions[index] = position
    }
    apply({ ...draft, additional: positions })
  }
  const bounds = manifest?.volumeRange
  const [levelText, editLevel] = useState<string>()
  const [otherLevelTexts, editOtherLevels] = useState<string[]>()
  const extraLevels = otherLevelTexts ?? layer.cut?.additionalLevels?.map(String) ?? []
  const nativeUnit = displayUnit(field?.unit || 'K')
  const levelValue = (text: string) => text.trim() ? Number(text) : NaN
  function drawLevels(level: number, others: number[]) {
    apply({ ...draft, level, additionalLevels: others.length ? others : undefined,
      additional: undefined, additionalNormals: undefined, contours: 0, outline: iso == null || !!layer.cut?.outline })
  }
  function addLevel() {
    if (!bounds) return
    const entered = [Number(levelText ?? iso), ...extraLevels.map(levelValue)]
    const knots = [...bounds, ...entered.filter(value => bounds[0] < value && value < bounds[1])].sort((a,b) => a-b)
    const largest = knots.slice(1).reduce((index, end, i) => end - knots[i] > knots[index+1] - knots[index] ? i : index, 0)
    editOtherLevels([...extraLevels, String(knots[largest]/2 + knots[largest+1]/2)])
  }
  const [offsetText, enterOffset] = useState<string>()
  const span = layer.cut?.normal.join() === draft.normal.join() ? s?.span_m : undefined
  const distance = span ? span[0] + draft.position * (span[1]-span[0]) : undefined
  function moveSection() {
    if (offsetText === undefined || !span) return apply(draft)
    const position = sectionPosition(span, offsetText.trim() ? Number(offsetText) : NaN)
    if (position === undefined)
      return notify('Enter a distance strictly between ' + span.map(short).join(' and ') + ' m.')
    apply({ ...draft, position })
  }
  const key = cutKey(layer)
  function restore(text: string) {
    const { plane, scale, contourLevels } = readView(layer, text)
    if (apply(plane, scale)) {
      editContours(undefined)
      reportContourError(false)
      setContours(divisions, contourLevels)
    }
  }
  function apply(c: Cut, scale?: Scale) {
    if (
      !c ||
      typeof c.position !== 'number' ||
      Object.keys(c).some((k) => !['normal', 'position', 'additional', 'additionalNormals', 'contours', 'outline', 'level', 'additionalLevels'].includes(k)) ||
      !Array.isArray(c.normal) ||
      c.normal.length !== 3 ||
      !c.normal.every(Number.isFinite) ||
      !(Math.hypot(...c.normal) > 1e-12) ||
      !(c.position > 0 && c.position < 1) ||
      ![0, 8].includes(c.contours) ||
      typeof c.outline !== 'boolean'
    ) {
      notify('Choose a finite, nonzero normal and an interior position.')
      return
    }
    if (c.level != null || c.additionalLevels != null) {
      if (c.level == null || c.contours !== 0 || c.additional || (c.additionalLevels != null &&
          (!canAddSection || !Array.isArray(c.additionalLevels) || c.additionalLevels.length < 1 || c.additionalLevels.length > 2))) {
        notify('Choose up to three levels on a fixed mesh.')
        return
      }
      const levels = [c.level, ...(c.additionalLevels ?? [])]
      if (levels.some(level => !Number.isFinite(level) || (bounds && !(bounds[0] < level && level < bounds[1])))) {
        notify('Enter each level strictly inside the nodal range.')
        return
      }
      if (new Set(levels).size !== levels.length) {
        notify('Enter distinct isosurface levels.')
        return
      }
    }
    if (c.additional != null || c.additionalNormals != null) {
      if (!canAddSection || c.level != null || !Array.isArray(c.additional) || c.additional.length < 1 || c.additional.length > 2 ||
          c.additional.some(position => !Number.isFinite(position) || !(position > 0 && position < 1))) {
        notify('Choose up to two additional positions inside the fixed mesh.')
        return
      }
      const normals = c.additionalNormals
      if (normals && (!Array.isArray(normals) || normals.length !== c.additional.length ||
          normals.some(normal => normal !== null && (!Array.isArray(normal) || normal.length !== 3 ||
            !normal.every(x => Number.isFinite(x) && Math.abs(x) <= 1e9) || !(Math.hypot(...normal) > 1e-12))))) {
        notify('Enter a finite, nonzero normal for each independent section.')
        return
      }
      const positions = [c.position, ...c.additional]
      const directions = [c.normal, ...c.additional.map((_, index) => normals?.[index] ?? c.normal)]
        .map(normal => normal.map(x => x / Math.hypot(...normal)))
      if (directions.some((normal, i) => directions.slice(0, i).some((other, j) => {
        const dot = normal.reduce((sum, x, axis) => sum + x*other[axis], 0)
        return 1 - Math.abs(dot) <= 1e-12 && Math.abs(positions[i] - (dot >= 0 ? positions[j] : 1-positions[j])) <= 1e-6
      }))) {
        notify('Choose sections with different normals or offsets.')
        return
      }
    }
    notify('')
    enterOffset(undefined)
    enterSectionOffsets({})
    editLevel(undefined)
    editOtherLevels(undefined)
    change(c)
    update({ cut: c, scale })
    return true
  }
  async function csv() {
    try {
      const data = await readScene(await client.scene(layer), layer)
      const velocity = data.m.cut && data.velocity
      const isosurfaces = data.m.isosurfaces
      const series = isosurfaces ?? data.m.sections
      let section = 0, end = series?.[0].triangles ?? 0
      const rows = [
        (isosurfaces ? 'isosurface,level,area_m2,field_sha256,mesh_sha256,' : series ? 'section,offset_m,' : '') +
          'triangle,domain,corner,x_m,y_m,z_m,' +
          (thermal ? 'T_K' : title.replaceAll(' ', '_') + '_' + unit) +
          (velocity ? ',vx_m_s,vy_m_s,vz_m_s' : '') +
          (data.m.sections ? ',normal_x,normal_y,normal_z,field_sha256,mesh_sha256' : ''),
      ]
      data.tri.forEach((j, i) => {
        const triangle = Math.floor(i / 3)
        if (series && triangle === end) end += series[++section].triangles
        rows.push([
            ...(isosurfaces ? [section + 1, isosurfaces[section].level, isosurfaces[section].area,
              data.m.source!.field_hash, data.m.source!.mesh_hash]
              : data.m.sections ? [section + 1, data.m.sections[section].offset] : []),
            triangle + 1,
            data.faces[triangle],
            (i % 3) + 1,
            ...data.xyz.subarray(3 * j, 3 * j + 3),
            data.temp![j],
            ...(velocity ? velocity.subarray(3*j, 3*j+3) : []),
            ...(data.m.sections ? [...data.m.sections[section].normal!, data.m.source!.field_hash, data.m.source!.mesh_hash] : []),
          ].join(','),
        )
      })
      download(
        new Blob([rows.join('\n')], { type: 'text/csv' }),
        (thermal ? 'temperature' : title.replaceAll(' ', '_')) +
          (field && field.study !== 'stationary' ? '-frame-' + field.frame : '') +
          (iso != null ? '-isosurface-r' : '-cut-r') +
          layer.revision +
          '-' +
          layer.run +
          '.csv',
      )
    } catch {
      notify('Unable to verify this cut for export.')
    }
  }
  if (layer.worst !== undefined) return null
  return (
    <div className="plotControls">
      {playback}
      {layer.source ? (
        <>
          <div className="row wrap">
            {showContours && (
              <label title="Contour lines interpolate the displayed triangles.">
                Contours
                <select aria-label="Contour levels" value={contourMode}
                  onChange={e => selectContours(e.target.value)}>
                  <option value={0}>Off</option>
                  {planar ? intervals.map(n => <option key={n} value={n}>{n - 1} levels</option>) :
                    <option value={8}>8 levels</option>}
                  <option value="explicit">Explicit values</option>
                </select>
              </label>
            )}
            {!layer.deformation && (manifest?.meridian || layer.mirrored) && (
              <button aria-pressed={!!layer.mirrored}
                disabled={!layer.mirrored && !manifest?.mirrorAvailable}
                title={manifest?.meridian && !manifest.mirrorAvailable ? 'Mirrored section exceeds the scene budget' :
                  'Reflect the scalar field across the axis. Probes and integrals use the original meridian.'}
                onClick={() => update({ mirrored: !layer.mirrored })}>Mirror about axis</button>
            )}
            {(layer.cut || layer.volume || (manifest && !planar && !shellSurface)) && (
              <>
                <button
                  aria-pressed={!layer.cut && !layer.volume}
                  onClick={() => {
                    update({})
                    notify('')
                  }}
                >
                  Surface
                </button>
                <button aria-pressed={!!layer.cut && iso == null}
                  onClick={() => apply({ ...defaultCut, level: undefined, additionalLevels: undefined })}>
                  Cut plane
                </button>
                {bounds && (
                  <button aria-pressed={iso != null} disabled={bounds[0] === bounds[1]}
                    title={bounds[0] === bounds[1] ? 'The field is constant' : 'Show an equal-value surface inside this volume'}
                    onClick={() => drawLevels(iso ?? bounds[0] / 2 + bounds[1] / 2, layer.cut?.additionalLevels ?? [])}>
                    Isosurface
                  </button>
                )}
                {(layer.volume || manifest?.volumeAvailable) && <button type="button" aria-pressed={!!layer.volume}
                  onClick={() => { update({ volume: layer.volume ?? 48 }); notify('') }}>Volume</button>}
              </>
            )}
            {(manifest?.velocityHash || manifest?.fluxHash) && <FlowControls seedAxis={manifest.seedAxis} flux={!!manifest.fluxHash} flow={flow} setFlow={setFlow} normal={layer.cut?.normal} meridian={manifest.meridian} />}
            {((manifest && !planar && !shellSurface) || manifest?.deformationField || layer.deformation || plotField) && (
              <ToolOptions label="Plot options">
                {manifest && !planar && !shellSurface && (
                  <div className="row wrap">
                    <button
                      onClick={() => {
                        try {
                          const legacy = legacyKey(layer)
                          const text = localStorage.getItem(key)
                          if (text) restore(text)
                          else if (legacy && localStorage.getItem(legacy))
                            apply(JSON.parse(localStorage.getItem(legacy)!))
                          else notify('No cut saved for this quantity in this browser.')
                        } catch {
                          notify('No readable view saved for this dataset.')
                        }
                      }}
                    >
                      Restore cut
                    </button>
                    <button onClick={() => picker.current?.click()}>Open cut…</button>
                    <input
                      hidden
                      ref={picker}
                      type="file"
                      accept=".json"
                      aria-label="Open saved cut"
                      onChange={async (e) => {
                        const file = e.target.files?.[0]
                        e.target.value = ''
                        if (!file) return
                        try {
                          if (file.size > 4096) throw Error()
                          restore(await file.text())
                        } catch {
                          notify('Choose an exported plane for this exact dataset (up to 4 KiB).')
                        }
                      }}
                    />
                  </div>
                )}
                {layer.cut && (
                  <button
                    disabled={!s}
                    onClick={() =>
                      download(
                        new Blob([saveView(layer, style)], {
                          type: 'application/json',
                        }),
                        (iso != null ? 'solution-isosurface-r' : 'solution-cut-r') + layer.revision + '.json',
                      )
                    }
                  >
                      {iso != null ? "Export isosurface" : "Export cut"}
                  </button>
                )}
                {!!(manifest?.deformationField || layer.deformation) && !layer.cut && (
                  <form
                    className="row wrap"
                    aria-label="Deformed shape"
                    key={JSON.stringify(layer.deformation)}
                    onSubmit={(event) => {
                      event.preventDefault()
                      const data = new FormData(event.currentTarget)
                      const manual = data.get('factor')
                      const scale = data.get('mode')
                      if (scale === 'reference') {
                        update({ deformation: undefined })
                        return
                      }
                      if (scale === 'manual' && (manual === '' || !Number.isFinite(Number(manual)))) {
                        notify('Enter a nonnegative deformation factor.')
                        return
                      }
                      notify('')
                      update({
                        deformation: {
                          scale: scale === 'auto' ? 'auto' : scale === 'true' ? 1 : Number(manual),
                          phase_deg: Number(data.get('phase') ?? 0),
                          outline: data.get('outline') === 'on',
                        },
                      })
                    }}
                  >
                    <label>
                      Shape{' '}
                      <select
                        aria-label="Shape"
                        name="mode"
                        defaultValue={
                          layer.deformation?.scale === 'auto'
                            ? 'auto'
                            : layer.deformation?.scale === 1 && field?.study !== 'eigen'
                              ? 'true'
                              : layer.deformation
                                ? 'manual'
                                : 'reference'
                        }
                      >
                        <option value="reference">Reference · 0×</option>
                        <option value="auto">Auto · 10% of extent</option>
                        {field?.study !== 'eigen' && <option value="true">Physical · 1×</option>}
                        <option value="manual">Manual</option>
                      </select>
                    </label>
                    <label>
                      {field?.study === 'eigen' ? 'Mode factor' : 'Manual factor'}{' '}
                      <input
                        type="number"
                        name="factor"
                        min="0"
                        step="any"
                        inputMode="decimal"
                        defaultValue={typeof layer.deformation?.scale === 'number' ? layer.deformation.scale : 1}
                      />
                    </label>
                    {field?.study === 'freq' && (
                      <label>
                        Phase (°){' '}
                        <input
                          type="number"
                          name="phase"
                          min="-360"
                          max="360"
                          step="any"
                          defaultValue={layer.deformation?.phase_deg ?? 0}
                        />
                      </label>
                    )}
                    <label>
                      <input type="checkbox" name="outline" defaultChecked={layer.deformation?.outline} />{' '}
                      Reference outline
                    </label>
                    <button type="submit">Apply shape</button>
                    {lineMesh && <small>Beam axis · displacement in global coordinates</small>}
                    {shellSurface && <small>Shell mid-surface · displacement in global coordinates</small>}
                    {planar && !lineMesh && <small>{manifest?.deformationField === 'deflection' || manifest?.deformationField === 'plate_mode'
                      ? 'Plate midsurface · transverse displacement'
                      : 'In-plane deformation · probes and integrals use the reference mesh.'}</small>}
                    {manifest && (
                      <output>
                        {short(manifest.deformationFactor ?? 0)}×{' '}
                        {field?.study === 'eigen' ? 'native mode normalization' : 'displacement'}
                        {field?.study === 'freq' &&
                          layer.deformation &&
                          ` · ${layer.deformation.phase_deg}° · Re(U exp(iφ))`}
                      </output>
                    )}
                  </form>
                )}
                {plotField && (
                  <ProjectPlot
                    evaluation={plotField}
                    client={client}
                    layer={layer}
                    style={{ ...style, volumeStyle,
                      divisions: planar && !contourLevels ? divisions : undefined,
                      contourLevels: showContours && !layer.cut?.contours ? contourLevels : undefined,
                      flow: manifest?.velocityHash || manifest?.fluxHash ? flow : undefined }}
                    vectorHash={manifest?.fluxHash ?? manifest?.velocityHash ?? sectionVector?.checksum}
                    ready={!!manifest && !!camera && (!layer.cut || !!s) && (!layer.volume || !!volume)}
                    camera={camera}
                    changed={savedPlotChanged}
                    open={openSavedPlot}
                  />
                )}
              </ToolOptions>
            )}
          </div>
          {showContours && explicitContours && (
            <form className="row wrap contour-entry" onSubmit={event => { event.preventDefault(); drawContours() }}>
              <label>Values ({nativeUnit})
                <input type="text" value={contourText ?? contourLevels?.join(', ') ?? ''}
                  placeholder="Comma-separated values" maxLength={512} aria-invalid={contourError}
                  onChange={event => { editContours(event.target.value); reportContourError(false) }}
                  onKeyDown={event => {
                    if (event.key !== 'Escape' || contourText === undefined) return
                    event.stopPropagation()
                    editContours(undefined)
                    reportContourError(false)
                  }} />
              </label>
              <button type="submit">Apply contours</button>
              {contourError && <span role="alert">Enter 1 to {maxContourLevels} distinct finite numbers separated by commas.</span>}
            </form>
          )}
          {layer.volume && <div className="row wrap" role="group" aria-label="Volume display">
            <label>Samples on longest axis
              <select value={layer.volume} onChange={event => update({ volume: Number(event.target.value) as Layer['volume'] })}>
                {[32, 48, 64].map(n => <option key={n}>{n}</option>)}
              </select>
            </label>
            <label>Opacity
              <input type="range" aria-label="Volume opacity" min={5} max={100} value={100*volumeAppearance.opacity}
                onChange={event => setVolumeStyle({ ...volumeAppearance, opacity: event.target.valueAsNumber/100 })} />
              {Math.round(volumeAppearance.opacity*100)}%
            </label>
            <label title="Hide values below this fraction of the displayed colour range">Lower threshold
              <input type="range" aria-label="Volume lower threshold" min={0} max={99} value={100*volumeAppearance.floor}
                onChange={event => setVolumeStyle({ ...volumeAppearance, floor: event.target.valueAsNumber/100 })} />
              {threshold !== undefined && (thermal ? temperature(threshold) + ' ' + displayUnit(unit)
                : short(threshold*volumeGain) + ' ' + volumeUnit)}
            </label>
            {volume && <output>{manifest?.fluidDomain !== undefined && `Fluid domain ${manifest.fluidDomain} · `}
              {volume.dimensions.join(' × ')} samples · {volume.valid.toLocaleString()} inside mesh</output>}
            {volume && manifest?.elementFamily === 'hex8' && <small>Interpolated from hexahedral node values.</small>}
            {volume && <VolumeCrop grid={volume} crop={volumeAppearance.crop}
              apply={crop => setVolumeStyle({ ...volumeAppearance, crop })} />}
          </div>}
          {layer.cut && iso != null && (
            <>
              <form className="row wrap" aria-label="Isosurface levels" onSubmit={event => {
                event.preventDefault()
                drawLevels(levelText === undefined ? iso : levelValue(levelText), extraLevels.map(levelValue))
              }}>
                <label>
                  Level ({nativeUnit})
                  <input type="number" step="any" required className="iso-value"
                    value={levelText ?? iso} onChange={e => { editLevel(e.target.value); notify('') }} />
                </label>
                {extraLevels.map((text, index) => <div className="row" key={index}>
                  <label>
                    Level {index + 2} ({nativeUnit})
                    <input type="number" step="any" required className="iso-value" value={text}
                      onChange={({ currentTarget }) => {
                        editOtherLevels(extraLevels.map((value, i) => i === index ? currentTarget.value : value))
                        notify('')
                      }} />
                  </label>
                  <button type="button" aria-label={'Remove level ' + (index + 2)}
                    onClick={() => editOtherLevels(extraLevels.filter((_, i) => i !== index))}>Remove</button>
                </div>)}
                {canAddSection && extraLevels.length < 2 && <button type="button" disabled={!bounds}
                  onClick={addLevel}>Add level</button>}
                <button type="submit">{extraLevels.length ? 'Apply levels' : 'Apply level'}</button>
                <label>
                  <input type="checkbox" checked={layer.cut.outline}
                    onChange={e => update({ cut: { ...layer.cut!, outline: e.target.checked } })} />
                  Original outline
                </label>
                <button type="button" disabled={!s} onClick={csv}>Isosurface CSV</button>
              </form>
              {s && bounds && (
                <output>
                  {title}{!manifest?.isosurfaces && <> · {temperature(iso)} {displayUnit(unit)}　Area {displayUnits.number(s.area)} m²</>} · Nodal range{' '}
                  {bounds.map(displayUnits.number).join(' to ')} {nativeUnit} ·{' '}
                  {cutCells}
                </output>
              )}
              {manifest?.isosurfaces && <div className="row wrap" aria-label="Isosurface areas">
                {manifest.isosurfaces.map(surface => <output key={surface.level}>
                  {temperature(surface.level)} {displayUnit(unit)} · {displayUnits.number(surface.area)} m²
                </output>)}
              </div>}
            </>
          )}
          {layer.cut && iso == null && (
            <>
              <div className="row wrap">
                {Object.entries(planes).map(([name, normal]) => (
                  <button
                    key={name}
                    aria-pressed={normal.join() === draft.normal.join()}
                    onClick={() => apply({ ...draft, normal })}
                  >
                    {name}
                  </button>
                ))}
                Normal{' '}
                {draft.normal.map((val, i) => (
                  <input
                    key={i}
                    type="number"
                    aria-label={'Normal ' + 'XYZ'[i]}
                    value={Number.isFinite(val) ? val : ''}
                    onChange={(e) =>
                      change({
                        ...draft,
                        normal: draft.normal.map((x, j) => (i === j ? e.currentTarget.valueAsNumber : x)),
                      })
                    }
                  />
                ))}
                <button onClick={() => apply(draft)}>Orient</button>
                <label>
                  Offset{' '}
                  <input
                    type="range"
                    aria-label="Plane offset"
                    min={1}
                    max={99}
                    value={100 * draft.position}
                    onChange={(e) => {
                      enterOffset(undefined)
                      change({ ...draft, position: Number(e.target.value) / 100 })
                    }}
                    onPointerUp={() => apply(draft)}
                    onKeyUp={() => apply(draft)}
                  />{' '}
                  {Math.round(draft.position * 100)}%
                </label>
                {span && distance !== undefined && (
                  <label title={'Signed distance along the unit normal · ' + span.map(short).join(' to ') + ' m'}>
                    n · x (m)
                    <input type="number" step="any" className="section-distance" aria-label="Signed distance (m)"
                      value={offsetText ?? String(Number(distance.toPrecision(9)))}
                      onChange={e => enterOffset(e.currentTarget.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') { e.preventDefault(); moveSection() }
                        if (e.key === 'Escape') { enterOffset(undefined); notify('') }
                      }} />
                  </label>
                )}
                <button onClick={moveSection}>Move</button>
                <label>
                  <input
                    type="checkbox"
                    checked={draft.outline}
                    onChange={(e) => apply({ ...draft, outline: e.target.checked })}
                  />{' '}
                  Original outline
                </label>
                <button
                  disabled={!s}
                  onClick={() => {
                    try {
                      localStorage.setItem(key, saveView(layer, style, contourLevels))
                      notify(
                        'Plane and color scale saved for this quantity in this browser. Export to share.',
                      )
                    } catch {
                      notify('Local storage unavailable.')
                    }
                  }}
                >
                  Save cut
                </button>
                <button disabled={!s} onClick={csv}>
                  Cut CSV
                </button>
              </div>
              {canAddSection && <div role="group" aria-label="Additional cut sections">
                {additional.map((position, index) => {
                  const label = 'Section ' + (index+2)
                  const normal = draft.additionalNormals?.[index]
                  const span = additionalSpan(index)
                  return <div className="row wrap" key={index} role="group" aria-label={label}>
                    <label>
                      {label} (%)
                      <input type="number" min="0.001" max="99.999" step="any"
                        aria-label={label + ' position (%)'}
                        value={Number.isFinite(position) ? Number((100*position).toPrecision(9)) : ''}
                        onChange={event => {
                          const next = event.currentTarget.valueAsNumber / 100
                          clearSectionOffset(index)
                          change({ ...draft, additional: additional.map((value, i) => i === index ? next : value) })
                        }} />
                    </label>
                    {span && <label>n · x (m)
                      <input type="number" step="any" className="section-distance" aria-label={label + ' signed distance (m)'}
                        value={sectionOffsets[index] ?? (Number.isFinite(position) ? Number((span[0] + position * (span[1]-span[0])).toPrecision(9)) : '')}
                        onChange={event => {
                          const value = event.currentTarget.value
                          enterSectionOffsets(current => ({ ...current, [index]: value }))
                        }}
                        onKeyDown={event => {
                          if (event.key === 'Enter') { event.preventDefault(); applySections() }
                        }} />
                    </label>}
                    <label>
                      <input type="checkbox" checked={normal != null}
                        aria-label={label + ' independent normal'}
                        onChange={event => {
                          const axis = draft.normal.reduce((lowest, value, i, vector) =>
                            Math.abs(value) < Math.abs(vector[lowest]) ? i : lowest, 0)
                          editSectionNormal(index, event.currentTarget.checked ? [planes.YZ, planes.XZ, planes.XY][axis] : null)
                        }} /> Independent normal
                    </label>
                    {normal && <div className="section-orientation">
                      <select aria-label={label + ' orientation'} value={Object.keys(planes).find(key => planes[key].join() === normal.join()) ?? ''}
                        onChange={event => editSectionNormal(index, planes[event.currentTarget.value])}>
                        <option value="" disabled>Custom</option>
                        {Object.keys(planes).map(name => <option key={name}>{name}</option>)}
                      </select>
                      {normal.map((value, axis) => <input key={axis} type="number" step="any" className="section-component"
                        aria-label={label + ' normal ' + 'XYZ'[axis]}
                        title={'Normal ' + 'XYZ'[axis]}
                        value={Number.isFinite(value) ? value : ''}
                        onChange={event => {
                          const next = event.currentTarget.valueAsNumber
                          editSectionNormal(index, normal.map((x, i) => i === axis ? next : x))
                        }} />)}
                    </div>}
                    <button type="button" aria-label={'Remove section ' + (index+2)} onClick={() => {
                      const next = additional.filter((_, i) => i !== index)
                      const normals = draft.additionalNormals?.filter((_, i) => i !== index)
                      apply({ ...draft, additional: next.length ? next : undefined,
                        additionalNormals: normals?.some(Boolean) ? normals : undefined })
                    }}>Remove</button>
                  </div>
                })}
                <div className="row wrap">
                  {additional.length > 0 && <button type="button" onClick={applySections}>Apply sections</button>}
                  {additional.length < 2 && <button type="button" onClick={addSection}>Add parallel section</button>}
                </div>
              </div>}
              {sections ? <div className="row wrap" aria-label="Section statistics">
                {sections.map((section, index) => <output key={index}>
                  {index+1} · {manifest?.cut?.additionalNormals && <>n ({section.normal?.map(short).join(', ')}) · </>}
                  {short(section.offset)} m · {short(section.area)} m² · Mean {temperature(section.mean)} {displayUnit(unit)}
                </output>)}
              </div> : s && (
                <output>
                  n · x = {short(s.offset)} m　Area {short(s.area)} m²　Area mean {temperature(s.mean)}{' '}
                  {displayUnit(unit)}　· {cutCells}
                </output>
              )}
            </>
          )}
          {message && <small role="status">{message}</small>}
        </>
      ) : (
        <>
          <div className="row wrap">
            <ChartColumn size={16} />
            <b>Mesh display</b>
            {!measure && <button type="button" onClick={geometry}>
              Geometry
            </button>}
            {lineMesh ? <small>Native two-node beam elements</small> : shellSurface ? <small>Mapped shell quadrilaterals</small> : manifest?.elementFamily === 'hex8' ? <small>Hex8 · use Native mesh quality for cell and face statistics.</small> : <select
              aria-label="Mesh display"
              value={layer.metric || ''}
              onChange={(e) => {
                const metric = (e.target.value || undefined) as Metric | undefined
                if (measure) rememberedBins.current[measure] = layer.qualityBins
                highlightQuality()
                setRange(undefined)
                update({
                  metric,
                  cut: !metric || isQuality(metric) ? layer.cut : undefined,
                  qualityBins: isQuality(metric) ? rememberedBins.current[metric] : undefined,
                })
              }}
            >
              <option value="">Elements</option>
              {Object.entries(metricNames)
                .filter(([key]) => (!planar || key !== 'boundary') && (planar || key !== 'angleSkew') &&
                  (!quadrilateral || key !== 'aspectRatio') && (!manifest?.nativeMesh || key !== 'quality'))
                .map(([id, name]) => (
                  <option key={id} value={id}>
                    {isQuality(id) ? 'Quality · ' + name : name}
                  </option>
                ))}
            </select>}
            {measure && <button type="button" aria-pressed={histogram}
              onClick={() => { highlightQuality(); setRange(undefined); showHistogram(!histogram) }}>Histogram</button>}
            {measure && layer.qualityBins && <button onClick={() => update({ metric: measure, cut: layer.cut })}>Reset range</button>}
            {m && (
              <span>
                {m.nodes.toLocaleString()} nodes · {m.elements.toLocaleString()}{' '}
                {mixedPlanar ? 'mixed elements' : quadrilateral
                  ? (manifest?.elementOrder === 1 ? 'Quad4' : 'Quad9')
                  : planar
                    ? manifest?.elementOrder === 1
                      ? 'Tri3'
                      : 'Tri6'
                    : (manifest?.elementOrder === 1 ? 'Tet4' : 'Tet10')}{' '}
                {!measure && <> · Longest corner edge {short(m.smallest)} – {short(m.largest)} m</>}
                {measure && layer.cut && <> · {population.toLocaleString()} intersected</>}
                {measure && layer.qualityBins && <> · {m.selectedElements.toLocaleString()} isolated</>}
              </span>
            )}
          </div>
          {m && measure && histogram && (
            <section className="qualityInspector" aria-label="Mesh quality">
              <div className="row wrap">
                <label>
                  Vertical axis{' '}
                  <select
                    value={share ? 'share' : 'count'}
                    onChange={(e) => setShare(e.target.value === 'share')}
                  >
                    <option value="count">Element count</option>
                    <option value="share">{layer.cut ? 'Share of section' : 'Share of all elements'}</option>
                  </select>
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={logCounts}
                    onChange={(e) => setLogCounts(e.target.checked)}
                  />
                  Logarithmic scale
                </label>
                {compare.choices.length > 0 && <label>Compare
                  <select aria-label="Compare mesh" value={compare.id} onChange={e => {
                    compare.select(e.target.value)
                    if (e.target.value) setShare(true)
                  }}>
                    <option value="">No reference</option>
                    {compare.choices.map(item => <option key={item.run} value={item.run}>
                      r{item.rev} · {item.run.slice(0, 8)}
                    </option>)}
                  </select>
                </label>}
              </div>
              {pinMesh && manifest?.topology && manifest.meshFrame && manifest.component && layer.run && layer.artifact &&
                <div className="row wrap quality-reference-actions">
                  <button type="button" onClick={() => {
                    pinMesh({
                      run: layer.run!, revision: layer.revision, artifact: layer.artifact!, topology: manifest.topology!,
                      component: manifest.component!, metric: measure, cut: layer.cut, nativeMesh: manifest.nativeMesh,
                    })
                    compare.select('')
                  }}>{meshReference?.run === layer.run ? 'Update rebuild reference' : 'Use as rebuild reference'}</button>
                  {meshReference && <>
                    <small>Rebuild reference · r{meshReference.revision} · {metricNames[meshReference.metric]}</small>
                    <button type="button" onClick={() => pinMesh(undefined)}>Clear reference</button>
                  </>}
                </div>}
              {compare.pending && <p role="status">Reading reference mesh…</p>}
              {compare.error && <p role="alert">{compare.error}</p>}
              {ref && <div className="qualityComparison" aria-label="Mesh comparison">
                <span>Current r{layer.revision} · {population.toLocaleString()}</span>
                <span>Reference r{compare.baseline!.revision} · {otherCount.toLocaleString()}</span>
                <span>{layer.cut ? 'intersected elements' : 'elements'}</span>
                {ref.qualityPercentiles && m.qualityPercentiles && <span>
                  {signed ? 'P5' : 'P95'} · Reference → current · {short(ref.qualityPercentiles[signed ? 1 : 3])} → {short(m.qualityPercentiles[signed ? 1 : 3])}
                </span>}
              </div>}
              <div className="qualityChart">
                <div className="qualityTicks" aria-hidden="true">
                  {[1, 0.75, 0.5, 0.25, 0].map((t) => (
                    <span key={t}>{axisValue(logCounts ? Math.expm1(Math.log1p(top) * t) : top * t)}</span>
                  ))}
                </div>
                <div
                  className={'qualityBins' + (ref ? ' compared' : '')}
                  role="group"
                  aria-label="Quality histogram"
                  onPointerLeave={() => {
                    anchor.current = null
                    setRange(undefined)
                    highlightQuality()
                  }}
                >
                  {m.histogram.map((count, i) => {
                    const [tick, label] = qualityBin(measure, i)
                    const description = `${label} · ${count.toLocaleString()} elements · ${short((100 * count) / population)}%` +
                      (ref ? ` · Reference ${ref.histogram[i].toLocaleString()} · ${short(100*ref.histogram[i]/otherCount)}%` : '')
                    return (
                      <button
                        key={i}
                        title={description}
                        aria-label={description}
                        aria-pressed={
                          !!selection && i >= Math.min(...selection) && i <= Math.max(...selection)
                        }
                        onPointerDown={(event) => {
                          if (event.button !== 0) return
                          skipClick.current = false
                          anchor.current = i
                          setRange([i, i])
                        }}
                        onPointerEnter={() => {
                          setRange([anchor.current ?? i, i])
                          highlightQuality(
                            anchor.current === null
                              ? [i, i]
                              : [Math.min(anchor.current, i), Math.max(anchor.current, i)],
                          )
                        }}
                        onFocus={() => { setRange([i, i]); highlightQuality([i, i]) }}
                        onBlur={() => { setRange(undefined); highlightQuality() }}
                        onPointerUp={() => {
                          const start = anchor.current
                          anchor.current = null
                          setRange(undefined)
                          if (start !== null && start !== i) {
                            skipClick.current = true
                            isolate(start, i)
                          }
                        }}
                        onClick={(event) => {
                          if (event.detail === 0 || !skipClick.current) {
                            isolate(event.shiftKey ? (layer.qualityBins?.[0] ?? i) : i, i)
                          }
                          skipClick.current = false
                        }}
                      >
                        <i
                          style={{
                            background: qualityColors[i],
                            height: `calc(var(--chart-height) * ${barHeight(count, population) / 100})`,
                          }}
                        />
                        {ref && <i className="referenceCount" style={{
                          height: `calc(var(--chart-height) * ${barHeight(ref.histogram[i], otherCount) / 100})`,
                        }} />}
                        <span aria-hidden="true" style={{ borderTopColor: qualityColors[i] }}>
                          {tick}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>
              <div className="qualityReadout">
                <span>{metricNames[measure]} · {signed ? 'Higher' : 'Lower'} is better</span>
                {refSelected !== undefined && selected !== undefined && <span>
                  Reference {refSelected.toLocaleString()} · Δ {short(100*selected/population - 100*refSelected/otherCount)} pp
                </span>}
                <span>{selection && selected !== undefined
                  ? [qualityBin(measure, Math.min(...selection))[1],
                      ...(selection[0] === selection[1] ? [] : [qualityBin(measure, Math.max(...selection))[1]])].join(' … ') +
                    ' · ' + selected.toLocaleString() + ' / ' + population.toLocaleString() + ' (' + short(100*selected/population) + '%)'
                  : m.minimumQuality === null ? 'No valid values' : short(m.minimumQuality) + ' to ' + short(m.maximumQuality!) +
                    ' · ' + population.toLocaleString() + (layer.cut ? ' intersected' : ' elements')}</span>
              </div>
              <small>
                Lower bin limits · {signed && '− Negative · '}× Invalid · ? Missing
                {logCounts && ' · Vertical spacing uses log(1 + axis value)'}
                {measure !== 'quality' && ' · Corner nodes only'}
                {layer.cut && ' · Section only'}
              </small>
              <details className="qualitySection">
                <summary>Quality statistics</summary>
                <p>{qualityDescription(measure, planar, quadrilateral)} Dimensionless.
                  {measure !== 'quality' && ' Check minSICN for inversion and curved elements.'}</p>
                {m.qualityPercentiles && m.meanQuality != null && (
                  <p>
                    Mean {short(m.meanQuality)} · Median {short(m.qualityPercentiles[2])} · P1 / P5 / P95 /
                    P99{' '}
                    {m.qualityPercentiles
                      .filter((_, i) => i !== 2)
                      .map(short)
                      .join(' / ')}
                  </p>
                )}
                <p>
                  {signed ? <>Below 0.1 · {(m.histogram[0] + m.histogram[1]).toLocaleString()} · Negative {m.histogram[0]}</>
                    : <>{measure === 'angleSkew' ? '≥ 0.9' : '≥ 8'} · {(m.histogram[0]+m.histogram[1]).toLocaleString()}</>}
                  {' '}· Zero {m.zeroQuality ?? '—'} · Invalid {m.histogram[11]} · Missing{' '}
                  {m.histogram[12]}
                </p>
                {measure !== 'edgeRatio' && m.edgeRatio && (
                  <dl className="property-facts" title="Longest corner edge divided by the shortest corner edge">
                    <div><dt>Corner edge ratio</dt><dd>{short(m.edgeRatio[0])} – {short(m.edgeRatio[3])}</dd></div>
                    <div><dt>Median / P95</dt><dd>{short(m.edgeRatio[1])} / {short(m.edgeRatio[2])}</dd></div>
                    {!!m.unavailableEdgeRatio && <div><dt>Undefined ratio</dt><dd>{m.unavailableEdgeRatio}</dd></div>}
                  </dl>
                )}
                <small>
                  {layer.cut ? 'Counts and statistics cover intersected elements before isolation.' : 'Counts cover the full mesh.'}
                  {' '}Longest corner edge across the mesh {short(m.smallest)} – {short(m.largest)} m.
                  {layer.cut
                    ? ' Each section facet uses its parent cell’s quality.'
                    : layer.qualityBins
                      ? ' Isolated cells are displayed as corner hulls.'
                      : ' Select a bar or drag across bins to inspect cells.'}
                </small>
              </details>
            </section>
          )}
          {!planar && !shellSurface && !lineMesh && (!layer.metric || measure) && (
            <details className="qualitySection">
              <summary>Section native cells{layer.cut ? " · " + (Object.keys(planes).find(key => planes[key].join() === layer.cut?.normal.join()) || "Plane") + " at " + short(100*layer.cut.position) + "%" : ""}</summary>
              <div className="row wrap">
                <label>
                  Plane{' '}
                  <select
                    aria-label="Mesh section plane"
                    value={Object.keys(planes).find((key) => planes[key].join() === draft.normal.join())}
                    onChange={(event) => change({ ...draft, normal: planes[event.target.value] })}
                  >
                    {Object.keys(planes).map((axis) => (
                      <option key={axis}>{axis}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Position{' '}
                  <input
                    type="range"
                    aria-label="Mesh section position"
                    min="0.01"
                    max="0.99"
                    step="0.01"
                    value={draft.position}
                    onChange={(event) => change({ ...draft, position: event.target.valueAsNumber })}
                  />
                  <output>{Math.round(draft.position * 100)}%</output>
                </label>
                <button
                  onClick={() =>
                    update({
                      metric: layer.metric,
                      qualityBins: layer.cut && layer.cut.normal.join() === draft.normal.join() && layer.cut.position === draft.position
                        ? layer.qualityBins : undefined,
                      cut: { ...draft, outline: false, contours: 0 },
                    })
                  }
                >
                  Apply section
                </button>
                {layer.cut && (
                  <button onClick={() => update({ metric: layer.metric, qualityBins: layer.qualityBins })}>
                    Show full mesh
                  </button>
                )}
                {!!layer.cut && !!m && !measure && <output>{m.selectedElements.toLocaleString()} intersected</output>}
              </div>
            </details>
          )}
        </>
      )}
    </div>
  )
}
