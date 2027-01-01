import type { Frame, Manifest, NodeLocation, VolumeCropBounds } from './scene'
import { chartScale, displayUnit } from './fieldCatalogue'
import { transfer } from './colors'

type FigureOptions = {
  title: string
  temperatureUnit?: string
  temperature?: (kelvin: number) => string
  legendPeak?: number
  axes: boolean
  volumeCrop?: VolumeCropBounds | null
  annotation?: NodeLocation
}

function labels(scene: Manifest, frame: Frame, options: FigureOptions) {
  const quantity = scene.source?.quantity
  const number = (value: number) => Number(value.toPrecision(6)).toString()
  const view = scene.mirrored ? 'Axisymmetric mirror' :
    scene.optical ? 'Optical surface' : scene.volumeGrid ? 'Volume rendering' :
    scene.cut ? scene.cut.level == null ? scene.sections ? 'Sections' : 'Cut plane' : scene.cut.additionalLevels ? 'Isosurfaces' : 'Isosurface' : 'Surface'
  const context = [view]
  if (options.annotation && frame.nodeCursor?.[2] === options.annotation.node) {
    const point = options.annotation
    const reading = options.temperature?.(point.value) ?? number(point.value)
    const unit = options.temperatureUnit ?? displayUnit(quantity?.unit ?? '1')
    const title = point.label || (point.end === 'minimum' ? 'Minimum' : 'Maximum')
    context.push(`${title} · Node ${point.node} · ${reading} ${unit}`)
  }
  if (scene.volumeGrid) {
    if (scene.fluidDomain !== undefined) context.push('Fluid domain ' + scene.fluidDomain)
    context.push(scene.volumeGrid.dimensions.join(' × ') + ' samples')
    if (options.volumeCrop) {
      const crop = options.volumeCrop
      const bounds = ['X', 'Y', 'Z'].map((axis, index) =>
        axis + ' [' + number(crop[2*index]) + ', ' + number(crop[2*index + 1]) + ']')
      context.push('Crop in m ' + bounds.join(', '))
    }
  }
  if (scene.sections) {
    scene.sections.forEach((section, index) => context.push(
      'Section ' + (index + 1) + ' · Unit normal (' + section.normal?.map(number).join(', ') + '), offset ' + number(section.offset) + ' m',
    ))
  } else if (scene.section && scene.cut?.level == null && scene.cut) {
    const length = Math.hypot(...scene.cut.normal)
    const orientation = scene.cut.normal.map(value => number(value / length)).join(', ')
    context.push('Unit normal (' + orientation + '), offset ' + number(scene.section.offset) + ' m')
  }
  if (scene.cut?.level != null && quantity) {
    const levels = [scene.cut.level, ...(scene.cut.additionalLevels ?? [])]
    context.push((levels.length > 1 ? 'Levels ' : 'Level ') + levels.map(number).join(', ') + ' ' + quantity.unit)
  }
  if (frame.contourLevels?.length && quantity) {
    context.push('Contours ' + frame.contourLevels.map(String).join(', ') + ' ' + displayUnit(quantity.unit))
  }
  if (scene.source?.temporal_interval_s) {
    context.push('Time window ' + scene.source.temporal_interval_s.map(number).join('–') + ' s')
  } else if (quantity && 'time_s' in quantity) context.push('Time ' + number(quantity.time_s) + ' s')
  if (quantity && 'frequency_Hz' in quantity && quantity.frequency_Hz !== undefined)
    context.push(number(quantity.frequency_Hz) + ' Hz')
  if (quantity && 'mode' in quantity) context.push('Mode ' + quantity.mode + ' · Arbitrary amplitude')
  if (quantity && 'load_factor' in quantity && quantity.load_factor !== undefined)
    context.push('Load factor ' + number(quantity.load_factor))
  if (scene.deformation && scene.deformationFactor !== undefined)
    context.push('Deformation × ' + number(scene.deformationFactor), 'Phase ' + number(scene.deformation.phase_deg) + '°')
  if (frame.flow) context.push(frame.flow.count + (scene.fluxHash
    ? ' in-plane field lines'
    : frame.flow.mode === 'arrows' ? ' arrows' : scene.cut ? ' in-plane streamlines' : ' streamlines'))
  const address = ['Model revision ' + scene.revision]
  if (scene.run) address.push('Run ' + scene.run)
  if (scene.source?.field_hash) address.push('Field SHA-256 ' + scene.source.field_hash)
  return { title: options.title, context: context.join(' · '), address: address.join(' · ') }
}

function wrap(ctx: CanvasRenderingContext2D, input: string, width: number) {
  const lines: string[] = []
  let line = ''
  for (const word of input.split(' ')) {
    const next = line ? line + ' ' + word : word
    if (line && ctx.measureText(next).width > width) {
      lines.push(line)
      line = word
    } else line = next
  }
  if (line) lines.push(line)
  return lines
}

export async function exportPlotFigure(image: Blob, scene: Manifest, frame: Frame, options: FigureOptions) {
  const bitmap = await createImageBitmap(image)
  try {
    const canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d')
    if (!ctx) throw Error('Could not compose the result figure.')
    const width = Math.max(720, bitmap.width)
    const scale = Math.min(2, Math.max(1, width / 1120))
    const padding = 24 * scale
    const titleFont = '600 ' + 21 * scale + 'px system-ui, sans-serif'
    const infoFont = 13 * scale + 'px system-ui, sans-serif'
    const caption = labels(scene, frame, options)
    ctx.font = titleFont
    const heading = wrap(ctx, caption.title, width - 2*padding)
    ctx.font = infoFont
    const context = wrap(ctx, caption.context, width - 2*padding)
    const address = wrap(ctx, caption.address, width - 2*padding)
    const viewportTop = Math.ceil(heading.length * 27*scale + context.length * 20*scale + 2*padding)
    const bottom = viewportTop + bitmap.height
    const legendHeight = frame.scalar ? 66*scale : 0
    canvas.width = width
    canvas.height = Math.ceil(bottom + legendHeight + address.length*20*scale + 2*padding)
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, width, canvas.height)
    ctx.fillStyle = '#172d41'
    ctx.font = titleFont
    heading.forEach((line, i) => ctx.fillText(line, padding, padding + (i+1)*27*scale))
    ctx.font = infoFont
    ctx.fillStyle = '#425568'
    context.forEach((line, i) => ctx.fillText(line, padding, viewportTop - padding - (context.length-1-i)*20*scale))
    ctx.fillStyle = '#eaf0f5'
    ctx.fillRect(0, viewportTop, width, bitmap.height)
    ctx.drawImage(bitmap, (width - bitmap.width)/2, viewportTop)
    if (options.annotation && frame.nodeCursor?.[2] === options.annotation.node) {
      const [u, v] = frame.nodeCursor
      if (u >= 0 && u <= 1 && v >= 0 && v <= 1) {
        const x = (width - bitmap.width)/2 + u*bitmap.width
        const y = viewportTop + v*bitmap.height
        ctx.beginPath()
        ctx.arc(x, y, 5.5*scale, 0, Math.PI*2)
        ctx.strokeStyle = '#fff'
        ctx.lineWidth = 4*scale
        ctx.stroke()
        ctx.strokeStyle = '#172d41'
        ctx.lineWidth = 2*scale
        ctx.stroke()
      }
    }
    if (options.axes) {
      const length = Math.max(...frame.axis.map(axis => Math.hypot(...axis)))
      if (length > 0 && Number.isFinite(length)) {
        const origin = [48*scale, bottom - 46*scale]
        ctx.lineWidth = 1.7*scale
        frame.axis.forEach(([x,y], i) => {
          // The renderer projects into window coordinates with Y upwards.
          const endpoint = [origin[0]+29*scale*x/length, origin[1]-29*scale*y/length]
          ctx.strokeStyle = ctx.fillStyle = ['#b52d3f','#277649','#2c519e'][i]
          ctx.beginPath()
          ctx.moveTo(origin[0], origin[1])
          ctx.lineTo(endpoint[0], endpoint[1])
          ctx.stroke()
          ctx.fillText('XYZ'[i], endpoint[0]+3*scale, endpoint[1]-2*scale)
        })
      }
    }
    if (frame.scalar) {
      const { minimum, maximum, center, palette, dataMin, dataMax } = frame.scalar
      const source = scene.source
      const unit = source?.quantity.unit ?? 'W/m²'
      const peak = options.legendPeak ?? Math.max(Math.abs(minimum), Math.abs(maximum))
      const [legendUnit, factor] = options.temperatureUnit
        ? [options.temperatureUnit, 1] : chartScale(unit, peak, source?.evaluation?.field)
      const format = options.temperature ?? ((value: number) => Number((value * factor).toPrecision(6)).toString())
      const bar = ctx.createLinearGradient(padding, 0, width-padding, 0)
      for (const stop of transfer(palette, center, minimum, maximum).stops) bar.addColorStop(stop.t, stop.color)
      ctx.fillStyle = bar
      ctx.fillRect(padding, bottom + 28*scale, width-2*padding, 10*scale)
      ctx.fillStyle = '#24394c'
      const clipped = minimum > dataMin || maximum < dataMax
      ctx.fillText((clipped ? 'Clipped display range' : 'Display range') + ' · ' + legendUnit, padding, bottom+19*scale)
      if (minimum === maximum) {
        ctx.fillText(format(minimum), padding, bottom+56*scale)
      } else {
        for (let i=0; i<=4; i++) {
          const tick = format(minimum + (maximum-minimum)*i/4)
          const x = padding + (width-2*padding)*i/4
          ctx.textAlign = i === 0 ? 'left' : i === 4 ? 'right' : 'center'
          ctx.fillText(tick, x, bottom+56*scale)
        }
      }
      ctx.textAlign = 'left'
    }
    ctx.fillStyle = '#425568'
    address.forEach((line, i) => ctx.fillText(line, padding, bottom + legendHeight + padding + i*20*scale))
    return await new Promise<Blob>((resolve, reject) => canvas.toBlob(
      blob => blob ? resolve(blob) : reject(Error('Could not encode the result figure.')), 'image/png'))
  } finally {
    bitmap.close()
  }
}
