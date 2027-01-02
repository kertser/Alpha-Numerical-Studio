import { ProfileLink } from './ProfileLocator'
import type { CircuitView } from './circuitSeries'
import type { SweepView } from './sweepData'
import { LessonActions, readGuide, restoreProgress, type LessonProgress, TutorialGuide, TutorialStep } from './TutorialGuide'
import type { OpticalView } from './opticalGrid'
import { ArchivedReport } from './ArchivedReport'
import { EngineeringField, PropertyEditor, PropertyHeader } from './EngineeringForm'
import { AnalysisWorkbench, type AnalysisDraft, type AnalysisBookmark } from './AnalysisWorkbench'
import { projectCommands, identityAction } from './CadCommands'
import { useCallback, useMemo, useEffect, useRef, useState } from 'react'
import {
  Thermometer,
  FolderOpen,
  Play,
  Grid3X3,
  Layers,
  ChartLine,
  Box,
  Boxes,
  ChevronDown,
  ChevronRight,
  Pencil,
  ArrowUp,
  ArrowRightLeft,
  ArrowDown,
  Copy,
  Trash2,
  Power,
  Eye,
  EyeOff,
  Focus,
  History,
  CircleHelp,
  BookOpen,
  Download,
  Network,
  Check,
  X,
  PanelLeft,
  Plus,
  Undo2,
  Redo2,
  Hammer,
  Search,
  RefreshCw,
  Square,
  FileInput,
  MousePointer2,
  SquareFunction,
  ExternalLink,
} from 'lucide-react'
import type {
  Change,
  Parameter,
  CadNode,
  Fields,
  NamedSelection,
  CadSnapshot,
  CadBuild as Build,
  CadLibrary as Library,
} from '../../experiments/p2/contracts'
import { download, type Client, type Problem } from './api'
import { uploadCad } from './cadUpload'
import { readFieldPreferences, type FieldPreferences } from './fieldCatalogue'
import type { DoseView } from './particleDistribution'
import type { DoseSelection } from './ParticleDose'
import { matchesStreamlines, sameQuantity, type ParticlePath, type NodeLocation, type StreamlineOverlay } from './scene'
import { RepairViewport, refreshRepair, type CaseRepair, type CaseReview } from './SweepRepair'
import type { FlowDraft } from './FlowBackend'
import {
  Science,
  AssetView,
  areaOf,
  meshReason,
  solverDestination,
  type Context,
  type Info,
  type Job,
} from './Science'
import type { ParticleView } from './particleView'
import type { Tracking } from './ParticleResults'
import { compareField, restoreResult, type ResultView } from './resultView'
import { readSavedPlot } from './savedPlots'
import { restoreMeshReference, restoreNativeMeshReference, type MeshComparisonReference, type NativeMeshReference } from './meshQuality'
import type { Layer } from './scene'
import { CommandGroup, Workbench } from './Workbench'
import { PhysicsPicker } from './PhysicsPicker'
import { assignedSymbols, previewSymbols, symbolColors, type BoundaryDraft } from './physicsSymbols'
import { Dock } from './Dock'
import { GraphicsWindow } from './GraphicsWindow'
import { initialStyle, Viewport } from './Viewport'
import { analysisLayout, editLayout, labels, restore, show, travel, type Layout, type Panel, type Journal } from './layout'
import { combine, collectGroups, parseIds, type Intent } from './selection'
import type { Camera, Style, Gesture } from './scene'
import { Parameters, Expression, useQuantities, feedback } from './Expressions'
import {
  symbol,
  ModelTree,
  Palette,
  CommandMenu,
  ActionButton,
  features,
  type Action,
  type Popup,
} from './CadCommands'
import { boundsOf, Inspection, restoreInspection, type InspectionState } from './Inspection'
import { composition } from './composition'
import { ActivityStrip, ReviewDialog, DeleteFeature, type Activity } from './Engineering'
import type { CadActivity, ControlSweep } from '../../experiments/p2/contracts'
import { sweepChanged, type SweepDraft } from './SweepPanel'
import {
  projection,
  radiationFaces,
  visibilityOf,
  solid,
  clearMask,
  changeMask,
  type Mask,
  type Appearance,
} from './visibility'
import { capture, frameKey, reapply, type Preferences } from './viewState'
import { DomainTable, Identifier } from './MeasurementPanel'
import { tuple, quantity } from './measurements'
import { presentation, defaults, settings } from './numbers'
import { DisplayControls } from './Display'
import './cad.css'

type Level = NamedSelection['level']
type EditorOrigin = {
  parent?: EditorOrigin
  context?: Context
  focus: string
  panel: Panel
  revision: number
  build?: string
  level: Level
  picked: number[]
  chosen: string[]
  range: string
  object: string
  run: string
  layer?: Layer
  meshView?: ResultView
  opener?: string
}
export type { CadSnapshot }
const names = { ...labels, jobs: 'Selection', data: 'Measurements', view: 'Geometry view' }
const uid = () => crypto.randomUUID().replaceAll('-', '')

const now = () => new Date().toLocaleTimeString()

function viewIds(build: Build, level: Level, ids: number[]) {
  if (level !== 'object' && level !== 'domain') return ids
  const domains =
    level === 'domain'
      ? ids
      : build.entities.object.filter((x) => ids.includes(x.number)).flatMap((x) => x.down)
  return build.dimension !== 3
    ? domains
    : build.entities.boundary.filter((x) => x.up.some((n) => domains.includes(n))).map((x) => x.number)
}

export function CadStudio({ client, initial }: { client: Client; initial: CadSnapshot }) {
  const graphicsWindow = useRef<{ open: () => void }>(null)
  const [guide] = useState(readGuide)
  const [journal, update] = useState<Journal>(() => ({
    book: (() => {
      const b = restore(client.prefs.layout)
      // Session-only drafts leave no restorable form. Do not cover the
      // graphics view with an empty panel after a restart.
      const display = (b as { cadDisplay?: { project?: string; analysisVisible?: boolean; analysis?: AnalysisBookmark } }).cadDisplay
      const current = b.layouts[b.current]
      if (display?.analysisVisible && (!display.analysis || display.project !== initial.project)) {
        if (current.max === 'data') delete current.max
        if (!current.hidden.includes('data')) current.hidden.push('data')
      }
      if (!client.prefs.layout)
        b.layouts[b.current].hidden = ['jobs', 'data', 'messages', 'history', 'help']
      if (guide && !client.prefs.layout) show(current, 'help')
      return b
    })(),
    past: [],
    future: [],
  }))
  const previousDisplay = (
    journal.book as {
      cadDisplay?: {
        active?: string
        axes?: boolean
        project: string
        views: Record<string, Preferences>
        muted: string[]
        mode: Style['mode']
        edges: boolean
        result?: ResultView
        meshReference?: MeshComparisonReference
        nativeMeshReference?: NativeMeshReference
        showResult?: boolean
        reportRun?: string
        fieldPreferences?: FieldPreferences
        particleView?: ParticleView
        doseView?: { run: string; artifact: string; view: DoseView }
        optical?: { run: string; artifact: string; view: OpticalView }
        analysisVisible?: boolean
        analysisOpenInResults?: boolean
        analysis?: AnalysisBookmark
        lesson?: LessonProgress
        circuitView?: CircuitView
        responseView?: SweepView
        flowDrafts?: Record<string, { baseline: string; draft: FlowDraft }>
      }
    }
  ).cadDisplay
  const stored = previousDisplay?.project === initial.project ? previousDisplay : undefined
  const restoreAnalysis = stored?.analysisOpenInResults === true && !!stored.analysisVisible && !!stored.analysis
  const currentPreference = useRef<string | undefined>(undefined)
  const savedPreference = useRef(client.prefs.layout)
  const savingPreference = useRef<{ payload: string; request: Promise<unknown> } | undefined>(undefined)
  async function flushPreference() {
    const payload = currentPreference.current
    if (!payload) return
    if (savingPreference.current?.payload === payload) return savingPreference.current.request
    if (!savingPreference.current && savedPreference.current === payload) return
    const request = client.save(undefined, payload)
    savingPreference.current = { payload, request }
    try {
      await request
      if (savingPreference.current?.request === request) savedPreference.current = payload
    } finally {
      if (savingPreference.current?.request === request) savingPreference.current = undefined
    }
  }
  const [restored] = useState(() => restoreResult(stored?.result, initial.project, initial.revision))
  const [meshReference, pinMesh] = useState(() => restoreMeshReference(stored?.meshReference, initial.revision))
  const [nativeMeshReference, pinNativeMesh] = useState(() => restoreNativeMeshReference(stored?.nativeMeshReference, initial.revision))
  const [meshFollow, followMesh] = useState<{ run: string; navigation: number }>()
  const [nativeMeshReview, reviewNativeMesh] = useState<string>()
  const [restoredReport] = useState(() => typeof stored?.reportRun === 'string' &&
    /^[0-9a-f]{32}$/.test(stored.reportRun) ? stored.reportRun : undefined)
  const [fieldPreferences, saveFieldPreferences] = useState(() => readFieldPreferences(stored?.fieldPreferences))
  const [particleView, saveParticleView] = useState(stored?.particleView)
  const referenceCache = useRef<{ run: string; artifact: string; data: Tracking } | undefined>(undefined)
  const [doseView, saveDoseView] = useState(stored?.doseView)
  const [optical, saveOptical] = useState(stored?.optical)
  const [lastResult, saveResult] = useState<ResultView | undefined>(restored)
  const [views] = useState(() => ({
    current:
      stored?.views && typeof stored.views === 'object'
        ? structuredClone(stored.views)
        : ({} as Record<string, Preferences>),
  }))
  const [precision, setPrecision] = useState(() =>
    journal.book.display ? settings(journal.book.display) : { ...defaults, digits: 8 },
  )
  const { number: format } = useMemo(() => presentation(precision, []), [precision])
  const numbers = (xs: number[]) => tuple(xs, format)
  const [snap, setSnap] = useState(initial),
    [focus, select] = useState(() => {
      if (restoreAnalysis || restoredReport || (restored && stored?.showResult !== false)) {
        const results = initial.nodes.find(n => n.kind === 'results')
        if (results) return results.node
      }
      const choices = initial.nodes.filter((n) => n.kind === 'geometry')
      return (
        choices.find((n) => n.component === stored?.active)?.node ??
        (choices.length === 1 ? choices[0].node : initial.nodes[0].node)
      )
    })
  const projectTitle = document.documentElement.dataset.projectTitle || snap.nodes[0].label
  const treeNodes = useMemo(() => snap.nodes.map((entry, i) =>
    i === 0 && entry.label === 'Untitled' ? { ...entry, label: projectTitle } : entry
  ), [snap.nodes, projectTitle])
  const [scientific, openScience] = useState<Context | undefined>(
    restoreAnalysis || restoredReport || (restored && stored?.showResult !== false) ? { area: 'Results' } : undefined)
  const [hiddenSymbols, hideSymbols] = useState<string[]>([])
  const [showSymbols, setShowSymbols] = useState(true)
  const [symbolDensity, setSymbolDensity] = useState(5)
  const [symbolScale, setSymbolScale] = useState(1)
  const [symbolSizing, setSymbolSizing] = useState<'uniform' | 'magnitude'>('uniform')
  const [symbolsThrough, setSymbolsThrough] = useState(false)
  const [physicsPicker, pickPhysics] = useState<'interfaces' | 'couplings'>()
  const [physicsError, setPhysicsError] = useState('')
  const [settingsFailure, setSettingsFailure] = useState<{base: number; message: string}>()
  const [projectionInfo, publish] = useState<{ base: number; info: Info }>()
  const [run, selectRun] = useState(restoredReport || restored?.layer.run || '')
  const [analysisVersion, refreshAnalyses] = useState(0)
  const [plotVersion, refreshPlots] = useState(0)
  const [plotVisit, visitPlot] = useState(0)
  const [browseResults, browse] = useState(false)
  const [resultSlot, mountResults] = useState<HTMLDivElement | null>(null)
  const [reportJob, displayReport] = useState<Job>()
  const [doseSelection, chooseDose] = useState<DoseSelection>({ flow: '', optical: '' })
  const [locator, locate] = useState<{ layer: Layer; point: NodeLocation }>()
  const [particlePath, showParticlePath] = useState<ParticlePath>()
  const [streamlines, showStreamlines] = useState<StreamlineOverlay>()
  const clearStreamlines = useCallback(() => showStreamlines(undefined), [])
  const [caseDrafts, setCaseDrafts] = useState<Record<string, CaseRepair>>({})
  const [caseRun, setCaseRun] = useState<string>()
  const caseRepair = caseRun ? caseDrafts[caseRun] : undefined
  const caseRequest = useRef(0)
  const caseAnchor = useRef<HTMLElement>(null)
  const [autoPlotRun, setAutoPlotRun] = useState('')
  function inspectRun(id: string) {
    selectRun(id)
    setAutoPlotRun('')
  }
  function openSavedPlot(view: ResultView) {
    if (!view.layer.run) return
    inspectRun(view.layer.run)
    showParticlePath(undefined)
    clearStreamlines()
    locate(undefined)
    saveResult(view)
    showAsset(view.layer)
    visitPlot(current => current + 1)
    activate('view')
  }
  const [prior, compareJob] = useState<Job>()
  const [lessonSlot, mountLesson] = useState<HTMLDivElement | null>(null)
  const [lesson, saveLesson] = useState(() => restoreProgress(guide, stored?.lesson))
  const [circuitView, saveCircuit] = useState<CircuitView | undefined>(stored?.circuitView)
  const [responseView, saveResponse] = useState<SweepView | undefined>(stored?.responseView)
  const [analysis, rememberAnalysis] = useState<AnalysisBookmark | undefined>(stored?.analysis)
  const [analysisDock, setAnalysisDock] = useState<{ visible: boolean; incoming?: AnalysisDraft } | undefined>(
    () => stored?.analysisVisible ? { visible: true } : undefined,
  )
  function rememberAnalysisBookmark(bookmark?: AnalysisBookmark, persist = false) {
    rememberAnalysis(bookmark)
    const payload = currentPreference.current
    if (!persist || !payload) return
    const layout = JSON.parse(payload) as { cadDisplay?: { analysis?: AnalysisBookmark; analysisVisible?: boolean;
      analysisOpenInResults?: boolean } }
    if (!layout.cadDisplay) return
    layout.cadDisplay.analysis = bookmark
    layout.cadDisplay.analysisVisible = analysisDock?.visible
    layout.cadDisplay.analysisOpenInResults = analysisDock?.visible && scientific?.area === 'Results'
    const updated = JSON.stringify(layout)
    if (new TextEncoder().encode(updated).length > 32768) return
    currentPreference.current = updated
    return flushPreference().catch(issue)
  }
  const [draftVersion, resetDraft] = useState(0)
  const [closing, askClose] = useState(false)
  const [removal, removeInput] = useState<{ node: string; label: string; revision: number; effects?: string[] }>()
  useEffect(() => {
    menu(undefined)
    removeInput(undefined)
  }, [snap.revision])
  const [pendingAction, requestAction] = useState<string>()
  function returnToManager(action?: string) {
    requestAction(action)
    if (running || discardable) askClose(true)
    else closeProject(action)
  }
  function closeProject(action?: string) {
    async function close() {
      await flushPreference()
      const managed = (window as Window & { studioCloseProject?: (action?: string) => Promise<void> }).studioCloseProject
      if (managed) await managed(action)
      else {
        window.close()
        window.setTimeout(() => issue('Close this workbench window to release the project.'), 500)
      }
    }
    void close().catch(issue)
  }
  const [dirty, setDirty] = useState(false)
  const [sweepEdits, setSweepEdits] = useState<Record<string, SweepDraft>>({})
  const [flowEdits, setFlowEdits] = useState<Record<string, { baseline: string; draft: FlowDraft }>>(() => {
    const storedDrafts = stored?.flowDrafts
    if (!storedDrafts || typeof storedDrafts !== 'object') return {}
    const studies = new Set(initial.nodes.filter((node) => node.kind === 'study').map((node) => node.node))
    return Object.fromEntries(Object.entries(storedDrafts).filter(([study, entry]) =>
      studies.has(study) && entry && typeof entry.baseline === 'string' && entry.baseline.length <= 4096 &&
      entry.draft && typeof entry.draft === 'object' && !Array.isArray(entry.draft) &&
      Object.entries(entry.draft).every(([key, value]) => /^[a-zA-Z][a-zA-Z0-9]{0,31}$/.test(key) &&
        typeof value === 'string' && value.length <= 80),
    ))
  })
  const [flowForm, resetFlowForm] = useState(0)
  const [emission, previewEmitter] = useState<import('./RegionGeometry').Emission>()
  const [boundaryDraft, setBoundaryDraft] = useState<BoundaryDraft>()
  const [inputError, inputProblem] = useState('')
  const [sending, send] = useState(false)
  const navigationTick = useRef(0)
  const editorOrigin = useRef<EditorOrigin | undefined>(undefined)
  const restoredOpener = useRef<string | undefined>(undefined)
  const meshView = useRef<ResultView | undefined>(undefined)
  const meshReturn = useRef<{ layer: Layer; view: ResultView } | undefined>(undefined)
  const rememberMeshView = useCallback((view: ResultView) => { meshView.current = view }, [])
  const [tick, reload] = useState(0)
  const pending = useRef(false)
  const uploadController = useRef<AbortController | null>(null)
  useEffect(() => () => uploadController.current?.abort(), [])
  function resolveDraft() {
    if (dirty && !window.confirm('Discard the unapplied scientific draft? Cancel to continue editing.'))
      return false
    if (dirty) resetDraft((v) => v + 1)
    inputProblem('')
    setDirty(false)
    return true
  }
  const [asset, showAsset] = useState<Layer | undefined>(stored?.showResult === false ? undefined : restored?.layer)
  useEffect(() => {
    if (!restored?.annotationRef) return
    const request = new AbortController()
    const navigation = navigationTick.current
    void readSavedPlot(client, restored.annotationRef, request.signal).then(view => {
      const { layer, annotation } = view
      if (request.signal.aborted || navigation !== navigationTick.current || !annotation ||
          layer.run !== restored.layer.run || layer.artifact !== restored.layer.artifact ||
          !sameQuantity(layer.source, restored.layer.source)) return
      saveResult(current => current?.layer === restored.layer ? { ...current, annotation } : current)
    }).catch(error => {
      if (!request.signal.aborted && navigation === navigationTick.current) issue(error)
    })
    return () => request.abort()
  }, [client, restored])
  const [active, setActive] = useState<Panel>(
    restoreAnalysis ? 'data' : asset || restoredReport ? 'view' : guide && !client.prefs.layout ? 'help' : 'inspect')
  const [error, fail] = useState(''),
    [logs, log] = useState<string[]>([]),
    [busy, wait] = useState(false),
    [transfer, progress] = useState<number>(),
    [attempt, working] = useState('')
  const [kind, insert] = useState(''),
    [search, filter] = useState(''),
    [lib, describe] = useState<Library>()
  const [drafts, draft] = useState<Record<string, Fields>>({}),
    [rows, write] = useState<Parameter[]>(),
    [sheet, showSheet] = useState(false),
    [paramError, report] = useState(''),
    [popup, menu] = useState<Popup>(),
    [catalog, list] = useState<Library>(),
    [role, arm] = useState(''),
    [replacement, replace] = useState(''),
    [auto, automatic] = useState(() => bookPreference().automatic === true),
    [folded, collapse] = useState<string[]>(() => bookPreference().folded || []),
    [name, rename] = useState('')
  const [treeMode, switchTree] = useState(() => (bookPreference().sequence ? 'History' : 'Composition'))
  const logical = treeMode === 'Composition'
  const [bodies, showBodies] = useState(false)
  const [chosen, chooseNodes] = useState<string[]>([])
  const rangeStart = useRef('')
  const [baseChoices, chooseBase] = useState<string[]>([])
  const graph = logical ? composition(snap.nodes) : undefined
  const [inspection, inspectView] = useState(() =>
    restoreInspection((journal.book as { inspection?: unknown }).inspection),
  )
  const [lens, openLens] = useState('')
  const [contexts, compare] = useState<Build[]>([])
  const [savedMasks, mask] = useState<Record<string, Mask>>({})
  const appearances = useRef<Record<string, Appearance>>({})
  const [muted, mute] = useState<string[]>(() =>
    Array.isArray(stored?.muted)
      ? stored.muted.filter((id) => initial.nodes.some((n) => n.node === id && n.kind === 'component'))
      : [],
  )
  const [unresolved, warnView] = useState<string[]>([])
  const [appearance, alpha] = useState<Appearance>(solid)
  const [currentMask, setMask] = useState<Mask>(clearMask)
  function saveInspection(s: InspectionState) {
    epoch.current++
    candidates([])
    inspectView(s)
  }
  const [measuring, measure] = useState(false)
  const [relocate, transferFeature] = useState<CadNode>()
  const [destination, chooseDestination] = useState('')
  const [deleting, reviewDeletion] = useState<CadNode[]>()
  function askDelete(n: CadNode) {
    reviewDeletion(
      chosen.length > 1 && chosen.includes(n.node)
        ? snap.nodes.filter((x) => chosen.includes(x.node))
        : [n],
    )
  }
  const [task, track] = useState<Activity>()
  const [building, markBuilding] = useState('')
  const [failedNode, flag] = useState('')
  const [foldGroups, collapseGroup] = useState<string[]>([])
  const [inspectFirst, requestEditor] = useState('')
  const [treeQuery, searchTree] = useState('')
  const [discard, askDiscard] = useState(false)
  const [treeObject, showTreeObject] = useState('')
  const [scene, display] = useState<Build>(),
    [style, setStyle] = useState<Style>(() =>
      stored &&
      ['Surface', 'Interfaces', 'Mesh', 'Wire'].includes(stored.mode) &&
      typeof stored.edges === 'boolean'
        ? { ...initialStyle, mode: stored.mode, edges: stored.edges, axes: stored.axes !== false }
        : initialStyle,
    ),
    [level, setLevel] = useState<Level>('boundary')
  const [picked, pick] = useState<number[]>([]),
    [through, depth] = useState(false)
  const [hits, candidates] = useState<number[]>([]),
    [idsText, typeIds] = useState(''),
    [setName, title] = useState(''),
    [history, review] = useState<CadSnapshot>()
  const epoch = useRef(0),
    viewCommand = useRef<((g: Gesture) => boolean) | null>(null),
    camera = useRef<Camera | undefined>(undefined),
    poses = useRef(new Map<string, Camera>()),
    latest = useRef(initial.revision),
    create = useRef<HTMLInputElement>(null)
  const { book } = journal,
    layout = book.layouts[book.current],
    base = snap.revision
  const node = snap.nodes.find((n) => n.node === focus) ?? snap.nodes[0]
  const byId = (id: string) => snap.nodes.find((n) => n.node === id)
  const parent = byId(node.parent || '')
  const geometries = snap.nodes.filter((n) => n.kind === 'geometry')
  const geom = snap.nodes.find(
    (n) =>
      n.kind === 'geometry' &&
      n.component ===
        (node.component ||
          scene?.component ||
          (node.kind === 'results' && stored?.active) ||
          (geometries.length === 1 ? geometries[0].component : undefined)),
  )
  function bookPreference(): { automatic?: boolean; folded?: string[]; sequence?: boolean } {
    const prefs = (journal.book as { cad?: { automatic?: boolean; folded?: string[]; sequence?: boolean } })
      .cad
    return prefs && Array.isArray(prefs.folded) && prefs.folded.every((id) => typeof id === 'string')
      ? prefs
      : {}
  }
  const key = node.node + '/' + kind,
    fields = drafts[key] || {}
  const contactMode = node.kind === 'pair.identity'
    ? (fields.tangential_contact ?? lib?.fields.find(p => p.key === 'tangential_contact')?.value)
    : undefined
  const info = projectionInfo?.base === base ? projectionInfo.info : undefined
  const final_build = scene?.final && scene.revision === base ? scene.build : undefined
  const running = info?.runs.find((r) => ['running', 'queued', 'stopping', 'unknown'].includes(r.status))
  useEffect(() => {
    let current = true
    let timer = 0
    async function read() {
      try {
        const info = await client.query<Info>({ op: 'science', base, final_build })
        if (!current) return
        setSettingsFailure(undefined)
        publish({ base, info })
        const active = info.runs.find((r) =>
          ['running', 'queued', 'stopping', 'unknown'].includes(r.status),
        )
        if (active || info.sweep?.queue?.status === 'running') {
          if (active) selectRun((id) => id || active.run)
          timer = window.setTimeout(read, 1500)
        } else if (info.runs.length) selectRun((id) => id || info.runs[0].run)
      } catch (e) {
        if (current) {
          setSettingsFailure({ base, message: feedback(e) })
          issue(e)
        }
      }
    }
    void read()
    return () => {
      current = false
      clearTimeout(timer)
    }
  }, [base, tick, client, final_build])
  const sweepEditor = info?.study ? sweepEdits[info.study] : undefined
  const pendingSweep = !!(info?.sweep && sweepEditor && sweepChanged(info.sweep, sweepEditor))
  const flowEditor = info?.study ? flowEdits[info.study] : undefined
  const hasFlowDraft = Object.keys(flowEdits).length > 0
  const flowBaseline = JSON.stringify([info?.foam ?? null, !!info?.time])
  const flowConflict = !!flowEditor && flowEditor.baseline !== flowBaseline
  const discardable = dirty || pendingSweep || !!rows || Object.values(drafts).some((d) => Object.keys(d).length)
  const unapplied = discardable || !!flowEditor
  function editSweep(study: string, value?: SweepDraft) {
    setSweepEdits((old) => {
      const next = { ...old }
      if (value) next[study] = value
      else delete next[study]
      return next
    })
  }
  function editFlow(study: string, value?: FlowDraft) {
    setFlowEdits((old) => {
      const next = { ...old }
      if (value) next[study] = { baseline: old[study]?.baseline ?? flowBaseline, draft: value }
      else delete next[study]
      return next
    })
    if (!value) {
      resetFlowForm((value) => value + 1)
      // Pagehide can run before React has rebuilt the preference payload.
      const payload = currentPreference.current
      if (payload) {
        const layout = JSON.parse(payload) as { cadDisplay?: { flowDrafts?: typeof flowEdits } }
        const flowDrafts = layout.cadDisplay?.flowDrafts
        if (flowDrafts?.[study]) {
          delete flowDrafts[study]
          currentPreference.current = JSON.stringify(layout)
        }
      }
    }
  }
  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (discardable) e.preventDefault()
    }
    // Send pending display edits through the keepalive preference request even
    // when a reload happens inside the normal 400 ms debounce interval.
    const flush = () => { void flushPreference().catch(() => {}) }
    if (discardable) window.addEventListener('beforeunload', warn)
    window.addEventListener('pagehide', flush)
    return () => {
      window.removeEventListener('beforeunload', warn)
      window.removeEventListener('pagehide', flush)
    }
  }, [client, discardable])
  // A scene reconstructed after reopening has a different revision-bound
  // build ID from the prepared snapshot. Only carry a verified pair over a
  // successful local scientific edit. CAD operations still require live.
  const carried = useRef<{ scene: Build; revision: number; prepared: string; inventory: string } | null>(null)
  const live = scene?.revision === base
  // Display the construction identity separately from revision-bound picking authority.
  const sameGeometry =
    scene?.final &&
    geometries.some((g) => g.component === scene.component && g.construction === scene.prefix)
  // A scientific revision references the reviewed build. CAD edits still require a live revision.
  const reviewed = !!(
    scene &&
    sameGeometry &&
    info?.ready &&
    scene.project === client.project &&
    scene.component === info.component &&
    scene.topology === info.topology &&
    (scene.build === info.build || live ||
      (carried.current?.scene === scene && carried.current.revision === base &&
       carried.current.prepared === info.build && carried.current.inventory === info.inventory))
  )
  const assigning = reviewed && !asset
  const symbols = useMemo(() => {
    if (!assigning || !scene || !info?.rows) return []
    const normals = scene.metrics.boundary || []
    const draft = dirty ? boundaryDraft : undefined
    const saved = assignedSymbols(
      draft?.node ? info.rows.filter((entry) => entry.node !== draft.node) : info.rows,
      scientific?.node || node.node,
      info.exterior,
      normals,
    )
    return draft ? [...saved, ...previewSymbols(draft, info.exterior, normals)] : saved
  }, [
    assigning,
    scene?.metrics,
    info?.rows,
    info?.exterior,
    scientific?.node,
    node.node,
    boundaryDraft,
    dirty,
  ])
  const shownSymbols = useMemo(
    () => (showSymbols ? symbols.filter((symbol) => !hiddenSymbols.includes(symbol.family)) : []),
    [symbols, showSymbols, hiddenSymbols],
  )
  const inspectable = live || assigning
  const locked = busy || !!attempt || sending
  const interfaces = style.mode === 'Interfaces' || style.mode === 'Wire' || style.mode === 'Mesh'
  const { hidden, absent, opacity, body, invisibleCurves, invisiblePoints } = useMemo(
    () =>
      scene
        ? projection(scene, currentMask, appearance, interfaces)
        : {
            hidden: [],
            absent: new Set<number>(),
            opacity: {},
            body: {} as Record<number, number>,
            invisibleCurves: [],
            invisiblePoints: [],
          },
    [scene, currentMask, appearance, interfaces],
  )
  const masks = useMemo(
    () =>
      Object.fromEntries(
        contexts.map((b) => [
          b.build,
          projection(b, savedMasks[b.build] || clearMask(), solid(), interfaces).hidden,
        ]),
      ),
    [contexts, savedMasks, interfaces],
  )
  const shells = useMemo(
    () =>
      scene
        ? Object.fromEntries(
            [scene, ...contexts].map((b) => {
              const passive = b !== scene
              const missing = passive
                ? visibilityOf(b, savedMasks[b.build] || clearMask(), solid()).absent
                : absent
              return [
                b.build,
                b.entities.domain
                  .filter((d) => !missing.has(d.number))
                  .map((d) => ({
                    number: d.number,
                    faces: d.down,
                    alpha: passive ? 62 : body[d.number] || 100,
                  })),
              ]
            }),
          )
        : undefined,
    [scene, contexts, savedMasks, absent, body],
  )
  const highlighted =
    live &&
    treeObject &&
    !picked.length &&
    !currentMask.object.some((i) => scene?.entities.object[i - 1]?.owners.includes(treeObject))
      ? facesForObject(treeObject)
      : []
  function facesForObject(id: string) {
    return scene
      ? viewIds(
          scene,
          'object',
          scene.entities.object.filter((o) => o.owners.includes(id)).map((o) => o.number),
        )
      : []
  }
  useEffect(() => {
    if (inspectFirst && lib?.node === inspectFirst && lib.revision === base) {
      document
        .querySelector<HTMLElement>(
          '.cadInputs input:not([type=hidden]),.cadInputs select,.cadInputs button:not(.propertySection)',
        )
        ?.focus()
      requestEditor('')
    }
  }, [inspectFirst, lib, base])
  useEffect(() => {
    if (!attempt) return
    let disposed = false,
      timer = 0,
      last = ''
    const stages = {
      starting: 'Starting native worker',
      feature: 'Building',
      import: 'Reading CAD and applying import settings',
      topology: 'Numbering topology',
      tessellation: 'Tessellating display surfaces',
      validation: 'Validating native entities',
      encoding: 'Encoding scene',
    }
    async function poll() {
      try {
        const event = await client.query<CadActivity>({ op: 'build-activity', base, attempt })
        if (disposed || event.attempt !== attempt || event.revision !== base) return
        if (event.stage === 'feature' && event.node) markBuilding(event.node)
        const stage = stages[event.stage] + (event.node ? ' · ' + label(event.node) : '')
        if (last !== stage) {
          last = stage
          track((current) => current && { ...current, stage })
          note('r' + base + ' · ' + stage)
        }
      } catch {
        /* The construct reply owns the terminal state, including cancellation. */
      }
      if (!disposed) timer = window.setTimeout(poll, 450)
    }
    timer = window.setTimeout(poll, 320)
    return () => {
      disposed = true
      clearTimeout(timer)
    }
  }, [attempt, base])
  async function cancelBuild() {
    if (!attempt || task?.pending) return
    track((t) => t && { ...t, pending: true })
    note('Cancellation requested')
    try {
      await client.query({ op: 'cancel-build', attempt })
    } catch (e) {
      track((t) => t && { ...t, pending: false })
      if ((e as { error?: string }).error !== 'inactive') issue(e)
    }
  }
  function prepare(stage?: string) {
    track((t) =>
      stage
        ? { operation: 'Geometry view', stage, started: t?.started || performance.now() }
        : t?.operation === 'Geometry view'
          ? undefined
          : t,
    )
  }
  const items = scene?.entities[level] || []
  const surface = scene?.dimension === 3 ? 'boundary' : 'domain'
  const highlight =
    level === 'point' || (scene?.dimension === 1 && level === 'boundary')
      ? 'point'
      : level === 'edge' || (scene?.dimension === 2 && level === 'boundary') || scene?.dimension === 1
        ? 'curve'
        : 'face'
  const displayed =
    level === 'domain'
      ? picked.filter((i) => !absent.has(i))
      : level === 'object'
        ? picked.filter((i) => !currentMask.object.includes(i))
        : picked
  const visual = scene ? viewIds(scene, level, picked) : []
  const renderedSelection = scene ? viewIds(scene, level, displayed) : []
  function note(text: string) {
    log((a) => [now() + ' · ' + text, ...a.slice(0, 39)])
  }
  function issue(e: unknown) {
    const text = feedback(e)
    fail(text)
    note(text)
  }
  useEffect(() => {
    if (!error) return
    const h = setTimeout(() => fail(''), 6000)
    return () => clearTimeout(h)
  }, [error])
  function parameterRows() {
    return snap.parameters.map(({ name, expr, descr }) => ({ name, expr, descr: descr || '' }))
  }
  function openSheet(name?: string) {
    const current = rows ?? parameterRows()
    if (name && current.length >= 64) return issue('The current limit is 64 parameters.')
    write(
      name
        ? [...current, { name, expr: '', descr: '' }]
        : current.length
          ? current
          : [{ name: '', expr: '', descr: '' }],
    )
    report('')
    showSheet(true)
  }
  function disarm() {
    if (role) epoch.current++
    arm('')
    replace('')
  }
  function reveal(id: string, nodes = snap.nodes) {
    const ancestors: string[] = []
    let a = nodes.find((n) => n.node === id)
    const arrangement = logical ? composition(nodes).parent : undefined
    while (a?.parent) {
      const ancestor: string = arrangement?.get(a.node) || a.parent
      ancestors.push(ancestor)
      a = nodes.find((n) => n.node === ancestor)
    }
    collapse((old) => old.filter((x) => !ancestors.includes(x) && nodes.some((n) => n.node === x)))
  }
  function change(fn: (l: Layout) => void, gesture?: symbol | false) {
    update((prev) => {
      const b = structuredClone(prev.book)
      fn(b.layouts[b.current])
      return editLayout(prev, b, gesture)
    })
  }
  function activate(p: Panel) {
    setActive(p)
    if (layout.max !== p) change((l) => show(l, p), false)
  }
  function openAnalysis(incoming?: AnalysisDraft) {
    if (scientific?.area !== 'Results' && !route({ area: 'Results' })) return
    setAnalysisDock((dock) => ({ visible: true, incoming: incoming ?? dock?.incoming }))
    activate('data')
  }
  function openMeasurements() {
    setAnalysisDock((dock) => dock?.visible ? { ...dock, visible: false } : dock)
    activate('data')
  }
  // The evaluator is session-local. Recreate the view from prepared, saved inputs
  // once, independently of the user's preference for rebuilding after CAD edits.
  // Moving between property editors keeps the same target. An archive takes priority.
  const geometryWanted = useRef(true)
  const openedModel = useRef(false)
  function restorePreparedGeometry() {
    if (!info?.ready || info.pending_build || running || info.sweep?.queue?.status === 'running' ||
        locked || reviewed) return
    const target = geometries.find((entry) => entry.component === info.component)
    if (target) void build(target.node, base, false, snap, false, true)
  }
  function updateWorkspace(area?: string) {
    if (area === 'Results') {
      geometryWanted.current = false
      if (!asset && lastResult && lastResult.layer.run === run) showAsset(lastResult.layer)
      return
    }
    // Study can retain a field layer. A standalone report disappears when
    // leaving Results, so resume the prepared geometry even during startup.
    if (area !== 'Study' || activeReport) returnToGeometry()
  }
  function returnToGeometry() {
    geometryWanted.current = true
    showAsset(undefined)
    if (asset || activeReport || (!scene && (scientific?.area === 'Results' || scientific?.area === 'Study')))
      restorePreparedGeometry()
  }
  useEffect(() => {
    if (openedModel.current || !info) return
    openedModel.current = true
    if (base !== initial.revision || asset || scene || restoredReport ||
        scientific?.area === 'Results') return
    restorePreparedGeometry()
  }, [info])
  function rememberEditor(opener?: string) {
    const mesh = asset && !asset.source && meshView.current
    const plot = asset?.source && lastResult?.layer.run === asset.run && lastResult.layer.artifact === asset.artifact &&
      sameQuantity(lastResult.layer.source, asset.source) ? lastResult : undefined
    editorOrigin.current = {
      parent: editorOrigin.current, context: scientific, focus, panel: active,
      revision: base, build: scene?.build, level, picked, chosen, range: rangeStart.current,
      object: treeObject, run, layer: plot?.layer ?? asset,
      meshView: mesh && mesh.layer.run === asset?.run && mesh.layer.artifact === asset.artifact &&
        mesh.layer.worst === asset.worst ? mesh : undefined,
      opener,
    }
  }
  function returnFromEditor() {
    inputProblem('')
    setDirty(false)
    setBoundaryDraft(undefined)
    previewEmitter(undefined)
    resetDraft((n) => n + 1)
    navigationTick.current++
    disarm()
    const origin = editorOrigin.current
    editorOrigin.current = origin?.parent
    restoredOpener.current = origin?.opener
    if (origin && byId(origin.focus) && (!origin.context?.node || byId(origin.context.node))) {
      const sameRevision = origin.revision === base
      set(origin.level, sameRevision && origin.build === scene?.build ? origin.picked : [])
      if (sameRevision) {
        chooseNodes(origin.chosen)
        rangeStart.current = origin.range
        showTreeObject(origin.object)
      }
      select(origin.focus)
      reveal(origin.focus)
      openScience(origin.context)
      if (origin.context?.area === 'Results' || origin.layer?.source || (sameRevision && origin.layer)) {
        inspectRun(origin.run)
        if (origin.layer && origin.meshView) meshReturn.current = { layer: origin.layer, view: origin.meshView }
        showAsset(origin.layer)
        geometryWanted.current = false
      } else updateWorkspace(origin.context?.area)
      activate(origin.panel)
      if (!origin.opener) requestAnimationFrame(() =>
        document.querySelector<HTMLElement>('[role=tree] [aria-selected=true]')?.focus(),
      )
      return
    }
    if (!scientific || !info) return
    const owner = info.species?.find((item) => item.node === (scientific.species ||
      info.rows.find((row) => row.node === scientific.node)?.species_interface))
    const target = owner && byId(owner.node) || (scientific.node && byId(byId(scientific.node)?.parent || ''))
    if (target && areaOf(target.kind) === scientific.area) {
      select(target.node)
      reveal(target.node)
    }
    if (scientific.input !== 'solver') set(level)
    openScience({ area: scientific.area, family: owner ? 'tds' : scientific.family,
      node: target && areaOf(target.kind) === scientific.area ? target.node : undefined })
    requestAnimationFrame(() => document.querySelector<HTMLElement>('[role=tree] [aria-selected=true]')?.focus())
  }
  function go(id: string, fresh?: CadNode, field?: string, opener?: string) {
    if (byId(id)?.kind === 'params') {
      openSheet()
      return false
    }
    if (!fresh && dirty && scientific?.node === id) return true
    if (!fresh && !resolveDraft()) return false
    navigationTick.current++
    const target = fresh || byId(id)
    if (target) {
      const area = areaOf(target.kind)
      if (!fresh) {
        restoredOpener.current = undefined
        if (opener || (scientific?.area === 'Results' && area !== 'Results')) rememberEditor(opener)
        else editorOrigin.current = undefined
      }
      const family = target.kind.match(
        /^(?:physics\.)?(ec|es|ht|spf|solid|tds|pde|cd|acpr|plate|beam|shell|mf|cir|optics)(?:\.|$)/,
      )?.[1]
      openScience(area ? { area, node: id, family, field } : undefined)
      updateWorkspace(area)
    }
    chooseNodes([])
    chooseBase([])
    rangeStart.current = ''

    disarm()
    reveal(id)

    if (id !== focus || kind) describe(undefined)
    select(id)
    insert('')
    filter('')
    rename('')
    activate('inspect')
    return true
  }
  function edit(k: string, value: Fields[string]) {
    const selectionReset: Fields = (kind || node.kind) === 'geom.setsel' && k === 'level'
      ? { sets: [], subtract_sets: [] } : {}
    draft((prev) => ({ ...prev, [key]: { ...prev[key], ...selectionReset, [k]: value } }))
  }
  const choices = Object.fromEntries(
    Object.entries(fields).filter(
      ([k, v]) => typeof v === 'string' && lib?.fields.some((p) => p.key === k && p.editor === 'choice'),
    ),
  ) as Record<string, string>
  const choiceKey = JSON.stringify(choices)
  useEffect(() => {
    let live = true
    if (busy || scientific) return
    client
      .query<Library>({ op: 'library', base, node: node.node, kind: kind || null, choices })
      .then((l) => {
        if (live) describe(l)
      })
      .catch((e) => {
        if (live) issue(e)
      })
    return () => {
      live = false
    }
  }, [key, base, choiceKey, busy, scientific])
  useEffect(() => {
    if (scene) views.current[frameKey(scene)] = capture(scene, currentMask, appearance)
  }, [scene, currentMask, appearance])
  useEffect(() => {
    const { cadDisplay: _, ...layout } = book as typeof book & { cadDisplay?: unknown }
    const common = {
      ...layout,
      display: precision,
      inspection,
      cad: { folded, automatic: auto, sequence: !logical },
    }
    const activeViews = Object.fromEntries(
      Object.entries(views.current).filter(([k]) =>
        snap.nodes.some((n) => n.kind === 'component' && n.node === k),
      ),
    )
    const flowPreference = { project: initial.project, flowDrafts: flowEdits, analysisVisible: analysisDock?.visible,
      analysisOpenInResults: analysisDock?.visible && scientific?.area === 'Results',
      analysis, circuitView, responseView, nativeMeshReference, lesson: lesson ?? stored?.lesson }
    const payload = JSON.stringify({
      ...common,
      cadDisplay: {
        ...flowPreference,
        active: scene?.component ?? geom?.component,
        axes: style.axes,
        views: activeViews,
        muted,
        mode: style.mode,
        edges: style.edges,
        result: lastResult,
        meshReference,
        optical, doseView, fieldPreferences, particleView,
        reportRun: scientific?.area === 'Results' && !asset ? reportJob?.run : undefined,
        showResult: !!(asset?.source && lastResult?.layer.run === asset.run),
      },
    })
    const fits = new TextEncoder().encode(payload).length <= 32768
    const compact = JSON.stringify({ ...common, cadDisplay: flowPreference })
    currentPreference.current = fits ? payload : new TextEncoder().encode(compact).length <= 32768
      ? compact : JSON.stringify(common)
    const id = setTimeout(() => {
      if (!fits)
        note(
          'Display overrides exceed the project preference budget. They will last for this session only.',
        )
      flushPreference().catch(issue)
    }, 400)
    return () => clearTimeout(id)
  }, [
    book,
    folded,
    auto,
    logical,
    inspection,
    scene,
    currentMask,
    appearance,
    muted,
    style,
    snap,
    precision,
    geom,
    asset,
    lastResult,
    meshReference,
    nativeMeshReference,
    optical, doseView, fieldPreferences, particleView,
    reportJob?.run,
    scientific?.area,
    flowEdits,
    analysisDock?.visible,
    analysis,
    circuitView, responseView,
    lesson,
  ])
  async function refresh(next?: string, committed = false, confirmed = false) {
    const s = await client.query<CadSnapshot>({ op: 'snapshot' })
    if (
      !committed &&
      (dirty || (s.revision !== base && (Object.keys(drafts).length || rows !== undefined)))
    ) {
      if (!confirmed) {
        askDiscard(true)
        return
      }
      draft({})
      write(undefined)
      resetDraft((v) => v + 1)
    }
    latest.current = s.revision
    setSnap(s)
    inputProblem('')
    setDirty(false)
    review(undefined)
    const current = s.nodes.find((n) => n.node === (next || node.node)) || s.nodes[0]
    if (current.kind !== 'params' && !sheet) go(current.node, current)
    reveal(current.node, s.nodes)
    epoch.current++
    return s
  }
  async function saveChange(change: Change, final_build?: string) {
    const request = { base, change, final_build }
    const preview = await client.query<{ plan: string }>({ op: 'model-preview', ...request })
    track((t) => t && { ...t, stage: 'Saving validated revision' })
    return client.query<{ focus: string; revision: number }>({
      op: 'model-commit',
      ...request,
      key: uid(),
      plan: preview.plan,
    })
  }
  async function commit(change?: Change, direction: 'undo' | 'redo' = 'undo',
                        completion?: (issue?: string) => void) {
    if (
      dirty &&
      ![
        'define',
        'assign',
        'configure-trace',
        'configure-solver',
        'configure-coupling',
        'configure-motion',
        'configure-time',
        'configure-dynamics',
        'configure-eigen',
        'configure-frequency',
        'flow-backend',
        'configure-optics',
      ].includes(change?.op || '') &&
      !resolveDraft()
    )
      return
    if (locked) {
      issue('Finish or cancel construction before saving edits.')
      return
    }
    wait(true)
    track({
      operation: 'Model revision',
      stage: change
        ? 'Validating changes'
        : direction === 'redo'
          ? 'Restoring edit'
          : 'Restoring previous revision',
      started: performance.now(),
    })
    fail('')
    report('')
    try {
      const start = performance.now()
      let next: string | undefined
      if (change) {
        const pending = [
          'assign',
          'interface',
          'define',
          'remove-input',
          'configure-solver',
          'configure-coupling',
          'configure-trace',
          'configure-flow',
          'flow-backend',
          'configure-solid',
          'configure-motion',
          'change-study',
          'configure-time',
          'configure-dynamics',
          'configure-eigen',
          'configure-frequency',
          'configure-optics',
        ].includes(change.op)
          ? info?.pending_build
          : undefined
        const result = await saveChange(change, pending)
        next = result.focus
        if (change.op === 'flow-backend') {
          editFlow(change.study)
          await flushPreference().catch(issue)
        }
      } else await client.query({ op: 'model-history', direction, base, key: uid() })
      if (change?.op === 'parameters') {
        write(undefined)
        showSheet(false)
        next = node.node
      }
      if (change?.op === 'insert' || change?.op === 'configure')
        draft((prev) => {
          const d = { ...prev }
          delete d[key]
          return d
        })
      searchTree('')
      showBodies(false)
      const togglePhysics = (change?.op === 'enable' || change?.op === 'disable') && !!info?.physics_lifecycle?.[change.node]
      if (togglePhysics && scientific?.area === 'Study' && info?.study) next = info.study
      const updated = await refresh(next, true)
      if (updated && scientific?.input === 'solver' && change &&
          ['configure-solver', 'configure-flow', 'flow-backend', 'configure-trace', 'configure-optics'].includes(change.op)) {
        openScience(scientific)
      }
      if (change?.op === 'configure-sweep') editSweep(change.study)
      flag('')
      set(level)
      if (scene && updated && !updated.nodes.some((n) => n.node === scene.component)) {
        display(undefined)
        compare([])
        camera.current = undefined
      }
      const changed =
        updated?.nodes.filter(
          (n) => n.kind === 'geometry' && byId(n.node)?.construction !== n.construction,
        ) || []
      if (
        !change &&
        changed.length === 1 &&
        changed[0].component !== geom?.component &&
        updated?.nodes.some((n) => n.parent === changed[0].node && n.editable)
      ) {
        next = changed[0].node
        go(next)
      }
      if (
        updated &&
        (!change ||
          [
            'delete',
            'delete-features',
            'reorder',
            'duplicate',
            'earlier',
            'later',
            'rename',
            'disable',
            'enable',
            'transfer',
          ].includes(change.op))
      ) {
        const id = updated.nodes.find((n) => n.node === (next || node.node))?.node || updated.nodes[0].node
        requestAnimationFrame(() =>
          document.querySelector<HTMLButtonElement>('[data-id="' + id + '"]')?.focus(),
        )
      }
      const input = togglePhysics || (change &&
        [
          'assign',
          'interface',
          'define',
          'remove-input',
          'prepare',
          'wizard',
          'configure-solver',
          'configure-coupling',
          'configure-trace',
          'configure-flow',
          'flow-backend',
          'configure-solid',
          'configure-motion',
          'change-study',
          'configure-time',
          'configure-dynamics',
          'configure-eigen',
          'configure-frequency',
          'configure-optics',
        ].includes(change.op))
      carried.current = input && updated?.revision === base + 1 && reviewed && scene && info?.build && info.inventory
        ? { scene, revision: updated.revision, prepared: info.build, inventory: info.inventory }
        : null
      if (change?.op === 'clear-mesh') {
        showAsset(undefined)
        selectRun('')
        openScience({ area: 'Mesh' })
      }
      if (change?.op === 'remove-input')
        openScience({ area: areaOf(byId(change.node)?.kind || '') || scientific?.area || 'Physics' })
      if (auto && !input && updated && !attempt && change?.op !== 'component') {
        const feature = updated.nodes.find((n) => n.node === (next || focus))
        const container = updated.nodes.find((n) => n.node === feature?.parent)
        const target =
          change && feature?.editable && feature.enabled && container?.kind === 'geom.workplane'
            ? feature
            : updated.nodes.find(
                (n) => n.kind === 'geometry' && n.component === (feature?.component || geom?.component),
              ) ||
              changed[0] ||
              updated.nodes.find((n) => n.kind === 'geometry' && n.component === scene?.component)
        if (
          target &&
          (target.editable ||
            updated.nodes.some((n) => n.parent === target.node && n.enabled && n.editable))
        ) {
          const compatible = spatial(updated)
          void build(
            target.node,
            updated.revision,
            false,
            updated,
            !!contexts.length &&
              compatible.length > 1 &&
              compatible.length <= 3 &&
              compatible.includes(target),
          )
        } else if (
          !target ||
          target.component === scene?.component ||
          !updated.nodes.some((n) => n.node === scene?.component)
        ) {
          display(undefined)
          camera.current = undefined
        }
      }
      note(
        (change?.op || 'Compensating revision') +
          ' · r' +
          latest.current +
          ' saved · ' +
          Math.round(performance.now() - start) +
          ' ms',
      )
      completion?.()
    } catch (e) {
      completion?.(feedback(e))
      if ((e as { error?: string })?.error === 'no-change') {
        if (change?.op === 'configure') draft((old) => ({ ...old, [key]: {} }))
        if (sheet) {
          showSheet(false)
          write(undefined)
        }
      } else if (sheet) report(feedback(e))
      else if (scientific) {
        inputProblem(feedback(e))
        note(feedback(e))
      } else issue(e)
    } finally {
      wait(false)
      track((t) => (t?.operation === 'Model revision' ? undefined : t))
    }
  }
  function spatial(model: CadSnapshot) {
    return model.nodes.filter(
      (n) =>
        n.kind === 'geometry' &&
        n.dimension === '3D' &&
        model.nodes.some((f) => f.parent === n.node && f.enabled && f.editable),
    )
  }
  const spatialTargets = spatial(snap)
  async function build(target?: string, revision = base, operand = false, model = snap, together = false,
                       restoring = false) {
    if (!target || attempt || busy) return
    if (!operand) disarm()
    const start = performance.now(),
      id = uid()
    working(id)
    markBuilding(target)
    const targetNode = model.nodes.find((n) => n.node === target)
    const operation = restoring ? 'Restore geometry' : together
      ? 'Build together'
      : operand
        ? 'Build inputs'
        : targetNode?.kind === 'geometry'
          ? 'Build all'
          : 'Build selected'
    track({
      operation,
      stage: (targetNode?.label || 'Native geometry') + ' · r' + revision,
      started: start,
    })
    note(operation + ' · r' + revision)
    flag('')
    fail('')
    try {
      const group = together ? spatial(model).filter((n) => n.node !== target) : []
      if (group.length > 2 || (together && !spatial(model).some((n) => n.node === target)))
        throw Error('Select two or three populated 3D components.')
      const b = await client.query<Build>({ op: 'construct', base: revision, target, attempt: id })
      const companions: Build[] = []
      for (const peer of group) {
        if (latest.current !== revision) return
        const attempt = uid()
        working(attempt)
        markBuilding(peer.node)
        track({ operation: 'Build together', stage: peer.label + ' · r' + revision, started: start })
        const other = await client.query<Build>({
          op: 'construct',
          base: revision,
          target: peer.node,
          attempt,
        })
        if (
          other.revision !== b.revision ||
          other.project !== b.project ||
          other.dimension !== 3 ||
          other.local ||
          !other.final
        )
          throw Error('Incompatible build')
        companions.push(other)
      }
      if (latest.current !== b.revision || (restoring && !geometryWanted.current)) return
      const problems: string[] = []
      const restoreView = (result: Build) => {
        const saved =
          views.current[frameKey(result)] ??
          (!result.local
            ? (views.current[result.component] ??
              (scene?.component === result.component && !scene.local
                ? views.current[frameKey(scene)]
                : undefined))
            : undefined)
        const view = reapply(result, saved)
        if (!saved && document.documentElement.dataset.tutorial === 'twin-driver' &&
            info?.ready && !info.pending_build && result.project === client.project &&
            result.component === info.component && result.topology === info.topology) {
          view.mask.boundary = radiationFaces(result, info.rows)
        }
        problems.push(...view.unresolved.map((item) => label(result.component) + ' · ' + item))
        return view
      }
      const activeView = restoreView(b)
      const others: Record<string, Mask> = {}
      const fades: Record<string, Appearance> = {}
      for (const peer of companions) {
        const other = restoreView(peer)
        others[peer.build] = other.mask
        fades[peer.build] = other.appearance
      }
      const destinationScope = cameraScope(b, !!companions.length)
      if (!scene || scope !== destinationScope) camera.current = poses.current.get(destinationScope)
      epoch.current++
      pick([])
      warnView(problems)
      if (problems.length) note('Review unresolved display settings · ' + problems.join(', '))
      setMask(activeView.mask)
      candidates([])
      setLevel(operand ? 'object' : b.dimension === 2 ? 'domain' : 'boundary')
      track(undefined)
      showTreeObject('')
      measure(false)
      alpha(activeView.appearance)
      openLens('')
      compare(companions)
      appearances.current = fades
      mask(others)
      mute((old) =>
        activeView.mask.isolation
          ? companions.map((peer) => peer.component)
          : old.filter((id) => id !== b.component && model.nodes.some((n) => n.node === id)),
      )
      display(b)
      for (const evaluated of [b, ...companions]) {
        for (const warning of evaluated.messages) note(label(evaluated.component) + ' · ' + warning)
      }
      if (!operand && !restoring && !layout.hidden.includes('data') && !analysisDock?.visible)
        openMeasurements()
      note(
        'r' +
          revision +
          ' · ' +
          (b.final ? 'Final union' : byId(target)?.label) +
          ' · ' +
          Math.round(performance.now() - start) +
          ' ms',
      )
    } catch (e) {
      if (latest.current === revision && (!restoring || geometryWanted.current)) {
        const problem = e as { error?: string; details?: { node?: string } }
        if (problem.error !== 'cancelled') flag(problem.details?.node || target)
        issue(e)
      }
    } finally {
      working('')
      track((t) => (t?.operation === 'Geometry view' ? t : undefined))
    }
  }
  function set(level: Level, ids: number[] = []) {
    chooseNodes([])
    rangeStart.current = ''
    epoch.current++
    showTreeObject('')
    if (level !== 'point') measure(false)
    if (level === 'edge' || (level === 'boundary' && scene?.dimension === 2))
      setStyle((s) => (s.edges ? s : { ...s, edges: true }))
    if (level !== 'object') disarm()
    setLevel(level)
    pick(ids)
    candidates([])
    typeIds('')
  }
  function resolveHits(ids: number[], window = false) {
    if (!scene || (!live && !assigning)) return []
    if (scene.dimension === 1 && level === 'object')
      return collectGroups(ids, items, window).filter((id) => !currentMask.object.includes(id))
    if (highlight !== 'face' || level === surface) return ids
    const domains = (
      scene.dimension === 2 ? ids : collectGroups(ids, scene.entities.domain, window)
    ).filter((i) => !absent.has(i))
    return level === 'object'
      ? collectGroups(domains, items, window).filter((i) => !currentMask.object.includes(i))
      : domains
  }
  function hit(ids: number[], intent: Intent, box: boolean, window: boolean) {
    const matched = resolveHits(ids, window)
    if (measuring && level === 'point' && !box) {
      if (matched.length)
        pick((old) => (old.length === 1 && old[0] !== matched[0] ? [old[0], matched[0]] : [matched[0]]))
      return
    }
    if (role) {
      if (busy) return
      if (!readyOperands || level !== 'object') return issue('Build inputs before picking operands.')
      if (!matched.length) return
      if (!box && matched.length !== 1)
        return issue('Multiple objects share this hit. Choose an entry in the tree.')
      const refs = matched.map((n) => scene!.entities.object[n - 1].owners)
      if (refs.some((x) => x.length !== 1)) return issue('Unresolved object. Choose an entry in the tree.')
      assign(
        role,
        refs.map((a) => a[0]),
      )
      return
    }
    chooseNodes([])
    rangeStart.current = ''
    showTreeObject('')
    candidates(box ? [] : matched)
    pick((prev) => combine(prev, box ? matched : matched.slice(0, 1), intent))
  }
  function cycle() {
    if ((live || assigning) && hits.length) pick([hits[(hits.indexOf(picked.at(-1)!) + 1) % hits.length]])
  }
  function startInsert(k: string) {
    fail('')
    disarm()
    if (kind !== k) describe(undefined)
    insert(k)
    filter('')
  }
  function find() {
    menu({ title: 'Commands & features', x: innerWidth / 2 - 245, y: 80, search: true })
  }
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (
        document.querySelector('dialog[open]') ||
        sheet ||
        popup ||
        deleting ||
        relocate ||
        discard ||
        e.defaultPrevented
      )
        return
      const editing =
        e.target instanceof HTMLElement &&
        !!e.target.closest('input,textarea,select,[contenteditable=true]')
      if (e.key === 'Escape' && !editing && !role && attempt) {
        void cancelBuild()
        return
      }
      if (e.key === 'Escape' && !editing && kind && !role) {
        go(node.node)
        return
      }
      if (e.key === 'Escape' && role) {
        disarm()
        return
      }
      if (e.key === 'Escape' && !editing && chosen.length) {
        set(level)
        return
      }
      if (e.key === 'F1' || e.key === 'F9') {
        e.preventDefault()
        invoke(e.key === 'F9' ? 'solve' : 'reference')
      }
      if (e.key === 'F7' || e.key === 'F8') {
        e.preventDefault()
        invoke(e.key === 'F7' ? 'selected' : 'all')
      }
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault()
        find()
      }
      if ((e.ctrlKey || e.metaKey) && !e.altKey && !editing && ['z', 'y'].includes(e.key.toLowerCase())) {
        e.preventDefault()
        invoke(e.shiftKey || e.key.toLowerCase() === 'y' ? 'redo' : 'undo')
      }
    }
    window.addEventListener('keydown', keys)
    return () => window.removeEventListener('keydown', keys)
  })
  const actual = kind || node.kind
  const needSupport = lib?.fields.some((p) => p.key === 'points' || p.key === 'face' || p.key === 'edges')
  const previous = (kind ? node : parent)?.node
  const siblings = snap.nodes.filter((n) => n.parent === previous && n.enabled && n.editable)
  const prev = kind ? siblings.at(-1) : siblings[siblings.findIndex((n) => n.node === node.node) - 1]
  // Copy native coordinates only inside a common component and coordinate frame.
  const position = ['x', 'y', 'z'].filter((k) => lib?.fields.some((p) => p.key === k && p.unit === 'LEN'))
  const anchor =
    live &&
    level === 'point' &&
    picked.length === 1 &&
    scene &&
    scene.component === geom?.component &&
    position.length === scene.dimension &&
    (scene.local ? previous === byId(scene.target)?.parent : previous === geom?.node)
      ? items.find((i) => i.number === picked[0])
      : undefined
  const exprs = Object.fromEntries(
    (lib?.fields || [])
      .filter((p) => p.editor === 'expr')
      .map((p) => [p.key, String(fields[p.key] ?? p.value)])
      .filter(([, v]) => v !== ''),
  )
  const evaluation = useQuantities(
    client,
    Object.keys(exprs).length && !busy && !scientific && lib?.revision === base
      ? { base, node: node.node, kind: kind || null, choices, expressions: exprs }
      : undefined,
  )
  const problem = evaluation?.error
  const evalErrors = evaluation?.data?.issues
  const partition = actual === 'geom.partition'
  const boolean = partition || ['geom.difference', 'geom.union', 'geom.intersection'].includes(actual)
  const readyOperands =
    live && !!scene && scene.target === prev?.node && scene.component === geom?.component
  function operands(k: string): string[] {
    return (fields[k] ?? lib?.fields.find((p) => p.key === k)?.value ?? []) as string[]
  }
  function assign(k: string, refs: string[]) {
    if (busy || lib?.revision !== base) return
    const valid = lib?.fields.find((p) => p.key === k)?.choices || []
    if (refs.some((id) => !valid.some((o) => o.id === id)))
      return issue('This object is unavailable in the current sequence.')
    if (
      (actual === 'geom.difference' || partition) &&
      refs.some((id) => operands(k === 'input' ? 'tools' : 'input').includes(id))
    )
      return issue('Remove the object from the other group before reassigning it.')
    if (replacement && (role !== k || refs.length !== 1))
      return issue('Choose one replacement in the active group.')
    if (replacement && refs[0] !== replacement && operands(k).includes(refs[0]))
      return issue('This object is already in the group.')
    const current = operands(k)
    const next = replacement ? current.map((v) => (v === replacement ? refs[0] : v)) : [...current, ...refs]
    edit(k, [...new Set(next)])
    replace('')
  }
  function beginPick(k: string, old = '') {
    set('object')
    depth(false)
    arm(k)
    replace(old)
    activate('view')
    if (!readyOperands && prev) void build(prev.node, base, true)
  }
  const marks = new Map<string, string>()
  if (boolean)
    for (const id of operands('input')) marks.set(id, actual === 'geom.difference' ? 'Base' : 'Input')
  if (actual === 'geom.difference' || partition)
    for (const id of operands('tools')) marks.set(id, partition ? 'Cutter' : 'Tool')
  function facesFor(ids: string[]) {
    if (!scene) return []
    return viewIds(
      scene,
      'object',
      scene.entities.object.filter((o) => o.owners.some((id) => ids.includes(id))).map((o) => o.number),
    )
  }
  const preview = boolean && readyOperands && level === 'object' && (!!role || !!marks.size)
  function saveFeature() {
    if (
      pendingBase ||
      unavailable.length ||
      locked ||
      !lib ||
      lib.revision !== base ||
      problem ||
      Object.keys(evalErrors || {}).length
    )
      return
    const values = Object.fromEntries(lib.fields.map((p) => [p.key, fields[p.key] ?? p.value]))
    const support = needSupport ? scene?.build : null
    commit(
      kind
        ? { op: 'insert', kind, parent: node.node, fields: values, support }
        : { op: 'configure', node: node.node, fields: values, support },
    )
  }
  const label = (id: string) => byId(id)?.label || 'Historical feature'
  const links = (ids: string[]) =>
    ids.map((id) => (
      <button key={id} onClick={() => go(id)}>
        {label(id)}
      </button>
    ))
  const blank = (
    <div className="pad">
      {geometries.length ? (
        <>
          <h3>Components</h3>
          <div className="row wrap">{geometries.map(g =>
            <button key={g.node} onClick={() => go(g.node)}>
              {label(g.component!)} · {g.dimension}
            </button>)}</div>
          <h4>Add a component</h4>
        </>
      ) : <>
        <h3>New model</h3>
        <p>Add a component to draw or import geometry.</p>
      </>}
      <div className="row dimensionChoices">
        {(['1D', '2D', '2Daxi', '2Dsurf', '3D'] as const).map((d) => (
          <button key={d} className="primary" onClick={() => commit({ op: 'component', dimension: d })}>
            <Plus />
            {d === '2Daxi' ? 'Axisymmetric' : d === '2Dsurf' ? 'Shell surface' : d} component
          </button>
        ))}
      </div>
    </div>
  )
  const param = snap.nodes.find((n) => n.kind === 'params')!
  const subject = byId(popup?.context || '') || node
  const container =
    popup?.context && !subject.component
      ? undefined
      : subject.kind === 'geom.workplane' || subject.kind === 'geometry'
        ? subject
        : snap.nodes.find((n) => n.node === subject.parent && n.kind === 'geom.workplane') ||
          snap.nodes.find((n) => n.kind === 'geometry' && n.component === subject.component) ||
          geom
  const targetGeom =
    snap.nodes.find((n) => n.kind === 'geometry' && n.component === subject.component) || geom
  const needMenu =
    !!container &&
    (chosen.length > 1 ||
      (!!popup &&
        (popup.search ||
          !!popup.context ||
          popup.group === 'Geometry' ||
          popup.group === 'Create' ||
          popup.group === 'Project')))
  useEffect(() => {
    if (!needMenu || !container) return
    let ok = true
    client
      .query<Library>({ op: 'library', node: container.node, base })
      .then((r) => {
        if (ok) list(r)
      })
      .catch((e) => {
        if (ok) issue(e)
      })
    return () => {
      ok = false
    }
  }, [needMenu, container?.node, base])
  function startFromTree(k: string) {
    if (!container) return
    const multi = chosen.length > 1 && ['geom.difference', 'geom.union', 'geom.intersection'].includes(k)
    if (
      multi &&
      (chosen.length > 32 ||
        chosen.some((id) => byId(id)?.parent !== container.node || !byId(id)?.enabled) ||
        !chosen.includes(subject.node))
    ) {
      return issue('Choose up to 32 inputs in the same geometry or sketch.')
    }
    const dest = container.node + '/' + k
    if (multi && drafts[dest] && Object.keys(drafts[dest]).length)
      return issue('This operation already has a draft. Open it from Geometry and apply or reset it first.')
    if (!go(container.node)) return
    startInsert(k)
    if (multi) {
      set('object')
      if (k === 'geom.difference') chooseBase(chosen)
      else draft((old) => ({ ...old, [dest]: { input: chosen } }))
    }
  }
  const creation =
    catalog?.node === container?.node && catalog?.revision === base && container
      ? features(catalog.kinds, startFromTree)
      : []
  const unavailable =
    boolean && lib && lib.node === node.node
      ? [...new Set([...baseChoices, ...marks.keys()])].filter(
          (id) => !lib.fields.find((p) => p.key === 'input')?.choices.some((c) => c.id === id),
        )
      : []
  const pendingBase = kind === 'geom.difference' && baseChoices.length > 0
  function chooseTree(id: string, toggle: boolean, range: boolean, visible: string[]) {
    if (role) {
      assign(role, [id])
      return
    }
    const n = byId(id)
    if (!n) return
    const origin = rangeStart.current || chosen[0] || focus
    const multiple = toggle || range
    if (multiple && (!n.editable || (chosen.length && byId(origin)?.component !== n.component)))
      return issue('Select features within one component.')
    let ids = [id]
    if (range && visible.includes(origin) && byId(origin)?.parent === n.parent) {
      const [a, b] = [visible.indexOf(origin), visible.indexOf(id)].sort((l, r) => l - r)
      ids = visible.slice(a, b + 1).filter((v) => {
        const f = byId(v)
        return f?.parent === n.parent && f.editable && f.enabled
      })
      if (toggle) ids = [...chosen, ...ids]
    } else if (toggle) ids = chosen.includes(id) ? chosen.filter((v) => v !== id) : [...chosen, id]
    ids = [...new Set(ids)]
    if (!ids.length) {
      set(level)
      return
    }
    if (!go(ids.includes(id) ? id : ids.at(-1)!)) return
    if (n.editable) {
      const objects =
        live && scene
          ? scene.entities.object.filter((o) => o.owners.some((v) => ids.includes(v))).map((o) => o.number)
          : []
      if (multiple) set('object', objects)
      else {
        if (level === 'object' || level === 'domain' || chosen.length > 1) set(level)
        showTreeObject(visibility.has(id) ? id : '')
      }
      chooseNodes(ids)
      rangeStart.current = range && ids.includes(origin) ? origin : ids.includes(id) ? id : ids[0]
    } else showTreeObject('')
  }
  function fold(n: CadNode, closed: boolean, branch = false) {
    const ids = new Set([n.node])
    if (branch) {
      for (const child of snap.nodes) {
        let p = graph?.parent.get(child.node) || child.parent
        while (p && p !== n.node) p = graph?.parent.get(p) || byId(p)?.parent || null
        if (p) ids.add(child.node)
      }
    }
    collapse((old) => (closed ? [...new Set([...old, ...ids])] : old.filter((i) => !ids.has(i))))
  }
  function focusField(id: string, selected = subject) {
    go(selected.node)
    if (id === 'renameFeature') rename(selected.label)
    requestAnimationFrame(() => {
      const el = document.getElementById(id)
      if (el instanceof HTMLDetailsElement) {
        el.open = true
        el.querySelector('input')?.select()
      } else el?.focus()
    })
  }
  function viewAction(gesture: Gesture) {
    activate('view')
    requestAnimationFrame(() => {
      if (!viewCommand.current?.(gesture)) issue('Wait for the geometry view to finish loading.')
    })
  }
  const destinationsMenu: Action[] = geometries.map((g) => ({
    id: 'destination-' + g.node,
    group: 'Choose destination',
    title: label(g.component!) + ' / ' + g.label + ' · ' + g.tag,
    Icon: Boxes,
    run: () => go(g.node),
  }))
  function route(context: Context) {
    const sameSolver =
      context.input === 'solver' && scientific?.input === 'solver' && scientific.node === context.node
    if (!sameSolver && !resolveDraft()) return false
    if (!sameSolver) {
      restoredOpener.current = undefined
      if ((context.input && context.input !== 'monitor') || context.duplicate || context.retarget) {
        if (context.input !== 'solver' || scientific?.input !== 'solver') rememberEditor(context.opener)
      } else editorOrigin.current = undefined
    }
    navigationTick.current++
    const component = info?.component || geom?.component
    const anchorKind = context.area === 'Mesh' ? 'mesh' : 'materials'
    const target = context.node || context.species
    const anchor =
      (target ? byId(target) : undefined) ||
      (context.area === 'Study' && info?.study ? byId(info.study) :
        context.area === 'Physics' && component ? byId(component) :
        context.area === 'Mesh' || context.area === 'Materials'
          ? snap.nodes.find((n) => n.parent === component && n.kind === anchorKind)
          : snap.nodes.find((n) => n.kind ===
              (context.area === 'Results' ? 'results' : context.area === 'Definitions' ? 'global' :
                context.area === 'Project' ? 'root' : undefined)))
    if (anchor) {
      select(anchor.node)
      reveal(anchor.node)
    }
    chooseNodes([])
    disarm()
    insert('')
    updateWorkspace(context.area)
    openScience(context)
    activate('inspect')
    if (context.input === 'solver' && info) {
      requestAnimationFrame(() => {
        const editor = document.getElementById(solverDestination(info))
        if (!editor) return
        if (editor instanceof HTMLDetailsElement) {
          editor.open = true
          editor
            .querySelectorAll<HTMLDetailsElement>(':scope > details[data-equation]')
            .forEach((entry) => {
              if (!context.node || entry.dataset.equation === context.node) entry.open = true
            })
        }
        const fields = Array.from(editor.querySelectorAll<HTMLElement>('input, select')).filter(
          (field) => field.matches(':enabled') && field.getClientRects().length > 0,
        )
        const target =
          fields.find(
            (field) =>
              !context.node ||
              field.closest('[data-equation]')?.getAttribute('data-equation') === context.node,
          ) ||
          fields[0] ||
          editor
        target.focus({ preventScroll: true })
        target.scrollIntoView({ block: 'nearest' })
      })
    }
    return true
  }
  function returnToPlot() {
    if (!lastResult?.layer.run || !route({ area: 'Results' })) return
    inspectRun(lastResult.layer.run)
    showAsset(lastResult.layer)
    activate('view')
  }
  function meshLayer(job: Job): Layer | undefined {
    if (job.status === 'completed' && job.intent.op === 'mesh' && job.result?.artifact)
      return { project: client.project, revision: job.revision, run: job.run, artifact: job.result.artifact,
        nativeMesh: job.result.foam_mesh ? 'OpenFOAM' : undefined,
        topology: job.intent.topology, component: job.intent.component, source: null }
  }
  useEffect(() => {
    if (!meshFollow || meshFollow.run !== info?.mesh || run !== meshFollow.run ||
        scientific?.area !== 'Mesh' || meshFollow.navigation !== navigationTick.current) return
    const request = new AbortController()
    client.query<Job>({ op: 'run', run: meshFollow.run }, request.signal).then(job => {
      if (request.signal.aborted || meshFollow.navigation !== navigationTick.current || job.revision !== latest.current) return
      const layer = meshLayer(job)
      if (layer) {
        showAsset(layer)
        activate('view')
        if (job.result?.foam_mesh && nativeMeshReference?.filter &&
          nativeMeshReference.topology === job.intent.topology &&
          nativeMeshReference.component === job.intent.component)
          reviewNativeMesh(job.run)
      }
      followMesh(undefined)
    }).catch(error => { if (!request.signal.aborted) issue(error) })
    return () => request.abort()
  }, [client, info?.mesh, meshFollow, nativeMeshReference, run, scientific?.area])
  async function submit(op: 'compute' | 'generate-mesh' | 'stop' | 'solve-sweep-case', index?: number) {
    if (!info || pending.current) return false
    if (op === 'compute' && solveIssue) {
      issue(solveIssue)
      return false
    }
    if (op === 'generate-mesh' && (gate || info.mesh_issue)) {
      issue(why || meshReason(info.mesh_issue) || 'Mesh is unavailable.')
      return false
    }
    if (op === 'solve-sweep-case' && (gate || !info.solver || info.pending_build)) return false
    if (
      (op === 'compute' || op === 'generate-mesh') &&
      !route({ area: op === 'generate-mesh' ? 'Mesh' : 'Study' })
    )
      return false
    pending.current = true
    let navigation = navigationTick.current
    send(true)
    try {
      const key = uid()
      let revision = base
      if (op !== 'stop' && info.pending_build) {
        revision = (await saveChange({ op: 'prepare', build: info.pending_build })).revision
        await refresh(undefined, true)
        if (navigationTick.current === navigation + 1) navigation++
      }
      const response = await client.query<{ run: string }>(
        op === 'compute'
          ? info.foam
            ? { op: 'solve-foam', base: revision, key, study: info.study! }
            : info.route === 'optics'
              ? { op: 'trace-rays', base: revision, key, study: info.study! }
              : { op, base: revision, key, mesh: info.mesh!, study: info.study! }
          : op === 'stop'
            ? { op, run: running!.run, key }
            : op === 'solve-sweep-case'
              ? { op, base: revision, key, case: index!, study: info.study! }
              : { op, base: revision, key, component: info.component },
      )
      if (op !== 'stop' && navigationTick.current === navigation) {
        selectRun(response.run)
        if (op === 'compute') setAutoPlotRun(response.run)
        if (op === 'generate-mesh' && (info.foam ||
          (meshReference?.topology === info.inventory && meshReference?.component === info.component)))
          followMesh({ run: response.run, navigation })
      }
      if (op === 'solve-sweep-case') {
        const refreshed = await client.query<Info>({ op: 'science', base: revision })
        if (latest.current === revision) publish({ base: revision, info: refreshed })
      }
      reload((t) => t + 1)
      return true
    } catch (e) {
      issue(e)
      reload((t) => t + 1)
      return false
    } finally {
      send(false)
      pending.current = false
    }
  }
  async function controlSweep(action: ControlSweep['action'], study: string) {
    if (pending.current || locked || (action === 'run' || action === 'resume') && (gate || !info?.solver || info.pending_build))
      return
    pending.current = true
    send(true)
    try {
      await client.query({ op: 'control-sweep', action, study, base, key: uid() })
    } catch (e) {
      issue(e)
    } finally {
      pending.current = false
      send(false)
      reload((value) => value + 1)
    }
  }
  async function calculateDose(sources: DoseSelection) {
    if (pending.current || locked || running || unapplied) return false
    const navigation = navigationTick.current
    pending.current = true
    send(true)
    try {
      const response = await client.query<{ run: string }>({
        op: 'particle-dose', base, key: uid(), ...sources,
      })
      if (navigation === navigationTick.current) inspectRun(response.run)
      return true
    } catch (e) {
      issue(e)
      return false
    } finally {
      pending.current = false
      send(false)
      reload((value) => value + 1)
    }
  }
  async function openCaseRepair(run: string) {
    const sequence = ++caseRequest.current
    const navigation = navigationTick.current
    const anchor = document.activeElement
    try {
      const review = await client.query<CaseReview>({ op: 'sweep-review', run })
      if (sequence !== caseRequest.current || navigation !== navigationTick.current || review.build.revision !== latest.current) return
      setCaseDrafts(drafts => ({
        ...drafts, [run]: drafts[run] ? refreshRepair(drafts[run], review) : { review, node: review.rows[0].node, selections: {} },
      }))
      if (anchor instanceof HTMLElement) caseAnchor.current = anchor
      setCaseRun(run)
      activate('inspect')
    } catch (e) {
      if (sequence === caseRequest.current && navigation === navigationTick.current) issue(e)
    }
  }
  function closeCaseRepair(run = caseRun) {
    if (!run) return
    setCaseDrafts((drafts) => {
      const next = { ...drafts }
      delete next[run]
      return next
    })
    setCaseRun((current) => current === run ? undefined : current)
    if (caseRun === run && scientific?.area === 'Study') {
      activate('inspect')
      requestAnimationFrame(() => caseAnchor.current?.focus({ preventScroll: true }))
    }
  }
  function editCaseRepair(value?: CaseRepair) {
    if (value) setCaseDrafts((drafts) => ({ ...drafts, [value.review.run]: value }))
    else closeCaseRepair()
  }
  async function saveCaseRepair() {
    if (!caseRepair || locked || pending.current) return
    const { review, selections } = caseRepair
    pending.current = true
    send(true)
    try {
      const picked: Record<string, [number, ...number[]]> = {}
      for (const [node, [first, ...rest]] of Object.entries(selections)) {
        if (first !== undefined) picked[node] = [first, ...rest]
      }
      await client.query({ op: 'save-sweep-repair', run: review.run, base, key: uid(), previous: review.version,
        selections: picked,
      })
      closeCaseRepair(review.run)
    } catch (e) {
      if ((e as Problem)?.error === 'stale-case-repair') {
        try {
          const latestReview = await client.query<CaseReview>({ op: 'sweep-review', run: review.run })
          const sameGeometry = latestReview.build.packet === review.build.packet && latestReview.build.revision === latest.current
          if (sameGeometry && latestReview.version > review.version) {
            setCaseDrafts(drafts => drafts[review.run] ? {
              ...drafts, [review.run]: refreshRepair(drafts[review.run], latestReview),
            } : drafts)
          } else issue(e)
        } catch (refreshError) {
          issue(refreshError)
        }
      } else issue(e)
    } finally {
      pending.current = false
      send(false)
    }
  }
  const gate = locked || unapplied || !!running || !info?.ready
  const why = flowEditor
    ? 'Apply or discard the OpenFOAM solver draft in Study.'
    : unapplied
    ? 'Apply or discard pending model edits before building or solving.'
    : !info?.ready
      ? 'Build final geometry'
      : running
        ? 'Attempt ' + running.status
        : locked
          ? 'Busy'
          : undefined
  const solveIssue =
    why ||
    info?.diagnostics[0] ||
    (!info?.study ? 'Create a study.' :
      !info.solver ? info.foam
        ? 'Check the study’s OpenFOAM Foundation installation in Solver Manager.'
        : info.route === 'optics' ? 'Native optical backend unavailable.' : 'Elmer unavailable.'
      : info.route !== 'optics' && !info.foam && !info.mesh
        ? 'Generate a matching mesh.'
        : undefined)
  const area = areaOf(subject.kind)
  const inputRow = info?.rows?.find((r) => r.node === subject.node)
  const family = subject.kind.match(
    /^(?:physics\.)?(ec|es|ht|spf|solid|tds|pde|cd|acpr|plate|beam|shell|mf|cir|optics)(?:\.|$)/,
  )?.[1]
  const inputs: Action[] = (info?.assignments || []).filter((spec) =>
    !info?.species || !spec.kind.startsWith('tds.') ||
    ['tds.tp', 'tds.conc', 'tds.flux', 'tds.sym', 'tds.reac'].includes(spec.kind) ||
    spec.kind === 'tds.init' && !!info.time,
  ).map((s) => ({
    id: 'input-' + s.kind,
    group: areaOf(s.kind),
    title: s.kind === 'material' ? 'Assign material…' : s.kind === 'mesh.size' ? 'Global size' :
      s.title,
    Icon: symbol(s.kind),
    off: locked,
    run: () => {
      const dualSpecies = s.kind.startsWith('tds.') ? info?.species : undefined
      const species = dualSpecies?.find((item) =>
        item.node === (scientific?.species || info?.rows.find((r) => r.node === subject.node)?.species_interface ||
          subject.node))?.node
      const existing = (!s.level || s.kind.endsWith('.init') || s.kind === 'mesh.bl') &&
        info?.rows.find((r) => r.kind === s.kind && (!dualSpecies || r.species_interface === species))
      if (existing) go(existing.node, undefined, undefined, 'input-' + s.kind)
      else
        route({
          area: areaOf(s.kind),
          input: s.kind,
          family: species ? 'tds' : undefined,
          species,
          node:
            popup?.viewport && s.kind === 'material'
              ? info?.rows.find(
                  (r) =>
                    r.kind === 'material' &&
                    !r.review &&
                    r.selection?.entities.length === picked.length &&
                    picked.every((id) => r.selection?.entities.includes(id)),
                )?.node
              : undefined,
          openLibrary: s.kind === 'material',
        })
    },
  }))
  const physicsFeatures = (group: string) =>
    inputs.filter((action) => {
      const spec = info?.assignments.find((entry) => 'input-' + entry.kind === action.id)
      if (!spec || action.group !== 'Physics') return false
      const source = spec.kind === 'shell.pressure' || /load|source|gravity|\.vf$|\.ecd$|\.ncd$|\.scd$|\.scharge$|\.efc$/.test(spec.kind)
      return group === 'Loads and Sources'
        ? source
        : !source &&
            (group === 'Boundary Conditions' ? spec.level === 'boundary' : spec.level !== 'boundary')
    })
  const physicsGroups = ['Domain Features', 'Boundary Conditions', 'Loads and Sources']
  const openPhysics = (mode: 'interfaces' | 'couplings') => {
    if (resolveDraft()) {
      setPhysicsError('')
      pickPhysics(mode)
    }
  }
  const canDetachGraphics = !!(asset || scene) &&
    !(scientific?.area === 'Study' && caseRepair?.review.build.revision === base) &&
    !(scientific?.area === 'Results' && !asset && (reportJob?.result?.dose || reportJob?.result?.optical))
  const actions: Action[] = [
    ...projectCommands(locked, returnToManager),
    ...(inputRow?.kind === 'local.size'
      ? [
          {
            id: 'toggle-size',
            title: subject.enabled ? 'Disable' : 'Enable',
            group: 'Edit',
            Icon: Power,
            off: locked,
            run: () => commit({ op: subject.enabled ? 'disable' : 'enable', node: subject.node }),
          },
        ]
      : []),
    ...(inputRow && ['material', 'local.size', 'mesh.distribution'].includes(inputRow.kind)
      ? [
          {
            id: 'copy-input',
            title: 'Duplicate',
            group: 'Edit',
            Icon: Copy,
            off: locked,
            run: () => route({ area, node: subject.node, duplicate: true }),
          },
        ]
      : []),
    ...(inputRow?.selection && (inputRow.assignment || inputRow.review)
      ? [
          {
            id: 'retarget-input',
            title: 'Reassign',
            group: 'Edit',
            Icon: Pencil,
            off: locked,
            run: () => route({ area, node: subject.node, retarget: true }),
          },
        ]
      : []),
    ...Object.entries(names)
      .filter(([key]) => !['jobs', 'data'].includes(key))
      .map(([key, title]) => ({
        id: 'panel-' + key,
        group: 'View',
        title: 'Show ' + title,
        Icon: PanelLeft,
        run: () => activate(key as Panel),
      })),
    {
      id: 'detach-graphics',
      group: 'View',
      title: 'Open graphics in new window',
      Icon: ExternalLink,
      off: !canDetachGraphics,
      run: () => graphicsWindow.current?.open(),
    },
    ...['Composition', 'History', 'Bodies'].map((id, i) => ({
      id: 'tree-' + id,
      title: ['Feature tree', 'Build sequence', 'Bodies'][i],
      group: 'View',
      Icon: Box,
      run: () => {
        switchTree(i === 1 ? 'History' : 'Composition')
        showBodies(i === 2)
        searchTree('')
        set(level)
        activate('tree')
      },
    })),
    {
      id: 'toggle-physics',
      title: (subject.enabled ? 'Disable ' : 'Enable ') + subject.label,
      group: 'Physics',
      Icon: subject.enabled ? EyeOff : Eye,
      off: locked,
      run: () => void commit({ op: subject.enabled ? 'disable' : 'enable', node: subject.node }),
    },
    {
      id: 'remove-science',
      title: inputRow?.kind === 'local.size' ? 'Delete local size' : 'Remove ' + subject.label,
      group: 'Edit',
      Icon: Trash2,
      off: locked,
      run: () => treeCommand(subject.node, 'delete'),
    },
    {
      id: 'close-project',
      title: 'Close project',
      group: 'Project',
      Icon: X,
      off: locked,
      hint: running ? 'Jobs continue independently' : 'Return to the launcher',
      run: () => returnToManager(),
    },
    {
      id: 'properties',
      title: 'Project properties',
      group: 'Project',
      Icon: FolderOpen,
      run: () => route({ area: 'Project' }),
    },
    {
      id: 'wizard',
      title: 'Model Wizard',
      group: 'Project',
      Icon: SquareFunction,
      off: locked || snap.nodes.some((n) => n.kind.startsWith('physics.') || n.kind === 'study'),
      hint: 'Choose dimension, physics and study.',
      run: () => route({ area: 'Model Wizard' }),
    },
    ...(!info?.ready
      ? [
          {
            id: 'input-material',
            title: 'Assign material…',
            group: 'Materials',
            Icon: symbol('material'),
            off: true,
            hint: why,
            run: () => route({ area: 'Materials' }),
          },
        ]
      : []),
    ...inputs,
    ...(info?.add_second_species ? [{
      id: 'add-second-species',
      title: 'Add second dissolved species',
      group: 'Physics',
      Icon: Plus,
      off: locked,
      run: () => { void commit({ op: 'interface', kind: 'tds', second_species: true }) },
    }] : []),
    {
      id: 'add-physics-picker',
      title: 'Add Physics…',
      group: 'Physics',
      Icon: Plus,
      off: locked || !info,
      run: () => openPhysics('interfaces'),
    },
    {
      id: 'add-coupling-picker',
      title: 'Add Multiphysics Coupling…',
      group: 'Physics',
      Icon: Network,
      off: locked || !info?.interfaces.some((item) => item.kind.startsWith('mp.')),
      run: () => openPhysics('couplings'),
    },
    ...physicsGroups.map((group): Action => ({
      id: 'physics-' + group.toLowerCase().replaceAll(' ', '-'),
      group: 'Physics',
      title: group,
      Icon: SquareFunction,
      off: !physicsFeatures(group).length || locked,
      hint: why,
      run: () => menu({ group, title: group, x: popup?.x ?? 400, y: popup?.y ?? 54 }),
    })),
    ...(info?.interfaces || []).map((i): Action => ({
      id: 'add-' + i.kind,
      title:
        i.kind === 'freq'
          ? 'Create frequency-domain study'
          : i.kind === 'eigen'
            ? 'Create eigenfrequency study'
            : i.kind === 'time'
              ? 'Create time-dependent study'
              : i.kind === 'stationary'
                ? 'Create stationary study'
                : 'Add ' + i.title,
      group: ['stationary', 'time', 'eigen', 'freq', 'raytrace'].includes(i.kind) ? 'Study' : 'Physics',
      Icon: symbol(
        ['stationary', 'time', 'eigen', 'freq', 'raytrace'].includes(i.kind)
          ? 'study'
          : 'physics.' + i.kind,
      ),
      off: locked,
      run: () => {
        void commit({ op: 'interface', kind: i.kind })
      },
    })),
    {
      id: 'physics',
      title: 'Physics Settings',
      group: 'Physics',
      Icon: Thermometer,
      run: () => route({ area: 'Physics' }),
    },
    {
      id: 'library',
      title: 'Check assignments',
      group: 'Materials',
      Icon: Layers,
      run: () => route({ area: 'Materials' }),
    },
    {
      id: 'input-define',
      title: 'Variable or function',
      group: 'Definitions',
      Icon: SquareFunction,
      off: !info?.ready || locked,
      hint: why,
      run: () => route({ area: 'Definitions', input: 'define' }),
    },
    {
      id: 'mesh',
      title: 'Mesh settings',
      group: 'Mesh',
      Icon: Grid3X3,
      run: () => route({ area: 'Mesh' }),
    },
    {
      id: 'generate',
      title: 'Build mesh',
      group: 'Mesh',
      Icon: Grid3X3,
      off: gate || !!info?.mesh_issue,
      hint: why || meshReason(info?.mesh_issue),
      run: () => submit('generate-mesh'),
    },
    {
      id: 'clear-mesh',
      title: 'Clear mesh',
      group: 'Mesh',
      Icon: Trash2,
      off: gate || !info?.mesh,
      hint: 'Require a new mesh build. Historical artifacts remain in Results.',
      run: () => {
        const mesh = snap.nodes.find((n) => n.kind === 'mesh')
        if (mesh) void commit({ op: 'clear-mesh', node: mesh.node })
      },
    },
    {
      id: 'export-mesh',
      title: 'Export mesh · NPZ',
      group: 'Mesh',
      Icon: Copy,
      off: !info?.mesh,
      run: async () => {
        if (!info?.mesh) return
        try {
          const j = await client.query<Job>({ op: 'run', run: info.mesh })
          if (j.result?.artifact) download(await client.original(j.run, j.result.artifact), j.run + '.npz')
        } catch (e) {
          issue(e)
        }
      },
    },
    {
      id: 'hide-mesh',
      title: 'Hide mesh',
      group: 'Mesh',
      Icon: Eye,
      off: !asset || !!asset.source,
      run: returnToGeometry,
    },
    {
      id: 'view-mesh',
      title: 'Show mesh',
      group: 'Mesh',
      Icon: Eye,
      off: !info?.mesh,
      hint: info?.mesh ? 'Current computational mesh' : 'Generate a matching mesh',
      run: async () => {
        if (!info?.mesh || !route({ area: 'Mesh' })) return
        selectRun(info.mesh)
        const navigation = navigationTick.current
        try {
          const j = await client.query<Job>({ op: 'run', run: info.mesh })
          if (navigation === navigationTick.current && base === latest.current)
            showAsset(meshLayer(j))
        } catch (e) {
          issue(e)
        }
      },
    },
    {
      id: 'preflight',
      title: 'Preflight',
      group: 'Study',
      Icon: Check,
      run: () => {
        if (route({ area: 'Study' })) reload((t) => t + 1)
      },
    },
    {
      id: 'solver-settings',
      title: 'Configure solver',
      group: 'Study',
      Icon: Network,
      hint: !info?.study
        ? 'Create a study to configure its solver'
        : running
          ? 'Solver settings are read-only while a job is active'
          : undefined,
      run: () => {
        if (!info?.study) {
          if (route({ area: 'Study' })) issue('Create a study to configure its solver.')
          return
        }
        const node =
          info.settings?.find((entry) => entry.node === focus)?.node ||
          (scientific?.input === 'solver' ? scientific.node : undefined)
        route({ area: 'Study', input: 'solver', node })
      },
    },
    {
      id: 'monitor',
      title: 'Jobs and monitors',
      group: 'Study',
      Icon: ChartLine,
      off: !info?.runs.length,
      run: () => {
        if (route({ area: 'Study', input: 'monitor' })) {
          const selected = info?.runs.find((row) => row.run === run)
          inspectRun(running?.run || selected?.run || info?.runs[0]?.run || '')
        }
      },
    },
    {
      id: 'solve',
      title: 'Solve',
      group: 'Study',
      Icon: Play,
      off: !!solveIssue,
      hint: solveIssue || 'F9',
      run: () => submit('compute'),
    },
    {
      id: 'stop',
      title: 'Request stop',
      group: running?.op === 'mesh' ? 'Mesh' : 'Study',
      Icon: Square,
      off: !running || sending || running.status === 'stopping',
      run: () => submit('stop'),
    },
    {
      id: 'results',
      title: 'Results and attempts',
      group: 'Results',
      Icon: ChartLine,
      run: () => route({ area: 'Results' }),
    },
    {
      id: 'add-result',
      title: 'Add result',
      group: 'Results',
      Icon: Plus,
      run: () => {
        if (scientific?.area !== 'Results' && !route({ area: 'Results' })) return
        browse(true)
        activate('tree')
      },
    },
    {
      id: 'open-analysis',
      title: 'Engineering Analysis',
      group: 'Results',
      Icon: SquareFunction,
      run: () => openAnalysis(),
    },
    {
      id: 'restore-result-view',
      title: 'Return to inspected plot',
      group: 'Results',
      Icon: History,
      off: !lastResult || !!asset,
      run: returnToPlot,
    },
    {
      id: 'geometry-view',
      title: 'Show geometry',
      group: 'View',
      Icon: Boxes,
      run: () => {
        if (scientific?.area === 'Results' && targetGeom) go(targetGeom.node)
        else returnToGeometry()
      },
    },
    {
      id: 'undo-layout',
      title: 'Undo layout',
      group: 'View',
      Icon: Undo2,
      off: !journal.past.length,
      run: () => update((j) => travel(j)),
    },
    {
      id: 'redo-layout',
      title: 'Redo layout',
      group: 'View',
      Icon: Redo2,
      off: !journal.future.length,
      run: () => update((j) => travel(j, true)),
    },
    {
      id: 'refresh',
      title: 'Refresh',
      group: 'Project',
      Icon: RefreshCw,
      off: locked,
      run: () => refresh().catch(issue),
    },
    {
      id: 'image',
      title: 'Export viewport PNG',
      group: 'Project',
      Icon: Download,
      off: !scene,
      run: () => viewAction({ snapshot: true }),
    },
    {
      id: 'saved',
      title: 'Save & reopen guide',
      group: 'Project',
      Icon: Check,
      run: () => activate('help'),
    },
    {
      id: 'history',
      title: 'Saved revisions',
      group: 'Project',
      Icon: History,
      run: () => activate('history'),
    },
    {
      id: 'paramfile',
      title: 'Import or export parameters',
      group: 'Project',
      Icon: FileInput,
      run: () => openSheet(),
    },
    {
      id: 'undo',
      title: 'Undo',
      group: 'Edit',
      Icon: Undo2,
      off: !snap.can_undo || locked,
      run: () => commit(),
      hint: snap.can_undo ? 'Ctrl Z' : 'No earlier model edit',
    },
    {
      id: 'redo',
      title: 'Redo',
      group: 'Edit',
      Icon: Redo2,
      off: !snap.can_redo || locked,
      run: () => commit(undefined, 'redo'),
      hint: snap.can_redo ? 'Ctrl Shift Z or Ctrl Y' : 'Undo a model edit first',
    },
    {
      id: 'edit',
      title: 'Edit ' + subject.label,
      group: 'Edit',
      Icon: Pencil,
      run: () => go(subject.node),
    },
    { id: 'rename', title: 'Rename', group: 'Edit', Icon: Pencil, run: () => focusField('renameFeature') },
    {
      id: 'uses',
      title: 'Inspect dependencies',
      group: 'Edit',
      Icon: Network,
      run: () => focusField('usesFeature'),
    },
    {
      id: 'component',
      title: 'Component',
      group: 'Geometry',
      Icon: Plus,
      run: () => go(snap.nodes[0].node),
    },
    {
      id: 'params',
      title: 'Parameters',
      group: 'Definitions',
      Icon: SquareFunction,
      run: () => openSheet(),
    },
    {
      id: 'geometry',
      title: 'Geometry',
      group: 'Geometry',
      Icon: Boxes,
      off: !targetGeom,
      run: () => targetGeom && go(targetGeom.node),
    },
    {
      id: 'selected',
      title: 'Build selected · F7',
      group: 'Geometry',
      Icon: Hammer,
      off: !subject.editable || !subject.enabled || !!attempt || busy,
      run: () => build(subject.node),
    },
    {
      id: 'all',
      title: 'Build all · F8',
      group: 'Geometry',
      Icon: Box,
      off: !targetGeom || !!attempt || busy,
      run: () => {
        const together =
          !!contexts.length &&
          spatialTargets.length > 1 &&
          spatialTargets.length <= 3 &&
          !!targetGeom &&
          spatialTargets.includes(targetGeom)
        const active =
          together && !popup?.context
            ? spatialTargets.find((n) => n.component === scene?.component)
            : undefined
        return build(active?.node || targetGeom?.node, base, false, snap, together)
      },
    },
    {
      id: 'cancel',
      title: 'Cancel build',
      group: 'Geometry',
      Icon: Square,
      off: !attempt || task?.pending,
      run: cancelBuild,
    },
    {
      id: 'selection',
      title: 'Selection · ' + picked.length,
      group: 'View',
      Icon: MousePointer2,
      run: () => activate('jobs'),
    },
    ...(scene?.final && live && picked.length && !role
      ? [
          {
            id: 'name-pick',
            title: 'Create named selection…',
            group: 'Definitions',
            Icon: MousePointer2,
            run: () => {
              activate('jobs')
              requestAnimationFrame(() =>
                document.querySelector<HTMLInputElement>('input[aria-label="Selection name"]')?.focus(),
              )
            },
          },
        ]
      : []),
    { id: 'measure', title: 'Measurements', group: 'View', Icon: Focus, run: openMeasurements },
    {
      id: 'fit',
      title: 'Fit geometry',
      group: 'View',
      Icon: Focus,
      off: !scene,
      run: () => viewAction({ orient: 'Fit' }),
    },
    {
      id: 'edges',
      title: style.edges ? 'Hide edges' : 'Show edges',
      group: 'View',
      Icon: Eye,
      off: !scene,
      run: () => setStyle({ ...style, edges: !style.edges }),
    },
    {
      id: 'reset-view',
      title: 'Reset view',
      group: 'View',
      Icon: Focus,
      off: !scene,
      run: () => {
        showEverything()
        views.current = {}
        poses.current.clear()
        appearances.current = {}
        alpha(solid())
        setStyle(initialStyle)
        saveInspection({ ...inspection, sections: {} })
        viewAction({ orient: scene?.local ? 'XY' : 'Iso', project: true })
      },
    },
    {
      id: 'show',
      title: 'Show all objects',
      group: 'View',
      Icon: Eye,
      off: !scene,
      run: () => {
        showEverything()
        setStyle({ ...style, visible: true })
      },
    },
    ...(guide ? [{
      id: 'lesson', title: 'Tutorial guide', group: 'Help', Icon: BookOpen,
      run: () => activate('help'),
    }] : []),
    {
      id: 'reference',
      title: 'CAD reference & shortcuts',
      group: 'Help',
      Icon: CircleHelp,
      run: () => activate('help'),
    },
    { id: 'log', title: 'Diagnostics', group: 'Help', Icon: PanelLeft, run: () => activate('messages') },
  ]
  const destinations = snap.nodes.filter((n) => n.kind === 'geometry' && n.component !== subject.component)
  if (subject.transferable && destinations.length)
    actions.push({
      id: 'transfer',
      group: 'Sequence',
      title: 'Move or copy to geometry…',
      Icon: ArrowRightLeft,
      off: locked,
      run: () => {
        transferFeature(subject)
        chooseDestination(
          destinations.find(
            (n) => n.dimension === subject.dimension && n.unit === byId(subject.parent!)?.unit,
          )?.node || destinations[0].node,
        )
      },
    })
  if (subject.kind === 'component')
    actions.push({
      id: 'delete',
      group: 'Sequence',
      title: 'Delete component',
      Icon: Trash2,
      off: locked,
      hint: 'Del',
      run: () => askDelete(subject),
    })
  if (subject.editable)
    for (const op of [
      'earlier',
      'later',
      'duplicate',
      subject.enabled ? 'disable' : 'enable',
      'delete',
    ] as const) {
      actions.push({
        id: op,
        group: 'Sequence',
        title:
          op === 'delete' && chosen.length > 1 && chosen.includes(subject.node)
            ? 'Delete selected features'
            : op[0].toUpperCase() + op.slice(1),
        Icon: {
          earlier: ArrowUp,
          later: ArrowDown,
          duplicate: Copy,
          enable: Power,
          disable: Power,
          delete: Trash2,
        }[op],
        off:
          locked ||
          (logical &&
            graph?.parent.get(subject.node) !== subject.parent &&
            ['earlier', 'later'].includes(op)),
        hint: op === 'delete' ? 'Del' : op === 'earlier' ? 'Alt ↑' : op === 'later' ? 'Alt ↓' : undefined,
        run: () => (op === 'delete' ? askDelete(subject) : void commit({ op, node: subject.node })),
      })
    }
  if (snap.nodes.some((n) => (graph?.parent.get(n.node) || n.parent) === subject.node))
    for (const closed of [false, true]) {
      actions.push({
        id: closed ? 'collapse' : 'expand',
        title: closed ? 'Collapse branch' : 'Expand branch',
        Icon: closed ? ChevronRight : ChevronDown,
        group: 'View',
        run: () => fold(subject, closed, true),
      })
    }
  const linked = new Set(
    inspectable ? items.filter((x) => picked.includes(x.number)).flatMap((x) => x.owners) : [],
  )
  const visibility = new Map<string, boolean>()
  if (scene && live)
    for (const obj of scene.entities.object) {
      const faces = viewIds(scene, 'object', [obj.number])
      if (faces.length)
        for (const id of obj.owners)
          visibility.set(
            id,
            currentMask.object.includes(obj.number) ||
              obj.down.every((d) => absent.has(d)) ||
              faces.every((x) => currentMask.boundary.includes(x) && scene.dimension === 3),
          )
    }
  const states = new Map<string, string>()
  for (const g of geometries) {
    const current = [scene, ...contexts].find((b) => b?.component === g.component && b?.final)
    const phase = current ? (current.prefix === g.construction ? 'Built' : 'Outdated') : 'Not built'
    states.set(g.node, phase)
    if (g.component) states.set(g.component, phase)
  }
  if (scene && !scene.final) states.set(scene.target, live ? 'Built' : 'Outdated')
  if (attempt && building) {
    states.set(building, 'Building')
    const component = byId(building)?.component
    if (component) states.set(component, 'Building')
  }
  if (failedNode) {
    states.set(failedNode, 'Build failed')
    const component = byId(failedNode)?.component
    if (component) states.set(component, 'Build failed')
  }
  if (info?.ready) {
    for (const r of info.rows)
      states.set(r.node, r.kind === 'local.size' ? 'Local size' : r.review ? 'Outdated' : 'Configured')
    for (const n of snap.nodes) {
      const op = n.kind === 'mesh' ? 'mesh' : n.kind === 'study' || n.kind === 'results' ? 'solve' : ''
      if (!op) continue
      const current = info.runs.find((r) => r.op === op && r.rev === base)
      states.set(
        n.node,
        running?.op === op
          ? 'Running'
          : current?.status === 'failed'
            ? 'Build failed'
            : op === 'mesh' && info.mesh
              ? 'Built'
              : current?.status === 'completed'
                ? 'Solved'
                : info.diagnostics.length
                  ? 'Incomplete'
                  : 'Configured',
      )
    }
  }
  function showEverything() {
    for (const saved of Object.values(views.current)) {
      if (Array.isArray(saved?.references)) {
        saved.references = saved.references.filter((ref) => Array.isArray(ref) && ref[3])
        delete saved.isolation
      }
    }
    warnView([])
    applyMask(clearMask())
    mask({})
    mute([])
  }
  function applyMask(value: Mask) {
    epoch.current++
    candidates([])
    setMask(value)
    setStyle((prev) => (prev.visible ? prev : { ...prev, visible: true }))
  }
  function toggleVisibility(id: string) {
    if (!visibility.has(id))
      return issue('Build the feature or select an object in the current view first.')
    if (!scene) return
    const objects = scene.entities.object.filter((o) => o.owners.includes(id)).map((o) => o.number)
    applyMask(changeMask(scene, currentMask, 'object', objects, visibility.get(id) ? 'show' : 'hide'))
    set(level)
  }
  function maskSelection(action: 'hide' | 'isolate' | 'toggle') {
    if (!scene || !inspectable || !picked.length) return
    const key = level === 'object' || level === 'domain' ? level : 'boundary'
    const off =
      key === 'domain'
        ? picked.every((i) => absent.has(i))
        : key === 'object'
          ? picked.every((i) => currentMask.object.includes(i))
          : visual.every((i) => currentMask.boundary.includes(i))
    if (action === 'isolate') {
      mute(contexts.map((b) => b.component))
      if (level === 'boundary') setStyle((s) => ({ ...s, mode: 'Interfaces' }))
    }
    applyMask(
      changeMask(scene, currentMask, key, picked, action === 'toggle' ? (off ? 'show' : 'hide') : action),
    )
    if (action !== 'toggle') set(level)
  }
  function treeCommand(id: string, cmd: string) {
    const n = byId(id)
    if (!n || role) return
    if (cmd === 'visibility') return toggleVisibility(id)
    if (cmd === 'edit') {
      go(id)
      if (n.editable) {
        collapseGroup([])
        requestEditor(id)
      }
      return
    }
    if (cmd === 'rename') return focusField('renameFeature', n)
    if (locked) return
    if (cmd === 'delete') {
      const physics = info?.physics_lifecycle?.[id]
      if (physics || info?.rows?.some((r) => r.node === id && r.removable)) {
        removeInput({ node: id, label: n.label, revision: base, effects: physics?.effects })
        return
      }
      askDelete(n)
    }
    if (
      (chosen.length > 1 || (logical && graph?.parent.get(id) !== n.parent)) &&
      (cmd === 'earlier' || cmd === 'later')
    )
      return issue('Select one independent feature or use Build sequence for nested inputs.')
    if (cmd === 'earlier' || cmd === 'later') void commit({ op: cmd, node: id })
  }
  const visibleFaces = live ? facesFor([subject.node]) : []
  const zoomItems =
    inspectable && scene
      ? level === 'object'
        ? scene.entities.domain.filter((x) =>
            items.some((o) => picked.includes(o.number) && o.down.includes(x.number)),
          )
        : items.filter((x) => picked.includes(x.number))
      : []
  actions.push({
    id: 'zoom-picked',
    title: 'Zoom to selection',
    group: 'View',
    Icon: Focus,
    off: !zoomItems.length,
    run: () => {
      if (!scene || !zoomItems.length) return
      const bounds = Array.from(
        { length: 6 },
        (_, i) => (i < 3 ? Math.min : Math.max)(...zoomItems.map((x) => x.bounds[i])) * scene.scale,
      )
      viewAction({ bounds })
    },
  })
  actions.push({
    id: 'reveal',
    title: 'Reveal in tree',
    group: 'View',
    Icon: Network,
    off: !linked.size,
    run: () => {
      searchTree('')
      activate('tree')
      showBodies(false)
      for (const id of linked) reveal(id)
      requestAnimationFrame(() =>
        document.querySelector<HTMLElement>('.modelRow[data-linked=true] [data-id]')?.focus(),
      )
    },
  })
  const radiation = scene && assigning && info ? radiationFaces(scene, info.rows) : []
  if (scene && radiation.length) {
    const concealed = radiation.every(face => currentMask.boundary.includes(face))
    actions.push({
      id: 'radiation-visibility',
      title: concealed ? 'Show radiation boundary' : 'Hide radiation boundary',
      Icon: Eye,
      group: 'View',
      hint: 'Toggle the outer acoustic boundary in the CAD view. The air domain stays in the calculation.',
      run: () => applyMask(changeMask(scene, currentMask, 'boundary', radiation, concealed ? 'show' : 'hide')),
    })
  }
  if (inspectable && highlight === 'face' && visual.length && !role) {
    for (const only of [false, true])
      actions.push({
        id: only ? 'only-pick' : 'hide-pick',
        title: only ? 'Isolate selection' : 'Hide selection',
        Icon: Eye,
        group: 'View',
        run: () => {
          maskSelection(only ? 'isolate' : 'hide')
        },
      })
  }
  if (visibleFaces.length && scene) {
    actions.push({
      id: 'hide',
      title: visibility.get(subject.node) ? 'Show object' : 'Hide object',
      group: 'View',
      Icon: Eye,
      run: () => toggleVisibility(subject.node),
    })
    actions.push({
      id: 'isolate',
      title: 'Isolate object',
      group: 'View',
      Icon: Focus,
      run: () => {
        mute(contexts.map((b) => b.component))
        applyMask(
          changeMask(
            scene,
            currentMask,
            'object',
            scene.entities.object.filter((o) => o.owners.includes(subject.node)).map((o) => o.number),
            'isolate',
          ),
        )
        set(level)
      },
    })
  }
  if (subject.kind === 'geom.import')
    actions.push({
      id: 'original',
      title: 'Download original CAD',
      group: 'Project',
      Icon: Download,
      run: async () => {
        try {
          const saved = await client.query<Library>({ op: 'library', base, node: subject.node })
          const asset = saved.fields.find((f) => f.key === 'file')?.value
          if (typeof asset !== 'string' || !asset) return issue('This feature has no committed asset.')
          download(await client.originalCad(base, subject.node), asset)
        } catch (e) {
          issue(e)
        }
      },
    })
  const menuActions = [...actions, ...creation, ...(!container ? destinationsMenu : [])]
    .filter((a) => {
      if (popup?.group === 'Identity') return identityAction(a)
      if (popup?.group === 'Physics' && !popup.context && !popup.search)
        return [
          'add-physics-picker',
          'add-coupling-picker',
          'physics',
          ...physicsGroups.map((group) => 'physics-' + group.toLowerCase().replaceAll(' ', '-')),
        ].includes(a.id)
      if (popup?.group && physicsGroups.includes(popup.group))
        return physicsFeatures(popup.group).includes(a)
      if (popup?.context && subject.kind === 'materials')
        return ['input-material', 'library'].includes(a.id)
      if (
        popup?.context &&
        inputRow &&
        ['material', 'local.size', 'mesh.distribution', 'mesh.bl'].includes(inputRow.kind)
      )
        return [
          'edit',
          'retarget-input',
          'copy-input',
          'toggle-size',
          'remove-science',
          'undo',
          'redo',
        ].includes(a.id)
      if (a.id === 'toggle-physics') return !!popup?.context && !!info?.physics_lifecycle?.[subject.node]
      if (a.id === 'stop' && !running) return false
      if (popup?.context && subject.kind === 'root' && a.id.startsWith('project-')) return true
      if (popup?.context && subject.kind === 'params') return a.id === 'params' || a.id === 'paramfile'
      if (popup?.context && area) {
        if (area === 'Mesh' && ['undo', 'redo'].includes(a.id)) return true
        if (a.id === 'remove-science')
          return !!info?.physics_lifecycle?.[subject.node] || !!info?.rows?.some((r) => r.node === subject.node && r.removable)
        if (['expand', 'collapse', 'edit'].includes(a.id)) return true
        if (area === 'Definitions' && a.id === 'params') return true
        if (a.group !== area) return false
        if (family && !subject.kind.startsWith('physics.')) return false
        if (family) return a.id.startsWith('input-' + family + '.') || a.id.startsWith('add-mp.') ||
          family === 'tds' && a.id === 'add-second-species'
        return true
      }
      if (a.id === 'remove-science') return false
      if (popup?.group === 'Create') return a.id.startsWith('geom.') || a.group === 'Choose destination'
      if (a.group === 'Choose destination') return !!popup?.search || popup?.group === 'Geometry'
      if (chosen.length > 1 && a.group === 'Sequence')
        return a.id === 'delete' && chosen.includes(subject.node)
      if (popup?.context && ['undo', 'redo'].includes(a.id)) return false
      if (subject.kind === 'params' && ['rename', 'uses'].includes(a.id)) return false
      if (popup?.context && !subject.component && ['selected', 'all', 'show'].includes(a.id)) return false
      if (a.id === 'cancel' && !attempt) return false
      if (popup?.viewport && picked.length && !role && !measuring) {
        if (assigning && info) {
          if (a.id === 'input-local.size') return level in info.targets
          if (a.id === 'input-mesh.distribution')
            return level === (scene?.dimension === 2 ? 'boundary' : 'edge')
          if (a.id === 'input-mesh.bl') return level === 'boundary' && picked.every(id => info.exterior.includes(id))
          if (level === 'domain') {
            if (a.id === 'input-material') return true
            if (info.assignments.some((s) => s.level === 'domain' && a.id === 'input-' + s.kind))
              return true
            if (
              info.interfaces.some(
                (i) =>
                  !['stationary', 'time', 'eigen', 'freq', 'raytrace'].includes(i.kind) &&
                  a.id === 'add-' + i.kind,
              )
            )
              return info.targets.domain.length === picked.length
          }
          if (
            level === 'boundary' &&
            picked.every((i) => info.exterior.includes(i) !== (a.id === 'input-cd.ies')) &&
            info.assignments.some((s) => s.level === 'boundary' && a.id === 'input-' + s.kind)
          )
            return true
        }
      }
      if (popup?.viewport)
        return [
          'reveal',
          'name-pick',
          'zoom-picked',
          'only-pick',
          'hide-pick',
          'selection',
          'fit',
          'edges',
          'show',
          'measure',
        ].includes(a.id)
      if (popup?.search) return true
      if (popup?.context && subject.kind === 'root')
        return ['component', 'wizard', 'properties', 'saved', 'history', 'expand', 'collapse'].includes(
          a.id,
        )
      if (popup?.context)
        return (
          ['Edit', 'Sequence', 'Model'].includes(a.group) ||
          [
            'expand',
            'collapse',
            'original',
            'hide',
            'isolate',
            'show',
            'selected',
            'all',
            'cancel',
            'params',
          ].includes(a.id) ||
          (subject.kind === 'root' && a.id === 'component') ||
          a.id.startsWith('geom.')
        )
      return (
        a.group === popup?.group ||
        (popup?.group === 'Geometry' && a.id.startsWith('geom.')) ||
        (popup?.group === 'Edit' && a.group === 'Sequence') ||
        (popup?.group === 'Project' && a.id === 'geom.import')
      )
    })
    .map((a) => {
      if (popup?.context && inputRow && a.id === 'edit') return { ...a, title: 'Edit properties' }
      const spec = info?.assignments.find((s) => a.id === 'input-' + s.kind)
      if (spec?.group) return { ...a, group: spec.group }
      if (!popup?.viewport) return a
      if (a.id === 'input-material') return { ...a, title: 'Assign material…' }
      if (a.id === 'input-local.size') return { ...a, title: 'Local size…' }
      return a
    })
  function invoke(id: string) {
    const a = actions.find((v) => v.id === id)
    if (a && !a.off) a.run()
  }
  function fade(faces: number[], name: string, group: keyof Appearance) {
    const opacity = appearance[group] ?? {}
    if (!faces.length) return null
    const values = new Set(faces.map((id) => opacity[id] || 100))
    return (
      <label className="alphaControl">
        Opacity
        <select
          aria-label={'Opacity · ' + name}
          value={values.size > 1 ? '' : opacity[faces[0]] || 100}
          onChange={(e) => {
            const next = { ...opacity },
              value = +e.target.value
            for (const id of faces)
              if (value === 100) delete next[id]
              else next[id] = value
            epoch.current++
            candidates([])
            alpha({ ...appearance, [group]: next })
            set(level)
          }}
        >
          {values.size > 1 && (
            <option disabled value="">
              Mixed
            </option>
          )}
          {[100, 80, 60, 40, 20].map((n) => (
            <option key={n} value={n}>
              {n}%
            </option>
          ))}
        </select>
      </label>
    )
  }
  const tree = (
    <div className="treeShell" data-mode={bodies ? 'Bodies' : treeMode}>
      {scientific?.area === 'Results' && <>
        <div className="result-switch">
          <button type="button" aria-pressed={!browseResults} onClick={() => browse(false)}>Model</button>
          <button type="button" aria-pressed={browseResults} onClick={() => browse(true)}>Results tree</button>
        </div>
        {browseResults && <div ref={mountResults} className="result-slot" />}
      </>}
      {!(scientific?.area === 'Results' && browseResults) && <>
      {(!logical || bodies) && <button onClick={() => invoke('tree-Composition')}>← Feature tree</button>}
      {bodies ? (
        <div className="cadTree">
          {!scene || !live ? (
            <p>Build current geometry to inspect its objects.</p>
          ) : (
            <>
              <small>
                {label(scene.component)} · r{scene.revision} · {scene.unit}
              </small>
              <h4>{scene.final ? 'Object contributions' : 'Intermediate objects'}</h4>
              {scene.entities.object.map((o) => (
                <div key={o.number} className="modelRow">
                  <button
                    aria-pressed={level === 'object' && picked.includes(o.number)}
                    onClick={() => set('object', [o.number])}
                  >
                    <Box />
                    <span>
                      {o.owners.map(label).join(', ')} ·{' '}
                      {o.down.length ? 'D' + o.down.join(', D') : 'no domains'}
                    </span>
                  </button>
                  {o.owners.length === 1 && visibility.has(o.owners[0]) && (
                    <button
                      className="treeEye"
                      title={(visibility.get(o.owners[0]) ? 'Show ' : 'Hide ') + label(o.owners[0])}
                      onClick={() => toggleVisibility(o.owners[0])}
                    >
                      {visibility.get(o.owners[0]) ? <EyeOff /> : <Eye />}
                    </button>
                  )}
                </div>
              ))}
              <h4>{scene.final ? 'Final domains' : 'Intermediate domains'}</h4>
              {scene.entities.domain.map((d) => {
                const faces = viewIds(scene, 'domain', [d.number]),
                  off =
                    absent.has(d.number) ||
                    faces.every((x) => scene.dimension === 3 && currentMask.boundary.includes(x))
                return (
                  <div key={d.number} className="bodyRow">
                    <button
                      aria-pressed={level === 'domain' && picked.includes(d.number)}
                      onClick={() => set('domain', [d.number])}
                    >
                      Domain {d.number} · {d.owners.map(label).join(', ')}
                    </button>
                    <button
                      title={(off ? 'Show' : 'Hide') + ' body ' + d.number}
                      onClick={() => {
                        applyMask(
                          changeMask(scene, currentMask, 'domain', [d.number], off ? 'show' : 'hide'),
                        )
                        set('domain')
                      }}
                    >
                      {off ? <EyeOff /> : <Eye />}
                    </button>
                    {fade([d.number], 'Body ' + d.number, 'body')}
                  </div>
                )
              })}
              <small>
                Object contributions may overlap. Hiding a contributor preserves shared domains. A domain
                eye overrides contributions. Shared interfaces use the more opaque visible side.
              </small>
            </>
          )}
        </div>
      ) : (
        <>
          {logical && (
            <small className="treeNote">
              {treeQuery ? 'Search shows history paths' : 'Drag to reorder · Ctrl / Shift to select'}
            </small>
          )}
          <ModelTree
            logical={logical}
            chosen={chosen}
            query={treeQuery}
            search={searchTree}
            nodes={treeNodes}
            focus={focus}
            folded={folded}
            fold={fold}
            marks={marks}
            linked={linked}
            visibility={visibility}
            states={states}
            locked={locked || !!role}
            command={treeCommand}
            removable={(id) => !!info?.physics_lifecycle?.[id] || !!info?.rows?.some((row) => row.node === id && row.removable)}
            moveNode={(node, anchor, side) => commit({ op: 'reorder', node, anchor, side })}
            choose={chooseTree}
            menu={(id, x, y) => {
              if (id !== focus && !chosen.includes(id) && areaOf(byId(id)?.kind || '') && !go(id)) return
              menu({ context: id, title: label(id), x, y })
            }}
          />
        </>
      )}
      </>}
    </div>
  )
  const boundaryPair = node.pair_key && scene?.pairs?.find(pair => pair.key === node.pair_key)
  const inspect = (
    <PropertyEditor>
      {editorOrigin.current?.context?.area === 'Results' && (
        <div className="pad"><button onClick={returnFromEditor}>Back to plot</button></div>
      )}
      <PropertyHeader title={kind ? lib?.kinds.find((k) => k.kind === kind)?.title || 'New feature' : node.kind === 'root' ? projectTitle : node.label} context={<>
          {kind ? 'Add to ' + label(node.component!) + ' / ' + node.label : node.tag} {node.dimension}{' '}
          {geom?.unit}{' '}
          {parent?.kind === 'geom.workplane' || (kind && node.kind === 'geom.workplane')
            ? '· local xw, yw'
            : ''}
        </>} />
      {node.kind === 'root' && !!snap.nodes.find((n) => n.kind === 'component') && blank}
      <div className="pad">
        {!kind && (
          <details id="renameFeature">
            <summary>Rename · {node.label}</summary>
            <div className="row">
              <input
                aria-label="Feature name"
                value={name}
                placeholder={node.label}
                onChange={(e) => rename(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && name.trim())
                    void commit({ op: 'rename', label: name, node: node.node })
                  if (e.key === 'Escape') {
                    e.currentTarget.closest('details')!.open = false
                    rename('')
                  }
                }}
              />
              <button
                disabled={!name || locked}
                onClick={() => commit({ op: 'rename', label: name, node: node.node })}
              >
                Rename
              </button>
            </div>
          </details>
        )}
        {chosen.length > 1 && (
          <div className="chosenFeatures">
            <div className="row wrap">
              <b>{chosen.length} features selected</b>
              <button disabled={locked} onClick={() => askDelete(byId(chosen[0])!)}>
                <Trash2 />
                Delete selected features
              </button>
              <button onClick={() => set(level)}>Clear selection</button>
            </div>
            <div>{chosen.map(label).join(' · ')}</div>
            <div className="row wrap">
              {creation
                .filter((a) => a.group === 'Boolean operations')
                .map((a) => (
                  <ActionButton key={a.id} action={a} />
                ))}
            </div>
          </div>
        )}
        {!kind && chosen.length <= 1 && (node.editable || node.kind === 'component') && (
          <div className="row wrap cadActions">
            {actions
              .filter(
                (a) =>
                  a.group === 'Sequence' &&
                  (!logical ||
                    graph?.parent.get(node.node) === node.parent ||
                    !['earlier', 'later'].includes(a.id)),
              )
              .map((a) => (
                <ActionButton key={a.id} action={a} />
              ))}
          </div>
        )}
        {node.kind === 'params' && <button onClick={() => openSheet()}>Edit parameters</button>}
        {!kind && !!lib?.kinds.length && (
          <>
            <div className="row">
              <Search />
              <input
                ref={create}
                type="search"
                aria-label="Find feature"
                placeholder="Filter features"
                value={search}
                onChange={(e) => filter(e.target.value)}
              />
            </div>
            <Palette actions={features(lib.kinds, startInsert)} search={search} />
          </>
        )}
        {kind && <button onClick={() => startInsert('')}>← Back to {node.label}</button>}
        {actual === 'geom.import' && (
          <p>
            STEP / IGES use native unit conversion. BREP coordinates use geometry units. Build to inspect
            repair and body counts.
          </p>
        )}
        {node.kind === 'geom.finalize' && <p>Form Assembly keeps each solid and its mesh separate. Build all to create matching boundary pairs under Definitions.</p>}
        {node.kind === 'pair.identity' && <>
          <p>{lib?.fields.some(property => ['rth', 'electrical_resistance'].includes(property.key))
            ? 'An areal resistance allows temperature or electric potential to jump across the paired boundaries.'
            : 'For stationary elasticity, paired boundaries can separate or transmit compression. Restrain each body and leave normal motion free at the joint.'}</p>
          {lib?.fields.some(property => property.key === 'source_heat_fraction') && <p>
            In stationary planar Joule Heating, enter an interpolation table as <code>resistanceTable(T)</code> to use the
            local temperature on the source side. Set the table units to K and Ω·m².
          </p>}
          {lib?.fields.some(property => property.key === 'tangential_contact') && <p>
            {contactMode === 'sticking' ? 'Stick while engaged restrains tangential motion across matching boundary nodes.'
              : contactMode === 'coulomb' ? 'Automatic Coulomb contact selects a single tangential state across the engaged interface.'
                : 'Sliding uses the kinetic friction coefficient and the source direction in global coordinates.'}
          </p>}
          {!!boundaryPair && boundaryPair.initial_clearance_m != null && <p>
            Initial clearance {Number(boundaryPair.initial_clearance_m.toPrecision(7))} m
          </p>}
          {live && boundaryPair && <div className="row wrap">
            <button type="button" onClick={() => set('boundary', boundaryPair.source)}>Show source side</button>
            <button type="button" onClick={() => set('boundary', boundaryPair.destination)}>Show destination side</button>
          </div>}
        </>}
        {['geom.fillet3d', 'geom.chamfer3d'].includes(actual) && (
          <p>Build the previous step to pick edges. Leave the list blank for all edges.</p>
        )}
        {anchor && (
          <button
            type="button"
            title="Copy coordinates into the draft. This does not create an associative constraint."
            onClick={() =>
              position.forEach((k, i) => edit(k, String((anchor.bounds[i] + anchor.bounds[i + 3]) / 2)))
            }
          >
            Place at vertex {anchor.number} · copy coordinates
          </button>
        )}
        {needSupport && (
          <div className="notice">
            Confirm IDs on the previous step before applying. After upstream edits, rebuild that step and
            reselect.
            <button disabled={!prev || !!attempt} onClick={() => build(prev?.node)}>
              Build previous step
            </button>
          </div>
        )}
        {unavailable.length > 0 && (
          <p className="invalid">
            Unavailable at this step · {unavailable.map(label).join(', ')}. Choose realized inputs or
            inspect the earlier build with F7.
          </p>
        )}
        {pendingBase && (
          <div className="chosenFeatures">
            <b>Choose the base to keep</b>
            <p>The other selected features become tools. Review both groups before applying.</p>
            {baseChoices.map((id) => (
              <button
                key={id}
                disabled={!!unavailable.length}
                onClick={() => {
                  draft((old) => ({
                    ...old,
                    [key]: { input: [id], tools: baseChoices.filter((i) => i !== id) },
                  }))
                  chooseBase([])
                }}
              >
                Keep {label(id)}
              </button>
            ))}
            <button onClick={() => chooseBase([])}>Choose inputs manually</button>
          </div>
        )}
        {problem && <p className="invalid">{problem}</p>}
        {boolean && (
          <div className="operandNote">
            {role
              ? replacement
                ? 'Select a replacement.'
                : partition && role === 'tools'
                  ? 'Select a work plane or curve in the Model Builder.'
                  : 'Select objects in the view or tree.'
              : 'Choose a group to pick operands.'}{' '}
            {preview
              ? 'Input preview · before operation'
              : !readyOperands
                ? 'Picking builds the input step.'
                : ''}
            {role && <button onClick={disarm}>Done picking</button>}
          </div>
        )}
        {lib && lib.fields.length > 0 && (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              saveFeature()
            }}
          >
            <fieldset className="cadInputs" disabled={pendingBase || busy || lib.revision !== base}>
              {Array.from(new Set(lib.fields.map((f) => f.section)))
                .filter(section => contactMode !== 'sticking' || section !== 'Steady sliding').map((section) => (
                <section className="propertyGroup" key={section}>
                  {section && (
                    <button
                      type="button"
                      className="propertySection"
                      aria-expanded={!foldGroups.includes(section)}
                      onClick={() =>
                        collapseGroup((old) =>
                          old.includes(section) ? old.filter((k) => k !== section) : [...old, section],
                        )
                      }
                    >
                      <ChevronDown />
                      {section}
                    </button>
                  )}
                  <div hidden={foldGroups.includes(section)}>
                    {lib.fields
                      .filter((p) => p.section === section && (contactMode !== 'coulomb' || !p.key.startsWith('slide_')))
                      .map((p) => {
                        const value = fields[p.key] ?? p.value
                        if (p.editor === 'expr') {
                          const unit = p.key === 'electrical_resistance' ? 'Ω·m²' : p.key === 'rth' ? 'm²·K/W'
                            : p.unit === 'LEN' ? geom?.unit : p.unit === 'deg' ? '°' : p.unit
                          return (
                            <EngineeringField key={p.key} title={p.help}
                              label={unit && unit !== '1' ? `${p.label} (${unit})` : p.label}>
                              <Expression
                                id={'cad-' + p.key}
                                label={p.label}
                                value={String(value)}
                                change={(v) => edit(p.key, v)}
                                expected={p.dimension}
                                symbols={[...snap.parameters, ...(info?.symbols || [])]}
                                quantity={evaluation?.data?.quantities[p.key]}
                                error={evalErrors?.[p.key]}
                                define={(name) => {
                                  edit(p.key, String(value))
                                  openSheet(name)
                                }}
                              />
                            </EngineeringField>
                          )
                        }
                        return (
                          <div
                            key={p.key}
                            className={
                              'cadField ' + (boolean && p.editor === 'objects' ? 'operandBox ' + p.key : '')
                            }
                            title={p.help}
                          >
                            <label htmlFor={'cad-' + p.key}>
                              {boolean && p.editor === 'objects'
                                ? p.key === 'tools'
                                  ? partition ? 'Cutting faces or curves' : 'Subtract · tools'
                                  : actual === 'geom.difference'
                                    ? 'Cut from · base objects'
                                    : partition ? 'Objects to partition' : 'Input objects'
                                : p.label}{' '}
                              <small>
                                {p.unit === 'LEN' ? geom?.unit : p.unit === 'deg' ? '°' : p.unit}
                              </small>
                            </label>
                            {p.editor === 'objects' ? (
                              <div className="cadObjects">
                                {boolean && (
                                  <>
                                    <button
                                      type="button"
                                      aria-pressed={role === p.key}
                                      disabled={!prev || !!attempt}
                                      onClick={() => beginPick(p.key)}
                                    >
                                      <MousePointer2 />
                                      Pick{' '}
                                      {p.key === 'tools'
                                        ? partition ? 'cutters' : 'tools'
                                        : actual === 'geom.difference'
                                          ? 'base'
                                          : 'inputs'}
                                    </button>
                                    {operands(p.key).map((id) => (
                                      <div key={id} className="assigned">
                                        <b>{label(id)}</b>
                                        <button
                                          type="button"
                                          disabled={!!attempt}
                                          onClick={() => beginPick(p.key, id)}
                                        >
                                          {replacement === id ? 'Picking…' : 'Replace'}
                                        </button>
                                        <button
                                          type="button"
                                          aria-label={'Remove ' + label(id)}
                                          onClick={() => {
                                            edit(
                                              p.key,
                                              operands(p.key).filter((v) => v !== id),
                                            )
                                            replace('')
                                          }}
                                        >
                                          <X />
                                        </button>
                                      </div>
                                    ))}
                                  </>
                                )}
                                {p.choices.length === 0 && (
                                  <small>No available inputs in this sequence</small>
                                )}
                                {p.choices.map(({ id, label: l }) => (
                                  <label key={id}>
                                    <input
                                      type="checkbox"
                                      checked={(value as string[]).includes(id)}
                                      onChange={(e) =>
                                        boolean && e.target.checked
                                          ? assign(p.key, [id])
                                          : edit(
                                              p.key,
                                              e.target.checked
                                                ? [...(value as string[]), id]
                                                : (value as string[]).filter((t) => t !== id),
                                            )
                                      }
                                    />
                                    {l}
                                  </label>
                                ))}
                              </div>
                            ) : p.editor === 'choice' ? (
                              <select
                                id={'cad-' + p.key}
                                value={String(value)}
                                onChange={(e) => edit(p.key, e.target.value)}
                              >
                                {p.choices.map(({ id, label: l }) => (
                                  <option key={id} value={id}>
                                    {l}
                                  </option>
                                ))}
                              </select>
                            ) : p.editor === 'bool' ? (
                              <input
                                id={'cad-' + p.key}
                                type="checkbox"
                                checked={!!value}
                                onChange={(e) => edit(p.key, e.target.checked)}
                              />
                            ) : p.editor === 'file' ? (
                              <>
                                <input
                                  id={'cad-' + p.key}
                                  type="file"
                                  accept=".step,.stp,.iges,.igs,.brep"
                                  disabled={locked}
                                  onChange={async (e) => {
                                    const f = e.target.files?.[0]
                                    if (!f) return
                                    e.target.value = ''
                                    fail('')
                                    const controller = new AbortController()
                                    uploadController.current = controller
                                    wait(true)
                                    progress(0)
                                    track({
                                      operation: 'CAD import',
                                      stage: 'Reading source checksum',
                                      started: performance.now(),
                                      progress: 0,
                                    })
                                    try {
                                      edit(
                                        p.key,
                                        await uploadCad(client, base, f, controller.signal, (v, stage) => {
                                          progress(v)
                                          track((t) => t && { ...t, progress: v, stage })
                                        }),
                                      )
                                    } catch (e) {
                                      if (controller.signal.aborted)
                                        issue('CAD upload cancelled. No feature was changed.')
                                      else if (
                                        e instanceof TypeError ||
                                        (e instanceof DOMException && e.name === 'TimeoutError')
                                      )
                                        issue(
                                          'CAD transfer interrupted. Reconnect and select the source again.',
                                        )
                                      else issue(e)
                                    } finally {
                                      uploadController.current = null
                                      progress(undefined)
                                      track(undefined)
                                      wait(false)
                                    }
                                  }}
                                />
                                <small>
                                  STEP, IGES or BREP · {client.prefs.cadFile >> 20} MiB per file ·{' '}
                                  {client.prefs.cadBudget >> 20} MiB or {client.prefs.cadFiles} files per
                                  project
                                </small>
                                {value && <Identifier label="Source asset" text={String(value)} />}
                                {!kind && node.kind === 'geom.import' && value === p.value && (
                                  <button
                                    type="button"
                                    disabled={busy}
                                    onClick={() =>
                                      client
                                        .originalCad(base, node.node)
                                        .then((bytes) => download(bytes, String(value)))
                                        .catch(issue)
                                    }
                                  >
                                    Download original
                                  </button>
                                )}
                              </>
                            ) : (
                              <input
                                id={'cad-' + p.key}
                                type={p.editor === 'int' ? 'number' : 'text'}
                                value={String(value)}
                                onChange={(e) =>
                                  edit(p.key, p.editor === 'int' ? Number(e.target.value) : e.target.value)
                                }
                              />
                            )}
                            {(p.key === 'points' || p.key === 'face' || p.key === 'edges') && (
                              <button
                                type="button"
                                disabled={
                                  !live ||
                                  !picked.length ||
                                  (p.key === 'points'
                                    ? level !== 'point'
                                    : p.key === 'edges'
                                      ? level !== 'edge'
                                      : level !== 'boundary' || picked.length !== 1)
                                }
                                onClick={() => edit(p.key, p.key !== 'face' ? picked.join(' ') : picked[0])}
                              >
                                Use selected IDs
                              </button>
                            )}
                          </div>
                        )
                      })}
                  </div>
                </section>
              ))}
              {Object.keys(fields).some(
                (key) =>
                  JSON.stringify(fields[key]) !==
                  JSON.stringify(lib.fields.find((f) => f.key === key)?.value),
              ) && <small className="pendingEdit">Unapplied edits</small>}
              <div className="row cadApply">
                <button
                  className="primary"
                  disabled={
                    locked ||
                    lib.revision !== base ||
                    !!unavailable.length ||
                    !!problem ||
                    !!Object.keys(evalErrors || {}).length ||
                    (needSupport &&
                      !live &&
                      !lib.fields.some((p) => p.key === 'edges' && !(fields.edges ?? p.value)))
                  }
                >
                  {kind ? 'Add feature' : 'Apply changes'}
                </button>
                <button type="button" onClick={() => draft((prev) => ({ ...prev, [key]: {} }))}>
                  Reset
                </button>
              </div>
            </fieldset>
          </form>
        )}
        {!kind && (
          <>
            <h4 id="usesFeature" tabIndex={-1}>
              Dependencies
            </h4>
            {links(node.uses)}
            {!node.uses.length && <small>No explicit inputs</small>}
            <h4>Used by</h4>
            {links(snap.nodes.filter((n) => n.uses.includes(node.node)).map((n) => n.node))}
            {parent && (
              <p>
                <button onClick={() => go(parent.node)}>↑ {parent.label}</button>
              </p>
            )}
          </>
        )}
      </div>
    </PropertyEditor>
  )
  const selection = (
    <div className="pad">
      {!scene ? (
        'Build geometry to inspect native entities.'
      ) : (
        <>
          <strong>
            {live ? 'Provisional selection' : assigning ? 'Reviewed selection' : 'Historical selection'} ·{' '}
            {picked.length} / {items.length}
          </strong>
          <fieldset disabled={!inspectable} className="cadSelect">
            <div className="row wrap">
              <select
                aria-label="Entity level"
                value={level}
                onChange={(e) => set(e.target.value as Level)}
              >
                {Object.keys(scene.entities).map((l) => (
                  <option key={l}>{l}</option>
                ))}
              </select>
              <select
                aria-label="Click depth"
                disabled={highlight !== 'face'}
                value={through || highlight !== 'face' ? 'through' : 'visible'}
                onChange={(e) => depth(e.target.value === 'through')}
              >
                <option value="visible">Visible click</option>
                <option value="through">Through click</option>
              </select>
              <button disabled={!hits.length} onClick={cycle}>
                Next hit · N ({hits.length})
              </button>
              <button
                onClick={() =>
                  set(
                    level,
                    items.map((x) => x.number),
                  )
                }
              >
                All
              </button>
              <button
                onClick={() =>
                  set(
                    level,
                    items.filter((x) => !picked.includes(x.number)).map((x) => x.number),
                  )
                }
              >
                Invert
              </button>
              <button onClick={() => set(level)}>Clear</button>
            </div>
            <div className="row wrap">
              {highlight === 'face' &&
                fade(
                  picked,
                  'selection',
                  level === 'object' ? 'object' : level === 'domain' ? 'body' : 'face',
                )}
              <input
                aria-label="Entity IDs"
                placeholder="1, 3-5"
                value={idsText}
                onChange={(e) => typeIds(e.target.value)}
              />
              <button
                onClick={() => {
                  try {
                    set(
                      level,
                      parseIds(
                        idsText,
                        items.map((x) => x.number),
                      ),
                    )
                  } catch (e) {
                    issue(e)
                  }
                }}
              >
                Select IDs
              </button>
              <button
                disabled={highlight !== 'face' || !visual.length}
                onClick={() => {
                  maskSelection('hide')
                }}
              >
                Hide
              </button>
              <button
                disabled={highlight !== 'face' || !visual.length}
                onClick={() => {
                  maskSelection('isolate')
                }}
              >
                Isolate
              </button>
              <button
                disabled={
                  !currentMask.isolation &&
                  !currentMask.boundary.length &&
                  !currentMask.object.length &&
                  !currentMask.domain.length &&
                  !muted.length &&
                  !Object.keys(savedMasks).length
                }
                onClick={() => {
                  showEverything()
                }}
              >
                Show all
              </button>
            </div>
            <small>
              Shift adds · Ctrl toggles · B for through box · Edges and vertices use projected distance
            </small>
            <div className="cadChips">
              {items.map((x) => (
                <button
                  key={x.number}
                  title={x.owners.map(label).join(', ')}
                  aria-pressed={picked.includes(x.number)}
                  onClick={() => set(level, combine(picked, [x.number], 'toggle'))}
                >
                  {x.number}
                </button>
              ))}
            </div>
            {items
              .filter((x) => picked.includes(x.number))
              .map((x) => (
                <div key={x.number} className="cadMeasure">
                  <b>
                    {level} {x.number}
                  </b>{' '}
                  {links(x.owners)}
                  {x.measure !== null && level !== 'point' && (
                    <span>
                      {quantity(
                        x.measure,
                        scene,
                        level === 'domain'
                          ? scene.dimension
                          : level === 'boundary'
                            ? scene.dimension - 1
                            : 1,
                        format,
                      )}
                    </span>
                  )}
                  <small>
                    {numbers(x.bounds.slice(0, 3))}{' '}
                    {level !== 'point' && x.bounds.length > 0 ? ' → ' + numbers(x.bounds.slice(3)) : ''}{' '}
                    {scene.unit} · adjacent ↑ {x.up.join(', ')} ↓ {x.down.join(', ')}
                  </small>
                </div>
              ))}
            <div className="row wrap">
              <input
                aria-label="Selection name"
                value={setName}
                onChange={(e) => title(e.target.value)}
                placeholder="Selection name"
                disabled={!live}
              />
              <button
                disabled={!live || !scene.final || !setName || !picked.length || locked}
                onClick={() =>
                  commit({
                    op: 'selection',
                    name: setName,
                    level,
                    build: scene.build,
                    numbers: picked as [number, ...number[]],
                  })
                }
              >
                {Object.hasOwn(snap.selections, setName) ? 'Replace set' : 'Save set'}
              </button>
            </div>
            {!live && assigning && (
              <small>Build at the current revision to save a new named selection.</small>
            )}
          </fieldset>
          {Object.entries(snap.selections).map(([name, s]) => {
            const map = scene.mappings[name],
              ids = map?.map((x) => x.number)
            return (
              <div className="row wrap" key={name}>
                <button
                  disabled={!live || !ids || ids.some((id) => id == null)}
                  onClick={() => {
                    title(name)
                    set(s.level, ids as number[])
                  }}
                >
                  {name} · r{s.source.revision}
                </button>
                <small>
                  {map?.map((x) => x.previous + ' → ' + (x.number ?? '?') + ' ' + x.status).join(', ') ||
                    'Build the source component'}
                </small>
                <button disabled={locked} onClick={() => commit({ op: 'forget', name })}>
                  Remove
                </button>
              </div>
            )
          })}
          {Object.entries(scene.named).map(([key, { level: l, numbers: ids }]) => {
            const [tag, derivedLevel] = key.split(':')
            const caption = snap.nodes.find(n => n.tag === tag)?.label ?? tag
            return <button key={key} disabled={!live || !ids.length}
              onClick={() => {
                title(derivedLevel ? caption + ' ' + l : caption)
                set(l, ids)
              }}>
              {caption} · {l} · {ids.length}
            </button>
          })}
        </>
      )}
    </div>
  )
  const measurements = (
    <div className="pad">
      {!!unresolved.length && (
        <details className="warning" open>
          <summary>Review {unresolved.length} display settings</summary>
          <p>
            Unmatched settings were released. Select the intended entities again in Bodies or Selection.
          </p>
          <ul>
            {unresolved.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
          <button onClick={() => warnView([])}>Dismiss</button>
        </details>
      )}
      {scene && (
        <>
          <strong>
            {scene.final ? 'Final union' : scene.local ? 'Local sketch' : 'Through feature'} ·{' '}
            {label(scene.target)} · r{scene.revision}
          </strong>
          <p>
            Gmsh {scene.kernel} · {scene.unit} · {scene.entities.domain.length} domains ·{' '}
            {scene.entities.boundary.length} boundaries · {scene.entities.point.length} vertices
          </p>
          <details>
            <summary>Number format · {precision.digits} significant digits</summary>
            <DisplayControls value={precision} scales={[]} onChange={setPrecision} />
          </details>
          {inspectable && picked.length > 0 && level !== 'object' && (
            <div className="metricReadings">
              <b>
                Native geometry · {label(scene.component)} · {level}
              </b>
              {picked.map((i) => {
                const e = items[i - 1],
                  m = scene.metrics[level]?.[i - 1]
                if (!e) return null
                const dimension =
                  level === 'domain' ? scene.dimension : level === 'boundary' ? scene.dimension - 1 : 1
                return (
                  <p key={i}>
                    #{i} ·{' '}
                    {level === 'point' ? (
                      'Coordinates ' + numbers(e.bounds.slice(0, 3)) + ' ' + scene.unit
                    ) : (
                      <>
                        {e.measure !== null && (
                          <>
                            {['', 'Length', 'Area', 'Volume'][dimension]}{' '}
                            {format(e.measure / scene.scale ** dimension)} {scene.unit}
                            {['', '', '²', '³'][dimension]} ·{' '}
                          </>
                        )}
                        {m?.centroid.length === 3 && (
                          <>
                            Centroid {numbers(m.centroid)} {scene.unit} ·{' '}
                          </>
                        )}
                        {m?.radius && (
                          <>
                            Radius {format(m.radius)} · Ø {format(2 * m.radius)} {scene.unit} ·{' '}
                          </>
                        )}
                        Bounds span {numbers(e.bounds.slice(0, 3).map((x, j) => e.bounds[j + 3] - x))}{' '}
                        {scene.unit}
                      </>
                    )}
                  </p>
                )
              })}
              <details>
                <summary>Raw native readings</summary>
                {picked.map((i) => (
                  <pre key={i}>
                    {JSON.stringify(
                      {
                        level,
                        number: i,
                        coordinateUnit: scene.unit,
                        bounds: items[i - 1]?.bounds,
                        measureSI: items[i - 1]?.measure,
                        metrics: scene.metrics[level]?.[i - 1],
                      },
                      null,
                      2,
                    )}
                  </pre>
                ))}
              </details>
              {level === 'boundary' &&
                picked.length === 2 &&
                (() => {
                  const [a, b] = picked.map((i) => scene.metrics.boundary?.[i - 1]?.normal)
                  if (a?.length !== 3 || b?.length !== 3) return null
                  return (
                    <p>
                      Acute plane angle ·{' '}
                      {format(
                        (Math.acos(Math.min(1, Math.abs(a.reduce((sum, x, j) => sum + x * b[j], 0)))) *
                          180) /
                          Math.PI,
                      )}
                      °
                    </p>
                  )
                })()}
            </div>
          )}
          {scene.messages.map((m, i) => (
            <div key={i} className="warning">
              {m}
            </div>
          ))}
          {scene.imports.map((x) => (
            <div key={x.node}>
              {label(x.node)} · {x.bodies} bodies · {quantity(x.measure, scene, scene.dimension, format)} ·{' '}
              {x.heal ? 'Native repair requested' : 'As read'}
              <Identifier label="Source asset" text={x.asset} />
            </div>
          ))}
          <DomainTable build={scene} format={format} />
          {Object.entries(scene.frames).map(([id, f]) => (
            <p key={id}>
              {label(id)} · origin {numbers(f[0])} · xw {numbers(f[1])} · yw {numbers(f[2])} · normal{' '}
              {numbers(f[3])}
            </p>
          ))}
          <Identifier label="Topology" text={scene.topology} />
        </>
      )}
    </div>
  )
  const measured =
    measuring && inspectable && picked.length === 2
      ? picked.map((i) => scene!.entities.point[i - 1].bounds)
      : null
  function cameraScope(b: Build, multiple: boolean) {
    return multiple ? 'combined' : b.local ? frameKey(b) : b.component
  }
  const scope = scene ? cameraScope(scene, !!contexts.length) : ''
  const section = scene?.dimension === 3 ? inspection.sections[scope] : undefined
  const bounds = scene ? boundsOf([scene, ...contexts]) : []
  function layerOf(b: Build) {
    return {
      project: b.project,
      revision: b.revision,
      run: null,
      source: null,
      artifact: null,
      build: b.build,
      component: b.component,
      topology: b.topology,
      packet: b.packet,
    }
  }
  function activateBuild(id: string) {
    const chosen = contexts.find((b) => b.component === id)
    if (!chosen || !live || !scene || locked) return
    // Rebind the inspector before accepting a pick. Component-local IDs cannot cross this boundary.
    const others = [scene, ...contexts].filter((b) => b !== chosen)
    compare(others)
    mute(muted.filter((x) => x !== id))
    mask({ ...savedMasks, [scene.build]: currentMask })
    appearances.current[scene.build] = appearance
    applyMask(savedMasks[chosen.build] || clearMask())
    alpha(appearances.current[chosen.build] || solid())
    set('boundary')
    go(chosen.target)
    display(chosen)
  }
  const normal =
    inspectable && scene && level === 'boundary' && picked.length === 1
      ? scene.metrics.boundary?.[picked[0] - 1]?.normal
      : undefined
  const populated = geom && snap.nodes.some((n) => n.parent === geom.node && n.editable && n.enabled)
  const view =
    !scene && attempt && task ? (
      <div className="cadStart building">
        <Boxes />
        <h2>{task.operation}</h2>
        <p>{task.pending ? 'Cancellation requested' : task.stage}</p>
        <progress aria-label="Native construction" />
        <button onClick={() => activate('messages')}>View diagnostics</button>
      </div>
    ) : !scene ? (
      <div className="cadStart">
        <Boxes />
        {!geometries.length ? (
          <>
            <h2>Start a model</h2>
            {scientific?.area !== 'Model Wizard' && blank}
          </>
        ) : !geom ? (
          <>
            <h2>Choose a geometry</h2>
            {destinationsMenu.map((a) => (
              <ActionButton key={a.id} action={a} />
            ))}
          </>
        ) : populated ? (
          <>
            <h2>{failedNode ? 'Build failed' : 'Ready to build'}</h2>
            <p>
              {label(geom.component!)} / {geom.label} · saved definitions at r{base}
            </p>
            <button className="primary" disabled={locked} onClick={() => invoke('all')}>
              Build geometry · F8
            </button>
            {failedNode && <button onClick={() => activate('messages')}>Open diagnostics</button>}
          </>
        ) : (
          <>
            <h2>No enabled features</h2>
            <button onClick={() => go(geom.node)}>Open {geom.label}</button>
          </>
        )}
      </div>
    ) : (
      <Viewport
        client={client}
        layer={layerOf(scene)}
        current={base}
        saveThumbnail={live && !!scene?.final && !asset && !preview}
        reviewedPick={assigning}
        emitter={assigning ? emission : undefined}
        selected={
          preview ? facesFor(operands('input')) : highlighted.length ? highlighted : renderedSelection
        }
        epoch={epoch}
        onScene={() => {}}
        onPick={() => {}}
        inspectOwner={go}
        describeOwner={label}
        camera={camera}
        setCamera={(v) => {
          camera.current = v
          poses.current.set(scope, v)
        }}
        style={{
          ...style,
          muted,
          masks,
          shells: section?.enabled ? shells : undefined,
          plane: section?.enabled ? section : undefined,
          opacity: Object.keys(opacity).length ? opacity : undefined,
          highlight: highlighted.length ? 'face' : highlight,
          hidden,
          invisibleCurves,
          invisiblePoints,
          toolFaces: preview ? facesFor(operands('tools')) : undefined,
          symbols: shownSymbols,
          symbolDensity,
          symbolScale,
          symbolSizing,
          symbolsThrough,
        }}
        setStyle={(next) => {
          if (next.visible !== style.visible) {
            const allHidden =
              contexts.every((b) => muted.includes(b.component)) &&
              hidden.length === scene.entities[surface].length
            if (allHidden) showEverything()
            mute(allHidden ? [] : contexts.map((b) => b.component))
            applyMask(
              allHidden
                ? clearMask()
                : { ...clearMask(), domain: scene.entities.domain.map((e) => e.number) },
            )
            set(level)
          } else setStyle({ mode: next.mode, visible: true, edges: next.edges, axes: next.axes })
        }}
        geometry={() => build(geom?.node)}
        cad={{
          commands: viewCommand,
          context: contexts.map(layerOf),
          bounds,
          offset: (v) => {
            if (section)
              saveInspection({
                ...inspection,
                sections: { ...inspection.sections, [scope]: { ...section, offset: v } },
              })
          },
          overlay:
            !scene.local && scene.entities.boundary.length ? (
              <>
                {!!symbols.length && (
                  <details className="physics-symbol-options">
                    <summary>Physics symbols</summary>
                    <label>
                      <input
                        type="checkbox"
                        checked={showSymbols}
                        onChange={(e) => setShowSymbols(e.target.checked)}
                      />{' '}
                      Show symbols
                    </label>
                    <label>
                      <input
                        type="checkbox"
                        checked={symbolsThrough}
                        disabled={!showSymbols}
                        onChange={(e) => setSymbolsThrough(e.target.checked)}
                      />
                      Show through geometry
                    </label>
                    {Array.from(new Set(symbols.map((symbol) => symbol.family))).map((family) => (
                      <label key={family}>
                        <input
                          type="checkbox"
                          checked={!hiddenSymbols.includes(family)}
                          disabled={!showSymbols}
                          onChange={(e) =>
                            hideSymbols(
                              e.target.checked
                                ? hiddenSymbols.filter((hidden) => hidden !== family)
                                : [...hiddenSymbols, family],
                            )
                          }
                        />{' '}
                        {family}
                      </label>
                    ))}
                    <label>
                      {scene.dimension === 2 ? 'Symbols per edge' : 'Symbols per face'}{' '}
                      <input
                        type="range"
                        min="1"
                        max="9"
                        value={symbolDensity}
                        onChange={(e) => setSymbolDensity(Number(e.target.value))}
                      />
                    </label>
                    <label>
                      Symbol size{' '}
                      <input
                        type="range"
                        min=".6"
                        max="1.8"
                        step=".1"
                        value={symbolScale}
                        onChange={(e) => setSymbolScale(Number(e.target.value))}
                      />
                    </label>
                    <label>
                      Scale
                      <select
                        value={symbolSizing}
                        onChange={(event) =>
                          setSymbolSizing(event.target.value === 'magnitude' ? 'magnitude' : 'uniform')
                        }
                      >
                        <option value="uniform">Uniform</option>
                        <option value="magnitude">Relative magnitude</option>
                      </select>
                    </label>
                    {shownSymbols.map((symbol) => (
                      <button
                        key={symbol.id}
                        type="button"
                        aria-pressed={symbol.selected}
                        disabled={symbol.draft}
                        onClick={() => go(symbol.id)}
                      >
                        <span
                          aria-hidden="true"
                          style={{
                            color:
                              'rgb(' +
                              symbolColors[symbol.family].map((v) => Math.round(v * 255)).join(' ') +
                              ')',
                          }}
                        >
                          ●
                        </span>
                        {symbol.label}
                      </button>
                    ))}
                  </details>
                )}
                <Inspection
                  key={scene.component}
                  build={scene}
                  scope={scope}
                  tab={lens}
                  open={openLens}
                  bounds={bounds}
                  inspection={inspection}
                  save={saveInspection}
                  style={style}
                  apply={setStyle}
                  camera={camera}
                  send={viewAction}
                  face={normal}
                >
                  {contexts.length > 0 && (
                    <>
                      <label>
                        Pick in
                        <select
                          disabled={!live || locked}
                          aria-label="Active component"
                          value={scene.component}
                          onChange={(e) => activateBuild(e.target.value)}
                        >
                          {[scene, ...contexts].map((b) => (
                            <option key={b.component} value={b.component}>
                              {label(b.component)} · {byId(b.component)?.tag}
                            </option>
                          ))}
                        </select>
                      </label>
                      <small>Context layers · excluded from picks</small>
                      {contexts.map((b) => (
                        <label key={b.component}>
                          {label(b.component)} · {b.unit}
                          <input
                            type="checkbox"
                            checked={!muted.includes(b.component)}
                            onChange={() =>
                              mute(
                                muted.includes(b.component)
                                  ? muted.filter((id) => id !== b.component)
                                  : [...muted, b.component],
                              )
                            }
                          />
                        </label>
                      ))}
                    </>
                  )}
                </Inspection>
              </>
            ) : undefined,
          empty:
            contexts.every((b) => muted.includes(b.component)) &&
            hidden.length > 0 &&
            hidden.length === scene.entities[surface].length,
          space: () => {
            if (!inspectable || role) return
            if (highlight === 'face' && visual.length) {
              maskSelection('toggle')
            } else if (visibility.has(focus)) toggleVisibility(focus)
            else if (hidden.length) {
              showEverything()
            }
          },
          levels: Object.keys(scene.entities),
          filter: (l) => set(l as Level),
          measuring,
          measure: () => {
            set('point')
            measure(!measuring)
          },
          measurement: measured
            ? 'Distance · ' +
              format(Math.hypot(...[0, 1, 2].map((i) => measured[0][i] - measured[1][i]))) +
              ' ' +
              scene.unit
            : measuring
              ? 'Choose two native vertices'
              : '',
          prepare,
          menu: (x, y) => menu({ x, y, title: 'Geometry view', viewport: true }),
          operand: role === 'tools' ? 'Subtract' : role ? 'Add input' : '',
          preview: contexts.length
            ? label(scene.component) + ' · active · ' + (contexts.length + 1) + ' components'
            : preview
              ? 'Input preview · ' + label(scene.target)
              : !scene.final
                ? 'Intermediate · ' + label(scene.target)
                : undefined,
          through,
          ids: items.map((x) => x.number),
          selectedCount: picked.length,
          cycle,
          pick: hit,
          hint: (hits, intent) => {
            const [id] = resolveHits(hits)
            if (!id) return ''
            const action =
              intent === 'toggle'
                ? picked.includes(id)
                  ? 'Remove'
                  : 'Add'
                : intent === 'add'
                  ? 'Add'
                  : 'Select'
            return (
              action +
              ' ' +
              level +
              ' ' +
              id +
              ' · ' +
              (level === 'point'
                ? numbers(items[id - 1].bounds.slice(0, 3)) + ' ' + scene.unit + ' · '
                : '') +
              items[id - 1].owners.map(label).join(', ')
            )
          },
          apply: (ids, intent) => set(level, combine(picked, ids, intent)),
          open: () => activate('jobs'),
          level,
          local: scene.dimension === 2,
        }}
      />
    )
  // Keep the draft mounted, without reserving canvas space in unrelated editors.
  const parkedAnalysis = !!analysisDock?.visible && scientific?.area !== 'Results'
  const visibleLayout = parkedAnalysis && !layout.hidden.includes('data') ? {
    ...layout, max: layout.max === 'data' ? undefined : layout.max, hidden: [...layout.hidden, 'data' as const],
  } : analysisDock?.visible && !parkedAnalysis ? analysisLayout(layout) : layout
  const externalMesh = info?.route === 'optics' || info?.foam
  const workspaceActions: Record<string, string[]> = {
    Physics: ['add-physics-picker', 'add-coupling-picker', ...(info?.route === 'optics' ? [] : ['input-material']), 'mesh', 'preflight'],
    Materials: ['input-material', 'library', 'physics', 'mesh', 'preflight'],
    Mesh: info?.route === 'optics' ? ['preflight', 'solve', 'monitor'] :
      ['generate', asset && !asset.source ? 'hide-mesh' : 'view-mesh', 'preflight', 'solve'],
    Study: [...(externalMesh ? [] : ['generate']), ...(info?.route === 'optics' ? [] : ['solver-settings']), 'solve', 'monitor', 'results'],
    Results: ['add-result', 'results', 'open-analysis', 'monitor', ...(!asset && lastResult ? ['restore-result-view'] : [])],
  }
  const tools = scientific && workspaceActions[scientific.area]
  const needsReview = info?.rows?.filter((r) => r.review) || []
  const activeRepair = scientific?.area === 'Study' && caseRepair?.review.build.revision === base ? caseRepair : undefined
  const activeReport = scientific?.area === 'Results' && !asset && (reportJob?.result?.dose || reportJob?.result?.optical) ? reportJob : undefined
  const referenceView = asset && !asset.source && asset.worst === undefined && asset.topology &&
    meshReference?.topology === asset.topology && meshReference.component === asset.component &&
    meshReference.nativeMesh === asset.nativeMesh ? {
      layer: { ...asset, metric: meshReference.metric, cut: meshReference.cut },
      camera: meshReference.camera,
    } : undefined
  const displayLayer = activeReport ? (
    <ArchivedReport current={base} key={activeReport.run} client={client} job={activeReport} open={inspectRun} analyze={openAnalysis}
      doseView={doseView?.run === activeReport.run && doseView.artifact === activeReport.result?.artifact ? doseView.view : undefined}
      saveDoseView={(view) => saveDoseView({ run: activeReport.run, artifact: activeReport.result!.artifact!, view })}
      view={optical?.run === activeReport.run && optical.artifact === activeReport.result?.artifact ? optical.view : undefined}
      update={(view) => saveOptical({ run: activeReport.run, artifact: activeReport.result!.artifact!, view })} />
  ) : activeRepair ? (
    <RepairViewport key={activeRepair.review.run} client={client} repair={activeRepair}
      update={editCaseRepair} close={() => closeCaseRepair()} />
  ) : asset ? (
    <AssetView
      meshRuns={asset.source ? undefined : info?.runs}
      meshReference={!asset.source && meshReference?.nativeMesh === asset.nativeMesh ? meshReference : undefined}
      pinMesh={asset.source ? undefined : pinMesh}
      key={JSON.stringify([asset.run, asset.artifact, asset.worst, !!asset.source, plotVisit])}
      series={reportJob?.run === asset.run ? reportJob?.result?.series : undefined}
      show={showAsset}
      layer={asset}
      owner={go}
      base={base}
      client={client}
      close={returnToGeometry}
      restore={asset === lastResult?.layer ? lastResult : asset === restored?.layer ? restored :
        asset === meshReturn.current?.layer ? meshReturn.current.view :
        locator?.layer === asset ? undefined : referenceView ?? compareField(lastResult, asset)}
      save={saveResult}
      rememberMesh={rememberMeshView}
      openSavedPlot={openSavedPlot}
      savedPlotChanged={() => refreshPlots(value => value + 1)}
      particlePath={particlePath?.run === asset.run ? particlePath : undefined}
      streamlines={matchesStreamlines(streamlines, asset.source) ? streamlines : undefined}
      nodeLocation={locator?.layer === asset ? locator.point : undefined}
      onAnalyze={openAnalysis}
      clearLocation={() => locate(undefined)}
    />
  ) : (
    <>
      {!!needsReview.length && !scientific && (
        <div className="row wrap warning">
          <button disabled={locked} onClick={() => go(needsReview[0].node)}>
            Review assignments ({needsReview.length})
          </button>
          <small>Geometry or selection changed</small>
        </div>
      )}
      {view}
    </>
  )
  const help = (
    <div className="pad">
      {guide && lesson && <TutorialGuide guide={guide} progress={lesson} save={saveLesson}>
        {[...(radiation.length ? ['radiation-visibility'] : []), 'params', 'physics', ...(info?.route === 'optics' ? [] : ['library','mesh']), 'preflight', 'results'].map(id =>
          <ActionButton key={id} action={actions.find(a => a.id === id)!} />)}
      </TutorialGuide>}
      {scientific && (
        <>
          <h3>{scientific.area}</h3>
          <p>
            {scientific.area === 'Mesh'
              ? 'Set global size before domain refinement. A geometry or sizing change requires a matching mesh.'
              : scientific.area === 'Study'
                ? 'Review the constraints on every connected region. Preflight does not remesh or start a solver.'
                : scientific.area === 'Results'
                  ? 'Choose an archived dataset, locate extrema for a quantity, then open a coordinate probe or plot its history. The history uses the saved times or frequencies at one fixed position.'
                  : 'Choose a domain for a material or exterior faces for a boundary condition. Ctrl toggles membership. Apply saves one revision.'}
          </p>
          <button onClick={() => activate('inspect')}>Show settings</button>
          {!guide && scientific.area === 'Results' && <p>
            Studio Manager includes an editable Species decay over time lesson for verification against the
            first-order decay law. Open the lesson from Tutorials to create a separate project.
          </p>}
        </>
      )}
      <h3>Feature history</h3>
      <p>
        Drag an independent row or use Alt ↑ and Alt ↓ to change construction order. Use Build sequence for
        nested inputs. F2 renames. Double-click edits. Space hides or restores an available object. Delete
        opens a review when a feature has tree focus. Right-click the view to reveal owners or zoom to a
        selection. Escape exits the active tool or requests build cancellation.
      </p>
      <h3>Inspect geometry</h3>
      <p>
        Build sequence shows construction order. Feature tree links inputs to operations. An arrow marks a
        repeated use of one definition. Bodies lists domains. Each visible domain retains its interfaces.
        Ctrl-click toggles inputs. Shift selects a range. Use Ctrl+Space or Shift+↑/↓ with tree focus.
        Select the Boolean in Properties and choose the base for Difference. F7 inspects a consumed operand
        before its operation. Delete an empty component with Del. Use the feature menu to copy or move an
        independent definition to another compatible geometry.
      </p>
      <p>
        Section fills closed contours from the display tessellation. Use Open clip to see behind the cut.
        Surface shows exposed material. Interfaces exposes partition seams and interior faces for inspection
        with transparency or through selection. Facets shows display triangles. Caps are never eligible for
        assignments. Drag the handle vertically or enter a signed distance along the normal. Cut edges and
        the plane are never assignable. Views saves the camera and section. Click a colored axis to face
        that direction, Shift for its opposite.
      </p>
      <p>
        Build together compares two or three populated Cartesian 3D components in metres. Choose the active
        pick scope in Views. Context layers use a translucent tint. F8 rebuilds a combined view together.
      </p>
      <h3>Saving & reopening</h3>
      <p>
        Each applied edit is saved to this private project. Unapplied drafts stay in this tab. Close the
        window to release the writer and reopen the same project in the launcher. Use Refresh to read the
        latest saved state.
      </p>
      <p>
        Parameters supports JSON exchange. Select a committed Import to download its original. Use the
        camera in the viewport to export a PNG. CAD project archive export is unavailable.
      </p>
      <h3>Parametric CAD</h3>
      <p>
        Set parameters with bracketed units. Bare lengths use the geometry unit. Bare angles use degrees.
        Evaluations show radians. Apply saves a revision. Build evaluates saved values only.
      </p>
      <p>
        Create feature uses the indicated geometry or work plane. Select a feature and press F7 for a prefix
        or F8 for final union. Sketch children build in local XY. For face planes and corners, first build
        the preceding step and confirm the native IDs.
      </p>
      <p>
        Through clicks collect candidates. Press N to cycle. Drag a box from left to right for containment
        or from right to left for crossing. Box selection passes through all depths.
      </p>
      <p>
        Save named sets on the final build. Every edit requires rebuilding to inspect the mapping. Lost or
        ambiguous assignments need a new explicit selection.
      </p>
      <p>
        Ctrl Z undoes model edits. Ctrl Shift Z restores them. Each step saves a revision. A new edit clears
        redo. Reopen this private project with the launcher to recover saved definitions and original
        assets. Drafts are local to this tab.
      </p>
    </div>
  )
  return (
    <LessonActions.Provider value={scientific?.area === 'Results' ? lessonSlot : null}>
    <ProfileLink source={analysisDock?.visible && !parkedAnalysis && !layout.hidden.includes('data') &&
      !asset?.deformation && !asset?.cut && !asset?.volume && !asset?.source?.difference ? asset?.source ?? undefined : undefined}>
    <Workbench
      popup={popup}
      menu={menu}
      title={projectTitle}
      status={'r' + base + ' saved' + (unapplied ? ' · draft' : '')}
      find={find}
      tools={
        <>
          {guide && <CommandGroup name="Tutorial">
            <ActionButton action={actions.find(a => a.id === 'lesson')!} />
            {lesson && <TutorialStep mount={mountLesson} guide={guide} progress={lesson} save={saveLesson} />}
          </CommandGroup>}
          <CommandGroup name="History">
            <ActionButton iconOnly action={actions.find((a) => a.id === 'undo')!} />
            <ActionButton iconOnly action={actions.find((a) => a.id === 'redo')!} />
          </CommandGroup>
          {tools ? (
            <CommandGroup name={scientific.area + ' tools'} contextual>
              {[...(attempt ? ['cancel'] : !info?.ready || info.pending_build ? ['all'] : []),
                ...tools, ...(running ? ['stop'] : [])].map(id => {
                const action = actions.find(a => a.id === id)
                return action && <ActionButton key={id} action={action} />
              })}
            </CommandGroup>
          ) : (
          <>
          <CommandGroup name="Model definition">
            <button
              className="createFeature"
              disabled={locked || !geometries.length}
              aria-haspopup="dialog"
              title={
                container
                  ? 'Add to ' + label(container.component!) + ' / ' + container.label
                  : 'Choose a component and geometry'
              }
              onClick={(e) => {
                const r = e.currentTarget.getBoundingClientRect()
                menu({
                  title: container
                    ? label(container.component!) + ' / ' + container.label
                    : 'Choose destination',
                  group: 'Create',
                  x: r.left,
                  y: r.bottom + 4,
                })
              }}
            >
              <Plus />
              Create feature
              <ChevronDown />
            </button>
            {['component', 'params', 'geometry'].map((id) => (
              <ActionButton key={id} action={actions.find((a) => a.id === id)!} />
            ))}
          </CommandGroup>
          <CommandGroup name="Geometry build">
            {['selected', attempt ? 'cancel' : 'all'].map((id) => (
              <ActionButton key={id} iconOnly={id === 'selected'} action={actions.find((a) => a.id === id)!} />
            ))}
            {spatialTargets.length > 1 && (
              <button
                title="Build two or three Cartesian 3D sequences. Switch the active component in Views."
                disabled={locked || spatialTargets.length > 3}
                onClick={() =>
                  build(
                    (spatialTargets.find((n) => n.component === geom?.component) || spatialTargets[0]).node,
                    base,
                    false,
                    snap,
                    true,
                  )
                }
              >
                <Boxes />
                Build together
              </button>
            )}
            <select
              aria-label="Build mode"
              value={auto ? 'auto' : 'manual'}
              onChange={(e) => automatic(e.target.value === 'auto')}
            >
              <option value="manual">Manual build</option>
              <option value="auto">Build after apply</option>
            </select>
          </CommandGroup>
          <CommandGroup name="Calculation">
            {[...(externalMesh ? [] : ['generate']), 'solve', ...(running ? ['stop'] : [])].map((id) => (
              <ActionButton key={id} action={actions.find((a) => a.id === id)!} />
            ))}
          </CommandGroup>
          </>
          )}
          <CommandGroup name="Workspace tools">
            <ActionButton iconOnly action={actions.find((a) => a.id === 'selection')!} />
          </CommandGroup>
        </>
      }
      state={attempt ? 'building' : scene && !live && !sameGeometry && !asset ? 'outdated' : ''}
      statusBar={
        <>
          {' '}
          <span className="connected">
            {client.prefs.forwarded ? 'Remote · SSH' : 'Local'} · r{base}{' '}
            {transfer !== undefined ? 'uploading CAD · ' + transfer + '%' : busy ? 'saving…' : 'saved'}
          </span>
          {transfer !== undefined && transfer < 100 && (
            <button type="button" onClick={() => uploadController.current?.abort()}>
              Cancel upload
            </button>
          )}
          {task && <ActivityStrip task={task} detail={() => activate('messages')} />}
          {running && (
            <button onClick={() => route({ area: running.op === 'mesh' ? 'Mesh' : 'Study' })}>
              {running.op} · {running.status} · r{running.rev}
            </button>
          )}
          <span className={task ? 'taskSummary' : ''}>
            {attempt
              ? 'Building native geometry…'
              : activeReport
                ? 'Report · r' + activeReport.revision + (activeReport.revision === base ? '' : ' · historical')
              : asset
                ? (asset.source ? 'Result' : 'Mesh') +
                  ' · r' +
                  asset.revision +
                  (asset.revision === base ? '' : ' · historical')
                : live
                  ? 'Viewing r' + base
                  : sameGeometry
                    ? assigning
                      ? 'Reviewed geometry · ' + level + ' picks'
                      : 'Geometry unchanged · rebuild to refresh CAD picks'
                    : scene
                      ? 'Last valid build r' + scene.revision + ' · rebuild required'
                      : 'No build'}
          </span>
          <span className="spacer" />
          {role
            ? 'Picking ' + role + ' · input preview'
            : live && scene && !scene.final
              ? 'Through ' + label(scene.target) + ' · intermediate'
              : auto
                ? 'Build after apply'
                : 'Manual build · saved values only'}
        </>
      }
    >
      {closing && (
        <ReviewDialog title="Close project?" cancel={() => askClose(false)}
          actions={(
            <>
              <button onClick={() => askClose(false)}>Keep editing</button>
              <button className="danger" onClick={() => closeProject(pendingAction)}>
                Close and return to launcher
              </button>
            </>
          )}
        >
          {discardable && <p>Unapplied model edits will be discarded. Saved revisions remain available.</p>}
          {hasFlowDraft && <p>OpenFOAM solver drafts will be available in Study when you reopen the project.</p>}
          {running && <p>The active attempt continues. Reopen this project to check its status.</p>}
        </ReviewDialog>
      )}
      {discard && (
        <ReviewDialog title="Revision changed" cancel={() => askDiscard(false)}
          actions={(
            <>
              <button onClick={() => askDiscard(false)}>Cancel</button>
              <button
                className="danger"
                onClick={() => {
                  askDiscard(false)
                  void refresh(undefined, false, true).catch(issue)
                }}
              >
                Discard and reload
              </button>
            </>
          )}
        >
          <p>Discard unapplied fields and reload the latest saved revision?</p>
        </ReviewDialog>
      )}
      {relocate && (
        <ReviewDialog title="Move or copy definition" cancel={() => transferFeature(undefined)}
          actions={(
            <>
              <button onClick={() => transferFeature(undefined)}>Cancel</button>
              {(['copy', 'move'] as const).map((mode) => (
                <button
                  key={mode}
                  className={mode === 'copy' ? 'primary' : ''}
                  disabled={
                    locked ||
                    byId(destination)?.dimension !== relocate.dimension ||
                    byId(destination)?.unit !== byId(relocate.parent!)?.unit
                  }
                  onClick={() => {
                    transferFeature(undefined)
                    void commit({ op: 'transfer', node: relocate.node, destination, mode })
                  }}
                >
                  {mode === 'copy' ? 'Copy definition' : 'Move definition'}
                </button>
              ))}
            </>
          )}
        >
          <p>
            <b>
              {relocate.label} · {relocate.tag}
            </b>{' '}
            from {label(relocate.component!)} · {byId(relocate.parent!)?.unit}
          </p>
          <p>
            Append before finalization. Both geometries must share dimension, units and global axes.
            Expressions and any original asset stay in this project.
          </p>
          <select
            aria-label="Destination geometry"
            value={destination}
            onChange={(e) => chooseDestination(e.target.value)}
          >
            {snap.nodes
              .filter((n) => n.kind === 'geometry' && n.component !== relocate.component)
              .map((n) => (
                <option key={n.node} value={n.node}>
                  {label(n.component!)} · {n.label} ({n.tag}) · {n.dimension} {n.unit}
                </option>
              ))}
          </select>
          {(byId(destination)?.dimension !== relocate.dimension ||
            byId(destination)?.unit !== byId(relocate.parent!)?.unit) && (
            <p className="warning">Incompatible target. Choose the same dimension and length unit.</p>
          )}
          <p>
            Move retains the feature ID and requires independent inputs. Copy creates a new ID without
            assignments.
          </p>
        </ReviewDialog>
      )}
      {deleting && (
        <DeleteFeature
          snapshot={snap}
          nodes={deleting}
          cancel={() => reviewDeletion(undefined)}
          remove={() => {
            reviewDeletion(undefined)
            void commit(
              deleting.length > 1
                ? {
                    op: 'delete-features',
                    nodes: [deleting[0].node, deleting[1].node, ...deleting.slice(2).map((n) => n.node)],
                  }
                : { op: 'delete', node: deleting[0].node },
            )
          }}
        />
      )}
      {removal && (
        <ReviewDialog title={`Remove ${removal.label}?`} cancel={() => removeInput(undefined)}
          actions={(
            <>
              <button onClick={() => removeInput(undefined)}>Cancel</button>
              <button className="danger" disabled={locked || removal.revision !== base}
                onClick={() => {
                  removeInput(undefined)
                  void commit({ op: 'remove-input', node: removal.node })
                }}>
                Confirm removal
              </button>
            </>
          )}
        >
          {!!removal.effects?.length && <ul>{removal.effects.map((effect) => <li key={effect}>{effect}</li>)}</ul>}
          <p>Previous revisions and results remain available.</p>
        </ReviewDialog>
      )}
      {physicsPicker && info && (
        <PhysicsPicker
          info={info}
          couplings={physicsPicker === 'couplings'}
          dimension={snap.nodes.find((entry) => entry.kind === 'component')?.dimension || undefined}
          busy={locked}
          error={physicsError}
          close={() => {
            if (!locked) pickPhysics(undefined)
          }}
          add={(kind, also, flow) => {
            setPhysicsError('')
            void commit({ op: 'interface', kind, also, flow }, 'undo', (problem) => {
              if (problem) setPhysicsError(problem)
              else pickPhysics(undefined)
            })
          }}
        />
      )}
      {popup && (
        <CommandMenu
          key={popup.group || popup.context}
          popup={popup}
          actions={menuActions}
          close={() => menu(undefined)}
        />
      )}
      {sheet && rows && (
        <Parameters
          client={client}
          node={param.node}
          base={base}
          saved={snap.parameters}
          rows={rows}
          set={(v) => {
            report('')
            write(v)
          }}
          busy={locked}
          problem={paramError}
          close={() => {
            showSheet(false)
            write(undefined)
          }}
          vocabulary={info?.symbols || []}
          apply={(rows) => commit({ op: 'parameters', rows })}
        />
      )}
      {error && (
        <div role="alert" className="cadToast">
          <span>{error}</span>
          <button
            onClick={() => {
              activate('messages')
              fail('')
            }}
          >
            Diagnostics
          </button>
          <button aria-label="Close message" onClick={() => fail('')}>
            <X />
          </button>
        </div>
      )}
      <Dock
        labels={{ ...names, ...(guide && { help: 'Tutorial' }), ...(asset && { view: asset.source ? 'Result view' : 'Mesh view' }),
          ...(analysisDock?.visible && { data: 'Engineering Analysis' }),
          ...(activeReport && { view: activeReport.result?.dose ? 'Exposure report' : 'Optical report' }) }}
        layout={visibleLayout}
        change={change}
        active={active}
        remember={setActive}
        activate={activate}
        content={{
          tree,
          inspect: scientific ? (
            info ? (
              <Science
                resultSlot={resultSlot}
                focusTools={() => activate('inspect')}
                analysisVersion={String(analysisVersion)}
                plotVersion={plotVersion}
                openSavedPlot={openSavedPlot}
                circuitView={circuitView} saveCircuit={saveCircuit}
                nativeMeshReference={nativeMeshReference} pinNativeMesh={pinNativeMesh}
                nativeMeshReview={nativeMeshReview} closeNativeMeshReview={() => reviewNativeMesh(undefined)}
                responseView={responseView} saveResponse={saveResponse}
                projectTitle={projectTitle}
                key={base + '/' + draftVersion + JSON.stringify(scientific)}
                info={info}
                dimensions={geometries.map((g) => g.dimension)}
                context={scientific}
                client={client}
                base={base}
                scene={scene}
                locked={locked}
                commit={commit}
                show={(layer, point) => {
                  locate(layer && point ? { layer, point } : undefined)
                  showAsset(layer)
                }}
                displayReport={displayReport}
                focusReport={() => activate('view')}
                level={level}
                picked={picked}
                format={format}
                build={() => {
                  showAsset(undefined)
                  void build(geom?.node)
                }}
                parameters={snap.parameters}
                actions={actions}
                navigate={(id, field, opener) => go(id, undefined, field, opener)}
                sizeDomain={(domain, opener) => route({ area: 'Mesh', input: 'local.size', domainToRefine: domain, opener })}
                sizeNativeWall={boundary => {
                  const existing = info.rows?.find(row => row.kind === 'local.size' && !row.review
                    && row.selection?.level === 'boundary' && row.selection.entities.length === 1
                    && row.selection.entities[0] === boundary)
                  route({ area: 'Mesh', input: 'local.size', node: existing?.node, wallToRefine: boundary })
                }}
                pick={set}
                reviewed={reviewed}
                building={!!attempt}
                prior={prior}
                compare={compareJob}
                run={run}
                select={inspectRun}
                onRetry={unapplied ? undefined : (run) => {
                  inspectRun(run)
                  reload((value) => value + 1)
                }}
                displayedRun={asset?.run}
                displayedSource={asset?.source}
                autoPlotRun={scientific.area === 'Study' && !unapplied && !asset?.source ? autoPlotRun : ''}
                solveIssue={solveIssue}
                sweepCase={(index) => submit('solve-sweep-case', index)}
                sweepDraft={sweepEditor}
                editSweep={(value) => { if (info.study) editSweep(info.study, value) }}
                flowDraft={flowEditor?.draft}
                flowConflict={flowConflict}
                flowForm={flowForm}
                editFlow={(value) => { if (info.study) editFlow(info.study, value) }}
                controlSweep={controlSweep}
                repairCase={openCaseRepair}
                caseRepair={activeRepair}
                editCaseRepair={editCaseRepair}
                saveCaseRepair={saveCaseRepair}
                doseSelection={doseSelection}
                chooseDose={chooseDose}
                calculateDose={calculateDose}
                returnPlot={!asset && !!lastResult && scientific.area !== 'Results' ? returnToPlot : undefined}
                editorBack={editorOrigin.current?.context?.area === 'Results' ? 'Back to plot' :
                  scientific.input === 'solver' || editorOrigin.current ? 'Back' : undefined}
                restoreOpener={restoredOpener.current}
                particleControls={{ particleView, saveParticleView, referenceCache, visibleRun: asset?.source?.run }}
                shortcuts={{ fieldPreferences, saveFieldPreferences }}
                onAnalyze={openAnalysis}
                particlePath={particlePath?.run === run ? particlePath : undefined}
                previewPath={(path, layer) => {
                  showParticlePath(path)
                  if (path && layer && asset?.run !== path.run) showAsset(layer)
                }}
                sweepReady={!unapplied && !!info.solver && info.ready && !info.pending_build}
                autoPlot={(layer) => {
                  if (route({ area: 'Results' })) {
                    showAsset(layer)
                    setAutoPlotRun('')
                  }
                }}
                cancel={returnFromEditor}
                dirty={setDirty}
                materialDraftChanged={dirty}
                previewEmitter={previewEmitter}
                previewBoundary={setBoundaryDraft}
                problem={inputError}
              />
            ) : settingsFailure?.base === base ? (
              <div className="pad">
                <p role="alert">Unable to load settings. {settingsFailure.message}</p>
                <button onClick={() => {
                  setSettingsFailure(undefined)
                  reload(value => value + 1)
                }}>Retry settings</button>
              </div>
            ) : (
              <p className="pad">Loading settings…</p>
            )
          ) : (
            inspect
          ),
          view: <GraphicsWindow key={initial.project} command={graphicsWindow} available={canDetachGraphics}
            title={(asset ? asset.source ? 'Result view' : 'Mesh view' : 'Geometry view') + ' · Alpha-Numerical Studio'}
            showInline={() => activate('view')}>{displayLayer}</GraphicsWindow>,
          jobs: selection,
          data: (
            <>
              <div hidden={!!analysisDock?.visible}>{measurements}</div>
              {analysisDock && <div className="analysis-panel" hidden={!analysisDock.visible}>
                <AnalysisWorkbench client={client} incoming={analysisDock.incoming}
                  initial={analysis} remember={rememberAnalysisBookmark} onSaved={() => refreshAnalyses(value => value+1)}
                  visible={analysisDock.visible && !parkedAnalysis && !layout.hidden.includes('data')}
                  particlePath={particlePath}
                  clearStreamlines={clearStreamlines}
                  inspectStreamline={(hash, active, sample) => showStreamlines(current =>
                    current?.hash === hash ? {...current, active, sample} : current)}
                  previewParticle={(source, path) => {
                    showParticlePath(path)
                    if (!path) return
                    inspectRun(source.run)
                    if (asset?.run !== source.run) showAsset({ project: client.project, revision: source.revision,
                      run: source.run, artifact: source.artifact, source })
                    if (path.reveal) activate('view')
                  }}
                  showFrame={(source, overlay) => {
                  if (scientific?.area !== 'Results' && !route({ area: 'Results' })) return
                  inspectRun(source.run)
                  showStreamlines(overlay)
                  if (overlay) {
                    showParticlePath(undefined)
                    locate(undefined)
                    if (!matchesStreamlines(streamlines, source)) visitPlot(current => current + 1)
                  }
                  showAsset({ project: client.project, revision: source.revision, run: source.run,
                    artifact: source.artifact, source })
                  activate('view')
                }} />
              </div>}
            </>
          ),
          messages: (
            <div className="pad messages">
              {task && <ActivityStrip task={task} detail={() => activate('messages')} />}
              {logs.map((x, i) => (
                <p key={i}>{x}</p>
              ))}
            </div>
          ),
          help,
          history: (
            <div className="pad">
              <h3>Saved revisions</h3>
              {Array.from({ length: Math.min(base, 100) }, (_, i) => base - i).map((revision) => (
                <button
                  key={revision}
                  onClick={() =>
                    client.query<CadSnapshot>({ op: 'revision', revision }).then(review).catch(issue)
                  }
                >
                  r{revision}
                </button>
              ))}
              {history && (
                <>
                  <h4>Read only · r{history.revision}</h4>
                  {history.nodes.map((n) => (
                    <div key={n.node}>
                      {n.label} · {n.node.slice(0, 8)}
                    </div>
                  ))}
                </>
              )}
            </div>
          ),
        }}
      />
    </Workbench>
    </ProfileLink>
    </LessonActions.Provider>
  )
}
