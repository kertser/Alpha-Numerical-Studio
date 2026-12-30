import { useState, useLayoutEffect, useRef, type ReactNode, type PointerEvent } from 'react'
import { X, Maximize, Minimize, PanelsTopLeft, GripVertical, PanelTopClose } from 'lucide-react'
import {
  labels as defaults,
  panels,
  move,
  redock,
  group,
  resize,
  arrange,
  type Layout,
  type Panel,
} from './layout'

type Props = {
  labels?: Record<Panel, string>
  layout: Layout
  change: (fn: (l: Layout) => void, gesture?: symbol | false) => void
  content: Record<Panel, ReactNode>
  active: Panel
  remember: (p: Panel) => void
  activate: (p: Panel) => void
}

const primaryPanes: Panel[] = ['tree', 'view', 'inspect']
function drag(e: PointerEvent, move: (dx: number, dy: number, gesture: symbol) => void) {
  if (e.button !== 0) return
  e.preventDefault()
  const gesture = Symbol()
  const startX = e.clientX,
    startY = e.clientY
  const onmove = (m: globalThis.PointerEvent) => move(m.clientX - startX, m.clientY - startY, gesture)
  function end() {
    window.removeEventListener('blur', end)
    window.removeEventListener('pointermove', onmove)
    window.removeEventListener('pointerup', end)
    window.removeEventListener('pointercancel', end)
  }
  window.addEventListener('blur', end)
  window.addEventListener('pointermove', onmove)
  window.addEventListener('pointerup', end)
  window.addEventListener('pointercancel', end)
}
export function Dock({ labels = defaults, layout: l, change, content, active: last, remember, activate }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const edit = useRef<HTMLElement | null>(null)
  const [size, setSize] = useState({ width: 1280, height: 780 })
  const [moving, setMoving] = useState<Panel | null>(null)
  useLayoutEffect(() => {
    const observer = new ResizeObserver(([e]) =>
      setSize({ width: e.contentRect.width, height: e.contentRect.height }),
    )
    observer.observe(ref.current!)
    return () => observer.disconnect()
  }, [])
  const compact = size.width < 860 || size.height < 420
  // Compact mode follows the visible workspace without editing the layout journal.
  const active = l.max ?? (l.hidden.includes(last) ? panels.find(p => !l.hidden.includes(p)) ?? 'view' : last)
  const { slots, splits } = arrange(l, { left: 0, top: 0, ...size }, compact ? active : undefined)
  function relocate(p: Panel, dest: Panel | null, edge?: string) {
    change((d) => move(d, p, dest, edge))
    activate(p)
  }
  return (
    <main className="dock" ref={ref} data-compact={compact || undefined}>
      {compact && (
        <nav className="panelbar tabs compact-panes" aria-label="Workspace panes">
          {primaryPanes.map((pane) => (
            <button key={pane} aria-current={pane === active ? 'true' : undefined}
              className={pane === active ? 'active' : ''} onClick={() => activate(pane)}>
              {labels[pane]}
            </button>
          ))}
          <select aria-label="Additional workspace panes"
            value={primaryPanes.includes(active) ? '' : active}
            onChange={(event) => activate(event.target.value as Panel)}>
            <option value="" disabled>More panes</option>
            {panels.filter((pane) => !primaryPanes.includes(pane)).map((pane) => (
              <option key={pane} value={pane}>{labels[pane]}</option>
            ))}
          </select>
        </nav>
      )}
      {!slots.length && <button onClick={() => activate('view')}>Restore 3D View</button>}
      {splits.map(({ rect, path, length, axis, ratio }) => {
        const x = axis === 'width'
        return (
          <div
            className={'divider ' + axis}
            role="separator"
            key={path}
            aria-label={'Resize ' + axis}
            aria-valuenow={Math.round(100 * ratio)}
            aria-orientation={x ? 'vertical' : 'horizontal'}
            tabIndex={0}
            style={rect}
            onPointerDown={(e) =>
              drag(e, (dx, dy, g) => change((d) => resize(d, path, ratio + (x ? dx : dy) / length), g))
            }
            onKeyDown={(e) => {
              if (e.key.startsWith('Arrow')) {
                e.preventDefault()
                change((d) =>
                  resize(d, path, ratio + (['ArrowLeft', 'ArrowUp'].includes(e.key) ? -0.03 : 0.03)),
                )
              }
            }}
          />
        )
      })}
      {panels.map((p) => {
        const slot = slots.find((s) => s.active === p)
        const floating = slot?.floating,
          rect = slot?.rect
        const setRect = (fields: Partial<NonNullable<typeof rect>>, gesture?: symbol) =>
          change((d) => {
            const floatingPanel = d.floats.find((f) => f.panel === p)
            if (floatingPanel) Object.assign(floatingPanel, fields)
          }, gesture)
        const targets = panels.filter(
          (other) => other !== p && group(l.root, other) && !l.floats.some((f) => f.panel === other),
        )
        const home = floating && !!group(l.root, p)
        const dockBack = () => change((d) => redock(d, p))
        return (
          <section
            key={p}
            data-panel={p}
            aria-label={labels[p]}
            hidden={!slot}
            className={'panel ' + (floating ? 'float' : '')}
            style={compact ? undefined : { ...rect, zIndex: floating ? 10 + slots.indexOf(slot!) : 1 }}
            onFocusCapture={() => { if (slot && !compact) remember(p) }}
            onPointerDownCapture={() => {
              if (slot && !compact) remember(p)
              if (floating && slots.at(-1) !== slot)
                change((d) => {
                  const i = d.floats.findIndex((f) => f.panel === p)
                  d.floats.push(...d.floats.splice(i, 1))
                }, false)
            }}
            onDragOver={(e) => {
              if (moving && !compact && !floating) e.preventDefault()
            }}
            onDrop={(e) => {
              e.preventDefault()
              if (moving) relocate(moving, p)
              setMoving(null)
            }}
          >
            {!compact && (
              <div
                className="panelbar"
                onPointerDown={(e) => {
                  if (!floating || (e.target as Element).closest('label, .window-action')) return
                  drag(e, (dx, dy, g) => setRect({ left: rect!.left + dx, top: rect!.top + dy }, g))
                }}
                onDoubleClick={(e) => {
                  if (home && !(e.target as Element).closest('label, .window-action')) dockBack()
                }}
                onKeyDown={(e) => {
                  if (!floating || !e.altKey || (e.target as Element).closest('select')) return
                  const dx = Number(e.key === 'ArrowRight') - Number(e.key === 'ArrowLeft')
                  const dy = Number(e.key === 'ArrowDown') - Number(e.key === 'ArrowUp')
                  if (dx || dy) {
                    e.preventDefault()
                    setRect({ left: rect!.left + dx * 16, top: rect!.top + dy * 16 })
                  }
                }}
                onMouseDown={(e) => {
                  if (!(e.target as HTMLElement).closest('select, [draggable=true]')) e.preventDefault()
                }}
              >
                {floating && <GripVertical aria-hidden="true" />}
                <div
                  className="tabs"
                  title={
                    floating
                      ? 'Drag or Alt + arrows to move' + (home ? ' · Double-click to redock' : '')
                      : undefined
                  }
                >
                  {slot?.tabs.map((tab) => (
                    <button
                      draggable={!compact && !floating}
                      aria-current={tab === p ? 'true' : undefined}
                      onDragStart={(e) => {
                        e.dataTransfer.setData('text/plain', tab)
                        setMoving(tab)
                      }}
                      onDragEnd={() => setMoving(null)}
                      className={tab === p ? 'active' : ''}
                      key={tab}
                      onClick={() => !floating && activate(tab)}
                      onDoubleClick={() =>
                        !floating &&
                        change((d) => {
                          d.max = d.max ? undefined : p
                        })
                      }
                    >
                      {labels[tab]}
                    </button>
                  ))}
                </div>
                {home && (
                  <button
                    className="window-action"
                    title={'Return ' + labels[p] + ' to previous dock'}
                    aria-label={'Return ' + labels[p] + ' to previous dock'}
                    onClick={dockBack}
                  >
                    <PanelTopClose />
                  </button>
                )}
                <label className="dock-select" title="Move or split">
                  <PanelsTopLeft />
                  <select
                    aria-label={'Move ' + labels[p]}
                    onPointerDown={() => {
                      const active = document.activeElement
                      edit.current = active instanceof HTMLInputElement ? active : null
                    }}
                    onBlur={() => {
                      edit.current = null
                    }}
                    value=""
                    onChange={(e) => {
                      const [edge, target] = e.target.value.split('/')
                      const input = edit.current
                      if (input)
                        requestAnimationFrame(() => {
                          if (input.checkVisibility()) input.focus({ preventScroll: true })
                        })
                      if (edge === 'float') relocate(p, null)
                      else if (edge === 'home') dockBack()
                      else if (edge === 'position') setRect({ left: 12, top: 12 })
                      else if (edge === 'grow' || edge === 'shrink')
                        setRect({
                          width: rect!.width + (edge === 'grow' ? 50 : -50),
                          height: rect!.height + (edge === 'grow' ? 40 : -40),
                        })
                      else relocate(p, target as Panel, edge)
                    }}
                  >
                    <option disabled value="">
                      Move {labels[p]}
                    </option>
                    {floating ? (
                      <>
                        {home && <option value="home">Return to previous dock</option>}
                        <option value="position">Return to corner</option>
                        <option value="grow">Enlarge</option>
                        <option value="shrink">Shrink</option>
                      </>
                    ) : (
                      targets.length > 0 && <option value="float">Float in window</option>
                    )}
                    {['tab', 'right', 'below'].map((edge, i) => (
                      <optgroup key={edge} label={['Tab with', 'Split right of', 'Split below'][i]}>
                        {targets.map((other) => (
                          <option value={edge + '/' + other} key={other}>
                            {labels[other]}
                          </option>
                        ))}
                      </optgroup>
                    ))}
                  </select>
                </label>
                <button
                  className="window-action"
                  title={l.max ? 'Restore panels' : 'Maximize ' + labels[p]}
                  aria-label={l.max ? 'Restore panels' : 'Maximize ' + labels[p]}
                  onClick={() =>
                    change((d) => {
                      d.max = d.max ? undefined : p
                    })
                  }
                >
                  {l.max ? <Minimize /> : <Maximize />}
                </button>
                <button
                  className="window-action"
                  title={'Hide ' + labels[p]}
                  aria-label={'Hide ' + labels[p]}
                  onClick={() =>
                    change((d) => {
                      delete d.max
                      d.hidden.push(p)
                    })
                  }
                >
                  <X />
                </button>
              </div>
            )}
            <div className={'body ' + p}>{content[p]}</div>
            {floating && (
              <div
                className="grip"
                onPointerDown={(e) =>
                  drag(e, (dx, dy, g) => setRect({ width: rect!.width + dx, height: rect!.height + dy }, g))
                }
              />
            )}
            {moving && p !== moving && !floating && (
              <div className="zones">
                {['tab', 'right', 'below'].map((edge, i) => (
                  <div
                    key={edge}
                    onDrop={(e) => {
                      e.stopPropagation()
                      e.preventDefault()
                      relocate(moving, p, edge)
                      setMoving(null)
                    }}
                  >
                    {['Tab here', 'Split right', 'Split below'][i]}
                  </div>
                ))}
              </div>
            )}
          </section>
        )
      })}
    </main>
  )
}
