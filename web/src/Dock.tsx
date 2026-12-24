import { useState, useLayoutEffect, useRef, type ReactNode, type PointerEvent } from 'react'
import { X, Maximize, Minimize, PanelsTopLeft, GripVertical } from 'lucide-react'
import { labels, panels, move, group, resize, arrange, type Layout, type Panel } from './layout'

type Props = {
  layout: Layout
  change: (fn: (l: Layout) => void) => void
  content: Record<Panel, ReactNode>
  active: Panel
  activate: (p: Panel) => void
}
function drag(e: PointerEvent, move: (dx: number, dy: number) => void) {
  e.preventDefault()
  const startX = e.clientX,
    startY = e.clientY
  const onmove = (m: globalThis.PointerEvent) => move(m.clientX - startX, m.clientY - startY)
  function end() {
    window.removeEventListener('pointermove', onmove)
    window.removeEventListener('pointerup', end)
    window.removeEventListener('pointercancel', end)
  }
  window.addEventListener('pointermove', onmove)
  window.addEventListener('pointerup', end)
  window.addEventListener('pointercancel', end)
}
export function Dock({ layout: l, change, content, active, activate }: Props) {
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
  const { slots, splits } = arrange(l, { left: 0, top: 0, ...size }, compact ? active : undefined)
  function relocate(p: Panel, dest: Panel | null, edge?: string) {
    change((d) => move(d, p, dest, edge))
    activate(p)
  }
  return (
    <main className="dock" ref={ref}>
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
              drag(e, (dx, dy) => change((d) => resize(d, path, ratio + (x ? dx : dy) / length)))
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
        const setRect = (fields: object) =>
          change((d) =>
            Object.assign(
              d.floats.find((f) => f.panel === p)!,
              fields,
            ),
          )
        const targets = panels.filter((other) => other !== p && group(l.root, other))
        return (
          <section
            key={p}
            data-panel={p}
            aria-label={labels[p]}
            hidden={!slot}
            className={'panel ' + (floating ? 'float' : '')}
            style={{ ...rect, zIndex: floating ? 10 + slots.indexOf(slot!) : 1 }}
            onPointerDownCapture={() => {
              if (floating && slots.at(-1) !== slot)
                change((d) => {
                  const i = d.floats.findIndex((f) => f.panel === p)
                  d.floats.push(...d.floats.splice(i, 1))
                })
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
            <div
              className="panelbar"
              onMouseDown={(e) => {
                if (!(e.target as HTMLElement).closest('select, [draggable=true]')) e.preventDefault()
              }}
            >
              {floating && (
                <button
                  title="Drag floating panel"
                  onPointerDown={(e) =>
                    drag(e, (dx, dy) => setRect({ left: rect!.left + dx, top: rect!.top + dy }))
                  }
                >
                  <GripVertical />
                </button>
              )}
              <div className="tabs">
                {slot?.tabs.map((tab) => (
                  <button
                    draggable={!compact}
                    onDragStart={(e) => {
                      e.dataTransfer.setData('text/plain', tab)
                      setMoving(tab)
                    }}
                    onDragEnd={() => setMoving(null)}
                    className={tab === p ? 'active' : ''}
                    key={tab}
                    onClick={() => activate(tab)}
                    onDoubleClick={() =>
                      change((d) => {
                        d.max = d.max ? undefined : p
                      })
                    }
                  >
                    {labels[tab]}
                  </button>
                ))}
              </div>
              {!compact && (
                <>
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
                    title={l.max ? 'Restore panels' : 'Maximize ' + labels[p]}
                    onClick={() =>
                      change((d) => {
                        d.max = d.max ? undefined : p
                      })
                    }
                  >
                    {l.max ? <Minimize /> : <Maximize />}
                  </button>
                  <button
                    title={'Hide ' + labels[p]}
                    onClick={() =>
                      change((d) => {
                        delete d.max
                        d.hidden.push(p)
                      })
                    }
                  >
                    <X />
                  </button>
                </>
              )}
            </div>
            <div className={'body ' + p}>{content[p]}</div>
            {floating && (
              <div
                className="grip"
                onPointerDown={(e) =>
                  drag(e, (dx, dy) => setRect({ width: rect!.width + dx, height: rect!.height + dy }))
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
