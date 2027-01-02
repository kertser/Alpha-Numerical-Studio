import { EngineeringDialog } from './EngineeringForm'
import { useEffect, useRef, useState } from 'react'
import { SymbolCatalogue } from './Catalogues'
import { completion, simple } from './completion'
import { flushSync } from 'react-dom'
import { ArrowDown, ArrowUp, Download, FileUp, Plus, Trash2, X } from 'lucide-react'
import type {
  CadEvaluate,
  CadEvaluation,
  CadQuantity,
  Parameter,
  CadParameter,
} from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'

const reasons: Record<string, string> = {
  'incompatible-geometry': 'Choose another global geometry with the same units and dimension.',
  'independent-feature': 'Transfer is limited to independent primitives and imports.',
  'named-reference': 'This feature has named references. Copy it or review those assignments first.',
  'referenced-feature': 'Edit the consuming operations first or copy the definition.',
  dimension: 'Incompatible units. Check each term and the required dimension.',
  'unsupported-expression': 'Use arithmetic, bracketed units or functions listed under ƒx.',
  incomplete: 'Enter an expression.',
  'reserved-name': 'Choose a different name. This symbol is reserved.',
  parameters: 'Resolve the parameter definition before applying.',
  'duplicate-name': 'Parameter names must be unique.',
  range: 'The value must be finite and within the supported range.',
  'unavailable-input': 'Build or enable the required inputs before this operation.',
  'missing-input': 'Choose all required inputs from the preceding steps.',
  'rebind-required': 'Build the preceding step and confirm this reference again.',
  'build-previous-feature': 'Build the preceding step and reselect its entities.',
  'asset-budget': 'Project asset quota reached. Reuse a stored source or start a new project.',
  'cad-format': 'The content does not match the selected CAD format. Check the file and extension.',
  'unsafe-cad': 'Choose a self-contained CAD file without scripts, markup or external references.',
  'inactive-upload': 'Upload expired. Select the source again.',
  'upload-busy': 'Another session is uploading CAD. Retry after it finishes or expires.',
  'asset-integrity': 'CAD file verification failed. Select the original again.',
  'missing-asset': 'Choose and upload a CAD file before applying.',
  'asset-limit': 'The source exceeds the configured CAD file limit.',
  stale: 'The project changed. Refresh the model and review your edits.',
  'no-domains': 'No closed domains. Check profiles, inputs and enabled features.',
  overlap: 'A tool cannot also be a base object.',
  'invalid-thermal-resistance': 'Enter a nonnegative thermal resistance in m²·K/W.',
  'invalid-electrical-resistance': 'Enter a nonnegative electrical resistance in Ω·m².',
  'invalid-contact-heat-fraction': 'Enter a heat fraction from 0 to 1.',
}
export function feedback(e: unknown) {
  const p = e as { error?: string; details?: Record<string, unknown> }
  const code = typeof e === 'string' ? e : p?.error
  const d = p?.details
  if (code === 'geometry-failed') {
    const reason = String(d?.reason || 'Check dimensions and input objects.')
    const feature = String(d?.feature || '')
    return (feature && !reason.startsWith(feature) ? feature + ' · ' : '') + reason
  }
  if (code === 'cancelled') return 'Build cancelled'
  return code && Object.hasOwn(reasons, code)
    ? [d?.field || d?.feature, reasons[code]].filter(Boolean).join(' · ')
    : explain(e)
}
type Probe = Omit<CadEvaluate, 'version' | 'project' | 'op'>
export function useQuantities(client: Client, query?: Probe) {
  const key = query && JSON.stringify(query)
  const [state, show] = useState<{ key: string; data?: CadEvaluation; error?: string }>()
  useEffect(() => {
    if (!key) return
    let live = true
    const timer = setTimeout(
      () =>
        client
          .query<CadEvaluation>({ op: 'cad-evaluate', ...JSON.parse(key) })
          .then((data) => {
            if (live) show({ key, data })
          })
          .catch((e) => {
            if (live) show({ key, error: feedback(e) })
          }),
      220,
    )
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [key, client])
  return key && state?.key === key ? state : undefined
}
const pretty = (q: CadQuantity) => Number(q.value.toPrecision(10)) + ' ' + q.unit
export type SymbolRow = { name: string; descr?: string } & { unit?: string; si?: number }
type InputProps = {
  id: string
  label: string
  'aria-describedby'?: string
  value: string
  change: (v: string) => void
  symbols: SymbolRow[]
  expected?: string
  quantity?: CadQuantity
  error?: string
  define?: (name: string) => void
}

export function Expression({
  id,
  label,
  'aria-describedby': describedBy,
  value,
  change,
  symbols,
  expected,
  quantity,
  error,
  define,
}: InputProps) {
  const input = useRef<HTMLInputElement>(null)
  const [browse, display] = useState(false)
  const original = useRef(value)
  const [open, toggle] = useState(false),
    [above, flip] = useState(false),
    [cursor, move] = useState(0),
    [index, choose] = useState(0)
  const [whole, replaceAll] = useState(false)
  const [end, mark] = useState(0)
  const token =
    whole || end !== cursor ? '' : value.slice(0, cursor).match(/\b[a-zA-Z][a-zA-Z0-9_]*$/)?.[0] || ''
  const compatible = (s: SymbolRow) => !expected || s.unit === expected
  const query = token.toLowerCase()
  const score = (s: SymbolRow) => Number(s.name.toLowerCase().startsWith(query)) * 2 + Number(compatible(s))
  const choices = !open
    ? []
    : symbols
        .filter((s) => s.name && (s.name + ' ' + (s.descr || '')).toLowerCase().includes(query))
        .sort((a, b) => score(b) - score(a))
  const canDefine =
    !!define && /^[A-Za-z][A-Za-z0-9_]{0,31}$/.test(token) && !symbols.some((x) => x.name === token)
  function replace(name: string) {
    const { value: result, caret: pos } = completion(value, cursor, end, name, whole)
    flushSync(() => {
      change(result)
      toggle(false)
    })
    input.current?.setSelectionRange(pos, pos)
  }
  const count = choices.length + Number(canDefine)
  function select(i: number) {
    if (choices[i]) replace(choices[i].name)
    else if (canDefine) {
      toggle(false)
      define!(token)
    }
  }
  function suggest(show = true, full = false) {
    if (show && input.current) {
      const el = input.current,
        rect = el.getBoundingClientRect()
      const container = el.closest('.paramGrid,.body')?.getBoundingClientRect()
      flip((container?.bottom ?? innerHeight) - rect.bottom < 190 && rect.top - (container?.top ?? 0) > 190)
    }
    replaceAll(full)
    mark(input.current?.selectionEnd || 0)
    move(input.current?.selectionStart || 0)
    choose(0)
    toggle(show)
  }
  return (
    <div className="formula">
      <input
        autoComplete="off"
        spellCheck={false}
        aria-label={label}
        aria-describedby={describedBy}
        id={id}
        ref={input}
        value={value}
        aria-invalid={!!error}
        role="combobox"
        aria-expanded={open && !!count}
        aria-controls={id + '-list'}
        aria-activedescendant={open ? id + '-option-' + index : undefined}
        onFocus={() => {
          original.current = value
        }}
        onBlur={() => toggle(false)}
        onClick={() => suggest(false)}
        onChange={(e) => {
          change(e.target.value)
          const prefix = e.target.value.slice(0, e.target.selectionStart || 0)
          const word = prefix.match(/\b[a-zA-Z][a-zA-Z0-9_]*$/)?.[0]
          // An already complete symbol needs no automatic popup over the next control.
          // Ctrl+Space still offers explicit replacement and longer alternatives.
          suggest(/[a-zA-Z_]$/.test(prefix) && !symbols.some((s) => s.name === word))
        }}
        onKeyDown={(e) => {
          if (e.ctrlKey && e.code === 'Space') {
            e.preventDefault()
            suggest()
            return
          }
          if (!open || !count) {
            if (id.startsWith('cad-') && (e.key === 'Escape' || e.key === 'Enter')) {
              e.preventDefault()
              e.stopPropagation()
              if (e.key === 'Escape') change(original.current)
              e.currentTarget.blur()
            }
            return
          }
          if (e.key === 'Escape') {
            e.preventDefault()
            e.stopPropagation()
            toggle(false)
          }
          if (e.key === 'Enter') {
            e.preventDefault()
            e.stopPropagation()
            select(index)
          }
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault()
            e.stopPropagation()
            const i = (index + (e.key === 'ArrowDown' ? 1 : -1) + count) % count
            choose(i)
            document.getElementById(id + '-option-' + i)?.scrollIntoView({ block: 'nearest' })
          }
          if (['ArrowLeft', 'ArrowRight', 'End', 'Home'].includes(e.key)) toggle(false)
        }}
      />
      <button
        type="button"
        className="fx"
        tabIndex={-1}
        title={
          simple.test(value)
            ? 'Replace value · Ctrl Space edits at cursor'
            : 'Insert at cursor · Ctrl Space'
        }
        aria-label={'Insert symbol for ' + label}
        onMouseDown={(e) => e.preventDefault()}
        onClick={() => {
          input.current?.focus()
          suggest(false, simple.test(value))
          display(true)
        }}
      >
        ƒx
      </button>
      {browse && (
        <SymbolCatalogue
          symbols={symbols}
          expected={expected}
          cancel={() => {
            display(false)
            input.current?.focus()
          }}
          choose={(name) => {
            display(false)
            replace(name)
            input.current?.focus()
          }}
        />
      )}
      {open && !!count && (
        <div
          className={'symbols' + (above ? ' above' : '')}
          role="listbox"
          id={id + '-list'}
          onMouseDown={(e) => e.preventDefault()}
        >
          {Array.from({ length: count }, (_, i) => {
            const item = choices[i]
            return (
              <div
                key={i}
                id={id + '-option-' + i}
                role="option"
                aria-selected={i === index}
                onClick={() => select(i)}
              >
                <b>{item?.name || 'Define ' + token + '…'}</b>
                <span>
                  {item && 'si' in item && item.si !== undefined
                    ? Number(item.si.toPrecision(7)) + ' '
                    : ''}
                  {item?.unit}
                </span>
                {item?.descr && <small>{item.descr}</small>}
              </div>
            )
          })}
        </div>
      )}
      {(error ||
        (quantity &&
          !(
            /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()) &&
            Number(value) === quantity.value
          ))) && (
        <small className={error ? 'invalid' : 'computed'}>
          {error ? feedback(error) : pretty(quantity!)}
        </small>
      )}
    </div>
  )
}

const blank = (): Parameter => ({ name: '', expr: '', descr: '' })
const columns = ['name', 'expr', 'descr'] as const
export function Parameters({
  client,
  node,
  base,
  saved,
  rows,
  set,
  busy,
  close,
  apply,
  problem,
  vocabulary,
}: {
  client: Client
  node: string
  base: number
  saved: CadParameter[]
  rows: Parameter[]
  set: (v: Parameter[]) => void
  busy: boolean
  close: () => void
  apply: (entered: Parameter[]) => void
  vocabulary: SymbolRow[]
  problem: string
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [text, write] = useState<string>(),
    [message, warn] = useState('')
  useEffect(() => {
    const d = dialog.current!
    d.showModal()
    return () => d.close()
  }, [])
  const [query, search] = useState('')
  const [selected, check] = useState<number[]>([])
  const clean = (rs: Parameter[]) => rs.filter((r) => r.name || r.expr || r.descr)
  const entered = clean(rows)
  const invalid = rows.findIndex(
    (r) =>
      !!(r.name || r.expr || r.descr) &&
      (!/^([A-Za-z][A-Za-z0-9_]{0,31})$/.test(r.name) ||
        r.expr.length > 160 ||
        !r.expr.trim() ||
        (r.descr?.length || 0) > 256),
  )
  const duplicates = rows.some((r, i) => r.name && rows.some((x, j) => j !== i && x.name === r.name))
  const local =
    invalid >= 0
      ? 'Row ' + (invalid + 1) + ' · Enter a name and expression. Start names with a letter.'
      : duplicates
        ? 'Each name must be unique.'
        : ''
  const result = useQuantities(client, local ? undefined : { base, node, rows: entered })
  const data = result?.data
  const symbols = rows.map((r) => ({
    ...r,
    unit: data?.quantities[r.name]?.unit,
    si: data?.quantities[r.name]?.value,
  }))
  function update(next: Parameter[]) {
    if (next.length !== rows.length) check([])
    if (next.length > 64) {
      warn('The current limit is 64 parameters.')
      return
    }
    warn('')
    set(next)
  }
  // Focus as part of the initiating key event. A deferred focus can steal the next keystroke.
  function focusCell(col: string, index: number, append = false) {
    if (append)
      flushSync(() => {
        search('')
        if (index === rows.length) update([...rows, blank()])
      })
    dialog.current?.querySelector<HTMLInputElement>('#p-' + col + '-' + index)?.focus()
  }
  function cell(i: number, col: (typeof columns)[number], v: string) {
    update(rows.map((r, j) => (j === i ? { ...r, [col]: v } : r)))
  }
  function swap(i: number, j: number) {
    check(selected.map((n) => (n === i ? j : n === j ? i : n)))
    const next = [...rows]
    ;[next[i], next[j]] = [next[j], next[i]]
    update(next)
  }
  function paste(raw: string, start: number, c: number) {
    if (raw.length > 65536 || raw.split('\n').length > 65) return warn('Paste up to 64 rows.')
    const next = structuredClone(rows)
    for (const [j, line] of raw.replace(/\r/g, '').replace(/\n+$/, '').split('\n').entries()) {
      const parts = line.split('\t')
      if (parts.length + c > 3) {
        warn('Paste up to three columns in name, expression, description order.')
        return
      }
      const row = (next[start + j] ??= blank())
      parts.forEach((s, k) => (row[columns[k + c]] = s.trim()))
    }
    update(next)
  }
  function expert() {
    if (text!.length > 65536 || text!.split('\n').length > 65) return warn('Enter up to 64 rows.')
    const next: Parameter[] = []
    for (const line of text!.split('\n').filter((l) => l.trim())) {
      const match = line.match(/^\s*(\w+)\s*=\s*(.+?)\s*$/)
      if (!match) {
        warn('Use name = expression on each line.')
        return
      }
      const [, name, expr] = match
      next.push({ name, expr, descr: rows.find((r) => r.name === name)?.descr || '' })
    }
    update(next)
    write(undefined)
  }
  function dismiss() {
    const differences =
      JSON.stringify(entered.map((r) => [r.name, r.expr, r.descr || ''])) !==
      JSON.stringify(saved.map((r) => [r.name, r.expr, r.descr || '']))
    if ((text !== undefined || differences) && !window.confirm('Discard unapplied parameter edits?')) return
    close()
  }
  const status = message || local || result?.error || problem
  return (
    <EngineeringDialog
      ref={dialog}
      className="parameterSheet"
      aria-label="Global parameters"
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) dismiss()
      }}
    >
      <header>
        <div>
          <h2>Global parameters</h2>
          <span>Revision {base} · Evaluate in SI · Ctrl Space for symbols</span>
        </div>
        <button aria-label="Close parameter editor" disabled={busy} onClick={dismiss}>
          <X />
        </button>
      </header>
      <fieldset disabled={busy}>
        <div className="row">
          <button
            className="primary"
            onClick={() => {
              const i = rows.findIndex((r) => !r.name && !r.expr && !r.descr)
              focusCell('name', i < 0 ? rows.length : i, true)
            }}
            disabled={rows.length >= 64 || text !== undefined}
          >
            <Plus />
            Add parameter
          </button>
          <input
            type="search"
            aria-label="Filter parameters"
            placeholder="Name, expression or description"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          {selected.length > 0 && text === undefined && (
            <>
              <button
                disabled={rows.length + selected.length > 64}
                onClick={() => {
                  search('')
                  update([
                    ...rows,
                    ...rows
                      .filter((_, i) => selected.includes(i))
                      .map((r) => ({ ...r, name: r.name + '_copy' })),
                  ])
                }}
              >
                Duplicate ({selected.length})
              </button>
              <button onClick={() => update(rows.filter((_, i) => !selected.includes(i)))}>
                Remove selected
              </button>
            </>
          )}
          <button
            aria-pressed={text !== undefined}
            onClick={() =>
              write(text === undefined ? rows.map((r) => r.name + ' = ' + r.expr).join('\n') : undefined)
            }
          >
            Text entry
          </button>
          <span className="spacer" />
          <button
            onClick={() => document.getElementById('import-params')?.click()}
            disabled={text !== undefined}
          >
            <FileUp />
            Import JSON
          </button>
          <input
            hidden
            type="file"
            id="import-params"
            accept=".json"
            onChange={async (e) => {
              const file = e.target.files?.[0]
              e.target.value = ''
              if (!file) return
              try {
                if (file.size > 65536) throw Error()
                const data = JSON.parse(await file.text())
                if (
                  !Array.isArray(data) ||
                  !data.every(
                    (r) =>
                      r &&
                      typeof r.name === 'string' &&
                      typeof r.expr === 'string' &&
                      (r.descr === undefined || typeof r.descr === 'string') &&
                      Object.keys(r).every((k) => ['name', 'expr', 'descr'].includes(k)),
                  )
                )
                  throw Error()
                update(data)
              } catch {
                warn('Expected a JSON array of parameter rows up to 64 KiB.')
              }
            }}
          />
          <button
            disabled={text !== undefined}
            onClick={() =>
              download(
                new Blob([JSON.stringify(rows, null, 2)], { type: 'application/json' }),
                'parameters.json',
              )
            }
          >
            <Download />
            Export draft
          </button>
        </div>
        {text !== undefined ? (
          <>
            <textarea
              rows={9}
              aria-label="Parameters"
              value={text}
              onChange={(e) => write(e.target.value)}
              placeholder="width = 20[mm]"
            />
            <button onClick={expert}>Use in table</button>
          </>
        ) : (
          <div
            className="paramGrid"
            onKeyDown={(e) => {
              if (
                !(e.target instanceof HTMLInputElement) ||
                !e.target.id.startsWith('p-') ||
                !['ArrowDown', 'ArrowUp', 'Enter'].includes(e.key)
              )
                return
              e.preventDefault()
              const [, col, i] = e.target.id.split('-')
              const next = Number(i) + (e.key === 'ArrowUp' || e.shiftKey ? -1 : 1)
              focusCell(e.key === 'Enter' ? 'name' : col, next, e.key === 'Enter')
            }}
            onPaste={(e) => {
              const plain = e.clipboardData.getData('text/plain')
              if (
                !(e.target instanceof HTMLInputElement) ||
                !e.target.id.startsWith('p-') ||
                !/[\t\n]/.test(plain)
              )
                return
              e.preventDefault()
              const [, col, i] = e.target.id.split('-')
              paste(
                plain,
                Number(i),
                columns.findIndex((x) => x === col),
              )
            }}
          >
            <table>
              <thead>
                <tr>
                  {['Name', 'Expression', 'Value', 'Unit', 'Description', ''].map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => {
                  const q = data?.quantities[r.name],
                    err = data?.issues[r.name]
                  return (
                    <tr
                      key={i}
                      hidden={
                        !!query &&
                        ![r.name, r.expr, r.descr].join(' ').toLowerCase().includes(query.toLowerCase())
                      }
                    >
                      <td>
                        <div className="row paramName">
                          <input
                            type="checkbox"
                            aria-label={'Select row ' + (i + 1)}
                            checked={selected.includes(i)}
                            onChange={(e) =>
                              check(e.target.checked ? [...selected, i] : selected.filter((v) => v !== i))
                            }
                          />
                          <input
                            aria-label={'Name ' + (i + 1)}
                            id={'p-name-' + i}
                            value={r.name}
                            aria-invalid={!!r.name && rows.some((x, j) => j !== i && x.name === r.name)}
                            maxLength={32}
                            onChange={(e) => cell(i, 'name', e.target.value)}
                          />
                        </div>
                      </td>
                      <td>
                        <Expression
                          id={'p-expr-' + i}
                          label={'Expression ' + (i + 1)}
                          value={r.expr}
                          change={(v) => cell(i, 'expr', v)}
                          symbols={[...symbols.filter((x) => x.name !== r.name), ...vocabulary]}
                          error={typeof err === 'string' ? err : undefined}
                        />
                      </td>
                      <td title={q ? String(q.value) : ''}>
                        {q && typeof q.value === 'number' ? Number(q.value.toPrecision(9)) : '—'}
                      </td>
                      <td>
                        {q?.unit}
                        {saved
                          .find((x) => x.name === r.name && x.expr === r.expr)
                          ?.symbols.map((k) => (
                            <small key={k}> · {k}</small>
                          ))}
                      </td>
                      <td>
                        <input
                          aria-label={'Description ' + (i + 1)}
                          id={'p-descr-' + i}
                          value={r.descr || ''}
                          maxLength={256}
                          onChange={(e) => cell(i, 'descr', e.target.value)}
                        />
                      </td>
                      <td>
                        {[-1, 1, 0].map((d) => (
                          <button
                            key={d}
                            aria-label={(d < 0 ? 'Move up ' : d ? 'Move down ' : 'Remove row ') + (i + 1)}
                            disabled={i + d < 0 || i + d >= rows.length}
                            onClick={() => (d ? swap(i, i + d) : update(rows.filter((_, j) => j !== i)))}
                          >
                            {d < 0 ? <ArrowUp /> : d ? <ArrowDown /> : <Trash2 />}
                          </button>
                        ))}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
            {!rows.length && <p>Add a row or paste definitions in Text entry.</p>}
          </div>
        )}
        <div className="row sheetActions">
          <span className={status ? 'invalid' : ''} role="status">
            {status || 'Paste tab-separated columns · Enter goes to the next Name'}
          </span>
          <span className="spacer" />
          <button
            onClick={() => {
              write(undefined)
              update(saved.map(({ name, expr, descr }) => ({ name, expr, descr })))
            }}
          >
            Reset
          </button>
          <button
            className="primary"
            disabled={
              !data ||
              !!local ||
              text !== undefined ||
              !!result?.error ||
              !!Object.keys(data?.issues || {}).length
            }
            onClick={() => apply(entered)}
          >
            Apply parameters
          </button>
        </div>
      </fieldset>
    </EngineeringDialog>
  )
}
