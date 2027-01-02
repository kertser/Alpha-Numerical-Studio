import { EngineeringDialog } from './EngineeringForm'
import { CommandGroup, Workbench } from './Workbench'
import { symbol, projectCommands, identityAction, CommandMenu, type Action, type Popup } from './CadCommands'
import { DisplayControls, DisplayContext } from './Display'
import { settings, presentation } from './numbers'
import { useMemo, useState, useEffect, useRef, useCallback } from 'react'
import {
  History as HistoryIcon,
  PanelsTopLeft,
  ChevronDown,
  Save,
  Undo2,
  Play,
  Square,
  Hexagon,
  BookOpen,
  SlidersHorizontal,
  Target,
  RotateCcw,
  Box,
  RefreshCcw,
  X,
  Activity,
  FolderOpen,
} from 'lucide-react'
import {
  type Client,
  type Snapshot,
  type Descriptor,
  type Preview,
  type Preflight,
  type Run,
  type Row,
  type Evidence,
  type Changes,
  type TreeNode,
  download,
  explain,
} from './api'
import type { Camera, Manifest, Geometry, Layer, Style } from './scene'
import { combine, sameBuild, type Intent, type BoundarySet } from './selection'
import { Viewport, initialStyle } from './Viewport'
import { Tree, Inspector, History, type Draft, type Review } from './Model'
import { Studies, Results, live } from './Study'
import { Dock } from './Dock'
import {
  type Journal,
  editLayout,
  travel,
  type Book,
  type Layout,
  type Panel,
  initial,
  restore,
  validName,
  panels,
  labels,
  show,
} from './layout'

type Saved = {
  node: string
  drafts: Draft[]
  expand: string[]
  selection?: BoundarySet
  camera?: Camera
  style: Style
  run?: string
  panel: Panel
}
type Choice = { name: string; action: () => void; reason?: string; kbd?: string }
export function Studio({ client, snap: initialSnap }: { client: Client; snap: Snapshot }) {
  const [saved] = useState<Saved | null>(() => (client.prefs.view ? JSON.parse(client.prefs.view) : null))
  const [proposals, setProposals] = useState(initialSnap.proposals)
  const [snap, setSnap] = useState(initialSnap),
    [latest, setLatest] = useState(initialSnap.revision),
    [remote, setRemote] = useState(initialSnap.runs)
  const project = client.project,
    base = snap.revision,
    nodes = snap.nodes,
    find = (kind: string) => nodes.find((n) => n.kind === kind)!
  const [journal, update] = useState<Journal>(() => ({
    book: restore(client.prefs.layout),
    past: [],
    future: [],
  }))
  const { book, past, future } = journal
  const setBook = (next: Book) => update((prev) => editLayout(prev, next))
  const undoLayout = () => update((prev) => travel(prev))
  const redoLayout = () => update((prev) => travel(prev, true))
  const [display, setDisplay] = useState(() => settings(book.display))
  const format = useMemo(() => presentation(display, client.prefs.temperatures), [display, client])
  const layout = book.layouts[book.current]
  const [panel, setPanel] = useState<Panel>(saved?.panel || 'view'),
    [modal, open] = useState<'' | 'commands' | 'workspace' | 'run'>(''),
    [search, setSearch] = useState(''),
    [name, setName] = useState('')
  const [where, go] = useState({ trail: [saved?.node || find('params').node], i: 0 })
  const current = where.trail[where.i],
    node = nodes.find((n) => n.node === current)
  const [expand, setExpand] = useState(
    saved?.expand ||
      nodes
        .filter((n) => ['root', 'global', 'component', 'physics.ec', 'physics.ht'].includes(n.kind))
        .map((n) => n.node),
  )
  const [desc, describe] = useState<Descriptor>(),
    [geo, setGeo] = useState<Geometry>(),
    [pre, setPre] = useState<Preflight>(),
    [nonce, recheck] = useState(0)
  const [drafts, setDrafts] = useState<Draft[]>(saved?.drafts || []),
    [review, setReview] = useState<Review>(),
    previewSeq = useRef(0)
  const [selection, select] = useState(saved?.selection),
    camera = useRef(saved?.camera),
    scheduleSave = useRef(() => {}),
    [style, setStyle] = useState<Style>(saved?.style || initialStyle)
  const [runLayer, setRunLayer] = useState<Layer>(),
    [records, addRecords] = useState<Evidence[]>([]),
    [detail, setDetail] = useState<Run>(),
    [active, monitor] = useState<Run>()
  const [busy, setBusy] = useState(''),
    busyRef = useRef(false),
    [offline, setOffline] = useState(''),
    [messages, setMessages] = useState<string[]>([]),
    [notice, setNotice] = useState('')
  const dialog = useRef<HTMLDialogElement>(null),
    viewSeq = useRef(0)
  const notify = useCallback((s: string) => {
    setMessages((a) => [s, ...a].slice(0, 60))
    setNotice(s)
  }, [])
  const snapForJobs = { ...snap, runs: remote },
    running = remote.find(live)
  const conflict = latest > base
  const lock = busy || offline || (conflict ? 'New revision available. Refresh to continue.' : '')
  const reason =
    lock ||
    (running
      ? 'A job is already reserved'
      : snap.diagnostics.length
        ? 'Resolve input diagnostics'
        : !pre?.available
          ? 'Waiting for available solver'
          : drafts.length
            ? 'Commit or discard drafts before running'
            : '')
  const layer = runLayer || { project, revision: base, run: null, artifact: null, source: null }
  const record = records.find((r) => r.source.run === layer.run)
  const selected =
    selection && geo && selection.revision === layer.revision && sameBuild(selection, geo)
      ? selection.ids
      : []
  const actionError = (e: unknown) => {
    notify(explain(e))
    if (e instanceof TypeError) setOffline('Disconnected · check launcher')
  }
  function change(fn: (l: Layout) => void, gesture?: symbol | false) {
    update((prev) => {
      const d = structuredClone(prev.book)
      fn(d.layouts[d.current])
      return editLayout(prev, d, gesture)
    })
  }
  function activate(p: Panel) {
    setPanel(p)
    if (layout.max === p) return
    change((l) => show(l, p), layout.hidden.includes(p) || layout.max ? undefined : false)
  }
  function invalidatePreview() {
    previewSeq.current++
    setReview(undefined)
  }
  function goTo(id: string, fromView = false) {
    if (!fromView) viewSeq.current++
    invalidatePreview()
    go((prev) =>
      prev.trail[prev.i] === id ? prev : { trail: [...prev.trail.slice(0, prev.i + 1), id], i: prev.i + 1 },
    )
  }
  function pick(ids: number[]) {
    viewSeq.current++
    invalidatePreview()
    if (!geo || geo.revision !== base) return
    if (layer.revision !== base) cad()
    select({
      ids,
      project,
      component: geo.component,
      build: geo.build,
      revision: base,
      topology: geo.topology,
    })
  }
  function choose(n: TreeNode) {
    viewSeq.current++
    goTo(n.node)
    activate('inspect')
    if (n.kind === 'results') activate('data')
    if (n.kind === 'study' || n.kind === 'mesh') activate('jobs')
    if ((n.kind === 'ec.pot' && n.enabled) || n.kind === 'ec.ground') {
      const id = ++viewSeq.current
      client
        .query<Descriptor>({ op: 'describe', base, node: n.node })
        .then((d) => {
          if (viewSeq.current === id) pick(d.selection?.entities || [])
        })
        .catch(actionError)
    } else if (n.kind.startsWith('geom.') && manifest.current?.revision === base) {
      pick(
        Object.entries(manifest.current.owners)
          .filter(([, v]) => v === n.node)
          .map(([k]) => Number(k)),
      )
    }
  }
  const manifest = useRef<Manifest | null>(null)
  function picked(m: Manifest, ids: number[], intent: Intent, reveal = false) {
    if (
      !geo ||
      geo.revision !== base ||
      !sameBuild(geo, m) ||
      m.run !== layer.run ||
      !ids.every((i) => Object.hasOwn(m.signatures, i))
    )
      return
    invalidatePreview()
    const { component, build, topology } = m
    select((prev) => ({
      project,
      revision: base,
      component,
      build,
      topology,
      ids: combine(prev && sameBuild(prev, m) ? prev.ids : [], ids, intent),
    }))
    if (reveal && ids.length === 1 && intent === 'replace') {
      const owner = m.owners[ids[0]]
      if (owner) {
        goTo(owner, true)
        activate('inspect')
      }
    }
  }
  function edit(field: string, value?: string, unit = '') {
    viewSeq.current++
    invalidatePreview()
    setDrafts((ds) => [
      ...ds.filter((d) => d.node !== current || d.field !== field),
      ...(value === undefined ? [] : [{ node: current, field, expression: value, unit, base }]),
    ])
  }
  async function preview(changes: Changes) {
    if (lock) return
    const seq = ++previewSeq.current
    setReview({ base, node: current, error: 'Checking candidate…' })
    try {
      const diff = await client.query<Preview>({ op: 'preview', changes, base })
      if (seq === previewSeq.current) setReview({ base, node: current, diff })
    } catch (e) {
      if (seq === previewSeq.current) {
        setReview({ base, node: current, error: explain(e) })
        notify(explain(e))
      }
    }
  }
  const pollSeq = useRef(0)
  async function sync(adopt = false) {
    const seq = ++pollSeq.current
    try {
      const next = await client.query<Snapshot>({ op: 'snapshot' })
      if (seq !== pollSeq.current && !adopt) return
      setLatest(next.revision)
      setProposals(next.proposals)
      setRemote(next.runs)
      setOffline('')
      if (adopt) {
        ++pollSeq.current
        setSnap(next)
        invalidatePreview()
        viewSeq.current++
      }
      const r = next.runs.find(live)
      if (!r) monitor(undefined)
      else {
        const job = await client.query<Run>({ op: 'run', run: r.run })
        if (seq === pollSeq.current) monitor(job)
      }
    } catch (e) {
      if (seq === pollSeq.current) setOffline(explain(e) + ' · Connection lost. Reload to pair again.')
    }
  }
  useEffect(() => {
    let closed = false,
      timer = 0
    async function poll() {
      await sync()
      if (!closed) timer = window.setTimeout(poll, running ? 1100 : 3600)
    }
    poll()
    return () => {
      closed = true
      clearTimeout(timer)
    }
  }, [running?.run])
  async function work(title: string, task: () => Promise<void>) {
    if (busyRef.current) return
    busyRef.current = true
    setBusy(title)
    try {
      await task()
    } catch (e) {
      actionError(e)
      await sync()
    } finally {
      busyRef.current = false
      setBusy('')
    }
  }
  function commit() {
    const diff = review?.diff
    if (!diff || review?.base !== base || lock) return
    work('Saving revision…', async () => {
      await client.query({
        op: 'commit',
        key: crypto.randomUUID(),
        base,
        plan: diff.plan,
        changes: diff.changes,
      })
      setDrafts((ds) =>
        ds.filter(
          (d) =>
            !diff.changes.some(
              (c) =>
                c.op === 'set' &&
                c.field === d.field &&
                c.node === d.node &&
                d.expression === c.expression &&
                (c.display_unit || '') === d.unit,
            ),
        ),
      )
      await sync(true)
    })
  }
  function decide(op: 'adopt' | 'reject', proposal: Snapshot['proposals'][number]) {
    if (lock || base !== proposal.base) return
    work('Recording decision…', async () => {
      await client.query({
        op,
        proposal: proposal.id,
        plan: proposal.diff.plan,
        base,
        key: crypto.randomUUID(),
      })
      await sync(true)
    })
  }
  function undo() {
    if (base > 1 && !lock)
      work('Restoring revision…', async () => {
        await client.query({ op: 'undo', base, key: crypto.randomUUID() })
        await sync(true)
      })
  }
  function save() {
    if (!lock)
      work('Saving model copy…', async () =>
        download(await client.export(base), 'busbar-r' + base + '.esm'),
      )
  }
  function launch(op: Exclude<Row['op'], 'dose'>) {
    if (reason) return
    activate('jobs')
    work('Reserving ' + op + '…', async () => {
      await client.query({ op, base, key: crypto.randomUUID(), study: find('study').node })
      await sync()
    })
  }
  function stop() {
    if (!running || offline || active?.stop_requested) return
    work('Requesting stop…', async () => {
      await client.query({ op: 'stop', run: running.run, key: crypto.randomUUID() })
      await sync()
    })
  }
  function cad() {
    viewSeq.current++
    setRunLayer(undefined)
    setStyle((s) => ({ ...s, mode: 'Surface', visible: true }))
  }
  async function loadRun(row: Row, restore = false) {
    const seq = ++viewSeq.current
    if (!restore) {
      activate('view')
      if (row.op === 'solve') activate('data')
    }
    try {
      const job = await client.query<Run>({ op: 'run', run: row.run })
      if (seq !== viewSeq.current || !job.result) return
      const r = job.result,
        e = 'source' in r ? r : undefined
      if (e) addRecords((prev) => [...prev.filter((x) => x.source.run !== row.run), e])
      setRunLayer({
        project,
        revision: row.rev,
        run: row.run,
        artifact: 'source' in r ? r.source.artifact : r.artifact,
        source: e?.source || null,
      })
      if (!restore) setStyle((s) => ({ ...s, visible: true, mode: e ? 'Temperature' : 'Mesh' }))
    } catch (e) {
      actionError(e)
    }
  }
  useEffect(() => {
    const row = snap.runs.find((r) => r.run === saved?.run)
    if (row) loadRun(row, true)
  }, [])
  const detailSeq = useRef(0)
  function check(r: Row) {
    const seq = ++detailSeq.current
    open('run')
    setDetail(undefined)
    client
      .query<Run>({ op: 'run', run: r.run })
      .then((job) => {
        if (seq === detailSeq.current) setDetail(job)
      })
      .catch(actionError)
  }
  const [help, setHelp] = useState('Select a node and press F1 for the local reference.'),
    helpSeq = useRef(0)
  function reference() {
    const seq = ++helpSeq.current
    activate('help')
    setHelp('Loading…')
    client
      .query<{ text: string; page: string }>({ op: 'help', node: current, base })
      .then((r) => {
        if (seq === helpSeq.current) setHelp(r.page + '\n' + r.text)
      })
      .catch((e) => {
        if (seq === helpSeq.current) setHelp(explain(e))
      })
  }
  useEffect(() => {
    let live = true
    if (node)
      client
        .query<Descriptor>({ op: 'describe', node: current, base })
        .then((d) => {
          if (live) describe(d)
        })
        .catch((e) => {
          if (live) actionError(e)
        })
    return () => {
      live = false
    }
  }, [current, base, nonce])
  useEffect(() => {
    let live = true
    setPre(undefined)
    setGeo(undefined)
    client
      .query<Geometry>({ op: 'geometry', base })
      .then((g) => {
        if (live) setGeo(g)
      })
      .catch((e) => {
        if (live) actionError(e)
      })
    client
      .query<Preflight>({ op: 'preflight', base })
      .then((v) => {
        if (live) setPre(v)
      })
      .catch((e) => {
        if (live) actionError(e)
      })
    return () => {
      live = false
    }
  }, [base, nonce])
  const data: Saved = {
    node: current,
    drafts,
    expand,
    selection,
    style,
    run: layer.run || undefined,
    panel,
  }
  const serialized = JSON.stringify({ ...book, display })
  const lastBook = useRef(serialized),
    savedText = JSON.stringify(data)
  useEffect(() => {
    let timer = 0
    const flush = () => {
      clearTimeout(timer)
      const changed = lastBook.current !== serialized
      client
        .save(JSON.stringify({ ...data, camera: camera.current }), changed ? serialized : undefined)
        .then(() => {
          if (changed) lastBook.current = serialized
        })
        .catch((e) => {
          if (e.error !== 'stale-view') notify('State save failed · ' + explain(e))
        })
    }
    // Camera frames stay local to the viewport. Persist the most recent pose
    // with the same draft and layout sequence, including on pagehide.
    scheduleSave.current = () => {
      clearTimeout(timer)
      timer = window.setTimeout(flush, 100)
    }
    scheduleSave.current()
    window.addEventListener('pagehide', flush)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('pagehide', flush)
    }
  }, [serialized, savedText])
  function popup(mode: 'commands' | 'workspace') {
    setSearch('')
    open(mode)
  }
  useEffect(() => {
    if (modal && !dialog.current?.open) dialog.current?.showModal()
    if (!modal) dialog.current?.close()
  }, [modal])
  function reset() {
    change((d) => {
      delete d.max
      Object.assign(d, initial())
    })
  }
  const commands: Choice[] = [
    { name: 'Build inspection mesh', action: () => launch('mesh'), reason },
    { name: 'Solve with Elmer', action: () => launch('solve'), reason },
    {
      name: 'Stop active job',
      action: stop,
      reason: !running ? 'No live job' : active?.stop_requested ? 'Stop already requested' : offline,
    },
    { name: 'Save model copy (.esm)', action: save, reason: lock, kbd: 'Ctrl S' },
    { name: 'Undo last revision', action: undo, reason: lock || (base === 1 ? 'Initial revision' : '') },
    { name: 'Refresh from project', action: () => sync(true), reason: busy },
    {
      name: 'Current geometry',
      action: () => {
        cad()
        activate('view')
      },
    },
    { name: 'Reference for ' + node?.label, action: reference, kbd: 'F1' },
    { name: 'Scientific display · precision, units and notation', action: () => popup('workspace') },
    { name: 'Workspace arrangements', action: () => popup('workspace') },
    {
      name: 'Undo layout',
      action: undoLayout,
      kbd: 'Ctrl Alt Z',
      reason: past.length ? '' : 'No layout changes',
    },
    {
      name: 'Redo layout',
      action: redoLayout,
      kbd: 'Ctrl Alt Y',
      reason: future.length ? '' : 'No layout changes',
    },
    { name: 'Reset current layout', action: reset },
    ...panels.map((p) => ({ name: 'Show ' + labels[p], action: () => activate(p) })),
    ...nodes.map((n) => ({ name: n.label + ' · ' + n.tag + ' · ' + n.kind, action: () => choose(n) })),
  ]
  const hits = commands.filter((c) =>
    (c.name + ' ' + (c.kbd || '')).toLowerCase().includes(search.toLowerCase()),
  )
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (modal) return
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        popup('commands')
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault()
        save()
      }
      if (e.ctrlKey && e.altKey && ['KeyZ', 'KeyY'].includes(e.code)) {
        e.preventDefault()
        if (e.code === 'KeyZ') undoLayout()
        else redoLayout()
      }
      if (e.key === 'F1') {
        e.preventDefault()
        reference()
      }
      if (e.key === 'F6') {
        e.preventDefault()
        const list = Array.from(
          document.querySelectorAll<HTMLElement>('section[data-panel]:not([hidden]) .active'),
        )
        const i = list.findIndex((el) => el.closest('section')?.contains(document.activeElement))
        list[(i + 1) % list.length]?.focus()
      }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })
  function use(c: Choice) {
    if (!c.reason) {
      open('')
      c.action()
    }
  }
  const info =
    offline || busy || (conflict ? 'Project advanced to r' + latest + ' · Refresh to review' : notice)
  const [menu, openMenu] = useState<Popup>()
  useEffect(() => openMenu(undefined), [base])
  function manager(action?: string) {
    const close = (window as Window & { studioCloseProject?: (action?: string) => Promise<void> })
      .studioCloseProject
    if (close) void close(action).catch(actionError)
    else window.close()
  }
  function section(kind: string) {
    if (kind === 'params' || kind.startsWith('global')) return 'Definitions'
    if (kind.startsWith('geom')) return 'Geometry'
    if (kind.startsWith('material')) return 'Materials'
    if (kind.startsWith('mesh')) return 'Mesh'
    if (/^(study|solver)/.test(kind)) return 'Study'
    if (/^(results?|dataset|plot)/.test(kind)) return 'Results'
    if (/^(physics|ec|ht|mp|multiphysics)/.test(kind)) return 'Physics'
    return 'Project'
  }
  const groups = ['Mesh', 'Study', 'Study', 'Project', 'Edit', 'Edit', 'Geometry', 'Help']
  const registry: Action[] = [
    ...projectCommands(!!busy, manager),
    {
      id: 'properties',
      title: 'Project properties',
      group: 'Project',
      Icon: FolderOpen,
      run: () => choose(nodes[0]),
    },
    {
      id: 'close-project',
      title: 'Close project',
      group: 'Project',
      Icon: X,
      off: !!busy,
      run: () => manager(),
    },
    {
      id: 'history',
      title: 'Saved revisions',
      group: 'Project',
      Icon: HistoryIcon,
      run: () => activate('history'),
    },
    {
      id: 'data',
      title: 'Measurements and evidence',
      group: 'Results',
      Icon: Hexagon,
      run: () => activate('data'),
    },
    ...commands.slice(0, -nodes.length).map((c, i) => ({
      id: 'command-' + i,
      title: c.name,
      group: groups[i] || 'View',
      Icon: SlidersHorizontal,
      off: !!c.reason,
      hint: c.reason,
      run: c.action,
    })),
    ...nodes
      .filter((n) => section(n.kind) !== 'Project' && !/^(ec|ht|mp)\./.test(n.kind))
      .map((n) => ({
        id: n.node,
        title: n.label,
        group: section(n.kind),
        Icon: symbol(n.kind),
        run: () => choose(n),
      })),
  ]
  const menuActions = registry.filter((a) =>
    menu?.group === 'Identity' ? identityAction(a) : a.group === menu?.group,
  )
  const workbench = (
    <Workbench
      popup={menu}
      menu={openMenu}
      title={document.documentElement.dataset.projectTitle || 'Busbar tutorial'}
      status={'r' + base + ' saved' + (drafts.length ? ' · draft' : '')}
      find={() => popup('commands')}
      workspace={
        <CommandGroup name="Workspace tools">
          <button onClick={() => popup('workspace')}>
            <PanelsTopLeft />
            Panels
          </button>
          <button onClick={() => popup('workspace')}>
            <PanelsTopLeft />
            <span>{book.current}</span>
            <ChevronDown />
          </button>
          <button title="Offline help (F1)" onClick={reference}>
            <BookOpen />
          </button>
        </CommandGroup>
      }
      tools={
        <>
          <CommandGroup name="Project revisions">
            <button onClick={save} title="Save a model-only .esm copy (Ctrl S)" disabled={!!lock}>
              <Save />
              Save copy
            </button>
            <button title="Undo last committed revision" disabled={!!lock || base === 1} onClick={undo}>
              <Undo2 />
              Undo
            </button>
            <button title="Refresh project" disabled={!!busy} onClick={() => sync(true)}>
              <RefreshCcw />
            </button>
          </CommandGroup>
          <CommandGroup name="Model definition">
            <button onClick={() => choose(find('params'))}>
              <SlidersHorizontal />
              Parameters
            </button>
            <button
              onClick={() => {
                cad()
                choose(find('ec.pot'))
              }}
            >
              <Target />
              Contacts
            </button>
            <button
              onClick={() => {
                cad()
                activate('view')
              }}
            >
              <Box />
              Geometry
            </button>
          </CommandGroup>
          <CommandGroup name="Calculation">
            <button title={reason} disabled={!!reason} onClick={() => launch('mesh')}>
              <Hexagon />
              Build mesh
            </button>
            {running ? (
              <button
                className="stop"
                disabled={!!busy || !!offline || active?.stop_requested}
                onClick={stop}
              >
                <Square />
                {active?.stop_requested ? 'Stop requested' : 'Stop job'}
              </button>
            ) : (
              <button className="primary" disabled={!!reason} title={reason} onClick={() => launch('solve')}>
                <Play />
                Solve
              </button>
            )}
          </CommandGroup>
        </>
      }
      state=""
      statusBar={
        <>
          {' '}
          <span className={offline ? 'bad' : 'connected'}>
            <i />
            {offline ? 'Disconnected' : client.prefs.forwarded ? 'Remote · SSH' : 'Local session'}
          </span>
          <button onClick={() => activate('history')}>r{base} · saved</button>
          <button onClick={() => activate('messages')}>
            {drafts.length} drafts · {snap.diagnostics.length} diagnostics
          </button>
          <span className="spacer" />
          {geo && (
            <span>
              {geo.domains} domains · {geo.boundaries} boundaries
            </span>
          )}
          <button onClick={() => activate('jobs')}>
            <Activity />
            {running ? running.op + ' · ' + running.status : 'Studies · ' + remote.length}
          </button>
        </>
      }
    >
      {menu && (
        <CommandMenu
          key={menu.group}
          popup={menu}
          actions={menuActions}
          close={() => openMenu(undefined)}
        />
      )}

      {info && (
        <div className="banner" role="status">
          {info}
          {conflict && (
            <button disabled={!!busy} onClick={() => sync(true)}>
              Refresh
            </button>
          )}
          {notice && !busy && !offline && !conflict && (
            <button title="Dismiss" onClick={() => setNotice('')}>
              <X />
            </button>
          )}
        </div>
      )}
      <Dock
        active={panel}
        remember={setPanel}
        activate={activate}
        layout={layout}
        change={change}
        content={{
          tree: (
            <Tree
              context={(n, x, y) => {
                choose(n)
                openMenu({ title: n.label, group: section(n.kind), x, y, context: n.node })
              }}
              snap={snap}
              current={current}
              choose={choose}
              drafts={drafts}
              expand={expand}
              setExpand={setExpand}
              nav={(dir) => {
                viewSeq.current++
                invalidatePreview()
                go({ ...where, i: where.i + dir })
              }}
              prev={where.i > 0}
              next={where.i + 1 < where.trail.length}
            />
          ),
          inspect: (
            <>
              <Inspector
                client={client}
                {...{
                  snap,
                  desc,
                  node,
                  drafts,
                  edit,
                  geometry: geo,
                  pick,
                  selected,
                  review,
                  preview,
                  commit,
                  disabled: !!lock,
                  help: reference,
                  study: () => activate('jobs'),
                }}
              />
              {selection && (selection.revision !== base || (geo && !sameBuild(selection, geo))) && (
                <p className="warning">
                  Selection belongs to r{selection.revision}. Pick again before use.
                </p>
              )}
              {selected.length > 0 && (
                <div className="pad">
                  <button onClick={() => pick([])}>Clear highlight</button>
                  {selected.length === 1 &&
                    geo?.terminals.some((t) => t.ref.number === selected[0]) &&
                    node?.kind !== 'ec.pot' && (
                      <button onClick={() => goTo(find('ec.pot').node)}>Inspect contact</button>
                    )}
                </div>
              )}
            </>
          ),
          view: (
            <Viewport
              {...{
                client,
                layer,
                current: base,
                selected,
                onPick: picked,
                describeOwner: (id: string) =>
                  nodes.find((n) => n.node === id)?.label || 'Unresolved owner',
                inspectOwner: (id: string) => {
                  goTo(id)
                  activate('inspect')
                },
                epoch: viewSeq,
                onScene: (m: Manifest) => {
                  manifest.current = m
                },
                camera,
                setCamera: (pose: Camera) => {
                  camera.current = pose
                  scheduleSave.current()
                },
                style,
                setStyle,
                record,
                geometry: cad,
              }}
            />
          ),
          history: <History snap={snap} client={client} undo={undo} disabled={!!lock} />,
          jobs: (
            <Studies
              client={client}
              {...{
                snap: snapForJobs,
                pre,
                active,
                launch,
                stop,
                open: loadRun,
                reason,
                busy: !!busy,
                offline: !!offline,
                retry: () => recheck(nonce + 1),
                check,
              }}
            />
          ),
          data: (
            <Results
              {...{
                records,
                client,
                current: base,
                focus: record,
                select: (r) => loadRun(remote.find((row) => row.run === r.source.run)!),
                notify,
              }}
            />
          ),
          messages: (
            <div className="pad">
              <b>Project diagnostics · r{base}</b>
              {snap.diagnostics.map((d, i) => (
                <p key={i}>{explain(d)}</p>
              ))}
              {!snap.diagnostics.length && (
                <p>Current inputs resolved. Numerical verification is reported per solve.</p>
              )}
              {drafts.map((d) => (
                <button
                  key={d.node + d.field}
                  onClick={() => {
                    goTo(d.node)
                    activate('inspect')
                  }}
                >
                  Draft · {d.field} · r{d.base}
                </button>
              ))}
              <details>
                <summary>
                  Review proposals · {proposals.filter((p) => p.status === 'pending').length} pending
                </summary>
                <p>
                  No provider connected. An adopted proposal creates a new model revision. It cannot launch
                  a job.
                </p>
                {proposals.map((p) => (
                  <article key={p.id}>
                    <b>
                      r{p.base} · {p.id.slice(0, 8)} · {p.status} {p.base !== base && '· historical'}
                    </b>
                    <p>Proposed changes · {p.diff.changes.length}</p>
                    <p>Invalidates {p.diff.effects.join(', ')}</p>
                    <details>
                      <summary>Advanced details · complete preview</summary>
                      <pre>{JSON.stringify(p.diff, null, 2)}</pre>
                    </details>
                    {p.status === 'pending' && p.base === base && (
                      <>
                        <button disabled={!!lock || !!drafts.length} onClick={() => decide('adopt', p)}>
                          Adopt revision
                        </button>
                        <button disabled={!!lock} onClick={() => decide('reject', p)}>
                          Reject
                        </button>
                      </>
                    )}
                  </article>
                ))}
              </details>
              {messages.map((m, i) => (
                <p key={i}>{m}</p>
              ))}
            </div>
          ),
          help: (
            <div className="pad">
              <b>Local reference</b>
              <p>Ctrl K commands · F6 cycle panels · F1 reference · Enter preview · Esc discard field</p>
              <pre>{help}</pre>
            </div>
          ),
        }}
      />

      <EngineeringDialog ref={dialog} onCancel={() => open('')} onClose={() => open('')}>
        <div className="dialog-title">
          <b>
            {modal === 'workspace'
              ? 'Workspace'
              : modal === 'commands'
                ? 'Commands and model'
                : 'Attempt record'}
          </b>
          <button title="Close" onClick={() => open('')}>
            <X />
          </button>
        </div>
        {modal === 'commands' && (
          <>
            <input
              placeholder="Find a command, node or shortcut"
              autoFocus
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter')
                  dialog.current?.querySelector<HTMLButtonElement>('.commands button:enabled')?.focus()
              }}
            />
            <div className="commands">
              {hits.map((c) => (
                <button key={c.name} disabled={!!c.reason} onClick={() => use(c)}>
                  {c.name}
                  <small>{c.reason || c.kbd}</small>
                </button>
              ))}
            </div>
          </>
        )}
        {modal === 'workspace' && (
          <>
            <div className="pad">
              <h4>Arrangement</h4>
              <div className="row wrap">
                {Object.keys(book.layouts).map((k) => (
                  <button
                    aria-pressed={k === book.current}
                    key={k}
                    onClick={() => setBook({ ...book, current: k })}
                  >
                    {k}
                  </button>
                ))}
              </div>
              <div className="row">
                <input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="New layout name"
                />
                <button
                  disabled={
                    !validName(name) || !!book.layouts[name] || Object.keys(book.layouts).length >= 12
                  }
                  onClick={() => {
                    setBook({
                      ...book,
                      current: name,
                      layouts: { ...book.layouts, [name]: structuredClone(layout) },
                    })
                    setName('')
                  }}
                >
                  Save as
                </button>
              </div>
              <div className="row wrap">
                <button disabled={!past.length} title="Ctrl + Alt + Z" onClick={undoLayout}>
                  Undo layout
                </button>
                <button disabled={!future.length} title="Ctrl + Alt + Y" onClick={redoLayout}>
                  Redo layout
                </button>
                <button title="Reset current layout to default" onClick={reset}>
                  <RotateCcw />
                  Reset
                </button>
              </div>
              <DisplayControls value={display} onChange={setDisplay} scales={client.prefs.temperatures} />
              <h4>Show panel</h4>
              <div className="row wrap">
                {panels.map((p) => (
                  <button
                    key={p}
                    onClick={() => {
                      activate(p)
                      open('')
                    }}
                  >
                    {labels[p]} {layout.hidden.includes(p) && '· hidden'}
                  </button>
                ))}
              </div>
              <p>
                Drag tabs to dock or use the panel menu. Drag a floating title or use Alt + arrows to move.
                Double-click the title to redock. Arrow keys resize focused dividers. Narrow screens use a
                single tab strip.
              </p>
            </div>
          </>
        )}
        {modal === 'run' && (
          <>
            <p>{detail ? detail.status + ' · revision ' + detail.revision : 'Reading attempt…'}</p>
            <details>
              <summary>Advanced details · run record</summary>
              <pre>{JSON.stringify(detail, null, 2)}</pre>
            </details>
          </>
        )}
      </EngineeringDialog>
    </Workbench>
  )
  return <DisplayContext value={format}>{workbench}</DisplayContext>
}
