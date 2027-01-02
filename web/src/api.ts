import type { UnitScale } from './numbers'
import type {
  Command,
  Changes,
  Evidence,
  Source,
  ReportBlock,
  Chart,
  Table1 as Table,
} from '../../experiments/p2/contracts'
import { fixedSnapshot, planarFlux, velocityBackground } from './scene.ts'
import type { Layer, Camera, Style } from './scene'
export type { Changes, Evidence, Source }
export type TreeNode = {
  node: string
  kind: string
  label: string
  tag: string
  enabled: boolean
  parent: string | null
}
type Fact = { expression: string; si: number; unit: string; dependencies: string[]; implicit_si: boolean }
export type Facts = Record<string, Fact>
export type Problem = { error: string; details: Record<string, unknown> }
export type Preview = {
  plan: string
  before: { inputs: Facts | null }
  after: Facts
  diagnostics: Problem[]
  changes: Changes
  effects: string[]
  potential_before: number[]
  potential_after: number[]
  nodes_added: string[]
  nodes_removed: string[]
}
export type Row = {
  run: string
  attempt: string
  rev: number
  op: 'mesh' | 'solve' | 'dose'
  status: string
  requested?: number | null
  operation?: string | null
  foam?: 1 | null
  sweep?: { index: number; parameters: Record<string, string> }
  convergence?: string | null
  repairable?: boolean
}
export type Snapshot = {
  capability?: string
  project: string
  revision: number
  nodes: TreeNode[]
  inputs: Facts | null
  model_hash: string
  watermark: number
  runs: Row[]
  diagnostics: Problem[]
  proposals: { id: string; diff: Preview; status: string; base: number }[]
}
export type Field = {
  field: string
  label: string
  section: string
  value: unknown
  unit: string
  display_units: [string, string][]
  visible: boolean
  writable: boolean
  reason: string | null
  help: string
}
export type Descriptor = {
  revision: number
  node: string
  fields: Field[]
  actions: string[]
  help: string[]
  selection?: { level: string; entities: number[]; all: boolean }
  parameters: { name: string; expression: string; unit: string; writable: boolean }[]
}
export type Run = {
  supervision?: import('./JobControls').Supervision
  status: string
  revision: number
  stop_requested: boolean
  progress?: { phase: string; iteration?: number; equation?: string }
  result?: Evidence | { artifact: string; mesh: Record<string, number> }
  failure?: unknown
  intent: { topology: string; profile: { profile: string }; op: string }
}
export type Revision = {
  revision: number
  decision: { op: string; restored?: number; diff?: Preview }
  inputs: Facts | null
  model_hash: string
}
export type Preflight = {
  available: boolean
  solver?: { profile: string; openmp_threads: number }
  qualification: string
  protocol: { version: string }
}
type Request<T = Command> = T extends Command ? Omit<T, 'version' | 'project'> : never
type Auth = { project: string; csrf: string; session: string }
type Preferences = {
  cadFile: number
  cadBudget: number
  cadFiles: number
  temperatures: UnitScale[]
  forwarded: boolean
  layout: string | null
  view: string | null
  sequence: number
}
type Extra =
  | { op: 'preferences'; tab: string; sequence?: number; layout?: string; view?: string }
  | { op: 'thumbnail'; base: number; png: string }
  | { op: 'help'; base: number; node: string }
  | { op: 'export'; base: number }
  | { op: 'original-cad'; base: number; node: string }
  | { op: 'begin-cad'; base: number; format: string; checksum: string; size: number }
  | { op: 'publish-cad' | 'abort-cad'; transfer: string }
  | {
      frame?: number
      op: 'scene'
      sweep_review?: string
      revision: number
      run: string | null
      artifact: string | null
      build?: string
      worst?: number
      cut?: Layer['cut']
      volume?: Layer['volume']
      mirrored?: boolean
      planar_velocity?: boolean
      planar_flux?: boolean
      deformation?: Layer['deformation']
      metric?: Layer['metric']
      optical?: Layer['optical']
      qualityBins?: Layer['qualityBins']
      evaluation?: import('./scene').Evaluation
      difference?: NonNullable<Layer['source']>['difference']
      temporal?: NonNullable<Layer['source']>['temporal']
    }
const id = () => crypto.randomUUID().replaceAll('-', '')
export function explain(e: unknown) {
  const p = e as Problem
  if (p?.error === 'acoustic-axis-regularity')
    return 'Move the boundary condition away from X = 0. At the symmetry axis, the pressure has zero radial gradient.'
  if (p?.error === 'magnetic-axis-regularity')
    return 'Select an edge away from the symmetry axis. The azimuthal magnetic potential is zero at X = 0.'
  if (p?.error === 'plastic-umat-unavailable')
    return 'Select an Elmer installation with the J2 plastic routine in UMATLib.'
  if (p?.error === 'shell-simple-edge') return 'Select straight Cartesian edges on a flat shell.'
  if (p?.error === 'rigid-stop-face')
    return 'Select one exterior face at a Cartesian extreme, or an axial end in a revolved model.'
  if (p?.error === 'sticking-contact-mesh')
    return 'Build matching mesh nodes on both sides of the sticking contact.'
  if (p?.error === 'electrode-axis-area')
    return 'Select an electrode edge with positive area after revolution. The symmetry axis has zero area.'
  if (p?.error === 'invalid-curved-mesh-quality')
    return 'The curved mesh contains inverted or degenerate elements. Reduce the minimum size or refine the nearby curved boundaries.'
  if (p?.error === 'thermal-time-table' || p?.error === 'electrical-time-table' || p?.error === 'species-time-table' || p?.error === 'structural-time-table')
    return 'Choose a piecewise linear interpolation function from Definitions and use time in seconds as its argument.'
  if (p?.error === 'particle-rebound-walls') return 'Specular rebound requires at least one exterior flow wall.'
  if (p?.error === 'negative-concentration') return 'Use nonnegative molar concentrations at every point of the time table.'
  if (p?.error === 'initial-temperature-source')
    return 'Choose a converged stationary temperature solution on this geometry, or use Initial Values.'
  if (p?.error === 'radiation-open-enclosure')
    return 'Select every surface of one closed radiation cavity. Include the complete surface of each radiating body inside it.'
  if (p?.error === 'radiation-exterior-faces')
    return 'Select radiation surfaces exposed to the cavity.'
  if (p?.error === 'radiation-linear-mesh')
    return 'Rebuild the linear tetrahedral mesh after adding the enclosure.'
  if (p?.error === 'radiation-view-factor-budget')
    return 'Reduce the number of radiating mesh faces. The view-factor calculation is limited to 2400 faces.'
  if (p?.error === 'initial-temperature-coverage')
    return 'The archived mesh does not cover every node in the target mesh. Reuse the source mesh or choose Initial Values.'
  if (p?.error === 'initial-temperature-unavailable')
    return 'Archived initial temperature is available for transient heat conduction and Joule heating without a parameter sweep.'
  if (p?.error === 'dynamic-viscosity-needs-elmer-heat')
    return 'Viscosity as a function of temperature requires Elmer laminar or Stokes flow coupled to Heat Transfer.'
  if (p?.error === 'species-interface-required') return 'Choose the dissolved species that owns this input.'
  if (p?.error === 'remove-prescribed-mesh-motion')
    return 'Remove prescribed mesh motion before adding computed flow to Transport of Diluted Species.'
  if (p?.error === 'independent-species-study-required')
    return 'Use a stationary or time-dependent Elmer study on a fixed mesh for two dissolved species.'
  if (p?.error === 'native-cell-frame-unavailable')
    return 'The requested native cell frame is unavailable. Choose a retained time in Results.'
  if (p?.error === 'native-cell-window-unavailable')
    return 'This archive needs at least two consecutive native cell outputs for time statistics.'
  if (p?.error === 'native-cell-window-field')
    return 'Select one native pressure or velocity quantity for the time window.'
  if (p?.error === 'integration-named-selection')
    return 'Choose the named set attached to this solution or use explicit entity numbers.'
  if (p?.error === 'missing-sweep-frame') return 'The latest cases have no archived output at this time or frequency.'
  if (p?.error === 'sweep-probe-plane') return 'Use Z = 0 for a probe in planar case geometry.'
  if (p?.error === 'sweep-probe-field') return 'Choose a probe field and quantity available in the archived cases.'
  if (p?.error === 'sweep-probe-source') return 'Select a saved field on fixed Cartesian case geometry.'
  if (p?.error === 'sweep-study-incompatible')
    return 'Sweep on fixed native geometry supports stationary Elmer, transient heat and species, 3D linear structures, and frequency-domain pressure acoustics.'
  if (p?.error === 'stale-report')
    return 'This report changed in another window. Refresh the list and reopen it before saving.'
  if (p?.error === 'report-section-changed')
    return 'A selected analysis changed or was removed. Refresh the analysis catalogue before saving the report.'
  if (p?.error === 'invalid-face-range')
    return 'Enter an upper bound greater than or equal to the lower bound.'
  if (p?.error === 'invalid-face-page' || p?.error === 'invalid-face-selection')
    return 'Apply the range again to refresh the selection.'
  if (p?.error === 'invalid-face-topology')
    return 'The archive has no valid physical faces in this part of the mesh.'
  if (p?.error === 'invalid-isosurface')
    return 'Choose distinct levels inside the nodal range of the displayed three-dimensional field.'
  if (p?.error === 'empty-section')
    return 'The selected plane or level does not intersect the displayed domain. Choose another value.'
  if (p?.error === 'assembly-contact-geometry')
    return 'Use solids meeting at complete rectangular faces or straight edges.'
  if (p?.error === 'nonnegative-clearance') return 'Enter zero or a positive search clearance.'
  if (p?.error === 'invalid-thermal-resistance')
    return 'Enter a nonnegative thermal resistance in m²·K/W.'
  if (p?.error === 'invalid-electrical-resistance')
    return 'Enter a nonnegative electrical resistance in Ω·m².'
  if (p?.error === 'invalid-contact-heat-fraction')
    return 'Enter a heat fraction from 0 to 1.'
  if (p?.error === 'assembly-result-connectivity')
    return 'The solver output did not preserve both sides of the contact.'
  if (p?.error === 'spatial-distribution-unavailable')
    return 'Area and volume weighting require a fixed result on planar or meridional triangles or on spatial tetrahedra.'
  if (p?.error === 'spatial-distribution-domains')
    return 'Choose distinct domains that contain the archived field.'
  if (p?.error === 'spatial-distribution-limit')
    return 'Select fewer domains to keep the distribution within 400,000 linear cells.'
  if (p?.error === 'heat-monitor-selection')
    return 'Choose up to four assigned exterior temperature conditions for the heat monitors.'
  if (p?.error === 'heat-monitor-shared-nodes')
    return 'Choose heat monitor groups on separate boundaries. These groups share mesh nodes.'
  if (p?.error === 'face-reference-geometry')
    return 'The reference must use the same CAD component and topology.'
  if (p?.error === 'openfoam-check-mesh-unavailable')
    return 'The selected OpenFOAM installation did not provide a complete checkMesh report. Check the native attempt and Foundation installation.'
  if (p?.error === 'conjugate-fluid-domain')
    return 'Select one fluid domain in a model with connected solid domains.'
  if (p?.error === 'conjugate-no-particles')
    return 'Particle tracking is unavailable for this fluid and solid study.'
  if (p?.error === 'electrical-conductivity-needs-heat')
    return 'Use a constant conductivity or link Heat Transfer through Joule heating or Induction Heating.'
  if (p?.error === 'electrical-conductivity-temperature-table')
    return 'Choose an interpolation table in K and S/m from Definitions and enter its name followed by (T).'
  if (p?.error === 'unsupported-conductivity-orientation')
    return 'Use rotation about Z for planar solid heat transfer or component X, Y and Z for spatial solid heat transfer.'
  if (p?.error === 'job-ownership-unverified' || p?.error === 'attempt-mismatch')
    return 'Studio could not verify this attempt. Reconnect to the workstation and refresh Jobs.'
  if (p?.error === 'retry-settings-changed')
    return 'The original settings or solver installation changed. Review the study before submitting a new job.'
  if (p?.error === 'retry-historical-job')
    return 'The current model revision changed. Open Study to submit a job for the current revision.'
  if (p?.error === 'attempt-lock-held')
    return 'The earlier attempt still holds its process lock. Wait for it to finish before retrying.'
  if (p?.error === 'dose-geometry-mismatch')
    return 'Choose trajectories and a ray trace calculated on the same geometry.'
  if (p?.error === 'invalid-dose-source' || p?.error === 'unavailable-dose-source')
    return 'Choose completed particle trajectories and a completed ray trace from this project.'
  if (p?.error === 'particle-exposure-failed')
    return String(p.details?.reason || 'Exposure could not be integrated. Check that the recorded paths overlap the optical domain.')
  if (p?.error === 'optical-frame-times')
    return 'Enter increasing times for the later optical states.'
  if (p?.error === 'optical-frame-basis')
    return 'Choose optical states with the same mesh, spectral bands and batch count.'
  if (p?.error === 'exposure-history-unavailable')
    return 'The selected analysis does not contain a stored exposure history.'
  if (p?.error === 'invalid-injection')
    return 'Check that the release overlaps the fluid and that all pulses occur within the saved velocity times.'
  if (p?.error === 'particle-release-segment')
    return 'Enter distinct start and end points for the release line.'
  if (p?.error === 'particle-reference-unavailable')
    return 'The archived release and flow must match exactly. Choose a single archived solution with particle tracks.'
  if (p?.error === 'particle-reference-budget')
    return 'This relaxation time requires too many steps for the saved release. Increase τ.'
  if (p?.error === 'particle-relaxation-step')
    return 'Set the maximum time step to half the particle relaxation time or less.'
  if (p?.error === 'particle-release-box')
    return 'Each upper coordinate of the release box must exceed its lower coordinate.'
  if (p?.error === 'internal-boundary-required')
    return 'Select the shared edge between electrode and electrolyte.'
  if (p?.error === 'outside-field-domain')
    return 'This node is outside the field domain. Use Locate extrema to find valid node numbers.'
  if (p?.error === 'optical-band-limit') return 'Increase the maximum band width to use at most 16 bands.'
  if (p?.error === 'single-window-face-required')
    return 'Use a single flat face at each end of the Z axis or start with an empty ray setup.'
  if (p?.error === 'optical-window-coverage')
    return 'Choose an increasing interval covered by the wavelength samples.'
  if (p?.error === 'empty-optical-window')
    return 'Include at least one emitting wavelength in the interval.'
  if (p?.error === 'exposure-input')
    return String(p.details?.reason || 'Use a resolved trace with at least four batches.')
  if (p?.error === 'invalid-optical-spectrum')
    return String(p.details?.reason || 'Check the source spectrum.')
  if (p?.error === 'source-spectrum-citation') return 'Identify the data source for this emission spectrum.'
  if (p?.error === 'source-spectrum-density') return 'Enter at least two wavelengths for a sampled density.'
  if (p?.error === 'invalid-optical-loss')
    return String(p.details?.reason || 'Check the loss data source and wavelength table.')
  if (p?.error === 'invalid-optical-scattering')
    return String(p.details?.reason || 'Check the scattering data source and wavelength table.')
  if (p?.error === 'invalid-impedance-table')
    return String(p.details?.reason || 'Check the impedance table and its data source.')
  if (p?.error === 'negative-acoustic-resistance') return 'Enter a nonnegative specific resistance for a passive surface.'
  if (p?.error === 'zero-acoustic-impedance') return 'Use a Sound Soft boundary for zero impedance.'
  if (p?.error === 'optical-detector-boundary')
    return 'Select shared interfaces for directional measurements or exterior faces for escape or entry.'
  if (p?.error === 'zero-detector-axis')
    return 'Enter a nonzero reference axis for this detector.'
  if (p?.error === 'emitting-domain-not-adjacent')
    return 'Choose an emitting domain adjacent to every selected face.'
  if (p?.error === 'invalid-optical-scatter')
    return String(p.details?.reason || 'Check the ABg scattering parameters.')
  if (p?.error === 'invalid-ray-table')
    return 'Check the ray table. ' + (p.details?.reason || 'Each row needs seven or eight numeric columns.')
  if (p?.error === 'remove-local-sizes')
    return 'Remove local sizes before selecting Mapped. Use edge distributions for spacing.'
  if (p?.error === 'distribution-count') return 'Choose a whole number from 2 to 1000 elements per edge.'
  if (p?.error === 'boundary-layer-count') return 'Choose a whole number from 1 to 64 layers.'
  if (p?.error === 'boundary-layers-require-planar-gmsh')
    return 'Use a single planar or axisymmetric domain with a free Gmsh mesh to add boundary layers.'
  if (p?.error === 'existing-boundary-layers') return 'Open Boundary Layers under Mesh to edit its edges and thickness.'
  if (p?.error === 'remove-boundary-layers') return 'Remove Boundary Layers before switching to this mesh method.'
  if (p?.error === 'distribution-ratio')
    return 'Set the last-to-first edge length ratio between 0.01 and 100.'
  if (p?.error === 'overlapping-distribution')
    return 'An edge already has a distribution. Edit it or choose different edges.'
  if (p?.error === 'remove-gmsh-distribution')
    return 'Remove Gmsh edge distributions before switching to the OpenFOAM block mesh.'
  if (p?.error === 'material-overlap')
    return 'Domains already assigned. Edit the existing material or choose other domains.'
  if (p?.error === 'optical-medium-overlap')
    return 'One or more selected domains already have an optical medium. Edit that assignment or choose different domains.'
  if (p?.error === 'optical-medium-scope')
    return 'Add a new optical medium to change the scope. The background and domain assignments have separate settings.'
  return p?.error
    ? [
        p.error,
        ...Object.entries(p.details || {}).map(
          ([k, v]) => k + ' ' + (typeof v === 'object' ? JSON.stringify(v) : String(v)),
        ),
      ].join(' · ')
    : e instanceof Error ? e.message : String(e)
}
async function post(path: string, data: object, bearer: string, csrf?: string, signal?: AbortSignal) {
  const r = await fetch('/v1/' + path, {
    method: 'POST',
    signal,
    keepalive: 'op' in data && data.op === 'preferences',
    mode: 'same-origin',
    credentials: 'omit',
    cache: 'no-store',
    redirect: 'error',
    headers: {
      'Content-Type': 'application/json',
      Authorization: 'Bearer ' + bearer,
      ...(csrf ? { 'X-Studio-CSRF': csrf } : {}),
    },
    body: JSON.stringify(data),
  })
  if (!r.ok) throw await r.json()
  return r
}
export async function connect(credential: string) {
  const auth: Auth = await (await post('session', {}, credential.trim())).json()
  const project = auth.project
  const tab = (sessionStorage.studioTab ||= id())
  const send = (cmd: Request | Extra, signal?: AbortSignal) =>
    post('command', { ...cmd, project, version: 1 }, auth.session, auth.csrf, signal)
  const query = async <T>(cmd: Request | Extra, signal?: AbortSignal): Promise<T> =>
    (await send(cmd, signal)).json()
  const prefs = await query<Preferences>({ op: 'preferences', tab })
  let sequence = prefs.sequence
  return {
    project,
    query,
    prefs,
    save: (view?: string, layout?: string) =>
      query({ op: 'preferences', tab, view, layout, sequence: ++sequence }),
    scene: async (
      {
        revision,
        run,
        artifact,
        build,
        sweepReview,
        worst,
        cut,
        volume,
        metric,
        qualityBins,
        optical,
        mirrored,
        deformation,
        source,
      }: Layer,
      signal?: AbortSignal,
    ) =>
      (
        await send(
          {
            op: 'scene',
            revision,
            run,
            artifact,
            build,
            sweep_review: sweepReview,
            worst,
            cut,
            volume,
            metric,
            qualityBins,
            optical,
            mirrored,
            deformation,
            planar_flux: !source?.difference && !source?.temporal && fixedSnapshot(source) && source.evaluation && planarFlux(source.evaluation.field) || undefined,
            planar_velocity: !source?.difference && !source?.temporal && fixedSnapshot(source) &&
              (velocityBackground(source.evaluation?.field ?? source.quantity.field, true) ||
               velocityBackground(source.evaluation?.field ?? source.quantity.field)) || undefined,
            frame: source && source.quantity.study !== 'stationary' ? source.quantity.frame : undefined,
            evaluation: source?.evaluation,
            difference: source?.difference,
            temporal: source?.temporal,
          },
          signal,
        )
      ).arrayBuffer(),
    sendCadChunk: async (
      transfer: string,
      offset: number,
      checksum: string,
      bytes: Blob,
      signal: AbortSignal,
    ) => {
      const r = await fetch('/v1/cad-chunk', {
        method: 'POST',
        mode: 'same-origin',
        credentials: 'omit',
        cache: 'no-store',
        redirect: 'error',
        headers: {
          'Content-Type': 'application/octet-stream',
          Authorization: 'Bearer ' + auth.session,
          'X-Studio-CSRF': auth.csrf,
          'X-Studio-Block': JSON.stringify({ transfer, offset, checksum }),
        },
        body: bytes,
        signal,
      })
      if (!r.ok) throw await r.json()
      return (await r.json()).offset as number
    },
    originalCad: async (base: number, node: string) =>
      (await send({ op: 'original-cad', base, node })).blob(),
    export: async (base: number) => (await send({ op: 'export', base })).blob(),
    original: async (run: string, artifact: string) =>
      (await post('artifact', { project, version: 1, run, artifact }, auth.session, auth.csrf)).blob(),
  }
}
export type Client = Awaited<ReturnType<typeof connect>>
export function download(file: Blob, name: string) {
  const a = document.createElement('a')
  a.download = name
  a.href = URL.createObjectURL(file)
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}
// Reference-only extension contracts. No grants, data transfer or document mutation.
type Handle = { project: string; id: string; revision: number }
export type EvaluationRef = {
  source: Source
  method: keyof Omit<Evidence['values'], 'width_mm'>
  protocol: string
}
export type FigureRef = {
  source: Source
  camera: Camera
  style: Style
  renderer: string
  representation: string
}
export type DocumentRef = Handle & {
  block: Pick<ReportBlock, 'id' | 'revision'>
  evidence: EvaluationRef[]
  content: FigureRef | Chart | Table
  mode: 'linked' | 'frozen'
}
export type SharedContext = {
  model: Handle
  nodes: string[]
  investigation?: Handle
  evidence: Source[]
  document?: DocumentRef
}
export type CollaborationEvent = { context: SharedContext } & (
  | { kind: 'explanation' | 'suggestion'; text: string }
  | { kind: 'proposal'; plan: Preview }
  | { kind: 'approval'; plan: string; decisionId: string }
  | { kind: 'execution'; run: Row }
  | { kind: 'evidence'; record: Evidence }
)
