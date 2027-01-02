import { isQuality, type MeshComparisonReference, type NativeMeshReference } from './meshQuality'
import { describe, XYChart } from './ScientificChart'
import { RegionGeometry, type Emission } from './RegionGeometry'
import { chartScale, fieldIdentity, plottedField, recordChoice } from './fieldCatalogue'
import { createPortal } from 'react-dom'
import { ResultNavigator } from './ResultNavigator'
import { CircuitResponse } from './CircuitResponse'
import type { Branch, CircuitView } from './circuitSeries'
import { RayTableEditor } from './RayTableEditor'
import { SweepResponse } from './SweepResponse'
import type { SweepView } from './sweepData'
import { JobControls, RetryAttempt, jobStatus, type Supervision } from './JobControls'
import { csvCell } from './analysisReport'
import type { AnalysisDraft } from './AnalysisWorkbench'
import { EngineeringField, PropertyEditor, PropertyFacts, PropertyHeader, PropertyLinks, PropertySection } from './EngineeringForm'
import { OutputProfiles } from './OutputProfiles'
import { DomainMonitor, type History as DomainHistory } from './DomainMonitor'
import { DomainFlow, type DomainFlowReport } from './DomainFlow'
import { MechanicalContact, type MechanicalContactReport } from './MechanicalContact'
import { SpeciesConversion, type SpeciesConversionReport } from './SpeciesConversion'
import { PdeDiffusion, type PdeDiffusionReport } from './PdeDiffusion'
import { BoundaryHeatMonitor, BoundaryHeatSetup, type HeatMonitorArchive } from './BoundaryHeatMonitor'
import { OutputSchedule, type Schedule } from './OutputSchedule'
import { InletTurbulenceEditor, inletDraft, inletInput } from './InletTurbulence'
import { CellEvaluation, NativeMeshDiagnostics, type NativeMeshSource } from './CellEvaluation'
import { WallDiagnostics, type WallReport } from './WallDiagnostics'
import type { ResultView } from './resultView'
import { boundaryGlyph, type BoundaryDraft } from './physicsSymbols'
import { FlowFormulation, FlowSettings, foamClosureLabels, type FoamSettings, type FlowDraft } from './FlowBackend'
import { FreeSurfaceResults, type TankReport } from './FreeSurfaceResults'
import { SweepPanel, type Sweep, type SweepDraft } from './SweepPanel'
import { RepairPanel, type CaseRepair } from './SweepRepair'
import { ModelWizard, type GuidedDimension } from './ModelWizard'
import { VolumePhaseField } from './VolumePhaseField'
import { initialMediumLoss, initialScattering, mediumLossInput, MediumLossField, MediumScatteringField, scatteringInput } from './MediumLossField'
import { ImpedanceField, impedanceDraft, impedanceInput } from './ImpedanceField'
import { emitterDraft, emitterSpectrum, EmitterSpectrum } from './EmitterSpectrum'
import { initialPhase, phaseInput } from './volumePhase'
import { Coating, coatingInput, type FinishDraft } from './Coating'
import { OpticalStudy, OpticalReport, type TraceSettings, type TraceReport } from './OpticalStudy'
import { DoseSetup, ParticleDoseReport, type DoseReport, type DoseSelection } from './ParticleDose'
import { displayLiteral } from './numbers'
import { PhysicsCatalogue } from './Catalogues'
import {
  CouplingPanel,
  type CouplingSettings,
  Monitor,
  SolverPanel,
  type Settings,
  type Progress,
} from './SolverPanel'
import { FramePlayer } from './FramePlayer'
import { playback, selectedFrames, type SavedFrame } from './seriesPlayback'
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'

import { MaterialLibrary } from './MaterialLibrary'
import { conductivityAxes, editable, overrides, planarConductivityAxes, type Choice, type NativeCard, type Property } from './materials'
import { HeatOrientation, orientationDraft, orientationInput } from './HeatOrientation'
import { Expression, type SymbolRow } from './Expressions'
import { literal } from './completion'
import { ActionButton, type Action } from './CadCommands'
import type {
  ControlSweep,
  Assignment,
  CadBuild,
  Change,
  ConfigureSolid,
  Definition,
  Interface,
  Release,
  OpticalCoating,
  RayTable,
} from '../../experiments/p2/contracts'
import { type Client, download, explain, type Row } from './api'
import { ParticleSetup, DatasetView, type Dataset, type NativeCatalogueField } from './Dataset'
import { fieldTitle, modeLabel, plotQuantity, sameQuantity, sceneKey, type FieldSource, type FrameRequest, type Camera, type Layer, type Style, type ParticlePath } from './scene'
import { combine, parseIds } from './selection'
import { initialStyle, Viewport } from './Viewport'

type Target = NonNullable<Assignment['target_level']>
const targetLabels: Record<Target, string> = {
  domain: 'Domains',
  boundary: 'Faces',
  edge: 'Edges',
  point: 'Vertices',
}
type Spec = {
  kind: Assignment['kind']
  variant?: Assignment['variant']
  variants?: { key: NonNullable<Assignment['variant']>; label: string; fields: Spec['fields']; level?: Target | null }[]
  group?: string | null
  assignment_group?: string | null
  title: string
  level?: Target
  fields: {
    key: string
    label: string
    unit: string
    initial: string
    units: string[]
    dimension: string
  }[]
}
const directionalDetector = (spec?: Spec) => spec?.kind === 'optics.detector' &&
  (spec.variant === 'forward' || spec.variant === 'backward' || spec.variant === 'net')

type OpticalIndex = { index_card?: Choice['indexCard']; provenance: string; wavelength: number[] | null }
type Input = {
  inlet_turbulence?: Assignment['inlet_turbulence']
  electrode?: string
  species_interface?: string | null
  dispersion?: (OpticalIndex & { name: string; digest: string }) | null
  volume_phase?: Assignment['volume_phase']
  medium_loss?: Assignment['medium_loss']
  medium_scattering?: Assignment['medium_scattering']
  acoustic_impedance?: Assignment['acoustic_impedance']
  conductivity_mode?: Assignment['conductivity_mode']
  conductivity_orientation?: Assignment['conductivity_orientation']
  source_spectrum?: Assignment['source_spectrum']
  emitting_domain?: number | null
  coating?: OpticalCoating | null
  rays?: RayTable | null
  variant?: Assignment['variant']
  node: string
  label: string
  kind: string
  default: boolean
  effective?: number[]
  removable: boolean
  selection?: { level: Target; entities: number[]; all: boolean }
  source?: { library: string | null; digest: string; overrides: string[]; custom?: Choice['custom'] }
  snapshot?: Record<string, string>
  values?: Record<string, string>
  assignment?: { named?: string }
  review?: { entities: number[]; named?: string; retained?: number[]; preview?: number[]; translation_m?: number[]; emitting_domain?: number }
  repairable?: boolean
  fields: Record<string, string>
  evaluated?: Record<string, unknown>
}
type SolveScope = { active: string; active_id: string; disabled: string; node: string; interface: string; coupling: string | null }
type StudyAlternative = { kind: 'stationary' | 'time' | 'freq' | 'eigen'; blocked?: string }
type LoadIncrement = { factor: number; iterations?: number; relative_change?: number }
const finiteMaterialLabels: Record<NonNullable<ConfigureSolid['finite_material']>, string> = {
  'saint-venant-kirchhoff': 'Saint Venant–Kirchhoff',
  'neo-hookean': 'Compressible neo-Hookean',
}
const studyLabels: Record<StudyAlternative['kind'], string> = {
  stationary: 'Stationary', time: 'Time Dependent', freq: 'Frequency Domain', eigen: 'Eigenfrequency',
}

export type Info = {
  add_second_species?: boolean
  species?: { node: string; label: string; symbol: string; transport?: string }[]
  fluid_domains?: number[]
  fluid_boundaries?: number[]
  solve_scope?: SolveScope
  independent?: Pick<SolveScope, "node" | "active" | "disabled">[]
  material_fields: Property[]
  output_schedule?: Schedule | null
  study_alternative?: StudyAlternative
  study_alternatives?: StudyAlternative[]
  physics_lifecycle?: Record<string, { enabled: boolean; effects: string[] }>
  guided?: GuidedDimension[]
  sweep?: Sweep
  frequency?: string[]
  eigen?: { analysis: 'modal' | 'prestress' | 'buckling'; modes: number; shift: string }
  time?: {
    monitor_field?: string
    heat_monitors?: {node: string; label: string; selected: boolean}[]
    heat_monitor_repair?: boolean
    nodes?: number
    interval: string
    outputs: number
    substeps: number
    bdf?: '1' | '2'
    integrator?: 'heun' | 'euler'
    cfl?: number
    sine_frequency?: string | null
    maxwell?: boolean
    acoustic_initial?: boolean
    seconds: number
  }
  initial_temperature?: { run: string | null; choices: { run: string; revision: number; interpolated?: boolean }[] }
  optical_design?: import('./OpticalDesign').DesignOptions
  optical?: TraceSettings
  route?: string
  kinematics?: ConfigureSolid['kinematics']
  finite_material?: NonNullable<ConfigureSolid['finite_material']>
  foam?: FoamSettings
  foam_versions?: NonNullable<FoamSettings['version']>[]
  foam_default?: NonNullable<FoamSettings['version']>
  flow?: 'laminar' | 'stokes' | 'k_epsilon' | 'rans'
  flow_turbulence?: FoamSettings['turbulence']
  particle?: Release
  symbols: SymbolRow[]
  required: string[]
  indices?: Record<string, OpticalIndex>
  catalogue: NativeCard[]
  physics: {
    kind: string
    category: string
    title: string
    dimensions: string[]
    studies?: string[]
    formulation?: string
    backend?: string
    material?: string[]
    description: string
    status: string
    features?: { kind: string; title: string; options: string[] }[]
    admitted: boolean
  }[]
  defaults: Record<string, { label: string; description: string; material: boolean; boundary: boolean }>
  pending_build?: string
  ready: boolean
  topology: string
  inventory?: string
  runs: Row[]
  diagnostics: string[]
  issue_refs?: Record<string, {
    code: string
    component: string
    study?: string | null
    node?: string | null
    field?: string | null
    command?: string | null
    selection?: { level: Target; entities: number[] } | null
  }>
  mesh?: string
  mesh_issue?: string
  solver?: { solver?: string; profile: string; binary: string; openmp_threads: number; processes?: number }
  component: string
  study?: string
  assignments: Spec[]
  interfacePairs?: [Interface['kind'], Interface['kind']][]
  interfaces: { kind: Interface['kind']; title: string }[]
  coupling?: CouplingSettings
  settings?: Settings[]
  algorithm: NonNullable<Assignment['algorithm']>
  structured_contact?: boolean
  extent: number
  targets: Record<Target, number[]>
  domains: number[]
  exterior: number[]
  optical_faces?: Record<string, number[]>
  named: Record<string, { level: string; numbers: number[]; label?: string }>
  materials: Record<string, Record<string, string>>
  build: string
  rows: Input[]
  capabilities: unknown
}
function complexValue(real: number, imaginary?: number) {
  if (imaginary === undefined) return real.toPrecision(7)
  return real.toPrecision(7) + (imaginary < 0 ? ' − j' : ' + j') + Math.abs(imaginary).toPrecision(7)
}
type PortSpecies = 'c' | 'c2'
type PortSpeciesReading = { advective: number; mixed_mol_m3: number | null }
type FlowBalanceReport = {
  interfaces?: DomainFlowReport
  inputs?: Record<string, string>
  density_kg_m3?: number
  heat_capacity_J_kg_K?: number
  pressure_reference_m?: number[]
  revolved?: boolean
  unit: 'm^2/s' | 'm^3/s'
  pressure_drop_Pa: number | null
  net_outward: number
  boundaries: { boundary: number; label: string | null; outward: number; pressure_Pa: number
    advective?: number; mixed_mol_m3?: number | null; mixed_K?: number | null; backflow?: boolean; temperature_flow?: number
    species?: Partial<Record<PortSpecies, PortSpeciesReading>> }[]
}
type ElectricalBalanceReport = {
  unit: 'A' | 'C' | 'A/m' | 'C/m'
  integral_unit: 'W' | 'J' | 'W/m' | 'J/m'
  revolved?: true
  exterior_outward: number
  integral: number
  contact_power?: Record<string, number>
  potential: { field: string; checksum: string; mesh: string }
  domains: { domain: number; integral: number; net_outward: number }[]
  boundaries: { domain: number; boundary: number; neighbor: number | null; outward: number }[]
}
const conductivityLawLabels = {
  constant: 'Constant scalar',
  tensor: 'Conductivity tensor',
  temperature_table: 'Temperature table',
} as const

type ConductiveHeatBalance = {
  temperature: { name: string; hash: string; mesh: string }
  revolved?: true
} & ({
  unit?: 'W'
  exterior_outward_W: number
  max_interface_imbalance_W: number | null
  domains: { domain: number; net_outward_W: number; conductivity_law: keyof typeof conductivityLawLabels }[]
  boundaries: { domain: number; boundary: number; neighbor: number | null; area_m2: number; outward_W: number }[]
} | {
  unit: 'W/m'
  exterior_outward_W_per_m: number
  max_interface_imbalance_W_per_m: number | null
  domains: { domain: number; net_outward_W_per_m: number; conductivity_law: keyof typeof conductivityLawLabels }[]
  boundaries: { domain: number; boundary: number; neighbor: number | null; length_m: number; outward_W_per_m: number }[]
})
type AcousticPowerReport = {
  revolved?: true
  unit?: 'W' | 'W/m'
  exterior_active_W?: number
  exterior_active_W_per_m?: number
  absorbed_W?: number
  absorbed_W_per_m?: number
  supplied_active_W?: number
  supplied_active_W_per_m?: number
  supplied_reactive_W?: number
  supplied_reactive_W_per_m?: number
  sources?: { tag: string; label: string; domain: number; source_real_per_s: number; source_imag_per_s: number;
    area_m2?: number; volume_m3?: number; active_W?: number; active_W_per_m?: number;
    reactive_W?: number; reactive_W_per_m?: number }[]
  active_balance_residual_W?: number
  active_balance_residual_W_per_m?: number
  max_interface_imbalance_W?: number | null
  max_interface_imbalance_W_per_m?: number | null
  pressure: { name: string; hash: string; mesh: string }
  boundaries: { domain: number; boundary: number; neighbor: number | null; density_kg_m3: number;
    area_m2?: number; length_m?: number; active_W?: number; active_W_per_m?: number;
    reactive_W?: number; reactive_W_per_m?: number }[]
}
type ReactionVector = [number, number, number]
type ReactionForce = [number | null, number | null, number | null]
type SupportReactionsReport = {
  values: { tag: string; label: string; boundaries: number[]; force_N?: ReactionForce;
    force_N_per_m?: ReactionForce; moment_N_m?: ReactionVector | null; moment_N_m_per_m?: ReactionVector | null }[]
  shared_N?: ReactionForce
  shared_N_per_m?: ReactionForce
  shared_moment_N_m?: ReactionVector | null
  shared_moment_N_m_per_m?: ReactionVector | null
  origin_m?: ReactionVector
  per_depth?: true
  revolved?: true
  configuration?: 'deformed'
  field: string
  checksum: string
}
type ResolvedInlet = {
  boundary: number
  label?: string
  basis: string
  intensity: number | null
  length_m: number | null
  hydraulic_diameter_m: number | null
  opening_patches?: number
  viscosity_ratio?: number
  modified_viscosity_ratio?: number
  molecular_nu_m2_s?: number
  speed_m_s?: [number, number] | null
  values: { k?: [number, number]; epsilon?: [number, number]; omega?: [number, number];
    nuTilda?: [number, number]; nut: [number, number] }
}
type HeatReaction = { boundaries: number[] } & ({ outward_W: number } | { outward_W_per_m: number })
type PlasticState = { cells: number; checksum: string; minimum: number; maximum: number }
type RigidStopReport = {
  boundary: number
  axis: 'x' | 'y' | 'z'
  outward_sign: 1 | -1
  clearance_m: number
  minimum_gap_m: number
  maximum_gap_m: number
  status: 'open' | 'touching' | 'engaged'
  compressive_force: number
  force_unit: 'N' | 'N/m'
  measure: number
  measure_unit: 'm' | 'm²'
  mean_pressure_Pa: number
  revolved: boolean
  contact_load_sha256: string
  displacement_sha256: string
}
type BulkJouleHeatReport = {
  domains: { domain: number; power: number }[]
  generated: number
  unit: 'W' | 'W/m'
  checksum: string
  outward?: number
  residual?: number
  reaction_boundaries?: number[]
  feedback?: boolean
}
type ContactJouleHeatReport = {
  pairs: { pair: string; label: string; source: number[]; destination: number[];
    power_W_per_m?: number; power_W?: number; profile_sha256: string; source_fraction?: number;
    source_power_W_per_m?: number; destination_power_W_per_m?: number;
    area_m2?: number; maximum_trace_error_V?: number; maximum_relative_trace_error?: number;
    maximum_relative_flux_error?: number }[]
  revolved?: boolean
  spatial?: boolean
  voltage_table?: string
  voltage_V?: number
  reference_voltage_V?: number
  voltage_terminals?: { tag: string; label: string; table: string | null; voltage_V: number }[]
  voltage_programs?: { table: string; voltage_V: number }[]
  drive_programs?: { table: string; quantity: 'voltage_V' | 'current_density_A_m2'; value: number }[]
  current_density_table?: string
  current_density_A_m2?: number
  reference_current_density_A_m2?: number
  total_W_per_m?: number
  total_W?: number
  potential_sha256: string
  precursor_sha256?: string
  native_current_feedback?: boolean
  temperature_sha256?: string
  volume_current_sha256?: string
  partition: 'equal' | 'prescribed'
  conductivity_feedback?: { iterations: number; initial_contact_power: number;
    potential_tolerance_V: number; maximum_potential_change_V: number; temperature_tolerance_K?: number;
    maximum_temperature_change_K?: number; temperature_sha256?: string; precursor_temperature_sha256?: string }
  outward_W_per_m?: number
  residual_W_per_m?: number
  contact_heat_at_prescribed_W_per_m?: number
  contact_heat_at_prescribed_W?: number
  outward_W?: number
  residual_W?: number
  reaction_boundaries?: number[]
}
type ContactThermalEnergyReport = {
  stored: number
  energy_unit: 'J' | 'J/m'
  power_unit: 'W' | 'W/m'
  reference_time_s: number
  temperature_sha256: string
  bdf: number
  substeps: number
  storage_rate: number | null
  storage_method?: 'tabulated_heat_capacity'
  enthalpy_rate?: number | null
  balance?: {
    outward: number; bulk_joule: number; contact_joule: number; volumetric: number; residual: number
    temperature_outward?: number; prescribed_inward?: number; convective_outward?: number; radiative_outward?: number; shared_surface_outward?: number
  }
}
type RadiationSurface = { label: string; boundaries: number[]; emissivity: number; area_m2: number; mean_temperature_K: number }
type ElectricalContact = {
  pair: string
  label: string
  source: number[]
  destination: number[]
  resistance_ohm_m2: number
  resistance_result?: { table: string; temperature_range_K: [number, number]; resistance_range_ohm_m2: [number, number] }
  source_V: number
  destination_V: number
  current_density_A_m2: number
  current: number
  current_unit: 'A' | 'A/m'
  measure: number
  revolved?: boolean
}
type ThermalContactReport = {
  pair: string
  label?: string
  source: number[]
  destination: number[]
  resistance_m2K_W: number
  source_K: number
  destination_K: number
  heat_flux_W_m2: number
  measure: number
  heat_rate: number
  rate_unit: 'W' | 'W/m'
  revolved?: true
}
type SubmittedSchedule = {
  label: string; field: string; level: string; entities: number[]; table?: string; unit: string
  samples: [number, number][]; checksum: string
  species?: string
  spatial_multiplier?: string
}
export type Job = {
  attempt: string
  supervision?: Supervision
  run: string
  revision: number
  status: string
  progress?: Progress
  failure?: Record<string, unknown> & { resolved_turbulence?: ResolvedInlet[] }
  intent: { op: string; topology?: string; component?: string; solve_scope?: SolveScope; sweep?: Row['sweep']; output_schedule?: Schedule }
  result?: Dataset & {
    stats?: {
      types: Record<string, number>
      min_segment_m?: number
      max_segment_m?: number
      boundary_layers?: { node: string; boundaries: number[]; first: number; layers: number; stretch: number; thickness: number }[]
    }
    domain_history?: DomainHistory
    acoustic_diffusivity?: { domain: number; diffusivity_m2_s: number }[]
    acoustic_initial_state?: { pressure: string; pressure_rate: string }
    transient_acoustic_impedance?: {
      node: string
      boundaries: number[]
      resistance_Pa_s_m: number
      fluid_impedance_Pa_s_m: number
      normal_reflection: number
    }[]
    heat_monitors?: HeatMonitorArchive[]
    series?: (Dataset & {
      acoustic_power?: AcousticPowerReport
      beam_translation_negligible?: boolean
      pde_diffusion?: PdeDiffusionReport
      circuit?: Branch[]
      thermal_reaction?: HeatReaction
      radiation_enclosure?: RadiationSurface[]
      thermal_contacts?: ThermalContactReport[]
      electrical_contacts?: ElectricalContact[]
      bulk_joule_heat?: BulkJouleHeatReport
      contact_thermal_energy?: ContactThermalEnergyReport
      contact_joule_heat?: ContactJouleHeatReport
      shell_sections?: ShellSection[]
      support_reactions?: SupportReactionsReport
      plastic_state?: PlasticState
      foam_balance?: FlowBalanceReport
      elmer_balance?: FlowBalanceReport
      electrode_motion?: {
        solved_V?: number
        average_A_m2?: number
        target_A_m2?: number
        label: string
        current_A_per_m: number
        maximum_motion_m: number
        profile?: {
          Ra: number
          Rq: number
          Rz: number
          i_avg: number
          i_min: number
          i_max: number
          peak_to_mean?: number
        }
      }[]
      source: FieldSource
      values: Record<string, number>
    })[]
    elmer_balance?: FlowBalanceReport
    pressure_reference_m?: number[]
    electrical_balance?: ElectricalBalanceReport
    electrical_contacts?: ElectricalContact[]
    conductive_heat_balance?: ConductiveHeatBalance
    support_reactions?: SupportReactionsReport
    maxwell?: { domain: number; viscosity_Pa_s: number }[]
    finite_material?: NonNullable<ConfigureSolid['finite_material']>
    load_continuation?: LoadIncrement[]
    capacitance_F?: number
    capacitance_F_per_rad?: number
    capacitance_F_per_m?: number
    foam_mesh?: {
      version: string
      cells: number
      source: NativeMeshSource
      mesh_check: { status: 'passed' | 'issues' }
    }
    foam?: {
      rho?: number
      cell_hash?: string
      cell_frames?: { frame: number; time_s: number; cell_hash: string }[]
      cell_history_issue?: 'archive-budget'
      block_distribution?: NonNullable<FoamSettings['distribution']>
      tank?: TankReport
      version?: string
      closure?: keyof typeof foamClosureLabels
      turbulence?: Record<string, number[]>
      resolved_turbulence?: ResolvedInlet[]
      rough_walls?: { boundary: number; label: string | null; height_m: number; constant: number }[]
      cells: number
      iterations: number
      max_speed_m_s: number
      pressure_Pa: number[]
      flow_balance?: FlowBalanceReport
      flow_history_hash?: string
      wall?: WallReport
    }
    optical?: TraceReport
    dose?: DoseReport
    conductivity?: { material: string; interval_K: number[]; valid_interval_K: number[] }[]
    thermal_laws?: { material: string; property: 'k' | 'Cp' | 'sigma' | 'mu' | 'E'; interval_K: number[];
      valid_interval_K: number[]; value_interval_Pa?: number[] }[]
    initial_temperature?: {
      run: string; revision: number; artifact: string; mesh_hash: string; field_hash: string
      target_mesh_hash?: string; mapped_field_hash?: string; mapped_nodes?: number
    }
    heat_schedules?: SubmittedSchedule[]
    electrical_schedules?: SubmittedSchedule[]
    species_schedules?: SubmittedSchedule[]
    pde_schedules?: SubmittedSchedule[]
    species_conversion?: SpeciesConversionReport
    pde_diffusion?: PdeDiffusionReport
    load_schedules?: SubmittedSchedule[]
    energy_J?: number
    energy_J_per_m?: number
    thermal_reaction?: HeatReaction
    radiation_enclosure?: RadiationSurface[]
    thermal_contacts?: ThermalContactReport[]
    foam_balance?: FlowBalanceReport
    circuit?: Branch[]
    electrode_geometry?: '2D' | '2Daxi' | '3D'
    bulk_joule_heat?: BulkJouleHeatReport
    contact_joule_heat?: ContactJouleHeatReport
    contact_thermal_energy?: ContactThermalEnergyReport
    plastic_state?: PlasticState
    rigid_stop?: RigidStopReport
    beam?: BeamTerminals
    shell_sections?: ShellSection[]
    mechanical_contacts?: MechanicalContactReport[]
    electrochemical_heat?: {
      unit: 'W' | 'W/m'
      electrode: number
      electrolyte: number
      activation: number
      generated: number
    }
    electrodes?: {
      tag: string
      label: string
      current_A?: number
      current_A_per_m?: number
      reactions?: { tag: string; label: string; current_A_m2: number[] }[]
      efficiency?: number[]
      dissolution_m_s?: number[]
      main_A_m2?: number[]
      kinetic_A_m2?: number[]
      dphi_film_V?: number[]
      eta_eff_V?: number[]
      solved_V?: number
      target_A?: number
      target_A_per_m?: number
      target_A_m2?: number
      average_A_m2?: number
    }[]
    monitor?: Progress
    source?: FieldSource
    artifact?: string
    mesh: { nodes: number; elements: number; order: number }
    volume_method?: string
    values?: Record<string, number>
    deck?: string
    convergence?: string
    verification: string
    physical_validation: string
    worst?: { cell: number; region: number; quality: number }[]
  }
}
type Plot = { x: number[]; y: number[]; x_unit: string; y_unit: string }
type Props = {
  previewEmitter?: (source?: Emission) => void
  resultSlot?: HTMLDivElement | null
  plotVersion: number
  openSavedPlot: (view: ResultView) => void
  focusTools?: () => void
  analysisVersion?: string
  circuitView?: CircuitView
  saveCircuit: (view: CircuitView) => void
  responseView?: SweepView
  saveResponse: (view: SweepView) => void
  projectTitle: string
  client: Client
  base: number
  scene?: CadBuild
  locked: boolean
  commit: (c: Change) => Promise<void>
  info: Info
  dimensions: (string | undefined | null)[]
  context: Context
  parameters: SymbolRow[]
  actions: Action[]
  navigate: (id: string, field?: string, opener?: string) => void
  sizeDomain: (domain: number, opener: string) => void
  sizeNativeWall: (boundary: number) => void
  nativeMeshReference?: NativeMeshReference
  pinNativeMesh: (reference?: NativeMeshReference) => void
  nativeMeshReview?: string
  closeNativeMeshReview: () => void
  pick: (level: Target | 'object', ids: number[]) => void
  reviewed: boolean
  building: boolean
  prior?: Job
  compare: (job: Job) => void
  run: string
  select: (run: string) => void
  onRetry?: (run: string) => void
  displayedRun?: string | null
  displayedSource?: FieldSource | null
  problem: string
  cancel: () => void
  editorBack?: string
  restoreOpener?: string
  dirty: (value: boolean) => void
  materialDraftChanged: boolean
  show: (layer?: Layer, location?: import('./scene').NodeLocation) => void
  displayReport: (job?: Job) => void
  focusReport: () => void
  level: Target | 'object'
  picked: number[]
  format: (n: number) => string
  build: () => void
  previewBoundary: (draft?: BoundaryDraft) => void
  autoPlotRun?: string
  autoPlot: (layer: Layer) => void
  solveIssue?: string
  sweepCase: (index: number) => Promise<boolean>
  sweepReady: boolean
  sweepDraft?: SweepDraft
  editSweep: (draft?: SweepDraft) => void
  controlSweep: (action: ControlSweep['action'], study: string) => Promise<void>
  flowDraft?: FlowDraft
  flowConflict: boolean
  flowForm: number
  editFlow: (draft?: FlowDraft) => void
  repairCase: (run: string) => void
  caseRepair?: CaseRepair
  editCaseRepair: (repair?: CaseRepair) => void
  saveCaseRepair: () => void
  doseSelection: DoseSelection
  chooseDose: (selection: DoseSelection) => void
  calculateDose: (selection: DoseSelection) => Promise<boolean>
  particlePath?: ParticlePath
  previewPath: (path?: ParticlePath, layer?: Layer) => void
  returnPlot?: () => void
  particleControls: import('./ParticleResults').ParticleControls
  shortcuts: import('./fieldCatalogue').FieldPreferencesControls
  onAnalyze: (draft?: AnalysisDraft) => void
}
export type Context = {
  duplicate?: boolean
  retarget?: boolean
  custom?: boolean
  openLibrary?: boolean
  material?: string
  area: string
  input?: string
  family?: string
  species?: string
  node?: string
  field?: string
  wallToRefine?: number
  domainToRefine?: number
  opener?: string
}

const archiveDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'short', timeStyle: 'medium' })

function ArchivePicker({ rows, run, base, select, job, results }: {
  rows: Row[]
  run: string
  base: number
  select: (id: string) => void
  job?: Job
  results: boolean
}) {
  if (!rows.length) return null
  const selected = rows.find((row) => row.run === run)
  const selectedDate = selected?.requested && new Date(selected.requested * 1000)
  const stamp = selectedDate && Number.isFinite(selectedDate.getTime()) ? archiveDate.format(selectedDate) : ''
  const formatted = rows.map((r) => {
    const name = r.sweep ? `Sweep case ${r.sweep.index + 1}` :
      r.op === 'dose' ? 'Particle radiant exposure' : r.op === 'mesh' ? 'Mesh' :
        r.operation === 'trace-rays' ? 'Ray trace' : 'Solution'
    const status = job?.run === r.run ? job.supervision?.state ?? job.status : r.status
    return `${name} · r${r.rev}${r.rev !== base ? ' · Historical' : ''} · ${r.convergence && r.convergence !== 'unknown' ? r.convergence : jobStatus(status)}`
  })
  const repeats = new Map<string, number>()
  for (const caption of formatted) repeats.set(caption, (repeats.get(caption) || 0) + 1)
  return (
    <div className="engineering-form">
      <EngineeringField label={results ? 'Dataset' : 'Attempt'} detail={selected && <small>
        {[results && (selected.rev !== base ? 'Historical revision' : 'Current revision'),
          results && jobStatus(job?.run === run ? job.supervision?.state ?? job.status : selected.status), stamp]
          .filter(Boolean).join(' · ')}
      </small>}>
        <select value={run} onChange={(event) => select(event.target.value)}>
          {rows.map((r, index) => {
            const caption = formatted[index]
            const duplicate = (repeats.get(caption) ?? 0) > 1
            return <option value={r.run} key={r.run}>
              {duplicate ? `Attempt ${rows.length - index} · ${caption}` : caption}
            </option>
          })}
        </select>
      </EngineeringField>
    </div>
  )
}
export function solverDestination(info: Info) {
  return info.foam
    ? 'foam-solver-settings'
    : info.route === 'optics'
      ? 'optical-solver-settings'
      : 'elmer-solver-settings'
}
export function meshReason(issue?: string) {
  const messages: Record<string, string> = {
    'mapped-opposite-counts': 'Give opposite edges equal element counts.',
    'mapped-missing-counts': 'Add a Distribution to each of the four edges.',
    'mapped-node-limit': 'Reduce edge counts to stay within 250,000 nodes.',
    'mapped-domain-required': 'Use one four-sided domain with compatible physics or remove Mapped.',
    'missing-mesh-settings': 'Choose a mesh method and specify the element size or distributions.',
    'reassignment-required': 'Review mesh selections after rebuilding the geometry.',
  }
  return issue && (messages[issue] || issue)
}

export function areaOf(kind: string) {
  if (/^(materials?)(\.|$)/.test(kind)) return 'Materials'
  if (
    /^(physics|ec|es|ht|spf|solid|dg|tds|pde|cd|acpr|plate|beam|shell|mf|cir|optics|mp|multiphysics)(\.|$)/.test(kind)
  )
    return 'Physics'
  if (/^(mesh|local)(\.|$)/.test(kind)) return 'Mesh'
  if (/^(studies|study|solver)(\.|$)/.test(kind)) return 'Study'
  if (/^(results?|dataset|plot)(\.|$)/.test(kind)) return 'Results'
  if (/^(variables|definitions|global|globaldefs|func)(\.|$)/.test(kind)) return 'Definitions'
  return ''
}
function explainGeometry(code: string) {
  const messages: Record<string, string> = {
    'prepare-required': 'Build all geometry to select domains and faces.',
    'stale-geometry': 'Geometry changed. Build all to check existing assignments.',
    'prescribed-heat-velocity':
      'Use prescribed velocity with Heat Transfer alone in a planar or 3D model. Remove it before coupling computed flow.',
    'migration-boundaries-required': 'For 2D ion migration use prescribed potential and concentration on matching edges. Remove reactions, current sources and flux conditions first.',
    'planar-component-required': 'Create a 2D component to model the plate midsurface.',
    'single-component-required': 'Choose a model with one Cartesian component.',
    'single-3d-component-required': 'Choose a model with one 3D component for this study.',
    'unsupported-assembly': 'Use a paired assembly for stationary or time-dependent Heat Transfer in Solids, or form a union for other studies.',
    'assembly-contact-geometry': 'Use two solids that meet across one complete rectangular face or straight edge.',
    'import-meshing-unavailable': 'Imported geometry supports inspection only in this study.',
    'unsupported-construction': 'This study cannot mesh retained Boolean inputs or selected-edge rounding.',
  }
  return messages[code] || code
}
const active = (state: string) => ['running', 'queued', 'stopping', 'unknown'].includes(state)

function ModeSettings({
  acoustic,
  plate,
  beam,
  shell,
  section,
  axial,
  study,
  settings,
  locked,
  dirty,
  commit,
}: Pick<Props, 'dirty' | 'commit' | 'locked'> & {
  acoustic: boolean
  plate: boolean
  beam: boolean
  shell: boolean
  section: boolean
  axial: boolean
  study: string
  settings: NonNullable<Info['eigen']>
}) {
  const [draftAnalysis, setAnalysis] = useState(settings.analysis)
  const unloaded = acoustic || plate || beam || axial
  const analysis = unloaded ? 'modal' : draftAnalysis
  return (
    <form
      className="scienceFields"
      onChange={() => dirty(true)}
      onSubmit={(e) => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        void commit({
          op: 'configure-eigen',
          study,
          analysis,
          modes: Number(data.get('modes')),
          shift: analysis === 'buckling' ? '0[Hz]' : String(data.get('shift')),
        })
      }}
    >
      <fieldset className="engineering-form" disabled={locked}>
        <legend>{acoustic ? 'Acoustic cavity modes' : plate ? 'Plate modes · unloaded' : beam ? 'Beam modes · unloaded' : shell ? 'Shell modes and stability' : axial ? 'Section modes · unloaded' :
          section ? 'Planar modes and stability' : 'Structural modes · fixed supports'}</legend>
        {acoustic && <p>Hard and pressure-release walls define the cavity. A closed hard cavity includes a uniform 0 Hz mode.</p>}
        {axial && <p>Axisymmetric modes are uniform around the axis.</p>}
        {!unloaded && (
          <EngineeringField label="Analysis">
            <select value={analysis} onChange={(e) => setAnalysis(e.target.value as typeof analysis)}>
              <option value="modal">Unloaded eigenfrequency</option>
              {!shell && <option value="prestress">Prestressed eigenfrequency</option>}
              <option value="buckling">Linear buckling</option>
            </select>
          </EngineeringField>
        )}
        {analysis === 'buckling' && (
          <p>Factors multiply the applied load. Negative factors reverse its direction.</p>
        )}
        <EngineeringField label="Number of modes">
          <input name="modes" required type="number" min={1} max={12} defaultValue={settings.modes} />
        </EngineeringField>
        {analysis !== 'buckling' && (
          <EngineeringField label="Search frequency (Hz)">
            <input name="shift" required defaultValue={settings.shift} />
          </EngineeringField>
        )}
        <button type="submit">Apply modal settings</button>
      </fieldset>
    </form>
  )
}
export function Science({
  resultSlot, analysisVersion, focusTools, previewEmitter,
  plotVersion, openSavedPlot,
  responseView, saveResponse, circuitView, saveCircuit, client,
  projectTitle,
  base,
  scene,
  locked,
  commit,
  show,
  displayReport,
  focusReport,
  info,
  dimensions,
  context,
  parameters,
  actions,
  navigate,
  sizeDomain,
  sizeNativeWall,
  nativeMeshReference, pinNativeMesh, nativeMeshReview, closeNativeMeshReview,
  pick,
  reviewed,
  building,
  prior,
  compare,
  run: attemptedRun,
  select,
  onRetry,
  displayedRun,
  displayedSource,
  dirty,
  cancel,
  editorBack,
  restoreOpener,
  problem,
  level,
  picked,
  format,
  build,
  previewBoundary,
  autoPlotRun,
  autoPlot,
  solveIssue,
  sweepCase,
  sweepReady,
  sweepDraft,
  editSweep,
  controlSweep,
  flowDraft,
  flowConflict,
  flowForm,
  editFlow,
  repairCase,
  caseRepair,
  editCaseRepair,
  saveCaseRepair,
  doseSelection,
  chooseDose,
  calculateDose,
  particlePath,
  previewPath,
  returnPlot,
  materialDraftChanged,
  onAnalyze, shortcuts, particleControls,
}: Props) {
  const [converting, convert] = useState(false)
  const written = useRef<Record<string, string>>({})
  const [rendered, renderValues] = useState<Record<string, string>>({})
  const [display, units] = useState<Record<string, string>>({})
  const [error, fail] = useState('')

  const [job, setJob] = useState<Job>()
  const [archiveError, setArchiveError] = useState('')
  const editor = useRef<HTMLDivElement>(null)
  const focusedOpener = useRef('')
  useEffect(() => {
    if (!restoreOpener || focusedOpener.current === restoreOpener) return
    const opener = CSS.escape(restoreOpener)
    const button = editor.current?.querySelector<HTMLElement>(`[data-editor-opener="${opener}"], [data-command="${opener}"]`)
    if (!button) return
    const details = button.closest('details')
    if (details) details.open = true
    button.focus()
    focusedOpener.current = restoreOpener
  }, [restoreOpener, job])

  const [form, edit] = useState<{ spec: Spec; node?: string }>()
  useEffect(() => {
    const studyField = context.area === 'Study' && context.field === 'sine_frequency'
    if (!context.field || (!studyField && (!form?.node || context.node !== form.node))) return
    const control = document.getElementById('input-' + context.field)
    control?.focus({ preventScroll: true })
    control?.scrollIntoView({ block: 'nearest' })
  }, [context.area, context.field, context.node, form?.node])
  const mapped = info.rows?.some((row) => row.kind === 'mesh.mapped')
  const boundaryLayers = info.rows?.some((row) => row.kind === 'mesh.bl')
  const triangleLabel = mapped
    ? 'Gmsh · mapped quadratic quadrilaterals'
    : boundaryLayers ? 'Gmsh · triangles and boundary-layer quadrilaterals'
    : info.route === 'plate'
      ? 'Gmsh · linear triangles · Smitc'
      : info.flow
        ? 'Gmsh · linear triangles'
        : 'Gmsh · quadratic triangles'
  const axial = dimensions[0] === '2Daxi'
  const planar = axial || dimensions[0] === '2D'
  const shellSurface = dimensions[0] === '2Dsurf'
  const boundaryName = dimensions[0] === '1D' ? 'endpoints' : planar || shellSurface ? 'edges' : 'faces'
  const tetrahedra = dimensions[0] === '3D' && !info.structured_contact
  const fixedMeshLabel = info.structured_contact ? 'Gmsh · mapped linear bricks for spatial contact'
    : dimensions[0] === '1D' ? 'Gmsh · linear beam segments'
    : shellSurface ? 'Gmsh · ' + (info.assignments.find(row => row.kind === 'mesh.size')?.title || 'Shell mesh')
    : triangleLabel
  const structuralTime = info.route === 'solid' || info.route === 'beam' || info.route === 'shell'
  const [electrodeId, setElectrodeId] = useState('')
  const [speciesId, setSpeciesId] = useState('')
  const surfaces = (info.rows || []).filter(
    (r) => r.kind === 'cd.es' && r.assignment && !r.variant?.endsWith('primary'),
  )
  const [algorithm, setAlgorithm] = useState(info.algorithm)
  const [emittingDomain, emitInto] = useState<number>()
  const allowedIds = (spec: Spec) => {
    if (spec.kind.startsWith('spf.') && info.fluid_domains)
      return spec.level === 'domain' ? info.fluid_domains : info.fluid_boundaries ?? []
    if (spec.kind === 'cd.ies' || directionalDetector(spec))
      return info.targets.boundary.filter(id => !info.exterior.includes(id))
    if (spec.kind === 'optics.detector' && spec.variant === 'incident') return info.targets.boundary
    if (spec.kind === 'optics.surfsrc' && emittingDomain !== undefined)
      return info.targets.boundary.filter(id => info.optical_faces?.[id]?.includes(emittingDomain))
    if (['local.size', 'mesh.distribution'].includes(spec.kind)) return info.targets[spec.level!] ?? []
    return spec.level === 'domain' ? info.domains : info.exterior
  }
  const [inlet, setInlet] = useState(() => inletDraft())
  const [phase, updatePhase] = useState(() => initialPhase())
  const [mediumLoss, changeMediumLoss] = useState(() => initialMediumLoss())
  const [scattering, changeScattering] = useState(() => initialScattering())
  const [impedance, changeImpedance] = useState(() => impedanceDraft())
  const [sourceSpectrum, changeSourceSpectrum] = useState(() => emitterDraft())
  const [coating, setCoating] = useState<FinishDraft>({ layers: [] })
  const [rays, setRays] = useState<RayTable>({ text: '', length_unit: 'mm', exterior: 'void' })
  const [inputs, type] = useState<Record<string, string>>({})
  const [heatConductivity, setHeatConductivity] = useState<Assignment['conductivity_mode']>()
  const [heatOrientation, setHeatOrientation] = useState(() => orientationDraft())
  const [lib, source] = useState('')
  const [indexCard, setIndexCard] = useState<Choice['indexCard']>()
  const [custom, origin] = useState<Choice['custom']>()
  const [previousMaterial, keepPreviousMaterial] = useState<{
    inputs: typeof inputs
    library: typeof lib
    custom: typeof custom
    conductivity: typeof heatConductivity
    orientation: typeof heatOrientation
    display: typeof display
    rendered: typeof rendered
    written: typeof written.current
    numbers: string
    named: string
    selected: number[]
  }>()
  const baseline = (key: string) =>
    key && key === saved?.source?.library
      ? (saved.snapshot ?? info.materials[key])
      : info.materials[key] || {}
  const [repair, setRepair] = useState(false)
  const [named, name] = useState('')
  const [numbers, write] = useState('')
  const [def, define] = useState<Definition>()
  const [table, rows] = useState('')
  const [plot, draw] = useState<Plot>()
  const [range, bounds] = useState(['0', '1'])
  const sampleRequest = useRef(0)
  const area = context.area
  const inResults = area === 'Results'
  const meshArchive = area === 'Mesh' && info.route !== 'optics'
  const archived = inResults ? info.runs.filter((r) => r.status === 'completed' && r.op !== 'mesh')
    : meshArchive ? info.runs.filter(r => info.foam ? r.foam : r.op === 'mesh' && !r.foam) : info.runs
  const run = (inResults || meshArchive) && !archived.some((r) => r.run === attemptedRun)
    ? ((meshArchive && archived.find(r => r.run === info.mesh)) || archived.find(r => r.rev === base) || archived[0])?.run || ''
    : attemptedRun
  const resultAnchor = useId()
  const openedDataset = useRef('')
  const condition = context.node && info.defaults[context.node]
  const saved = info.rows?.find((r) => r.node === context.node)
  const contextSpecies = info.species?.find((item) =>
    item.node === (context.species || saved?.species_interface || context.node))
  const knots = saved?.evaluated?.knots as Plot | undefined
  const live = scene?.final && scene.revision === base
  const relevant = (kind: string) =>
    areaOf(kind) === area &&
    (!context.family || kind.startsWith(context.family + '.') || kind === 'physics.' + context.family)
  const visibleActions = actions.filter(
    (a) =>
      a.group === area &&
      (!context.family ||
        a.id.startsWith('add-mp.') ||
        (context.family === 'tds' && a.id === 'add-second-species') ||
        (a.id.startsWith('input-') && relevant(a.id.slice(6)))),
  )
  const symbols = [...parameters, ...info.symbols]
  const materialDomains = named ? info.named[named]?.numbers ?? [] : numbers.split(',').map(Number).filter(Boolean)
  const modelMaterialKeys = info.fluid_domains && materialDomains.length &&
    !materialDomains.some(id => info.fluid_domains?.includes(id))
    ? info.required.filter(key => key !== 'mu') : info.required
  const directionalHeat = (heatConductivity ?? (conductivityAxes.some(key => inputs[key]?.trim())
    ? 'directional' : 'isotropic')) === 'directional'
  const heatAxes = planar ? planarConductivityAxes : conductivityAxes
  const materialRequired = modelMaterialKeys.flatMap(key => key === 'k' && directionalHeat ? heatAxes : [key])
  function changeInput(key: string, value: string) {
    dirty(true)
    written.current[key] = display[key] || ''
    renderValues(({ [key]: _, ...rest }) => rest)
    type({ ...inputs, [key]: value })
  }

  function timeSchedule(kind: string, key: string, unit: string) {
    const structuralSchedule = ['solid.bload', 'solid.bodyload', 'solid.disp', 'beam.tip', 'beam.line_load', 'shell.edge_load'].includes(kind)
    if ((!structuralSchedule && !['ht.source/Q0', 'ht.temperature/T0', 'ht.heatflux/q0', 'ht.heatflux/h', 'ht.heatflux/Text',
      'ht.radiation/Tamb', 'ht.radiation/eps', 'tds.conc/c0', 'tds.flux/N0', 'tds.reac/R0', 'pde.cfeq/f', 'pde.dir/r', 'pde.flux/g',
      'pde.flux/q', 'shell.pressure/p', 'ec.pot/V0', 'ec.ncd/Jn'].includes(kind + '/' + key))
      || [...symbols, ...local].some(symbol => symbol.name === 't')) return
    const tables = info.rows.filter(row => row.kind === 'func.interp' && row.evaluated?.argument === 's'
      && row.evaluated.unit === unit).map(row => ({ node: row.node, label: row.label, name: String(row.evaluated?.name ?? row.label) }))
    const expression = inputs[key] ?? ''
    const law = kind === 'ec.pot' && key === 'V0'
      ? expression.match(/^\s*(\w+)\(\s*t\s*\)\s*(\*\s*\(.+\))?\s*$/)
      : expression.match(/^\s*(\w+)\(\s*t\s*\)\s*$/)
    const name = law?.[1] ?? ''
    if (!tables.length && !name) return
    return <label className="materialUnit">
      Time table
      <select aria-label={'Time table for ' + key} value={name}
        onChange={event => {
          const selected = event.target.value
          if (selected) changeInput(key, selected + '(t)' + (law?.[2] ?? ''))
        }}>
        <option value="" disabled>Choose an interpolation function</option>
        {name && !tables.some(row => row.name === name) &&
          <option value={name} disabled>{name} · unavailable</option>}
        {tables.map(row => <option value={row.name} key={row.node}>{row.label}</option>)}
      </select>
    </label>
  }

  function temperatureLaw(key: string) {
    if (!info.required.includes(key) || !info.rows.some(r => r.kind === 'physics.ht')) return
    if (key === 'sigma' && !info.rows.some(r => r.kind === 'physics.ec')) return
    if (key === 'E' && !info.rows.some(r => r.kind === 'mp.te')) return
    const axes = key === 'sigma' ? ['S/m', 'metalSigma'] : key === 'k' ? ['W/(m*K)', 'wallK']
      : key === 'Cp' ? ['J/(kg*K)', 'wallCp'] : key === 'E' ? ['Pa', 'elasticModulus'] : null
    if (!axes) return
    const [unit, example] = axes
    const tables = info.rows.filter(r => r.kind === 'func.interp' && r.evaluated?.argument === 'K'
      && r.evaluated.unit === unit && Array.isArray(r.evaluated.interval))
    if (!tables.length) return <small>For {example}(T), define an interpolation table in Definitions with axes K and {unit}.</small>
    return tables.map(({ node, label, evaluated }) => {
      const call = String(evaluated?.name ?? label) + '(T)'
      const active = inputs[key]?.trim() === call
      return <small key={node}>
        {active ? <strong>Using {call}</strong> :
          <button type="button" onClick={() => changeInput(key, call)}>Use {call}</button>} · {(evaluated!.interval as number[]).map(format).join('–')} K
      </small>
    })
  }

  const functions = (info.rows || [])
    .filter((r) => r.kind.startsWith('func.'))
    .map((r) => ({
      name: r.label + '()',
      unit: String(r.evaluated?.unit),
      descr:
        'Project function · ' +
        String(r.evaluated?.parameter || 'x') +
        ' in ' +
        String(r.evaluated?.argument),
    }))
  const local = (info.rows || [])
    .filter((r) => r.kind === 'variables')
    .map((r) => ({
      name: r.label,
      descr: 'Component variable',
      unit: String(r.evaluated?.unit),
      si: Number(r.evaluated?.si),
    }))
  function applyLibrary(choice: Choice, apply = false, target?: number[], focusField?: string) {
    if (!form) return false
    const fields = choice.library ? editable(baseline(choice.library), form.spec.fields) : choice.properties
    const mode = conductivityAxes.some(key => fields[key]?.trim()) ? 'directional'
      : directionalHeat ? 'isotropic' : undefined
    const ids = apply ? target ?? (named ? [] : parseIds(numbers, info.domains)) : undefined
    if (materialDraftChanged) keepPreviousMaterial({
      inputs, library: lib, custom, conductivity: heatConductivity, orientation: heatOrientation, display, rendered, written: written.current,
      numbers, named, selected: level === 'domain' ? picked : [],
    })
    fail('')
    dirty(true)
    source(choice.library)
    origin(choice.custom)
    setHeatConductivity(mode)
    setHeatOrientation(orientationDraft())
    type(fields)
    if (target) {
      name('')
      write(target.join(', '))
      if (reviewed) pick('domain', target)
    }
    units({})
    renderValues({})
    written.current = {}
    if (apply) {
      void commit({
        op: 'assign',
        kind: 'material',
        build: info.build,
        node: form.node,
        fields: overrides(fields, baseline(choice.library)),
        custom: choice.custom,
        conductivity_mode: mode,
        conductivity_orientation: null,
        library: choice.library || null,
        named: target ? null : named || null,
        repair_named: !named && !target && repair ? saved?.review?.named : undefined,
        numbers: ids ?? [],
      })
    } else if (focusField) requestAnimationFrame(() => document.getElementById('input-' + focusField)?.focus())
    return true
  }
  function restoreMaterial() {
    if (!previousMaterial) return
    type(previousMaterial.inputs)
    source(previousMaterial.library)
    origin(previousMaterial.custom)
    setHeatConductivity(previousMaterial.conductivity)
    setHeatOrientation(previousMaterial.orientation)
    units(previousMaterial.display)
    renderValues(previousMaterial.rendered)
    written.current = previousMaterial.written
    name(previousMaterial.named)
    write(previousMaterial.numbers)
    if (reviewed) pick('domain', previousMaterial.selected)
    keepPreviousMaterial(undefined)
    fail('')
  }
  function issue(e: unknown) {
    fail(explain(e))
  }
  function start(spec: Spec, row?: Input, domains?: number[]) {
    keepPreviousMaterial(undefined)
    if (spec.kind.startsWith('tds.')) setSpeciesId(row?.species_interface || contextSpecies?.node || '')
    if (spec.kind === 'spf.inlet') setInlet(inletDraft(row?.inlet_turbulence))
    if (spec.kind === 'cd.er')
      setElectrodeId(row?.electrode || (surfaces.length === 1 ? surfaces[0].node : ''))
    const requested = row?.variant ?? (spec.kind === 'tds.tp' ? contextSpecies?.transport : undefined) ?? (spec.kind === 'optics.medium' &&
      (domains?.length || reviewed && level === 'domain' && picked.length) ? 'domain_override' : undefined)
    const variant = spec.variants?.find((v) => v.key === requested)
    if (variant) spec = { ...spec, variant: variant.key, fields: variant.fields,
      level: variant.level === null ? undefined : variant.level ?? spec.level }
    const wall = spec.kind === 'local.size' && context.input === 'local.size'
      && context.wallToRefine !== undefined && info.targets.boundary.includes(context.wallToRefine)
      ? context.wallToRefine : undefined
    if (spec.kind === 'local.size')
      spec = {
        ...spec,
        level:
          row?.selection?.level ||
          (wall !== undefined ? 'boundary' : undefined) ||
          (domains ? 'domain' : undefined) ||
          (reviewed && picked.length && level in info.targets ? (level as Target) : 'domain'),
      }
    if (spec.kind === 'optics.medium') {
      updatePhase(initialPhase(row?.volume_phase))
      changeMediumLoss(initialMediumLoss(row?.medium_loss))
      changeScattering(initialScattering(row?.medium_scattering))
    }
    if (spec.kind === 'acpr.imp') changeImpedance(impedanceDraft(row?.acoustic_impedance))
    if (spec.kind === 'optics.finish') setCoating(row?.coating || { layers: [] })
    if (spec.kind === 'optics.surfsrc') emitInto(row?.emitting_domain ?? undefined)
    if (spec.kind === 'optics.surfsrc' || spec.kind === 'optics.regsrc')
      changeSourceSpectrum(emitterDraft(row?.source_spectrum))
    if (spec.kind === 'optics.raysrc')
      setRays(row?.rays || { text: '', length_unit: 'mm', exterior: 'void' })
    edit({ spec, node: context.duplicate ? undefined : row?.node })
    renderValues({})
    written.current = {}
    units({})
    define(undefined)
    const preset =
      spec.kind === 'material' &&
      !row &&
      context.material &&
      Object.hasOwn(info.materials, context.material)
        ? context.material
        : ''
    const library = row?.dispersion?.name || row?.source?.library || preset
    type(
      spec.kind === 'material'
        ? editable(row?.values ?? info.materials[library] ?? {}, spec.fields)
        : spec.kind.startsWith('spf.')
          ? Object.fromEntries(spec.fields.map((p) => [p.key, row?.fields[p.key] ?? p.initial]))
          : (row?.fields ?? Object.fromEntries(spec.fields.map((p) => [p.key, p.initial]))),
    )
    source(library)
    setHeatConductivity(row?.conductivity_mode ?? undefined)
    setHeatOrientation(orientationDraft(row?.conductivity_orientation))
    setIndexCard(row?.dispersion?.index_card)
    origin(row?.source?.custom)
    setRepair(false)
    const bound = row?.assignment?.named
    name(bound && info?.named[bound]?.numbers.join(',') === row?.selection?.entities.join(',') ? bound : '')
    const selected = reviewed && spec.level === level ? picked : []
    const unassigned =
      spec.kind === 'material' && !row && !selected.length
        ? info.domains.filter(
            (id) => !info.rows.some((r) => r.kind === 'material' && r.selection?.entities.includes(id)),
          )
        : []
    const ids = domains ?? row?.selection?.entities ?? (wall !== undefined ? [wall] :
      unassigned.length === 1 ? unassigned : selected)
    write(ids.join(', '))
    if (spec.level && reviewed) pick(spec.level, ids)
    fail('')
  }
  function definition(row?: Input) {
    edit(undefined)
    define({
      op: 'define',
      kind: (row?.kind as Definition['kind']) || 'variables',
      name: String(row?.evaluated?.name || ''),
      node: row?.node,
      argument: String(row?.evaluated?.parameter || 'x'),
      argument_unit: String(row?.evaluated?.argument_unit || ''),
      output_unit: String(row?.evaluated?.output_unit || ''),
      expression: String(row?.evaluated?.expression || ''),
    })
    const pairs = row?.evaluated?.table as Definition['table']
    rows(pairs?.map((p) => [p.x, p.y].join(', ')).join('\n') || '')
    const unit = String(row?.evaluated?.argument_unit || '')
    bounds(pairs?.length ? [pairs[0].x, pairs.at(-1)!.x] : unit ? ['0[' + unit + ']', '1[' + unit + ']'] : ['0', '1'])
    sampleRequest.current++
    draw(undefined)
    fail('')
  }
  useEffect(() => {
    if (!info.ready || area === 'Model Wizard' || condition) return
    const spec = info.assignments.find((s) => s.kind === (context.input || saved?.kind))
    if (spec) {
      start(spec, saved, context.domainToRefine === undefined ? undefined : [context.domainToRefine])
      if (context.duplicate) dirty(true)
    } else if (context.input === 'define' || saved?.kind.startsWith('func.') || saved?.kind === 'variables')
      definition(saved)
  }, [])
  // An inspector for a saved feature is not a live assignment tool until explicitly armed.
  const [retarget, armSelection] = useState(!!context.retarget || !!saved?.review)
  const [materialPick, setMaterialPick] = useState<{ level: Props['level']; ids: number[] }>()
  const [targetPick, setTargetPick] = useState<{
    level: Props['level']; ids: number[]; button: HTMLButtonElement
    scroll: { element: HTMLElement; top: number }[]
  }>()
  const pickBar = useRef<HTMLDivElement>(null)
  const lastPick = useRef(picked)
  // Highlight the effective natural boundary only after the displayed CAD
  // has passed the same revision and topology checks as explicit assignments.
  // An empty effective set must clear a previous feature's highlights.
  useEffect(() => {
    if (reviewed && condition && condition.boundary && saved?.effective)
      pick('boundary', saved.effective)
  }, [reviewed, scene?.build, saved?.node, saved?.effective?.join(',')])
  const previousBuild = useRef(scene?.build)
  useEffect(() => {
    if (!reviewed || !form?.spec.level || previousBuild.current === scene?.build) return
    previousBuild.current = scene?.build
    lastPick.current = picked
    const allowed = allowedIds(form.spec)
    try {
      pick(form.spec.level, named ? info.named[named].numbers : numbers ? parseIds(numbers, allowed) : [])
    } catch (e) {
      issue(e)
    }
  }, [reviewed, scene?.build])
  useEffect(() => {
    if (lastPick.current === picked) return
    lastPick.current = picked
    if (targetPick || materialPick || !reviewed || form?.spec.level !== level || named || (form.node && !retarget)) return
    if (
      !['local.size', 'mesh.distribution'].includes(form.spec.kind) &&
      level === 'boundary' &&
      picked.some((i) => !allowedIds(form.spec).includes(i))
    ) {
      fail(
        form.spec.kind === 'cd.ies'
          ? 'Select the shared edge between the electrode and electrolyte.'
          : `Select exterior ${boundaryName} for this condition.`,
      )
      return
    }
    fail('')
    if (numbers !== picked.join(', ')) {
      write(picked.join(', '))
      dirty(true)
    }
  }, [picked])
  const running = info.runs.find((r) => active(r.status))
  useEffect(() => {
    if (!run) return
    const request = new AbortController()
    let timer = 0
    setArchiveError('')
    const poll = async () => {
      try {
        const j = await client.query<Job>({ op: 'run', run }, request.signal)
        if (request.signal.aborted) return
        setJob(j)
        if (active(j.status)) timer = window.setTimeout(poll, 850)
      } catch (e) {
        if (!request.signal.aborted) setArchiveError(explain(e))
      }
    }
    void poll()
    return () => {
      request.abort()
      clearTimeout(timer)
    }
  }, [client, run, running?.run])
  function save(opticalChoice?: Choice) {
    const selectedLibrary = opticalChoice ? opticalChoice.library : lib
    const selectedIndex = opticalChoice ? opticalChoice.indexCard : indexCard
    if (!info) return
    fail('')
    try {
      if (form) {
        const { spec, node } = form
        const ids = spec.level && !named ? parseIds(numbers, allowedIds(spec)) : []
        if (spec.variant === 'conjugate' && (named ? info.named[named]?.numbers.length : ids.length) !== 1)
          return fail('Select one fluid domain.')
        if (spec.kind === 'material' && directionalHeat && heatAxes.some(key => !inputs[key]?.trim()))
          return fail(planar ? 'Enter thermal conductivity along the material X and Y axes.' :
            'Enter thermal conductivity along the material X, Y and Z axes.')
        const acoustic_impedance = spec.kind === 'acpr.imp' ? impedanceInput(impedance) : undefined
        const fields = Object.fromEntries(
          Object.entries(inputs)
            .filter(([key, v]) => v.trim() && !(spec.kind === 'optics.medium' && selectedLibrary && key === 'n') &&
              !(acoustic_impedance && (key === 'Z' || key === 'Zimag')))
            .map(([k, v]) => [
              k,
              written.current[k] && literal.test(v.trim()) ? v.trim() + '[' + written.current[k] + ']' : v,
            ]),
        )
        const volume_phase = spec.kind === 'optics.medium' ? phaseInput(phase) : undefined
        if (volume_phase) fields.g = '0'
        void commit({
          op: 'assign',
          kind: spec.kind,
          volume_phase,
          medium_loss: spec.kind === 'optics.medium'
            ? spec.variant === 'domain_override'
              ? opticalChoice?.indexCard?.medium_loss ?? mediumLossInput(mediumLoss) ?? null
              : null
            : undefined,
          medium_scattering: spec.kind === 'optics.medium'
            ? opticalChoice?.indexCard?.medium_scattering ?? scatteringInput(scattering) : undefined,
          acoustic_impedance,
          source_spectrum: spec.kind === 'optics.surfsrc' || spec.kind === 'optics.regsrc'
            ? emitterSpectrum(sourceSpectrum) : undefined,
          emitting_domain: spec.kind === 'optics.surfsrc' ? emittingDomain : undefined,
          variant: spec.variant,
          electrode: spec.kind === 'cd.er' ? electrodeId : undefined,
          species_interface: spec.kind.startsWith('tds.') ? speciesId || undefined : undefined,
          coating:
            spec.kind === 'optics.finish' && spec.variant === 'coating' ? coatingInput(coating) : undefined,
          rays: spec.kind === 'optics.raysrc' ? rays : undefined,
          inlet_turbulence: spec.kind === 'spf.inlet' && info.flow_turbulence
            ? inletInput(inlet, spec.variant === 'pressure') : undefined,
          ...(spec.kind === 'local.size' ? { target_level: spec.level } : {}),
          ...(spec.kind === 'mesh.size' && tetrahedra && (algorithm !== '1' || info.algorithm !== '1')
            ? { algorithm }
            : {}),
          build: info.build,
          node,
          fields: spec.kind === 'material' ? overrides(fields, baseline(lib)) : fields,
          conductivity_mode: spec.kind === 'material' ? heatConductivity ??
            (directionalHeat ? 'directional' : undefined) : undefined,
          conductivity_orientation: spec.kind === 'material' && !axial ? orientationInput(heatOrientation, planar) : undefined,
          custom,
          library: selectedIndex ? null : selectedLibrary || null,
          index_card: selectedIndex,
          named: named || null,
          repair_named: !named && repair ? row?.review?.named : undefined,
          numbers: ids,
        })
      } else if (def) {
        const tableRows =
          def.kind === 'func.interp'
            ? table
                .trim()
                .split('\n')
                .map((line) => {
                  const pair = line.split(',').map((s) => s.trim())
                  if (pair.length !== 2) throw Error('Enter one x, y pair per line')
                  return { x: pair[0], y: pair[1] }
                })
            : []
        void commit({ ...def, expression: tableRows.length ? '' : def.expression, table: tableRows })
      }
    } catch (e) {
      issue(e)
    }
  }
  const spec = form?.spec
  const opticalFaceSelection = (spec?.kind === 'optics.detector' && spec.variant === 'incident') ||
    (spec?.kind === 'optics.surfsrc' && emittingDomain !== undefined)
  const oneFluid = spec?.kind === 'mp.nitf' && spec.variant === 'conjugate'
  const row = info?.rows?.find((r) => r.node === (form?.node || def?.node))
  const [boundaryDraft, setBoundaryDraft] = useState<BoundaryDraft>()
  useEffect(() => {
    setBoundaryDraft(undefined)
    if (!spec || !reviewed || spec.level !== 'boundary' || !boundaryGlyph(spec.kind)) return
    let ids: number[]
    try {
      ids = named ? info.named[named].numbers : numbers ? parseIds(numbers, allowedIds(spec)) : []
    } catch {
      return
    }
    if (!ids.length) return
    let current = true
    const timer = window.setTimeout(async () => {
      try {
        const entries = await Promise.all(
          spec.fields.map(async (field) => {
            const expression = inputs[field.key] || ''
            const saved = row?.evaluated?.[field.key] as { si?: number } | undefined
            if (expression === row?.fields[field.key] && typeof saved?.si === 'number')
              return [field.key, saved.si] as const
            const draft = displayLiteral(expression, written.current[field.key] || field.unit, [
              field.unit,
              ...field.units,
            ])
            if (!draft) throw Error('Use a constant to preview draft values.')
            const value =
              draft.source_unit === field.unit
                ? draft.expression
                : (
                    await client.query<{ expression: string }>({
                      op: 'display-value',
                      base,
                      ...draft,
                      target_unit: field.unit,
                    })
                  ).expression
            const number = Number(value)
            if (!Number.isFinite(number)) throw Error('Invalid draft value.')
            return [field.key, number] as const
          }),
        )
        if (current)
          setBoundaryDraft({
            node: form?.node,
            kind: spec.kind,
            variant: spec.variant,
            ids,
            values: Object.fromEntries(entries),
          })
      } catch {
        // Saved expressions remain visible while the draft cannot be evaluated.
      }
    }, 160)
    return () => {
      current = false
      window.clearTimeout(timer)
    }
  }, [spec, numbers, inputs, named, reviewed, base])
  useEffect(() => {
    previewBoundary(boundaryDraft)
    return () => previewBoundary(undefined)
  }, [boundaryDraft, previewBoundary])
  const loadSummary = (() => {
    const kind = boundaryDraft?.kind || row?.kind
    const variant = boundaryDraft?.variant || row?.variant
    const ids = boundaryDraft?.ids || row?.selection?.entities
    if (
      !reviewed ||
      scene?.dimension !== 3 ||
      kind !== 'solid.bload' ||
      !ids?.length ||
      (!boundaryDraft && (!row?.assignment || row.review)) ||
      !['force', 'total'].includes(variant || '')
    )
      return
    const areas = ids.map((id) => scene.entities.boundary[id - 1]?.measure)
    if (areas.some((value) => typeof value !== 'number' || !Number.isFinite(value) || value <= 0)) return
    const area = areas.reduce<number>((sum, value) => sum + (value || 0), 0)
    const keys = variant === 'total' ? ['Ftx', 'Fty', 'Ftz'] : ['Fx', 'Fy', 'Fz']
    const vector = keys.map((key) => {
      const saved = row?.evaluated?.[key] as { si?: number } | undefined
      const value = boundaryDraft?.values[key] ?? saved?.si
      return typeof value === 'number' ? value * (variant === 'total' ? 1 : area) : NaN
    })
    if (vector.every(Number.isFinite)) return { area, vector }
  })()
  const indexData = indexCard?.index_nm
    ? { wavelength: [indexCard.index_nm[0][0], indexCard.index_nm.at(-1)![0]],
        provenance: [indexCard.citation, indexCard.conditions, 'Personal table · linear interpolation'].filter(Boolean).join(' · ') }
    : !row?.dispersion?.index_card && row?.dispersion?.name === lib ? row.dispersion : info?.indices?.[lib]
  function materialIssue() {
    if (spec?.kind !== 'material') return ''
    if (!named && !numbers.trim()) return 'Choose a domain in the model or enter domain numbers to apply.'
    try {
      const ids = named ? info.named[named]?.numbers : parseIds(numbers, info.domains)
      if (!ids?.length) return 'Choose a nonempty domain selection.'
      const owner = info.rows.find(
        (r) =>
          r.kind === 'material' &&
          r.node !== form?.node &&
          r.assignment &&
          r.selection?.entities.some((id) => ids.includes(id)),
      )
      if (owner)
        return 'Already assigned to ' + owner.label + '. Edit that material or change the selection.'
    } catch (e) {
      return (e as Error).message
    }
    return ''
  }
  const otherAssignments = []
  const conflicts = []
  if (spec?.level) {
    const targetLevel = spec.level
    let ids: Set<number>
    try {
      const draft = named ? info.named[named].numbers : numbers ? parseIds(numbers, allowedIds(spec)) : []
      ids = new Set(draft)
    } catch {
      ids = new Set()
    }
    if (targetPick) ids = new Set(level === targetLevel ? picked : [])
    if (ids.size) {
      const groups = new Map<string, string | null | undefined>(
        info.assignments.map(item => [item.kind, item.assignment_group]))
      for (const r of info.rows) {
        if (r.node === row?.node) continue
        if (info.species && spec.kind.startsWith('tds.') && r.species_interface && r.species_interface !== speciesId) continue
        const defaults = targetLevel === 'boundary' && r.effective
        const explicit = r.assignment && r.selection?.level === targetLevel && r.selection.entities
        const shared = (defaults || explicit || []).filter(i => ids.has(i))
        if (!shared.length) continue
        const names = shared.slice(0, 12).join(', ') + (shared.length > 12 ? ' …' : '')
        if (explicit && spec.assignment_group && groups.get(r.kind) === spec.assignment_group) {
          conflicts.push(<div key={r.node}>{r.label} · {names}</div>)
        } else {
          otherAssignments.push(<p key={r.node}>{defaults ? 'Default' : 'Explicit'} · {r.label} · {names}</p>)
        }
      }
    }
  }
  const overlap = conflicts.length > 0 && (
    <div className="warning" role="status">
      <strong>Conflicting assignments</strong>
      {conflicts}
      <p>Choose different targets or edit the existing assignment before solving.</p>
    </div>
  )
  const scopeIssue =
    info.species && spec?.kind.startsWith('tds.') && !speciesId
      ? 'Select the dissolved species for this input.'
      : spec?.kind === 'cd.er' && !surfaces.some((s) => s.node === electrodeId)
      ? surfaces.length
        ? 'Select the electrode surface for this reaction.'
        : 'Add or reassign an electrode surface with kinetic control first.'
      : materialIssue()
  const incompatiblePick =
    reviewed &&
    !named &&
    (!form?.node || retarget) &&
    spec?.kind !== 'local.size' &&
    spec?.kind !== 'mesh.distribution' &&
    spec?.level === 'boundary' &&
    level === 'boundary' &&
    picked.some((i) => !allowedIds(spec).includes(i))
  function startPick(button: HTMLButtonElement) {
    if (!spec?.level || !reviewed) return
    const scroll = []
    for (let p = button.parentElement; p; p = p.parentElement) {
      if (p.scrollHeight > p.clientHeight) scroll.push({ element: p, top: p.scrollTop })
    }
    let initial: number[] = []
    try {
      if (numbers) initial = parseIds(numbers, allowedIds(spec))
    } catch {
      // The selection tool can repair invalid text. Cancel preserves it verbatim.
    }
    setTargetPick({ button, level, ids: picked, scroll })
    pick(spec.level, initial)
  }
  const targetIds = targetPick && spec ? new Set(allowedIds(spec)) : undefined
  const validTargets = !!(targetIds && reviewed && spec?.level === level && picked.length &&
    (!oneFluid || picked.length === 1) && picked.every(id => targetIds.has(id)))
  function finishPick(keep: boolean) {
    if (!targetPick || (keep && !validTargets)) return
    if (keep) {
      lastPick.current = picked
      const value = picked.join(', ')
      if (numbers !== value) {
        write(value)
        dirty(true)
      }
      armSelection(false)
      fail('')
    } else {
      lastPick.current = targetPick.ids
      pick(targetPick.level, targetPick.ids)
    }
    setTargetPick(undefined)
    requestAnimationFrame(() => {
      if (!targetPick.button.isConnected) return
      for (const { element, top } of targetPick.scroll) element.scrollTop = top
      targetPick.button.focus({ preventScroll: true })
    })
  }
  useLayoutEffect(() => {
    if (!targetPick) return
    pickBar.current?.focus()
    const cancelPick = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented || document.querySelector('dialog[open], :popover-open')) return
      event.preventDefault()
      event.stopPropagation()
      finishPick(false)
    }
    window.addEventListener('keydown', cancelPick, true)
    return () => window.removeEventListener('keydown', cancelPick, true)
  }, [targetPick])
  const [sample, selectFrame] = useState<{ run: string; frame: number }>()
  const raw = job?.run === run ? job.result : undefined
  const reportJob = inResults && (raw?.dose || raw?.optical || raw?.series) ? job : undefined
  useEffect(() => {
    displayReport(reportJob)
    return () => displayReport(undefined)
  }, [reportJob, displayReport])
  const series = raw?.series
  const displayedFrame = displayedRun === run ? displayedSource?.quantity.frame : undefined
  const frame = series
    ? displayedFrame !== undefined && series[displayedFrame] ? displayedFrame : sample?.run === run
      ? sample.frame
      : raw?.source?.quantity.study !== 'time'
        ? 0
        : series.length - 1
    : 0
  const sampling = job?.intent.output_schedule?.kind === 'time' ? job.intent.output_schedule.monitor : undefined
  const heatMonitoring = job?.intent.output_schedule?.kind === 'time' ? job.intent.output_schedule.heat_monitors : undefined
  const historyRows = job?.result?.domain_history ?? (job && active(job.status) ? job.progress?.domain_history : undefined)
  const result = series ? { ...raw!, ...series[frame] } : raw
  const electricalContactRows = series?.[frame]?.electrical_contacts ??
    (!series || frame === 0 ? raw?.electrical_contacts : undefined)
  const foamBalance = result?.foam_balance ?? result?.foam?.flow_balance
  const elmerBalance = series ? series[frame].elmer_balance : result?.elmer_balance
  const frameTime = result?.source?.quantity.study === 'time' ? result.source.quantity.time_s : undefined
  const finalFrameTime = raw?.source?.quantity.study === 'time' ? raw.source.quantity.time_s : undefined
  const plotted = displayedRun === run && !displayedSource?.difference && !displayedSource?.temporal
    ? plottedField(displayedSource, result?.source, result?.fields) : undefined
  // Native finite-volume extrema are recorded only at the last saved time.
  const nodalPressure = result?.statistics?.pressure?.pressure
  const cellPressure = result?.foam?.pressure_Pa
  const pressureOutlier = (!series || frame === series.length - 1) && nodalPressure && cellPressure &&
    Math.max(Math.abs(nodalPressure.minimum), Math.abs(nodalPressure.maximum)) >
      8 * Math.max(...cellPressure.map(Math.abs))
  const showingDefaultField = displayedRun === run && !!displayedSource && !!result?.source &&
    displayedSource.field_hash === result.source.field_hash &&
    displayedSource.quantity.field === result.source.quantity.field &&
    displayedSource.quantity.frame === result.source.quantity.frame && !displayedSource.evaluation
  const lessonShape = document.documentElement.dataset.tutorial === 'thermal-flexure' &&
    result?.source?.quantity.field === 'T' && result.source.quantity.study === 'stationary' &&
    result.fields?.some(f => f.name === 'displacement' && f.dimension === 3 && f.mesh === result.source!.mesh_hash)
    ? { scale: 60, phase_deg: 0, outline: true } : undefined
  useEffect(() => {
    if (!autoPlotRun || job?.run !== autoPlotRun || job.status !== 'completed' || !result?.source) return
    autoPlot({
      project: client.project,
      revision: job.revision,
      run: job.run,
      artifact: result.source.artifact,
      source: result.source,
      deformation: lessonShape,
    })
  }, [autoPlotRun, job?.status, job?.run])

  const layer = (worst?: number) => {
    if (!result || !job) return
    show({
      project: client.project,
      revision: job.revision,
      run,
      artifact: result.source?.artifact || result.artifact!,
      topology: job.intent.topology,
      component: job.intent.component,
      nativeMesh: result.foam_mesh ? 'OpenFOAM' : undefined,
      source: result.source || null,
      deformation: lessonShape,
      worst,
    })
  }
  useEffect(() => {
    if (!inResults || !result || openedDataset.current === run) return
    openedDataset.current = run
    if (displayedRun === run) return
    if (result.source) layer()
    else if (displayedRun) show(undefined)
  }, [inResults, result?.source, result?.artifact, run, displayedRun])
  const resultLinks: [string, string][] = []
  if (result) {
    if (result.statistics) resultLinks.push([resultAnchor + '-fields', 'Fields & probes'])
    if (result.foam || result.values) resultLinks.push([resultAnchor + '-values', 'Derived values'])
    if (result.species_conversion) resultLinks.push([resultAnchor + '-conversion', 'Species conversion'])
    if (result.pde_diffusion) resultLinks.push([resultAnchor + '-pde-diffusion', 'Diffusive flux'])
    if (result.optical || result.dose) resultLinks.push([resultAnchor + '-reports', 'Reports'])
    resultLinks.push([resultAnchor + '-export', 'Export'])
  }
  function showSample(index: number) {
    if (!series || !job) return
    const source = selectedFrames(series, displayedSource)[index]?.source ?? series[index].source
    selectFrame({ run, frame: index })
    show({ project: client.project, revision: job.revision, run, artifact: source.artifact, source })
  }
  const frames = series && job && (
    <div className="engineering-form">
      <EngineeringField label={result?.source?.quantity.study === 'eigen' ? 'Mode' :
        result?.source?.quantity.study === 'freq' ? 'Frequency' : 'Output time'}
        hint={result?.source?.quantity.study === 'eigen' ? 'Mode shape amplitude is arbitrary.' : undefined}>
        <select aria-label={result?.source?.quantity.study === 'eigen' ? 'Eigenmode' :
          result?.source?.quantity.study === 'freq' ? 'Frequency' : 'Output time'}
          value={frame} onChange={event => showSample(Number(event.target.value))}>
          {series.map(({ source }, index) => (
            <option key={source.field_hash + '/' + index} value={index}>
              {source.quantity.study === 'time' ? Number(source.quantity.time_s.toPrecision(10)) + ' s' :
                source.quantity.study === 'eigen' ? modeLabel(source.quantity) :
                  source.quantity.study === 'freq' ? Number(source.quantity.frequency_Hz.toPrecision(10)) + ' Hz' : index}
            </option>
          ))}
        </select>
      </EngineeringField>
      {series[frame].beam_translation_negligible &&
        <small>The centerline barely moves in this mode. Plot Beam mode rotation to inspect twist.</small>}
    </div>
  )
  return (
    <PropertyEditor
      ref={editor}
      className="scientificInputs"
      onKeyDown={(e) => {
        if (
          e.key === 'Escape' &&
          !e.defaultPrevented &&
          (def || form || editorBack) &&
          !(e.target as HTMLElement).closest('dialog')
        ) {
          e.preventDefault()
          e.stopPropagation()
          cancel()
        }
      }}
    >
      {inResults && resultSlot && createPortal(
        <ResultNavigator rows={archived} run={run} select={select} data={result} artifact={result?.source?.artifact}
          client={client} refresh={analysisVersion} links={resultLinks} focusTools={focusTools} analyze={onAnalyze}
          plotVersion={plotVersion} openSavedPlot={openSavedPlot}
          plotted={plotted}
          history={(series?.length ?? 0) > 1 ? result?.source?.quantity.study === 'time' ? 'time' :
            result?.source?.quantity.study === 'freq' ? 'frequency' : undefined : undefined}
          plot={(source, point) => {
            const value = source.evaluation
            const field = value && result?.fields?.find(f => f.name === value.field && f.hash === value.checksum)
            if (field && value) shortcuts.saveFieldPreferences(recordChoice(shortcuts.fieldPreferences,
              { field: fieldIdentity(field), name: value.name }))
            show({ project: client.project, revision: source.revision, run, artifact: source.artifact, source }, point)
            focusReport()
          }} />, resultSlot)}
      <PropertyHeader title={(condition && condition.label) || saved?.label || area} context={`r${base}`}>
        {editorBack && !targetPick && (!form && !def || editorBack === 'Back to plot') ?
          <button onClick={cancel}>{editorBack}</button> :
          returnPlot && !targetPick && <button onClick={returnPlot}>Back to plot</button>}
      </PropertyHeader>
      {targetPick && spec?.level && (
        <div ref={pickBar} tabIndex={-1} className="pad targetPick" role="region" aria-label="Pick assignment targets">
          <strong>{spec.title} · {spec.level === 'boundary' ? boundaryName : targetLabels[spec.level]}</strong>
          <p role="status">
            {!reviewed ? 'Build the current geometry to select targets.' :
              level !== spec.level ? 'Restore the target level to continue.' :
              !picked.length ? 'Select in the geometry view.' :
              !validTargets ? 'Choose only eligible targets for this input.' :
              picked.length + ' selected · ' + picked.slice(0, 20).join(', ') + (picked.length > 20 ? ' …' : '')}
          </p>
          <p className="muted">Ctrl toggles, Shift adds. Done updates the draft. Esc cancels selection.</p>
          <div className="row">
            <button className="primary" disabled={!validTargets} onClick={() => finishPick(true)}>Done</button>
            <button onClick={() => finishPick(false)}>Cancel</button>
            <button disabled={!reviewed} onClick={() => pick(spec.level!, [])}>
              {level === spec.level ? 'Clear' : 'Restore level'}
            </button>
          </div>
          {overlap}
          {otherAssignments.length > 0 && <details>
            <summary>Other assignments · {otherAssignments.length}</summary>{otherAssignments}
          </details>}
        </div>
      )}
      <div
        className="pad"
        style={targetPick ? { display: 'none' } : undefined}
        onChangeCapture={(e) => {
          if ((form || def) && !(e.target as HTMLElement).closest('.materialPicker,.symbolExplorer,.function-inspection,input[type=file]'))
            dirty(true)
        }}
      >
        {info.ready && !inResults && info.rows.some((r) => r.review) && (
          <section aria-label="Assignment review" className="warning">
            <strong>Assignments to review</strong>
            {info.rows
              .filter((r) => r.review)
              .map((r) => (
                <div key={r.node}>
                  <button disabled={locked || context.node === r.node} data-editor-opener={'review-' + r.node}
                    onClick={() => navigate(r.node, undefined, 'review-' + r.node)}>
                    {context.node === r.node ? 'Editing' : 'Reassign'} {r.label} ·{' '}
                    {r.review?.named || r.selection?.level} {r.review?.entities.join(', ')}
                  </button>
                </div>
              ))}
          </section>
        )}
        {area === 'Project' && (
          <>
            <p>{client.prefs.forwarded ? 'Remote via SSH' : 'Local'} · Engineering project</p>
            <details>
              <summary>Project identity</summary>
              <code>{client.project}</code>
            </details>
            <p>Committed revision {base}. Apply saves a revision. Drafts stay in this session.</p>
            <p>
              {running ? 'Active attempt · ' + running.status : 'No active attempt'} · {info.runs.length}{' '}
              attempts
            </p>
            <ActionButton action={actions.find((a) => a.id === 'history')!} />
          </>
        )}
        {area === 'Model Wizard' && (
          <ModelWizard catalogue={info.guided || []} physics={info.physics} geometry={live ? scene.build : undefined}
            component={dimensions.length > 0} disabled={locked} apply={commit} />
        )}
        {axial && <p>Axisymmetric section · X is radius, Y is axial position. Use X ≥ 0.</p>}
        {info.solve_scope && (area === 'Study' || (area === 'Physics' && !form)) && (
          <PropertySection title="Active physics">
            <strong>{info.solve_scope.active}</strong>
            <p>{info.solve_scope.disabled} is disabled.
              {info.solve_scope.coupling && ' This solve excludes ' + info.solve_scope.coupling + '.'}
              {' '}Its settings stay in the model.</p>
            <button type="button" disabled={locked || !!running}
              onClick={() => void commit({op:'enable', node:info.solve_scope!.node})}>
              Enable {info.solve_scope.disabled}
            </button>
          </PropertySection>
        )}
        {area === 'Physics' && info.kinematics && !form && (!condition || saved?.kind === 'solid.lemm') && (
          <>
            <label className="cadField">
              Structural kinematics
              <select
                aria-label="Structural kinematics"
                disabled={locked || !!info.eigen || !!info.frequency || !!info.time}
                value={info.kinematics}
                onChange={(e) =>
                  commit({
                    op: 'configure-solid',
                    kinematics: e.target.value as ConfigureSolid['kinematics'],
                  })
                }
              >
                {axial ? (
                  <>
                    <option value="axisymmetric">Axisymmetric · small strain</option>
                    <option value="finite-axisymmetric">Axisymmetric · finite deformation</option>
                  </>
                ) : planar ? (
                  <>
                    <option value="plane-strain">Plane strain · εzz = 0</option>
                    <option value="plane-stress">Plane stress · σzz = 0</option>
                    {!info.rows.some(row => row.kind === 'physics.ht') && <>
                      <option value="finite-plane-strain">Plane strain · finite deformation</option>
                      <option value="finite-plane-stress">Plane stress · finite Saint Venant–Kirchhoff</option>
                    </>}
                  </>
                ) : (
                  <>
                    <option value="small-strain">Small strain</option>
                    <option value="finite-deformation">Finite deformation</option>
                  </>
                )}
              </select>
            </label>
            {planar && info.kinematics && info.rows.some(row => row.kind === 'mp.te') && (
              <p>{info.kinematics === 'plane-strain'
                ? 'Use for a section restrained through its thickness. Thermal stress σzz enters von Mises stress.'
                : 'Use for a thin part free to expand through its thickness. Out-of-plane stress is zero.'}</p>
            )}
            {(info.eigen || info.frequency || info.time) && (
              <p>Dynamic studies require small strain. Use a stationary study for finite deformation.</p>
            )}
            {info.finite_material && (
              <>
                <EngineeringField label="Finite elastic material">
                  <select value={info.finite_material} disabled={locked || info.kinematics === 'finite-plane-stress'}
                    onChange={event => commit({
                      op: 'configure-solid', kinematics: info.kinematics!,
                      finite_material: event.target.value as ConfigureSolid['finite_material'],
                    })}>
                    {Object.entries(finiteMaterialLabels).filter(([law]) =>
                      info.kinematics !== 'finite-plane-stress' || law === 'saint-venant-kirchhoff'
                    ).map(([law, label]) => <option value={law} key={law}>{label}</option>)}
                  </select>
                </EngineeringField>
                <small>Pressure follows the deformed surface. A specified total force uses the reference area.</small>
              </>
            )}
          </>
        )}
        {area === 'Physics' && info.flow && !form && !condition && (
          <FlowFormulation key={base} value={info.flow} turbulence={info.flow_turbulence}
            versions={info.foam_versions ?? []} version={info.foam?.version ?? undefined}
            planar={planar} axial={axial} coupled={info.route !== 'spf'} planarTransient={planar && !!info.time} locked={locked || !!running}
            commit={commit} />
        )}
        {condition && (
          <section aria-label="Default condition">
            <strong>Interface default · read only</strong>
            <p>{condition.description}</p>
            {info.ready &&
              (condition.boundary ? (
                <p>Effective exterior {planar ? 'edges' : 'faces'} · {saved?.effective?.join(', ') || 'All overridden'}</p>
              ) : (
                <p>Domains · {info.domains.join(', ')}</p>
              ))}
            {!!saved?.effective?.length && (!reviewed ? (
              <button disabled={locked} onClick={build}>Build and highlight {planar ? 'edges' : 'faces'}</button>
            ) : (
              <button disabled={locked} onClick={() => pick('boundary', saved.effective!)}>
                Select effective {planar ? 'edges' : 'faces'}
              </button>
            ))}
            {condition.material && info.ready && (
              <>
                {info.rows
                  .filter((r) => r.kind === 'material')
                  .map((r) => (
                    <button key={r.node} className="inputRow" data-editor-opener={'input-' + r.node}
                      onClick={() => navigate(r.node, undefined, 'input-' + r.node)}>
                      {r.label} · {r.review ? 'Reassign' : 'Domain ' + r.selection?.entities.join(', ')}
                    </button>
                  ))}
                {actions
                  .filter((a) => a.id === 'input-material')
                  .map((a) => (
                    <ActionButton key={a.id} action={a} />
                  ))}
              </>
            )}
          </section>
        )}
        {area === 'Physics' && !form && !context.family && (
          <PhysicsCatalogue info={info} actions={visibleActions} />
        )}
        {problem && (
          <p className="warning" role="alert">
            {problem}
          </p>
        )}
        {error && (
          <p className="warning" role="alert">
            {error}
          </p>
        )}
        {!info.ready && area !== 'Project' && area !== 'Model Wizard' && area !== 'Results' && (
          <>
            <p>{info.diagnostics.map(explainGeometry).join(' · ')}</p>
            {!live && (
              <button disabled={locked} onClick={build}>
                Build final geometry
              </button>
            )}
          </>
        )}
        {info.ready && !['Study', 'Results', 'Model Wizard', 'Project'].includes(area) && (
          <>
            <small>
              {info.domains.length} {info.domains.length === 1 ? 'domain' : 'domains'} ·{' '}
              {info.exterior.length} exterior {boundaryName} · r{base}
            </small>
            {live && !form && !def && scene.build !== info.build && (!info.ready || scene.topology !== info.topology) && (
              <button disabled={locked} onClick={() => commit({ op: 'prepare', build: scene.build })}>
                Review latest geometry and sets
              </button>
            )}
            {form || def ? (
              <>
                <div className="row">
                  <h3>{spec?.title || 'Definition'}</h3>
                  <button style={{ marginLeft: 'auto' }} aria-label="Close editor" onClick={cancel}>
                    ×
                  </button>
                </div>
                {info.species && spec?.kind.startsWith('tds.') && (form?.node ? (
                  <PropertyFacts rows={info.species.filter((item) => item.node === speciesId)
                    .map((item) => ['Dissolved species', item.symbol + ' · ' + item.label])} />
                ) : (
                  <EngineeringField label="Dissolved species" stacked>
                    <select value={speciesId}
                      onChange={(e) => {
                      setSpeciesId(e.target.value)
                      dirty(true)
                    }}>
                      <option value="">Select a species</option>
                      {info.species.map((item) => (
                        <option key={item.node} value={item.node}
                          disabled={spec.kind === 'tds.reac' && spec.variant === 'conversion' && item.symbol !== 'c2'}>
                          {item.symbol} · {item.label}</option>
                      ))}
                    </select>
                  </EngineeringField>
                ))}
                {spec?.kind === 'cd.er' && (
                  <>
                    <label>
                      Electrode surface
                      <select
                        aria-label="Parent electrode"
                        value={electrodeId}
                        disabled={!!form?.node}
                        onChange={(e) => setElectrodeId(e.target.value)}
                      >
                        <option value="">Select a surface</option>
                        {surfaces.map((s) => (
                          <option key={s.node} value={s.node}>
                            {s.label} · {s.selection?.entities.join(', ')}
                          </option>
                        ))}
                      </select>
                    </label>
                    <p>
                      This side reaction shares the electrode selection and adds current without removing
                      metal.{' '}
                      {form?.node &&
                        'To change the parent, remove this reaction and add it on another electrode.'}
                    </p>
                  </>
                )}
                {spec?.variants && (!form?.node || !['optics.medium', 'pde.cfeq'].includes(spec.kind)) && (
                  <EngineeringField label={spec.kind === 'solid.disp' ? 'Constrained components' : ['optics.medium', 'pde.cfeq'].includes(spec.kind) ? 'Scope' :
                    spec.kind === 'optics.detector' ? 'Measurement' : spec.kind === 'shell.simple' ? 'In-plane displacement' : 'Formulation'}
                    stacked title={spec.variants.find(v => v.key === spec.variant)?.label}>
                    {spec.kind === 'tds.tp' && spec.variants.length === 1 ? (
                      <output aria-label="Feature formulation">{spec.variants[0].label}</output>
                    ) : <select
                      aria-label={spec.kind === 'optics.detector' ? 'Detector measurement'
                        : spec.kind === 'shell.simple' ? 'In-plane displacement' : 'Feature formulation'}
                      value={spec.variant || ''}
                      onChange={(e) => {
                        const choice = spec.variants!.find((v) => v.key === e.target.value)!
                        const target = choice.level === null ? undefined : choice.level ?? spec.level
                        edit({ ...form!, spec: { ...spec, variant: choice.key, fields: choice.fields, level: target } })
                        if (target !== spec.level) {
                          const ids = target && reviewed && target === level ? picked : []
                          name('')
                          write(ids.join(', '))
                          if (target && reviewed) pick(target, ids)
                        }
                        type(
                          Object.fromEntries(
                            choice.fields.map((p) => [
                              p.key,
                              inputs[p.key] ??
                                (row?.variant === choice.key ? row.fields[p.key] : undefined) ??
                                p.initial,
                            ]),
                          ),
                        )
                        written.current = {}
                        units({})
                        renderValues({})
                        fail('')
                        dirty(true)
                      }}
                    >
                      {spec.variants.map((v) => (
                        <option key={v.key} value={v.key} disabled={v.key === 'conversion' &&
                          !info.species?.some(item => item.symbol === 'c2' && item.node === speciesId)}>
                          {v.label}
                        </option>
                      ))}
                    </select>}
                  </EngineeringField>
                )}
                {spec?.kind === 'mp.nitf' && spec.variant === 'conjugate' &&
                  <p>Select one fluid domain. Heat transfer spans the fluid and all connected solids. The shared walls are no slip and conduct heat.</p>}
                {spec?.kind === 'optics.medium' && (
                  <p>
                    {spec.variant === 'domain_override'
                      ? 'The index and attenuation apply to the selected domains. Shared faces use Fresnel reflection and refraction.'
                      : 'The background covers domains without a separate medium. Set its absorption spectrum in the Ray Tracing study.'}
                  </p>
                )}
                {spec?.kind === 'optics.raysrc' && (
                  <RayTableEditor key={context.node ?? 'new'} rays={rays} locked={locked}
                    change={value => { setRays(value); dirty(true) }} />
                )}
                {spec?.kind === 'optics.regsrc' && <RegionGeometry inputs={inputs} units={written.current} law={spec.variant ?? "isotropic"} saved={row} preview={previewEmitter} />}
                {spec?.kind === 'optics.regsrc' && (
                  <p>
                    The overlay shows the emitter through the geometry. Arrow length is symbolic.
                    Keep the whole source inside the optical domain. Set unused edges to zero.
                  </p>
                )}
                {spec?.kind === 'optics.surfsrc' && (
                  <>
                    <EngineeringField label="Emitting domain" stacked hint="For an interior face, choose the material side that receives light.">
                      <select value={emittingDomain ?? ''} onChange={event => {
                        emitInto(event.target.value ? Number(event.target.value) : undefined)
                        dirty(true)
                      }}>
                        <option value="">Inward from exterior face</option>
                        {info.domains.map(domain => <option value={domain} key={domain}>Domain {domain}</option>)}
                      </select>
                    </EngineeringField>
                    {row?.review?.emitting_domain !== undefined && <p>Choose the material side again for the rebuilt interface.</p>}
                    <p>{spec.variant === 'exitance'
                        ? 'Power equals radiant exitance times selected area. Emission is normal to each face.'
                        : 'Radiant flux is shared across the selected faces by area. Angles are measured from the inward normal.'}</p>
                  </>
                )}
                {(spec?.kind === 'optics.surfsrc' || spec?.kind === 'optics.regsrc') &&
                  <EmitterSpectrum value={sourceSpectrum} automatic={!!info.optical?.interval}
                    change={value => { changeSourceSpectrum(value); dirty(true) }} />}
                {spec?.kind === 'optics.detector' && (
                  <p>
                    {spec.variant === 'incident'
                      ? 'Read arrivals from both sides of selected faces before reflection or absorption.'
                      : spec.variant === 'entered'
                        ? 'Measure power transmitted into the model from the ambient exterior.'
                        : directionalDetector(spec)
                          ? 'Select shared optical faces. Each face normal must have a nonzero projection on the reference axis.'
                          : 'Measure escaped radiant power without changing the surface.'}
                  </p>
                )}
                {spec?.kind === 'optics.finish' && spec.variant === 'coating' && (
                  <Coating
                    value={coating}
                    change={(value) => {
                      setCoating(value)
                      dirty(true)
                    }}
                  />
                )}
                {spec?.kind === 'optics.finish' && (
                  <p>
                    {spec.variant === 'absolute'
                      ? 'Fractions must sum to one. Transmission requires matched refractive indices.'
                      : spec.variant === 'coating'
                        ? 'After explicit fractions and scattering, the remaining power follows the layered or bare interface.'
                        : spec.variant === 'absorber'
                          ? 'Absorb all incident power.'
                          : 'Absorb the unreflected fraction.'}
                  </p>
                )}
                {spec?.kind === 'mf.coil' && (
                  <p>
                    {spec.variant === 'massive'
                      ? 'Solid conductor · choose one domain and enter its full cross-sectional area. Use a stationary voltage source. The current is for one metre of depth.'
                      : spec.fields.some((f) => f.key === 'I')
                        ? 'Stranded coil · enter signed turns, current and winding cross section. The uniform current density is NI/A in the out-of-plane direction.'
                        : 'Circuit-driven stranded coil · select one conducting domain. The series loop determines the current for one metre of depth.'}
                  </p>
                )}
                {spec?.kind.startsWith('cir.') && (
                  <p>
                    {spec.kind === 'cir.resistor'
                      ? 'The resistance is in series with the coil and any other resistors.'
                      : 'Assign one source to the same domain as the stranded coil.'}
                  </p>
                )}
                {spec?.kind === 'plate.lemm' && (
                  <p>
                    Set the thickness normal to the midsurface. Young’s modulus, Poisson’s ratio and density
                    come from the domain material.
                  </p>
                )}
                {spec?.kind === 'plate.load' && (
                  <p>Positive pressure acts in the direction of positive deflection.</p>
                )}
                {spec?.kind === 'plate.disp' && (
                  <p>w is transverse deflection. θx and θy are rotations of the normal in radians.</p>
                )}
                {spec?.kind === 'acpr.swr' && (
                  <p>
                    Select a closed outer sphere and enter its centre. The solver checks all selected faces
                    against the mesh.
                    {spec.variant?.startsWith('plane_') && <>
                      {' '}Enter peak pressure. The wave travels along the selected axis with zero phase at the origin.
                      Use one homogeneous fluid domain. Leave a rigid scatterer unassigned.
                      Resolve both the wavelength and surface curvature, then check the scattered pressure on a finer mesh.
                    </>}
                  </p>
                )}
                {spec?.kind === 'acpr.efc' && (
                  <p>
                    Select the same closed sphere as Spherical Wave Radiation. Enter one observation point
                    outside it.
                  </p>
                )}
                {spec?.kind === 'cd.es' && spec.variant?.startsWith('moving_') && (
                  <p>
                    Use a time-dependent study and a fixed electrolyte potential. Positive current removes
                    metal. Enter a current efficiency from 0 to 1.
                    {spec.variant === 'moving_pulse_primary' &&
                      ' Use explicit Euler with the switch at an interior output time. The second level starts at the switch.'}
                  </p>
                )}
                {spec?.kind === 'cd.es' && spec.variant === 'bv_conc' && (
                  <p>
                    Enter positive dimensionless concentrations. With Faraday flux use c/1000[mol/m^3] or c
                    divided by a reference concentration parameter to include the transported species.
                  </p>
                )}
                {spec?.kind === 'cd.es' && spec.variant === 'expr' && (
                  <p>
                    Use eta for overpotential in volts. Return A/m². A project function such as pol(eta)
                    must include zero volts. Tables accept up to 32 points and hold endpoint values outside
                    their range.
                  </p>
                )}
                {spec?.kind === 'es.infinity' && (
                  <p>
                    Choose the complete outer sphere centered at the origin. This open boundary assumes a
                    1/r potential from sources near the origin. Higher multipoles are approximate.
                  </p>
                )}
                {spec?.kind === 'dg.pnmv' && (
                  <p>
                    Adding mesh motion replaces transient diffusion with a stationary solve on each new
                    shape. Positive speed expands the domain. An opposite edge follows the mean speed of one
                    dissolution selection with reversed sign.
                  </p>
                )}
                {spec?.kind === 'tds.esc' && (
                  <p>
                    Select exactly the faces of a potential-controlled linear or Butler–Volmer electrode.
                    Use Galerkin with zero velocity and set the bulk concentration.
                    {spec.variant === 'nernst'
                      ? ' One mole of product per reaction. A linearized Nernst shift adds RT(c/cᵦ − 1)/(nF) to the electrode equilibrium potential.'
                      : ' A positive stoichiometric coefficient releases species into the electrolyte for anodic current.'}{' '}
                    The coupled solve uses up to 100 iterations with tolerance 10⁻¹¹.
                  </p>
                )}
                {spec?.kind === 'tds.tp' && (
                  <p>
                    {spec.variant === 'migration'
                      ? `Enter a signed, nonzero integer charge and absolute temperature. Set concentration and electrolyte potential on the same ${planar ? 'edges' : 'faces'}. The potential gradient drives migration without feedback from the species.`
                      : spec.variant?.startsWith('flow_')
                        ? info.species
                          ? 'Both species use the computed fluid velocity. Set diffusivity for the selected species.'
                          : 'Convection uses the computed fluid velocity. First-order reactions require Galerkin.'
                        : info.species ? 'Set the diffusivity and prescribed transport velocity for this species. A zero velocity gives diffusion.'
                          : 'One species with prescribed velocity. Add Laminar Flow for computed velocity or Current Distribution for migration. First-order reactions require Galerkin.'}
                  </p>
                )}
                {spec?.kind === 'tds.reac' && info.species && (
                  <p>{spec.variant === 'conversion'
                    ? 'The selected domain consumes c at rate kc and produces c2 at the same molar rate. Study uses Galerkin to solve c before c2.'
                    : 'Enter a volumetric source with a zero rate constant. To convert c to c2, select c2 and choose First-order conversion.'}</p>
                )}
                {spec?.kind.endsWith('.init') && (
                  <p>All domains · {['ec.init', 'es.init'].includes(spec.kind)
                    ? 'Starting potential for the solver. Set prescribed potentials on boundaries.'
                    : info.time ? 'initial state' : 'stationary initial guess'}</p>
                )}
                {spec && (
                  <>
                    {spec.kind === 'material' && (
                      <>
                        {(lib || custom) && (
                          <button
                            disabled={locked || converting}
                            onClick={() => applyLibrary({ library: '', properties: {} })}
                          >
                            Clear material values
                          </button>
                        )}
                        <MaterialLibrary
                          client={client}
                          info={info}
                          fields={spec.fields}
                          heatAxes={heatAxes}
                          snapshot={row?.snapshot}
                          savedSource={row?.source?.library}
                          current={lib ? 'studio:' + lib : custom ? 'custom:' + custom.name : ''}
                          disabled={locked || converting}
                          domains={named ? info.named[named]?.numbers.join(', ') : numbers}
                          scopeIssue={scopeIssue}
                          graphical={{
                            available: reviewed,
                            active: !!materialPick,
                            ids: level === 'domain' ? picked : [],
                            begin: (ids) => {
                              if (!reviewed) return
                              setMaterialPick({ level, ids: picked })
                              pick('domain', ids)
                            },
                            end: () => {
                              if (materialPick) {
                                lastPick.current = materialPick.ids
                                pick(materialPick.level, materialPick.ids)
                              }
                              setMaterialPick(undefined)
                            },
                          }}
                          eligible={info.domains.filter(
                            (id) =>
                              !info.rows.some(
                                (entry) =>
                                  entry.kind === 'material' &&
                                  entry.node !== form?.node &&
                                  entry.assignment &&
                                  entry.selection?.entities.includes(id),
                              ),
                          )}
                          autoOpen={context.openLibrary}
                          addCustom={context.custom}
                          choose={applyLibrary}
                        />
                        {previousMaterial && (
                          <button type="button" disabled={locked || converting} onClick={restoreMaterial}>
                            Restore previous material draft
                          </button>
                        )}
                        {custom && (
                          <p>
                            <b>{custom.name}</b>
                            <br />
                            Based on {custom.citation} · {custom.grade} · {custom.conditions}
                          </p>
                        )}
                        {lib && (
                          <p className="materialSummary">
                            {row?.source?.library === lib
                              ? 'Project snapshot · ' + row.source.digest.slice(0, 12)
                              : 'Studio · stationary-solid/1 · 20 °C'}
                            <br />
                            {info.catalogue.find((c) => c.name === lib)?.note}
                          </p>
                        )}
                        <small>
                          Required · {materialRequired.join(', ')}. Edit a value to override it. Other fields
                          are saved for reference.
                        </small>
                      </>
                    )}
                    {spec.kind === 'local.size' && (
                      <>
                        <label className="cadField">
                          Refine on
                          <select
                            aria-label="Refinement level"
                            value={spec.level}
                            onChange={(e) => {
                              const level = e.target.value as Target
                              edit({ ...form!, spec: { ...spec, level } })
                              name('')
                              write('')
                              fail('')
                              pick(level, [])
                            }}
                          >
                            {(Object.keys(targetLabels) as Target[])
                              .filter((l) => info.targets[l]?.length)
                              .map((l) => (
                                <option key={l} value={l}>
                                  {targetLabels[l]}
                                </option>
                              ))}
                          </select>
                        </label>
                        <small>
                          Smallest requested size wins. Global minimum and maximum still apply.{' '}
                          {info.solver?.solver === 'openfoam' && !planar
                            ? 'Build mesh to check the refined native mesh.' : 'Rebuild to see changes.'}
                        </small>
                      </>
                    )}
                    {spec.kind === 'mesh.mapped' && (
                      <p>
                        Use mapped quadratic quadrilaterals on the four-sided domain. Add a Distribution to
                        each edge, with matching counts on opposite edges. Edge counts control the spacing.
                        Remove Mapped to return to triangles.
                      </p>
                    )}
                    {spec.kind === 'mesh.distribution' && (
                      <p>
                        Gmsh applies 2–1000 elements per selected edge. Use ratio 1 for uniform spacing or
                        0.01–100 for geometric grading. Rebuild the mesh after applying.
                      </p>
                    )}
                    {spec.kind === 'mesh.bl' && (
                      <p>Choose exterior edges. Gmsh grows quadrilateral layers into the domain. Automatic first layer
                        thickness uses the maximum element size divided by 20 and multiplied by the adjustment factor.</p>
                    )}
                    {spec.kind === 'mesh.size' && (
                      <>
                        {!tetrahedra ? (
                          <p>{fixedMeshLabel}</p>
                        ) : (
                          <label className="cadField">
                            Gmsh · quadratic tetrahedra
                            <select
                              aria-label="3D algorithm"
                              value={algorithm}
                              onChange={(e) => setAlgorithm(e.target.value as typeof algorithm)}
                            >
                              <option value="1">Delaunay</option>
                              <option value="4">Frontal (Netgen)</option>
                              <option value="10">HXT</option>
                            </select>
                          </label>
                        )}
                        <div className="row">
                          {['Coarse', 'Normal', 'Fine', 'Halve sizes'].map((label, i) => (
                            <button
                              key={label}
                              disabled={!info.extent}
                              onClick={() => {
                                const h = info.extent * [0.15, 0.1, 0.08][i]
                                const half = (k: string) =>
                                  '(' +
                                  inputs[k] +
                                  (literal.test(inputs[k]) ? '[' + (written.current[k] || 'm') + ']' : '') +
                                  ')/2'
                                const halved =
                                  i === 3
                                    ? { ...inputs, hmax: half('hmax'), hmin: half('hmin') }
                                    : undefined
                                renderValues({})
                                written.current = {}
                                units({})
                                dirty(true)
                                type(
                                  halved ?? {
                                    hmax: Number(h.toPrecision(15)) + '[m]',
                                    hmin:
                                      Number((info.extent * [0.03, 0.018, 0.01][i]).toPrecision(15)) +
                                      '[m]',
                                    hgrad: ['1.6', '1.5', '1.45'][i],
                                    hcurve: ['.7', '.6', '.5'][i],
                                  },
                                )
                              }}
                            >
                              {label}
                            </button>
                          ))}
                        </div>
                        <small>
                          Presets scale with the longest side. Growth (1.01–10) controls transition from
                          local sizes. Rebuild after applying.
                        </small>
                      </>
                    )}
                    {spec.level && (
                      <>
                        <label className="cadField">
                          Selection
                          <select
                            aria-label="Assignment source"
                            value={named}
                            onChange={(e) => {
                              const key = e.target.value
                              name(key)
                              const ids = info.named[key]?.numbers || []
                              write(ids.join(', '))
                              if (reviewed) pick(spec.level!, ids)
                            }}
                          >
                            <option value="">Explicit IDs</option>
                            {Object.entries(info.named)
                              .filter(([, g]) => g.level === spec.level && (!oneFluid || g.numbers.length === 1))
                              .map(([n, group]) => (
                                <option key={n} value={n}>{group.label ?? n}</option>
                              ))}
                          </select>
                        </label>
                        <label className="cadField targets-field">
                          {['local.size', 'mesh.distribution'].includes(spec.kind)
                            ? targetLabels[spec.level]
                            : spec.level === 'domain'
                              ? (oneFluid ? 'Fluid domain' : 'Domains')
                              : planar
                                ? spec.kind === 'cd.ies'
                                  ? 'Internal edges'
                                  : 'Exterior edges'
                                : directionalDetector(spec)
                                  ? 'Shared optical faces'
                                  : opticalFaceSelection
                                    ? 'Optical faces'
                                    : 'Exterior ' + boundaryName}
                          <input
                            id="input-selection"
                            aria-label="Native targets"
                            disabled={!!named}
                            value={named ? info.named[named]?.numbers.join(', ') : numbers}
                            placeholder={oneFluid ? '2' : '1, 3-5'}
                            onChange={(e) => write(e.target.value)}
                            onBlur={(e) => {
                              // Apply parses the draft itself. Updating highlights during pointer-down
                              // can move the button before pointer-up and swallow the first click.
                              if (!reviewed || named || e.relatedTarget?.closest('[data-apply-input],[data-pick-input]'))
                                return
                              try {
                                const ids = numbers ? parseIds(numbers, allowedIds(spec)) : []
                                if (ids.join() !== picked.join() || spec.level !== level)
                                  pick(spec.level!, ids)
                              } catch (e) {
                                issue(e)
                              }
                            }}
                          />
                        </label>
                        {!named && (
                          <div className="row">
                            {!oneFluid && <button
                              onClick={() => {
                                const ids = allowedIds(spec)
                                write(ids.join(', '))
                                dirty(true)
                                if (reviewed) pick(spec.level!, ids)
                              }}
                            >
                              All{' '}
                              {['local.size', 'mesh.distribution'].includes(spec.kind)
                                ? targetLabels[spec.level].toLowerCase()
                                : spec.level === 'domain'
                                  ? 'domains'
                                  : spec.kind === 'cd.ies' || directionalDetector(spec)
                                    ? 'internal'
                                    : opticalFaceSelection ? 'eligible faces' : 'exterior'}
                            </button>}
                            {reviewed ? (
                              <>
                                <button
                                  onClick={() => {
                                    armSelection(true)
                                    write('')
                                    dirty(true)
                                    pick(spec.level!, [])
                                  }}
                                >
                                  Clear
                                </button>
                                <button data-pick-input="" onClick={e => startPick(e.currentTarget)}>
                                  Pick {spec.level}
                                </button>
                                {row &&
                                  level === spec.level &&
                                  !!picked.length &&
                                  numbers !== picked.join(', ') &&
                                  !retarget && (
                                    <button
                                      onClick={() => {
                                        write(picked.join(', '))
                                        dirty(true)
                                      }}
                                    >
                                      Use selection
                                    </button>
                                  )}
                                <small>
                                  {level === spec.level ? picked.length : 0} highlighted
                                  {oneFluid ? ' · Select one' : ' · Ctrl toggles, Shift adds'}
                                </small>
                              </>
                            ) : (
                              <button disabled={locked} onClick={build}>
                                {building ? 'Preparing geometry…' : 'Build for picking'}
                              </button>
                            )}
                          </div>
                        )}
                        <small>
                          Applied · {row?.selection?.entities.join(', ') || 'none'} · draft above
                        </small>
                        {overlap}
                        {otherAssignments.length > 2 ? (
                          <details key={row?.node}>
                            <summary>Other assignments on selection · {otherAssignments.length}</summary>
                            {otherAssignments}
                          </details>
                        ) : otherAssignments}
                        {row?.review && (
                          <div className="warning">
                            Previous {spec.level} IDs · {row.review.entities.join(', ')}
                            {row.review.named && ' · ' + (info.named[row.review.named]?.label ??
                              (row.review.named.startsWith('CAD set ') ? 'Geometry selection' : row.review.named))}
                            <p>
                              Pick the new {spec.level} selection in the model or choose a named set, then
                              apply.
                            </p>
                            {!!row.review.preview?.length && !named && (
                              <>
                                <p>
                                  {row.review.translation_m ? row.review.translation_m.some(Boolean)
                                    ? 'Candidate translation (X, Y, Z) in metres · ' + row.review.translation_m.join(', ') + '.'
                                    : 'Same bounds, area and adjoining faces.'
                                    : 'Matching bounds and total measure.'}
                                  {' '}Inspect the highlighted region before applying.
                                </p>
                                <button
                                  type="button"
                                  disabled={locked}
                                  onClick={() => {
                                    if (!reviewed) return build()
                                    const ids = row.review!.preview!
                                    write(ids.join(', '))
                                    dirty(true)
                                    if (reviewed) pick(spec.level!, ids)
                                    fail('')
                                  }}
                                >
                                  {reviewed ? 'Preview ' + spec.level + ' IDs · ' + row.review.preview.join(', ') : 'Build for preview'}
                                </button>
                              </>
                            )}
                            {!!row.review.retained?.length && !named && (
                              <button
                                onClick={() => {
                                  try {
                                    const draft = numbers ? parseIds(numbers, allowedIds(spec)) : []
                                    const ids = [...new Set([...draft, ...row.review!.retained!])].sort(
                                      (a, b) => a - b,
                                    )
                                    write(ids.join(', '))
                                    dirty(true)
                                    if (reviewed) pick(spec.level!, ids)
                                    fail('')
                                  } catch (e) {
                                    issue(e)
                                  }
                                }}
                              >
                                Include unchanged {spec.level} IDs · {row.review.retained.join(', ')}
                              </button>
                            )}
                            {row.repairable && !named && (
                              <label>
                                <input
                                  type="checkbox"
                                  checked={repair}
                                  onChange={(e) => setRepair(e.target.checked)}
                                />
                                Replace named set “{row.review.named}” with these targets. Other affected
                                assignments will need review.
                              </label>
                            )}
                          </div>
                        )}
                      </>
                    )}
                    <fieldset className="engineering-form" disabled={converting}>
                      {spec.kind === 'material' && (modelMaterialKeys.includes('k') || directionalHeat) && (
                        <EngineeringField label="Thermal conductivity"
                          hint={directionalHeat ? 'Use positive, constant values along the material axes.' : undefined}>
                          <select value={directionalHeat ? 'directional' : 'isotropic'} onChange={event => {
                            setHeatConductivity(event.target.value === 'directional' ? 'directional' : 'isotropic')
                            dirty(true)
                          }}>
                            <option value="isotropic">Isotropic</option>
                            <option value="directional" disabled={axial}>Orthotropic</option>
                          </select>
                        </EngineeringField>
                      )}
                      {spec.kind === 'material' && directionalHeat && !axial &&
                        <HeatOrientation planar={planar} draft={heatOrientation}
                          change={value => { setHeatOrientation(value); dirty(true) }} />}
                      {spec.kind === 'solid.bload' && spec.variant !== 'pressure' && (
                        <div className="loadFrame">
                          <strong>Global coordinates</strong>
                        </div>
                      )}
                      {loadSummary && (
                        <output
                          className="loadResultant"
                          title={'Global X, Y, Z: ' + loadSummary.vector.map(format).join(', ') + ' N'}
                        >
                          Applied resultant {format(Math.hypot(...loadSummary.vector))} N · Area{' '}
                          {format(loadSummary.area * 1e6)} mm²
                        </output>
                      )}
                      {spec.kind === 'optics.medium' && (
                        <>
                          <MaterialLibrary
                            client={client}
                            info={info}
                            fields={info.material_fields}
                            current={indexCard ? 'project:index' : lib ? 'studio:' + lib : ''}
                            indexSnapshot={indexCard}
                            savedSource={lib}
                            opticalAssignment
                            allowOpticalLoss={spec.variant === 'domain_override'}
                            disabled={locked || converting}
                            domains={spec.variant === 'domain_override' ? numbers || 'Select domains' : info.domains.join(', ')}
                            scopeIssue=""
                            choose={(choice, apply) => {
                              setIndexCard(choice.indexCard)
                              if (choice.indexCard?.medium_loss) changeMediumLoss(initialMediumLoss(choice.indexCard.medium_loss))
                              if (choice.indexCard?.medium_scattering) changeScattering(initialScattering(choice.indexCard.medium_scattering))
                              source(choice.library)
                              dirty(true)
                              if (apply) save(choice)
                              return true
                            }}
                          />
                          {lib && (
                            <button
                              type="button"
                              onClick={() => {
                                setIndexCard(undefined)
                                source('')
                                dirty(true)
                              }}
                            >
                              Use custom refractive index
                            </button>
                          )}
                          {indexData && (
                            <p>
                              <strong>{lib}</strong>
                              <br />
                              {indexData.wavelength && indexData.wavelength.join('–') + ' nm · '}
                              {indexData.provenance}
                            </p>
                          )}
                        </>
                      )}
                      {spec.kind === 'optics.medium' && (
                        <>
                          <VolumePhaseField value={phase} change={draft => { updatePhase(draft); dirty(true) }} />
                          <MediumScatteringField value={scattering} change={draft => { changeScattering(draft); dirty(true) }} />
                        </>
                      )}
                      {spec.kind === 'optics.medium' && spec.variant === 'domain_override' &&
                        <MediumLossField value={mediumLoss} change={draft => { changeMediumLoss(draft); dirty(true) }} />}
                      {spec.kind === 'acpr.src' && (
                        <p>Enter the complex peak volume injected per unit fluid volume and time, using exp(+iωt).</p>
                      )}
                      {spec.kind === 'acpr.imp' && (
                        <>
                          {info.time && <p>Use constant resistance from 0.5 to 2 times the local fluid impedance ρc and zero reactance.</p>}
                          {(!info.time || impedance.tabulated) &&
                            <ImpedanceField draft={impedance} change={draft => { changeImpedance(draft); dirty(true) }} />}
                        </>
                      )}
                      {spec.fields
                        .filter((p) => !(spec.kind === 'optics.medium' &&
                          ((lib && p.key === 'n') || (phase.law !== 'auto' && p.key === 'g') ||
                          (scattering.tabulated && p.key === 'scattering') ||
                          (spec.variant === 'domain_override' && mediumLoss.mode !== 'constant' && p.key === 'absorption'))) &&
                          !(spec.kind === 'acpr.imp' && impedance.tabulated) &&
                          !(spec.kind === 'material' && (directionalHeat
                            ? p.key === 'k' || conductivityAxes.includes(p.key) && !heatAxes.includes(p.key)
                            : conductivityAxes.includes(p.key))))
                        .map((p) => {
                          const schedule = timeSchedule(spec.kind, p.key, p.unit)
                          return <EngineeringField
                            key={p.key}
                            stacked={!!schedule}
                            label={p.units.length || !p.unit || p.unit === '1' ? p.label : `${p.label} (${p.unit})`}
                            addon={p.units.length > 0 && (
                                <select
                                  aria-label={'Unit ' + p.key}
                                  value={display[p.key] || p.unit}
                                  onChange={async (e) => {
                                    const target_unit = e.target.value
                                    convert(true)
                                    try {
                                      const original = inputs[p.key] || ''
                                      const quantity = displayLiteral(
                                        original,
                                        written.current[p.key] || p.unit,
                                        p.units,
                                      )
                                      if (!quantity && original.trim()) {
                                        fail(
                                          'The expression defines its own units. Edit the expression to change it.',
                                        )
                                        return
                                      }
                                      const result = quantity
                                        ? await client.query<{ expression: string }>({
                                            op: 'display-value',
                                            base,
                                            ...quantity,
                                            target_unit,
                                          })
                                        : { expression: '' }
                                      fail('')
                                      renderValues((old) => ({
                                        ...old,
                                        [p.key]: String(
                                          result.expression === '' ? '' : Number(result.expression),
                                        ),
                                      }))
                                      units((old) => ({ ...old, [p.key]: target_unit }))
                                    } catch (e) {
                                      issue(e)
                                    } finally {
                                      convert(false)
                                    }
                                  }}
                                >
                                  {p.units.map((u) => (
                                    <option key={u}>{u}</option>
                                  ))}
                                </select>
                            )}
                            detail={spec.kind === 'material' ? (
                              <>
                                <small>
                                  {baseline(lib)[p.key] ? (
                                    inputs[p.key] === baseline(lib)[p.key] ? (
                                      row?.source?.library === lib ? (
                                        'Project snapshot'
                                      ) : (
                                        'Library value'
                                      )
                                    ) : (
                                      <>
                                        {inputs[p.key]?.trim() ? 'Project override' : 'Will revert on Apply'}{' '}
                                        ·{' '}
                                        <button
                                          type="button"
                                          onClick={() => {
                                            dirty(true)
                                            type({ ...inputs, [p.key]: baseline(lib)[p.key] })
                                          }}
                                        >
                                          Restore {baseline(lib)[p.key]} {p.unit}
                                        </button>
                                      </>
                                    )
                                  ) : inputs[p.key]?.trim() ? (
                                    'Custom value'
                                  ) : materialRequired.includes(p.key) ? (
                                    'Missing · required'
                                  ) : (
                                    'Optional'
                                  )}
                                </small>
                                {temperatureLaw(p.key)}
                              </>
                            ) : schedule}
                          >
                            <Expression
                              id={'input-' + p.key}
                              label={spec.kind === 'acpr.src' || (spec.kind === 'pde.cfeq' && spec.variant === 'domain_override')
                                ? p.label.replace(/:$/, '') : 'Value ' + p.key}
                              value={rendered[p.key] ?? inputs[p.key] ?? ''}
                              symbols={
                                spec.kind.endsWith('size')
                                  ? symbols
                                  : [
                                      ...symbols,
                                      ...functions,
                                      ...local,
                                      ...(schedule ? [{ name: 't', unit: 's', descr: 'Study time' }] : []),
                                      ...(spec.kind === 'ec.pot' && p.key === 'V0' && planar && !axial
                                        ? ['x', 'y'].filter(name => ![...symbols, ...local].some(item => item.name === name))
                                            .map(name => ({ name, unit: 'm', descr: 'Reference coordinate' })) : []),
                                      ...(p.key === 'iexpr'
                                        ? [{ name: 'eta', unit: 'V', descr: 'Electrode overpotential' }]
                                        : []),
                                    ]
                              }
                              expected={p.dimension}
                              change={(v) => changeInput(p.key, v)}
                            />
                          </EngineeringField>
                        })}
                    </fieldset>
                  </>
                )}
                {def && (
                  <>
                    {!def.node && (
                      <select
                        aria-label="Definition type"
                        value={def.kind}
                        onChange={(e) => define({ ...def, kind: e.target.value as Definition['kind'] })}
                      >
                        <option value="variables">Component variable</option>
                        <option value="func.analytic">Analytical function</option>
                        <option value="func.interp">Piecewise linear · interpolation</option>
                      </select>
                    )}
                    <label className="cadField">
                      Name
                      <input value={def.name} onChange={(e) => define({ ...def, name: e.target.value })} />
                    </label>
                    {def.kind !== 'variables' && (
                      <>
                        <label className="cadField">
                          Argument
                          <input
                            value={def.argument}
                            onChange={(e) => define({ ...def, argument: e.target.value })}
                          />
                        </label>
                        <label className="cadField">
                          Argument unit
                          <input
                            placeholder="1"
                            value={def.argument_unit}
                            onChange={(e) => define({ ...def, argument_unit: e.target.value })}
                          />
                        </label>
                        <label className="cadField">
                          Output unit
                          <input
                            placeholder="Infer"
                            value={def.output_unit}
                            onChange={(e) => define({ ...def, output_unit: e.target.value })}
                          />
                        </label>
                        <p>
                          Units declare dimensions. Use explicit units on data points and arguments. Values
                          are evaluated in SI before solving.
                        </p>
                      </>
                    )}
                    {def.kind === 'func.interp' ? (
                      <textarea
                        aria-label="Data pairs"
                        placeholder={'0[s], 300[K]\n1[s], 310[K]'}
                        rows={4}
                        value={table}
                        onChange={(e) => rows(e.target.value)}
                      />
                    ) : (
                      <label className="cadField">
                        Expression
                        <Expression
                          id="definition"
                          label="Expression"
                          value={def.expression || ''}
                          symbols={
                            def.kind === 'func.analytic'
                              ? [
                                  { name: def.argument || 'x', descr: 'Argument', unit: def.argument_unit },
                                  ...symbols,
                                ]
                              : [...symbols, ...functions]
                          }
                          change={(expression) => {
                            dirty(true)
                            define({ ...def, expression })
                          }}
                        />
                      </label>
                    )}
                    {def.node && def.kind !== 'variables' && (
                      <section className="function-inspection">
                        <h4>Evaluate saved function</h4>
                        {range.map((v, i) => (
                          <label key={i} className="cadField">
                            {i ? 'End' : 'Start'}
                            <input
                              value={v}
                              onChange={(e) => {
                                sampleRequest.current++
                                draw(undefined)
                                bounds(range.map((x, j) => (i === j ? e.target.value : x)))
                              }}
                            />
                          </label>
                        ))}
                        <button
                          onClick={() => {
                            const request = ++sampleRequest.current
                            draw(undefined)
                            fail('')
                            client
                              .query<Plot>({
                                op: 'sample',
                                node: def.node!,
                                base,
                                start: range[0],
                                end: range[1],
                                count: 65,
                              })
                              .then(data => { if (request === sampleRequest.current) draw(includeKnots(data, knots)) })
                              .catch(error => { if (request === sampleRequest.current) issue(error) })
                          }}
                        >
                          Plot values
                        </button>
                        {knots && plot && <button type="button" onClick={() => {
                          const pairs = saved?.evaluated?.table as Definition['table']
                          if (pairs?.length) bounds([pairs[0].x, pairs.at(-1)!.x])
                          draw(undefined)
                        }}>Show table points</button>}
                        {(plot || knots) && <Graph key={plot ? 'samples' : 'table'} plot={(plot || knots)!}
                          format={format} name={String(saved?.evaluated?.name)} knots={!plot}
                          argument={String(saved?.evaluated?.parameter)} />}
                      </section>
                    )}
                  </>
                )}
                {spec?.kind === 'spf.inlet' && axial && <small>
                  Velocity X is radial and Y is axial. With a uniform inlet touching a no-slip wall, check the
                  achieved rate under Boundary flow and pressure and refine the inlet edge.
                </small>}
                {spec?.kind === 'spf.inlet' && info.flow_turbulence && (
                  <InletTurbulenceEditor defaults={info.flow_turbulence} draft={inlet} pressure={spec.variant === 'pressure'}
                    onChange={(next) => { dirty(true); setInlet(next) }} />
                )}
                {scopeIssue && <p role="status">{scopeIssue}</p>}
                {row && (
                  <details>
                    <summary>Advanced · saved input record</summary>
                    <pre>{JSON.stringify(row, null, 2)}</pre>
                  </details>
                )}
                <div className="row scienceApply">
                  <button
                    disabled={locked || converting || incompatiblePick || !!scopeIssue}
                    className="primary"
                    data-apply-input=""
                    onClick={() => save()}
                  >
                    Apply input
                  </button>
                  <button disabled={locked} onClick={cancel}>
                    Cancel
                  </button>
                  {row?.removable && (
                    <button
                      disabled={locked}
                      onClick={() => commit({ op: 'remove-input', node: row.node })}
                    >
                      Remove
                    </button>
                  )}
                </div>
              </>
            ) : (
              <>
                {info.species && area === 'Physics' && (!context.family || context.family === 'tds') && (
                  <p>Each species has its own diffusivity and boundary conditions in the shared domain.</p>
                )}
                <div className="cadPalette">
                  {visibleActions
                    .filter((a) => a.id.startsWith('input-') || a.id === 'add-second-species' ||
                      (context.family && a.id.startsWith('add-')))
                    .map((a) => (
                      <ActionButton action={a} key={a.id} />
                    ))}
                </div>

                {info.rows
                  .filter((r) => relevant(r.kind) && (!contextSpecies ||
                    r.species_interface === contextSpecies.node || r.node === contextSpecies.node))
                  .map((r) => {
                    const s = info.assignments.find((s) => s.kind === r.kind)
                    const d = r.kind.startsWith('func.') || r.kind === 'variables'
                    const text = (
                      <>
                        <span>
                          {r.label}
                          {!contextSpecies && r.species_interface && info.species && (
                            <small> · {info.species.find((item) => item.node === r.species_interface)?.symbol}</small>
                          )}
                          {r.source?.overrides.length && r.source.library ? (
                            <small> · overrides {r.source.overrides.join(', ')}</small>
                          ) : null}
                        </span>
                        <small>
                          {r.review
                            ? 'Reassign'
                            : r.effective
                              ? r.effective.length
                                ? 'Default · ' + r.effective.length + (r.kind === 'spf.wall' && info.fluid_domains ? ' fluid faces' : ' exterior')
                                : 'Overridden'
                              : r.default
                                ? 'Default'
                                : r.selection?.all
                                  ? 'All domains'
                                  : r.selection?.entities.join(', ')}
                        </small>
                      </>
                    )
                    return s || d || info.defaults[r.node] ? (
                      <button key={r.node} className="inputRow" data-editor-opener={'input-' + r.node}
                        onClick={() => navigate(r.node, undefined, 'input-' + r.node)}>
                        {text}
                      </button>
                    ) : (
                      <div key={r.node} className="inputRow">
                        {text}
                        {r.removable && (
                          <button
                            disabled={locked}
                            onClick={() => commit({ op: 'remove-input', node: r.node })}
                          >
                            Remove
                          </button>
                        )}
                      </div>
                    )
                  })}
              </>
            )}
          </>
        )}
        {(['Study', 'Results'].includes(area) || (area === 'Mesh' && !form)) && (
          <>
            {inResults && (
              <PropertySection title="Source">
                <ArchivePicker rows={archived} run={run} base={base} select={select} job={job} results />
                {!archived.length && <p>Completed solutions, ray traces and particle reports appear here.</p>}
                {!!run && job?.run !== run && !archiveError && <p role="status">Opening dataset…</p>}
                {frames}
                {pressureOutlier && (
                  <p className="warning" role="alert">
                    Reconstructed nodal pressure exceeds eight times the largest absolute cell pressure.
                    Check boundary values and use Cell calculations for this archive. Native cells span{' '}
                    {cellPressure.map(p => p.toPrecision(5)).join(' to ')} Pa.
                  </p>
                )}
                {result?.source && !showingDefaultField && <button className="primary" onClick={() => layer()}>
                  Plot {fieldTitle(result.source)}
                </button>}
                {!!resultLinks.length && <PropertyLinks label="Result tools" links={resultLinks} />}
                <button type="button" onClick={() => onAnalyze()}>Saved analyses</button>
              </PropertySection>
            )}
            {inResults && job?.run === run && job.intent.sweep && raw?.source && (
              <SweepResponse key={job.revision + raw.source.study} client={client} revision={job.revision}
                study={raw.source.study} run={run} frame={displayedFrame} saved={responseView} save={saveResponse}
                select={(next, source) => {
                  select(next)
                  if (source) {
                    selectFrame({ run: next, frame: source.quantity.frame })
                    show({ project: client.project, revision: source.revision, run: source.run, artifact: source.artifact, source })
                  }
                }}
                snapshot={info.runs.filter(r => r.rev === job.revision && r.sweep).map(r => r.run+r.status).join()} />
            )}
            {info.ready && area !== 'Results' && (
              <>
                {area === 'Study' && <PropertyLinks label="Study sections" links={[
                  ...(info.output_schedule ? [['study-output', 'Output settings'] as [string, string]] : []),
                  ['study-preflight', 'Preflight'],
                  ...(archived.length ? [['study-jobs', 'Jobs & monitors'] as [string, string]] : []),
                ]} />}
                <h3>
                  {info.foam
                    ? `OpenFOAM Foundation ${info.foam.version} · ${info.foam.free_surface ? 'Free surface' : info.time ? 'PIMPLE' : 'SIMPLE'}`
                    : info.route === 'optics'
                      ? area === 'Mesh'
                        ? 'Independent optical mesh'
                        : 'Ray Tracing · native CPU'
                      : area === 'Mesh'
                        ? planar
                          ? triangleLabel
                          : 'Gmsh · quadratic tetrahedra'
                        : info.frequency
                          ? 'Frequency domain · Elmer'
                          : info.eigen
                            ? info.eigen.analysis === 'buckling'
                              ? 'Linear buckling · Elmer'
                              : info.eigen.analysis === 'prestress'
                                ? 'Prestressed eigenfrequency · Elmer'
                                : 'Eigenfrequency · Elmer'
                            : info.time
                              ? 'Time dependent · Elmer'
                              : 'Stationary · Elmer'}
                </h3>
                {area === 'Study' && !!info.independent?.length && (
                  <details className="independent-physics">
                    <summary>Run one physics interface</summary>
                    <p>Disable the other interface and its coupling until you enable it again. All settings are retained.</p>
                    {info.independent.map(option => <button key={option.node} type="button" disabled={locked || !!running}
                      title={'Disable ' + option.disabled}
                      onClick={() => void commit({op:'disable', node:option.node})}>
                      Keep only {option.active}
                    </button>)}
                  </details>
                )}
                {area === 'Study' && info.study && (() => {
                  const alternatives = info.study_alternatives ?? (info.study_alternative ? [info.study_alternative] : [])
                  if (!alternatives.length) return null
                  if (alternatives[0].blocked) return <p>{alternatives[0].blocked}</p>
                  return <div className="row wrap">{alternatives.map(({ kind }) => (
                    <button key={kind} type="button" disabled={locked || !!running}
                      title="Keep the model and archived runs. Restore step settings when switching back."
                      onClick={() => void commit({ op: 'change-study', study: info.study!, kind })}>
                      Switch to {studyLabels[kind]}
                    </button>
                  ))}</div>
                })()}
                {area === 'Study' && !axial && info.route === 'spf' && info.solve_scope?.interface !== 'spf' &&
                  info.flow &&
                  info.study &&
                  (info.flow === 'laminar' || info.flow === 'rans' ? (
                    <div id="foam-solver-settings" tabIndex={-1}>
                      <FlowSettings
                        key={base + '/' + flowForm}
                        settings={info.foam}
                        versions={info.foam_versions ?? []}
                        defaultVersion={info.foam_default}
                        transient={!!info.time}
                        spatial={!planar}
                        study={info.study}
                        locked={locked || !!running}
                        draft={flowDraft}
                        conflict={flowConflict}
                        edit={editFlow}
                        commit={commit}
                      />
                    </div>
                  ) : (
                    <p>
                      The selected formulation uses Elmer. Select an OpenFOAM formulation in Single-Phase Flow to configure Foundation.
                    </p>
                  ))}
                {info.optical && info.study && (
                  <div id="optical-solver-settings" tabIndex={-1}>
                    <OpticalStudy
                      key={base}
                      settings={info.optical}
                      design={info.optical_design}
                      study={info.study}
                      locked={locked || !!running}
                      dirty={dirty}
                      commit={commit}
                    />
                  </div>
                )}
                {area === 'Study' && info.output_schedule && (
                  <PropertySection id="study-output" title={info.time?.monitor_field ? 'Output & monitors' : 'Output settings'}>
                    <OutputSchedule schedule={info.output_schedule} />
                    {info.mesh && info.time?.nodes && <small>
                      {info.time.monitor_field} · {(8 * info.time.nodes * info.time.outputs / 1024).toFixed(1)} KiB
                      {' '}for one scalar across all frames, before compression. Excludes mesh and other fields.
                    </small>}
                  </PropertySection>
                )}
                {area === 'Study' && info.eigen && info.study && (
                  <ModeSettings
                    acoustic={info.route === 'acpr'}
                    plate={info.route === 'plate'}
                    beam={info.route === 'beam'}
                    shell={info.route === 'shell'}
                    section={planar && info.route === 'solid'}
                    axial={axial}
                    key={JSON.stringify(info.eigen)}
                    study={info.study}
                    settings={info.eigen}
                    locked={locked || !!running}
                    dirty={dirty}
                    commit={commit}
                  />
                )}
                {area === 'Study' && info.frequency && info.study && (
                  <form
                    key={JSON.stringify(info.frequency)}
                    onChange={() => dirty(true)}
                    className="scienceFields"
                    onSubmit={(e) => {
                      e.preventDefault()
                      const lines = String(new FormData(e.currentTarget).get('frequencies'))
                        .split('\n')
                        .map((s) => s.trim())
                        .filter(Boolean)
                      const input = e.currentTarget.elements.namedItem('frequencies') as HTMLTextAreaElement
                      input.setCustomValidity(
                        lines.length && lines.length <= 32 ? '' : 'Enter 1 to 32 frequencies.',
                      )
                      if (!input.reportValidity()) return
                      void commit({
                        op: 'configure-frequency',
                        study: info.study!,
                        frequencies: [lines[0], ...lines.slice(1)],
                      })
                    }}
                  >
                    <fieldset className="engineering-form" disabled={locked || !!running}>
                      <legend>Harmonic response</legend>
                      <EngineeringField label="Frequencies (Hz)" hint="Enter one positive frequency per line, up to 32.">
                        <textarea
                          required
                          name="frequencies"
                          onInput={(e) => e.currentTarget.setCustomValidity('')}
                          rows={4}
                          defaultValue={info.frequency.join('\n')}
                        />
                      </EngineeringField>
                      <p>
                        {info.route === 'mf'
                          ? info.rows.some((row) => row.kind === 'physics.cir')
                            ? 'Circuit sources use real amplitudes at zero phase. Loop quantities are complex phasors.'
                            : 'Prescribe the real amplitude of the magnetic vector potential. Loss density is averaged over a cycle.'
                          : info.route === 'acpr'
                            ? 'Pressure and acceleration use real amplitudes. The response includes phase.'
                            : 'Boundary loads are real amplitudes. Add Rayleigh damping under Solid Mechanics.'}
                      </p>
                      <button type="submit">Apply frequencies</button>
                    </fieldset>
                  </form>
                )}
                {area === 'Study' && info.time && info.study && (
                  <form
                    key={JSON.stringify([info.time, info.initial_temperature?.run])}
                    onChange={() => dirty(true)}
                    className="scienceFields"
                    onSubmit={(e) => {
                      e.preventDefault()
                      const data = new FormData(e.currentTarget)
                      const grid = {
                        study: info.study!,
                        interval: String(data.get('interval')),
                        outputs: Number(data.get('outputs')),
                        substeps: Number(data.get('substeps')),
                      }
                      void commit(
                        structuralTime
                          ? {
                              op: 'configure-dynamics',
                              ...grid,
                              sine_frequency: String(data.get('drive') ?? '').trim() || null,
                            }
                          : info.time?.integrator
                            ? {
                                op: 'configure-motion',
                                ...grid,
                                integrator: data.get('integrator') === 'euler' ? 'euler' : 'heun',
                                cfl: Number(data.get('cfl')),
                              }
                            : { op: 'configure-time', ...grid, monitor: info.time?.monitor_field ? data.has('monitor') : undefined,
                                heat_monitors: info.time?.heat_monitors ? data.getAll('heat-monitor').map(String) : undefined,
                                initial_temperature_run: data.has('initial-temperature-run')
                                  ? String(data.get('initial-temperature-run')) || null : undefined,
                                bdf: info.time?.maxwell ? info.time.bdf ?? '1' : data.get('bdf') === '1' ? '1' : '2' },
                      )
                    }}
                  >
                    <fieldset className="engineering-form" disabled={locked || !!running}>
                      <legend>Time stepping</legend>
                      {info.initial_temperature && (info.initial_temperature.choices.length > 0 || info.initial_temperature.run) && (
                        <EngineeringField label="Initial temperature" hint="Use a converged stationary field on the same geometry. A different mesh requires interpolation at every node.">
                          <select id="input-initial-temperature-run" name="initial-temperature-run"
                            defaultValue={info.initial_temperature.run ?? ''}>
                            <option value="">Initial Values from the model</option>
                            {info.initial_temperature.run && !info.initial_temperature.choices.some(item =>
                              item.run === info.initial_temperature?.run) && (
                              <option value={info.initial_temperature.run} disabled>Selected solution unavailable</option>
                            )}
                            {info.initial_temperature.choices.map(item => (
                              <option key={item.run} value={item.run}>
                                Stationary temperature · r{item.revision} · {item.run.slice(0, 8)}
                                {item.interpolated && ' · Interpolate to current mesh'}
                              </option>
                            ))}
                          </select>
                        </EngineeringField>
                      )}
                      {info.time.monitor_field && <>
                        <label>
                          <input type="checkbox" name="monitor" defaultChecked={
                            info.output_schedule?.kind === 'time' && !!info.output_schedule.monitor
                          } />
                          Monitor {info.time.monitor_field} at every step
                        </label>
                        <small>Record nodal limits and {axial ? 'the mean over the full revolution' : 'the spatial mean'} between field outputs.</small>
                      </>}
                      <OutputProfiles interval={info.time.interval} frames={info.time.outputs}
                        substeps={info.time.substeps} moving={!!info.time.integrator} enabled={!!info.time.monitor_field} />
                      {info.time.heat_monitors && <BoundaryHeatSetup choices={info.time.heat_monitors} repair={info.time.heat_monitor_repair} />}
                      {structuralTime ? (
                        <>
                          <p>{info.time.maxwell ? 'First-order backward differentiation · Maxwell relaxation' :
                            'Bossak integration · zero initial displacement and velocity'}</p>
                          {info.route === 'beam' && <small>Use an interpolation table for each varying force or moment.</small>}
                          {info.route === 'shell' && <small>Use an interpolation table for time-dependent normal pressure.</small>}
                          {info.route === 'solid' && (!info.time.maxwell || info.time.sine_frequency) && <>
                            <label>
                              Sinusoidal drive (Hz)
                              <input
                                id="input-sine_frequency"
                                name="drive"
                                defaultValue={info.time.sine_frequency || ''}
                                placeholder="Optional"
                              />
                            </label>
                            <small>{info.time.maxwell ? 'Clear this drive to use Maxwell viscoelasticity.' :
                              'Leave blank for constant loads or time tables. Enter a frequency to scale all constant boundary loads by sin(2πft). Save more than two samples per cycle.'}</small>
                          </>}
                        </>
                      ) : info.route === 'acpr' ? (
                        <p>Bossak integration · {info.time.acoustic_initial
                          ? 'authored initial pressure and pressure rate' : 'zero initial pressure and pressure rate'}</p>
                      ) : info.time.integrator ? (
                        <>
                          <label>
                            Boundary motion
                            <select
                              aria-label="Boundary motion"
                              name="integrator"
                              defaultValue={info.time.integrator}
                            >
                              <option value="heun">Second order · Heun</option>
                              <option value="euler">Explicit Euler</option>
                            </select>
                          </label>
                          <label>
                            Maximum motion per step (fraction of boundary spacing)
                            <input
                              required
                              type="number"
                              name="cfl"
                              step="any"
                              min="0"
                              max="0.5"
                              defaultValue={info.time.cfl}
                            />
                          </label>
                          <p>
                            All electrolyte domains follow the moving electrode. The initial frame is saved.
                            Adaptive stepping may subdivide the requested intervals. No remeshing.
                          </p>
                        </>
                      ) : info.time.maxwell ? (
                        <p>First-order backward differentiation · heat conduction and Maxwell relaxation</p>
                      ) : (
                        <label>
                          {info.rows.some(row => row.kind === 'mp.te') ? 'Thermal method' : 'Method'}
                          <select name="bdf" defaultValue={info.time.bdf}>
                            <option value="1">Backward Euler</option>
                            {!info.foam?.free_surface && <option value="2">BDF 2</option>}
                          </select>
                        </label>
                      )}
                      {info.rows.some(row => row.kind === 'mp.te') && (
                        <p>Heat Transfer advances first. Solid Mechanics uses the temperature at the same time step.</p>
                      )}
                      <p>
                        Limit ·{' '}
                        {info.time.integrator
                          ? '128 requested substeps and 512 stationary solves'
                          : (structuralTime ? 600 : 512) + ' internal steps'}
                      </p>
                      <button type="submit">Apply time settings</button>
                    </fieldset>
                  </form>
                )}
                <p>
                  {meshReason(info.mesh_issue) ||
                    (info.mesh
                      ? info.foam ? 'Native mesh check available for this revision' : 'Compatible mesh available'
                      : 'No matching mesh · check geometry and size')}
                </p>
                {area === 'Study' && (
                  <>
                    <small>
                      {info.solver
                        ? info.solver.profile +
                          (info.foam
                            ? ` · ${info.foam.processes ?? 1} MPI process${(info.foam.processes ?? 1) === 1 ? '' : 'es'}`
                            : ` · ${info.solver.openmp_threads} threads`)
                        : info.foam
                          ? 'Check the study’s OpenFOAM Foundation installation in Solver Manager'
                          : 'Solver unavailable'}
                    </small>
                    {info.kinematics?.startsWith('finite-') && (
                      <p>Finite deformation · Newton iteration</p>
                    )}
                    {info.flow && info.solve_scope?.interface !== 'spf' && (
                      <p>
                        {info.foam?.turbulence
                          ? `OpenFOAM ${foamClosureLabels[info.foam.turbulence.closure]}`
                          : info.flow === 'k_epsilon'
                            ? 'Elmer KESolver · stationary RANS k–ε · wall functions · relaxation 0.75 · up to 2500 iterations · default coupling tolerance 1e−5'
                            : info.flow === 'stokes'
                              ? 'Stokes flow · fluid inertia neglected'
                              : 'Laminar Navier–Stokes'}
                      </p>
                    )}
                    {info.study && info.flow && !info.fluid_domains && info.solve_scope?.interface !== 'spf' && !planar && (
                      <ParticleSetup
                        start={info.time?.seconds}
                        dirty={dirty}
                        key={base}
                        release={info.particle}
                        focus={context.field === 'particle-release'}
                        apply={release => commit({ op: 'configure-trace', release })}
                        locked={locked}
                      />
                    )}
                    {context.input === 'solver' && running && (
                      <p>Solver settings are read-only while this job is active.</p>
                    )}
                    {info.study && !info.foam && info.route !== 'optics' && (
                      <details
                        id="elmer-solver-settings"
                        tabIndex={-1}
                        open={
                          context.input === 'solver' ||
                          info.settings?.some((s) => !!s.node && s.node === context.node)
                        }
                      >
                        <summary>Solver configuration</summary>
                        <small>
                          {info.frequency
                            ? info.route === 'acpr'
                              ? 'Elmer Helmholtz solver'
                              : info.route === 'mf'
                                ? 'Elmer MagnetoDynamics2DHarmonic'
                                : 'Direct complex solve · UMFPACK'
                            : info.time && info.route === 'acpr'
                              ? 'Elmer WaveSolver · transient acoustic pressure'
                              : info.eigen
                              ? 'Direct linear solver · eigenvalue tolerance 10⁻⁹ · smallest magnitude about shift'
                              : (planar
                                  ? mapped
                                    ? 'Quadratic quadrilaterals · Elmer · '
                                    : info.route === 'plate' || info.route === 'spf'
                                      ? 'Linear triangles · Elmer · '
                                      : 'Quadratic triangles · Elmer · '
                                  : 'Quadratic tetrahedra · Elmer · ') +
                                info.settings?.map((s) => s.title).join(' + ')}
                        </small>
                        {info.coupling && (
                          <CouplingPanel
                            key={base}
                            settings={info.coupling}
                            study={info.study}
                            apply={commit}
                            dirty={dirty}
                            locked={locked || !!running}
                          />
                        )}
                        {info.settings?.map((s) => (
                          <details
                            key={s.species_interface || s.interface}
                            data-equation={s.node || s.interface}
                            open={info.settings?.length === 1 || (!!s.node && s.node === context.node)}
                          >
                            <summary>
                              {s.title} · {s.linear}
                            </summary>
                            <SolverPanel
                              settings={s}
                              transient={!!info.time}
                              study={info.study!}
                              apply={commit}
                              cancel={cancel}
                              dirty={dirty}
                              locked={locked || !!running}
                            />
                          </details>
                        ))}
                      </details>
                    )}
                    <PropertySection id="study-preflight" title="Preflight">
                    {info.rows.some((r) => r.kind === 'cd.ies') &&
                      info.settings?.some((s) => s.interface === 'ht') && (
                        <p>
                          Only electrolyte Joule losses heat this stack. Solid losses and internal
                          activation heat are excluded.
                          {info.settings.some((s) => s.interface === 'cd' && s.nonlinear > 1e-11) &&
                            ' For Butler–Volmer kinetics, set the Current Distribution nonlinear relative tolerance to 1e-11 in Solver configuration to improve convergence.'}
                        </p>
                      )}
                    {caseRepair && <RepairPanel repair={caseRepair} update={editCaseRepair}
                      save={saveCaseRepair} cancel={() => editCaseRepair()} graphics={focusReport} locked={locked} />}
                    {info.sweep && info.study && context.input !== 'solver' && (
                      <SweepPanel
                        plan={info.sweep}
                        study={info.study}
                        revision={base}
                        parameters={parameters}
                        runs={info.runs}
                        disabled={locked}
                        ready={sweepReady}
                        editor={sweepDraft}
                        edit={editSweep}
                        save={commit}
                        run={sweepCase}
                        select={select}
                        queueCommand={controlSweep}
                        repair={repairCase}
                      />
                    )}
                    {!info.study && (
                      <>
                        {actions
                          .filter((a) =>
                            [
                              'add-stationary',
                              'add-time',
                              'add-eigen',
                              'add-freq',
                              'add-raytrace',
                            ].includes(a.id),
                          )
                          .map((a) => (
                            <ActionButton key={a.id} action={a} />
                          ))}
                      </>
                    )}
                    {info.diagnostics.map((v, i) => {
                        const ref = info.issue_refs?.[i]
                        const target = ref?.node
                        const action = ref?.command && actions.find((a) => a.id === ref.command)
                        const input = ref?.field ? info.rows.find((row) => row.node === target) : undefined
                        const assignment = input && info.assignments.find((spec) => spec.kind === input.kind)
                        const fields = assignment?.variants?.find((variant) => variant.key === input?.variant)?.fields ?? assignment?.fields
                        const field = fields?.find((entry) => entry.key === ref?.field)?.label
                        return (
                          <p className="warning" key={i}>
                            {v}{' '}
                            {field && !v.toLowerCase().includes(field.toLowerCase()) && <small>{field} </small>}
                            {target ? (
                              <button data-editor-opener={'fix-' + i} aria-label={field ? 'Fix ' + field : undefined}
                                onClick={() => navigate(target, ref.field || undefined, 'fix-' + i)}>Fix</button>
                            ) : (
                              action && <ActionButton action={action} />
                            )}
                          </p>
                        )
                      })}
                    {info.route !== 'optics' && !info.foam && !info.mesh && (
                      <ActionButton action={actions.find((a) => a.id === 'mesh')!} />
                    )}
                    <p role="status">{solveIssue || 'Ready for submission'}</p>
                    </PropertySection>
                  </>
                )}
                <div className="row">
                  {visibleActions
                    .filter((a) => ['generate', 'solve', 'view-mesh'].includes(a.id))
                    .map((a) => (
                      <ActionButton key={a.id} action={a} />
                    ))}
                </div>
              </>
            )}
            {inResults && !planar && (info.route === 'spf' || info.route === 'optics' ||
              result?.trajectory || result?.optical || result?.dose) && !!archived.length && (
              <DoseSetup client={client} archived={result?.dose} selection={doseSelection} choose={chooseDose}
                refresh={info.runs[0].run + info.runs[0].status} locked={locked || !!running}
                submit={calculateDose}
                inventory={info.inventory}
                windowBuild={document.documentElement.dataset.tutorial === 'flow-cell' ? info.build : undefined}
                configureOptics={info.ready && info.route === 'spf'
                  ? window => void commit({ op: 'add-ray-analysis', window })
                  : undefined} />
            )}
            {!inResults && !!archived.length && <PropertySection id={area === 'Study' ? 'study-jobs' : undefined} title={meshArchive ? 'Mesh history' : 'Jobs & monitors'}>
              <ArchivePicker rows={archived} run={run} base={base} select={select} job={job} results={false} />
            </PropertySection>}
            {archiveError && <p role="alert">{archiveError}</p>}
            {job && job.run === run && (
              <>
                {!inResults && <p>
                  {job.revision !== base ? 'Historical · ' : ''}
                  {jobStatus(job.supervision?.state ?? job.status)} {active(job.status) && job.progress?.phase}{' '}
                  {active(job.status) && job.progress?.iteration}
                </p>}
                {job.intent.sweep && (
                  <dl className="sweepValues">
                    {Object.entries(job.intent.sweep.parameters).map(([name, value]) => (
                      <div key={name}>
                        <dt>{name}</dt>
                        <dd>{value}</dd>
                      </div>
                    ))}
                  </dl>
                )}
                {active(job.status) && (
                  <>
                    <ActionButton action={actions.find((a) => a.id === 'stop')!} />
                    <JobControls key={job.run} client={client} project={projectTitle} run={job.run} attempt={job.attempt}
                      stage={job.progress?.phase || job.intent.op} supervision={job.supervision} disabled={locked} />
                  </>
                )}
                {onRetry && job.revision === base && job.supervision?.can_retry && (
                  <RetryAttempt key={job.attempt} client={client} base={base} run={job.run}
                    attempt={job.attempt} disabled={locked || !!running} select={onRetry} />
                )}
                {job.intent.solve_scope && (
                  <PropertyFacts rows={[
                    ['Solved', job.intent.solve_scope.active],
                    ['Excluded', [job.intent.solve_scope.disabled, job.intent.solve_scope.coupling].filter(Boolean).join(' · ')],
                  ]} />
                )}
                {job.intent.op !== 'mesh' && (
                  <Monitor job={job} live={active(job.status)} expanded={context.input === 'monitor'} />
                )}
                {sampling && historyRows?.length ? <DomainMonitor key={`domain-monitor-${job.run}`} plan={sampling}
                  rows={historyRows} live={active(job.status)} run={job.run} /> : null}
                {!!heatMonitoring?.length && <BoundaryHeatMonitor key={`heat-monitor-${job.run}`} plans={heatMonitoring}
                  archived={raw?.heat_monitors} progress={active(job.status) ? job.progress?.heat_history : undefined}
                  live={active(job.status)} source={{run:job.run, revision:job.revision, artifact:raw?.source?.artifact}}
                  analyze={raw?.source && ((monitor, quantity) => onAnalyze({
                    title: monitor.label + ' · Boundary heat',
                    spec: {kind:'thermal-reaction', monitor:monitor.tag, quantity,
                      source:{run:job.run, revision:job.revision, artifact:raw.source!.artifact}},
                  }))} />}
                {job.intent.output_schedule && (
                  <details>
                    <summary>Submitted output settings · r{job.revision}</summary>
                    <OutputSchedule schedule={job.intent.output_schedule} />
                  </details>
                )}
                {job.failure != null && (
                  <div role="alert">
                    {Object.values(job.failure).includes('solver-file-limit') && (
                      <p>
                        Elmer reached the worker’s individual file size limit. Reduce the number of saved
                        steps or adjust mesh resolution, then check convergence again.
                      </p>
                    )}
                    {Object.entries(job.failure).filter(([key]) => key !== 'resolved_turbulence').map(([k, v]) => (
                      <p key={k}>
                        {v === 'invalid-injection'
                          ? 'Check the seed point or choose an inlet with positive inward flow.'
                          : v === 'invalid-curved-mesh-quality' || v === 'initial-temperature-coverage' ||
                            typeof v === 'string' && v.startsWith('radiation-') ? explain({ error: v })
                          : v === 'empty-mode'
                            ? 'Elmer returned missing or zero mode shapes. Check the load direction and supports before solving again.'
                            : v === 'openfoam-not-converged'
                              ? 'OpenFOAM did not meet the configured convergence criteria.'
                            : v === 'sweep-assignment-review'
                              ? 'This geometry changed. Review the listed assignments before solving this variation.'
                              : k + ' · ' + String(v)}
                      </p>
                    ))}
                    <ResolvedInlets entries={job.failure.resolved_turbulence} format={format} />
                  </div>
                )}
                {result && (
                  <>
                    <p>
                      {result.mesh.nodes} nodes · {result.mesh.elements} elements
                    </p>
                    {result.stats?.min_segment_m !== undefined && result.stats.max_segment_m !== undefined &&
                      <PropertyFacts rows={[
                        ['Shortest segment', describe(1000 * result.stats.min_segment_m) + ' mm'],
                        ['Longest segment', describe(1000 * result.stats.max_segment_m) + ' mm'],
                      ]} />}
                    {!!result.stats?.boundary_layers?.length && (
                      <PropertySection title="Built boundary layers">
                        {result.stats.boundary_layers.map(layer => <PropertyFacts key={layer.node} rows={[
                          ['Edges', layer.boundaries.join(', ')],
                          ['Layers · growth factor', `${layer.layers} · ${describe(layer.stretch)}`],
                          ['Requested first thickness', `${describe(1000*layer.first)} mm`],
                          ['Requested total thickness', `${describe(1000*layer.thickness)} mm`],
                        ]} />)}
                        <PropertyFacts rows={Object.entries(result.stats.types).map(([name, count]) => [name, count.toLocaleString()])} />
                      </PropertySection>
                    )}
                    {result.foam_mesh && (
                      <PropertySection title="OpenFOAM mesh check">
                        <p role={result.foam_mesh.mesh_check.status === 'issues' ? 'alert' : undefined}>
                          {result.foam_mesh.mesh_check.status === 'passed'
                            ? 'OpenFOAM reported that the native mesh passed its checks.'
                            : 'OpenFOAM reported mesh issues. Review the native diagnostics before solving.'}
                        </p>
                        <NativeMeshDiagnostics key={result.foam_mesh.source.run} client={client}
                          review={nativeMeshReview === job.run} closeReview={closeNativeMeshReview}
                          source={result.foam_mesh.source} comparison={job.intent.topology && job.intent.component ? {
                            current: { run: job.run, revision: job.revision, artifact: result.foam_mesh.source.artifact,
                              topology: job.intent.topology, component: job.intent.component },
                            reference: nativeMeshReference, pin: pinNativeMesh,
                          } : undefined} />
                      </PropertySection>
                    )}
                    {!elmerBalance && result.pressure_reference_m && (
                      <PropertyFacts rows={[[ 'Pressure reference', '0 Pa at (' + result.pressure_reference_m.map(describe).join(', ') + ') m' ]]} />
                    )}
                    {elmerBalance && <FlowBalance key={`elmer-balance-${job.run}`} report={elmerBalance} transient={!!series} time={frameTime}
                      run={job.run} revision={job.revision} artifact={result.source!.artifact}
                      onSectionHistory={series && series.length > 1 && series.every(entry => !!entry.elmer_balance)
                        ? onAnalyze : undefined} />}
                    {result.source && !!electricalContactRows?.length && (
                      <ElectricalContacts key={job.run} contacts={electricalContactRows} source={result.source}
                        potentialHash={result.fields?.find(field => field.name === 'potential')?.hash}
                        losses={result.electrical_balance?.contact_power} />
                    )}
                    {!electricalContactRows?.length && !!raw?.electrical_contacts?.length && (
                      <PropertySection title="Electrical contact">
                        <p>Select the first saved output to inspect the contact averages in this archive.</p>
                      </PropertySection>
                    )}
                    {result.bulk_joule_heat && result.source && (
                      <BulkJouleHeat report={result.bulk_joule_heat} source={result.source} />
                    )}
                    {result.contact_joule_heat && result.source &&
                      <ContactJouleHeat report={result.contact_joule_heat} source={result.source} series={series}
                        format={format} showFrame={showSample} />}
                    {result.contact_thermal_energy && result.source && series &&
                      <ContactThermalEnergy report={result.contact_thermal_energy} source={result.source} series={series} format={format} />}
                    {result.electrical_balance && <ElectricalBalance key={`electrical-balance-${job.run}`} report={result.electrical_balance}
                      run={job.run} revision={job.revision} artifact={result.source!.artifact} />}
                    {result.conductive_heat_balance && result.source && (
                      <ConductiveBalance key={`conductive-balance-${job.run}`} report={result.conductive_heat_balance} source={result.source} />
                    )}
                    {result.finite_material && <PropertyFacts rows={[
                      ['Finite elastic material', finiteMaterialLabels[result.finite_material]],
                      ['Stress measure', 'Cauchy stress'],
                    ]} />}
                    {result.load_continuation && result.source && (
                      <LoadContinuation history={result.load_continuation} source={result.source} />
                    )}
                    {!!result.maxwell?.length && <PropertySection title="Maxwell viscoelasticity">
                      <PropertyFacts rows={result.maxwell.map(row => [
                        'Domain ' + row.domain + ' viscosity', describe(row.viscosity_Pa_s) + ' Pa·s',
                      ])} />
                      <small>The archived solution includes displacement and native support reactions.</small>
                    </PropertySection>}
                    {result.support_reactions && <SupportReactions key={`support-reactions-${job.run}`} report={result.support_reactions}
                      run={job.run} revision={job.revision} source={result.source!}
                      openHistory={inResults && series && series.length > 1 && series.every(output => output.support_reactions)
                        ? onAnalyze : undefined} />}
                    {result.plastic_state && result.source?.quantity.study === 'time' &&
                      <PlasticStateSummary report={result.plastic_state} source={result.source} />}
                    {result.beam && result.source && <BeamResults report={result.beam} source={result.source} />}
                    {result.shell_sections && result.source &&
                      <ShellSections key={job.run} sections={result.shell_sections} source={result.source}
                        fields={result.fields} series={series} />}
                    {result.rigid_stop && result.source &&
                      <RigidStopSummary report={result.rigid_stop} source={result.source} />}
                    {result.source && result.mechanical_contacts?.map(report =>
                      <MechanicalContact key={job.run + report.pair} report={report} source={result.source!} client={client} />)}
                    {result.foam?.tank && result.source && (
                      <>
                        <FreeSurfaceResults key={job.run} report={result.foam.tank} source={result.source}
                          anchor={resultAnchor + '-values'} frame={frame} show={showSample} />
                        {inResults && raw?.source && result.foam.cell_hash && frameTime !== undefined && (
                          <CellEvaluation key={`phase-cells-${raw.source.run}`} client={client} source={raw.source}
                            activeFrame={{ index: frame, time: frameTime,
                              retained: !!result.foam.cell_frames?.some(sample => sample.frame === frame),
                              archiveBudget: result.foam.cell_history_issue === 'archive-budget' }}
                            twoPhase onAnalyze={onAnalyze} />
                        )}
                      </>
                    )}
                    {result.foam && !result.foam.tank && (
                      <PropertySection title="OpenFOAM results" id={resultAnchor + '-values'}>
                        <h4>
                          OpenFOAM {result.foam.version} · {result.foam.cells} cells ·{' '}
                          {result.foam.iterations} {series ? 'time steps' : 'iterations'}
                        </h4>
                        {result.foam.block_distribution && <PropertyFacts rows={[
                          ['Submitted cell counts', [result.foam.block_distribution.nx, result.foam.block_distribution.ny,
                            result.foam.block_distribution.nz].filter(count => count != null).join(' × ')],
                          ['Y expansion ratio', describe(result.foam.block_distribution.expansion_y)],
                          ...(result.foam.block_distribution.nz == null ? [] : [['Z expansion ratio',
                            describe(result.foam.block_distribution.expansion_z ?? 1)] as [string, string]]),
                        ]} />}
                        {result.foam.closure && (
                          <p>{foamClosureLabels[result.foam.closure]}</p>
                        )}
                        {result.foam.closure === 'spalart_allmaras' && <small>
                          OpenFOAM evaluates the viscosity damping factor from the preceding turbulence iterate.
                        </small>}
                        {Object.entries(result.foam.turbulence || {}).map(([key, limits]) => (
                          <p key={key}>
                            {
                              (
                                {
                                  k_m2_s2: 'Kinetic energy (m²/s²)',
                                  nut_m2_s: 'Turbulent viscosity (m²/s)',
                                  nu_tilda_m2_s: 'Modified turbulent kinematic viscosity (m²/s)',
                                  epsilon_m2_s3: 'Dissipation (m²/s³)',
                                  omega_per_s: 'Specific dissipation (1/s)',
                                } as Record<string, string>
                              )[key]
                            }{' '}
                            · {limits.map((v) => v.toPrecision(5)).join(' to ')}
                          </p>
                        ))}
                        <ResolvedInlets entries={result.foam.resolved_turbulence} format={format} />
                        {!!result.foam.rough_walls?.length && <details>
                          <summary>Wall roughness</summary>
                          {result.foam.rough_walls.map(wall => (
                            <div key={wall.boundary}>
                              <h4>{wall.label || 'Wall'} · Boundary {wall.boundary}</h4>
                              <PropertyFacts rows={[
                                ['Sand-grain height', format(wall.height_m * 1e6) + ' µm'],
                                ['Roughness constant', format(wall.constant)],
                              ]} />
                            </div>
                          ))}
                        </details>}

                        {series && <p>Native cell statistics for the final saved time.</p>}
                        <p>Maximum cell speed {result.foam.max_speed_m_s.toPrecision(7)} m/s</p>
                        <p>
                          Cell pressure {result.foam.pressure_Pa.map((v) => v.toPrecision(6)).join(' to ')}{' '}
                          Pa
                        </p>
                        <p>
                          Surface plots and node probes use reconstructed values. Use Cell calculations to map the original cell data.
                        </p>
                        {raw?.source && (
                          <CellEvaluation key={`cells-${raw.source.run}`} client={client} source={raw.source}
                            activeFrame={inResults && series && frameTime !== undefined ? { index: frame, time: frameTime,
                              retained: frame === series.length - 1 || !!result.foam.cell_frames?.some(sample => sample.frame === frame),
                              archiveBudget: result.foam.cell_history_issue === 'archive-budget' } : undefined}
                            qualityOnly={area === 'Mesh'} onAnalyze={onAnalyze}
                            meshComparison={job.intent.topology && job.intent.component ? {
                              current: { run: job.run, revision: job.revision, artifact: raw.source.artifact,
                                topology: job.intent.topology, component: job.intent.component },
                              reference: nativeMeshReference, pin: pinNativeMesh,
                            } : undefined} />
                        )}
                        {!!foamBalance?.boundaries.length && (
                          <FlowBalance key={`balance-${job.run}`}
                            report={{ ...foamBalance, density_kg_m3: result.foam.rho }} transient={!!series}
                            time={result.foam_balance ? frameTime : undefined}
                            run={job.run} revision={job.revision} artifact={result.source!.artifact}
                            onAnalyze={result.foam.flow_history_hash ? onAnalyze : undefined} />
                        )}
                        {foamBalance?.interfaces && result.source && (
                          <DomainFlow report={foamBalance.interfaces} unit={foamBalance.unit} run={job.run}
                            revision={job.revision} artifact={result.source.artifact}
                            time={result.foam_balance ? frameTime : finalFrameTime}
                            onHistory={result.foam.flow_history_hash && series ? onAnalyze : undefined} />
                        )}
                        {inResults && result.foam.wall && result.source && (
                          <WallDiagnostics key={job.run} report={result.foam.wall} source={result.source} transient={!!series}
                            frame={series ? frame : undefined}
                            onAnalyze={onAnalyze}
                            onRefine={!locked && !running && !planar && info.ready && !building && !!info.inventory &&
                              info.solver?.solver === 'openfoam' && job.intent.topology === info.inventory &&
                              job.intent.component === info.component ? boundary => {
                                if (info.targets.boundary.includes(boundary)) sizeNativeWall(boundary)
                              } : undefined} />
                        )}
                      </PropertySection>
                    )}
                    {(result.optical || result.dose) && (
                      <PropertySection title="Reports" id={resultAnchor + '-reports'}>
                        {inResults && <button type="button" onClick={focusReport}>
                          {result.dose ? 'View particle exposure' : 'View optical report'}
                        </button>}
                        {!inResults && result.optical && result.artifact &&
                          <OpticalReport report={result.optical} source={{ client, run: job.run, artifact: result.artifact }} />}
                        {!inResults && result.dose && <ParticleDoseReport key={run} client={client} artifact={result.artifact!} report={result.dose} run={run} open={select} />}
                      </PropertySection>
                    )}
                    {(result.thermal_laws ?? result.conductivity?.map((law) => ({ ...law, property: 'k' as const })))?.map((law) => (
                      <p key={law.material + '/' + law.property}>
                        {law.material} · {{ k: 'thermal conductivity', sigma: 'electrical conductivity',
                          Cp: 'heat capacity', mu: 'dynamic viscosity', E: 'Young’s modulus' }[law.property]} evaluated over{' '}
                        {law.interval_K.map(format).join('–')} K in the saved solution.
                        Table range {law.valid_interval_K.map(format).join('–')} K.
                        {'value_interval_Pa' in law && law.value_interval_Pa &&
                          ' Evaluated modulus ' + law.value_interval_Pa.map(value => format(value/1e9)).join('–') + ' GPa.'}
                      </p>
                    ))}
                    <SubmittedSchedules title="Submitted heat schedules" kind="heat" schedules={result.heat_schedules}
                      artifact={result.source?.artifact} format={format} />
                    <SubmittedSchedules title="Submitted electrical schedules" kind="electrical" schedules={result.electrical_schedules}
                      artifact={result.source?.artifact} format={format} />
                    {result.initial_temperature && (
                      <p title={'Field SHA-256 ' + result.initial_temperature.field_hash}>
                        Initial temperature from stationary solution r{result.initial_temperature.revision} ·{' '}
                        {result.initial_temperature.run.slice(0, 8)}
                        {result.initial_temperature.mapped_nodes !== undefined &&
                          <span title={'Interpolated field SHA-256 ' + result.initial_temperature.mapped_field_hash}>
                            {' · Interpolated at ' + result.initial_temperature.mapped_nodes.toLocaleString() + ' nodes'}
                          </span>}
                      </p>
                    )}
                    <SubmittedSchedules title="Submitted species schedules" kind="species" schedules={result.species_schedules}
                      artifact={result.source?.artifact} format={format} />
                    {result.species_conversion && result.source && <SpeciesConversion report={result.species_conversion}
                      source={result.source} anchor={resultAnchor + '-conversion'} frame={frame} show={showSample} />}
                    <SubmittedSchedules title="Submitted scalar PDE schedules" kind="pde" schedules={result.pde_schedules}
                      artifact={result.source?.artifact} format={format} />
                    {result.pde_diffusion && result.source && <PdeDiffusion report={result.pde_diffusion}
                      source={result.source} anchor={resultAnchor + '-pde-diffusion'} key={result.source.run}
                      plot={inResults && series && series.length > 1 && series.every(output => output.pde_diffusion)
                        ? (domain, boundary) => onAnalyze({
                          title: boundary === undefined ? `Net diffusion from domain ${domain}`
                            : `Diffusive flux · Domain ${domain} · Boundary ${boundary}`,
                          evaluateOnOpen: true,
                          spec: { kind: 'pde-diffusion', domain, boundary, source: {
                            run: result.source!.run, revision: result.source!.revision, artifact: result.source!.artifact,
                          } },
                        }) : undefined} />}
                    {result.acoustic_initial_state && <PropertySection title="Submitted acoustic initial state">
                      <PropertyFacts rows={[
                        ['Pressure', result.acoustic_initial_state.pressure],
                        ['Pressure rate', result.acoustic_initial_state.pressure_rate],
                      ]} />
                    </PropertySection>}
                    {!!result.transient_acoustic_impedance?.length && <PropertySection title="Submitted resistive terminations">
                      {result.transient_acoustic_impedance.map(row => <PropertyFacts key={row.node + '-' + row.boundaries.join('-')} rows={[
                        [row.boundaries.length === 1 ? 'Boundary' : 'Boundaries', row.boundaries.join(', ')],
                        ['Specific resistance', describe(row.resistance_Pa_s_m) + ' Pa·s/m'],
                        ['Fluid impedance ρc', describe(row.fluid_impedance_Pa_s_m) + ' Pa·s/m'],
                        ['Normal-incidence reflection', describe(row.normal_reflection)],
                      ]} />)}
                    </PropertySection>}
                    {!!result.acoustic_diffusivity?.length && <PropertySection title="Viscous acoustic attenuation">
                      <PropertyFacts rows={result.acoustic_diffusivity.map(({ domain, diffusivity_m2_s }) =>
                        ['Domain ' + domain + ' diffusivity', describe(diffusivity_m2_s) + ' m²/s'])} />
                    </PropertySection>}
                    <SubmittedSchedules title={result.source?.quantity.field === 'transient_acoustic_pressure'
                      ? 'Submitted acoustic excitation' : result.load_schedules?.some(schedule => schedule.unit === 'm')
                        ? 'Submitted motion and load schedules' : 'Submitted load schedules'} kind="load" schedules={result.load_schedules}
                      artifact={result.source?.artifact} format={format} />
                    {!inResults && frames}
                    {series?.[frame].electrode_motion?.map((m) => (
                      <p key={m.label}>
                        {m.label} · current per depth {m.current_A_per_m.toPrecision(7)} A/m · maximum
                        motion {(m.maximum_motion_m * 1e6).toPrecision(7)} µm
                        {m.profile && (
                          <span>
                            <br />
                            Detrended profile · Ra {(m.profile.Ra * 1e6).toPrecision(5)} µm · Rq{' '}
                            {(m.profile.Rq * 1e6).toPrecision(5)} µm · peak to valley{' '}
                            {(m.profile.Rz * 1e6).toPrecision(5)} µm
                            <br />
                            Current density · {m.profile.i_min.toPrecision(5)} to{' '}
                            {m.profile.i_max.toPrecision(5)} A/m²
                            {m.profile.peak_to_mean !== undefined && (
                              <> · peak / mean {m.profile.peak_to_mean.toPrecision(5)}</>
                            )}
                          </span>
                        )}
                        {m.solved_V !== undefined && (
                          <>
                            {' '}
                            · average {m.average_A_m2?.toPrecision(7)} A/m² · target {m.target_A_m2} A/m² ·
                            solved potential {m.solved_V.toPrecision(7)} V
                          </>
                        )}
                      </p>
                    ))}
                    {result.statistics && (
                      <>
                        {!result.values && (
                          <p>
                            {result.convergence === 'unknown' ? 'Convergence not established' : result.convergence} · verification {result.verification} · physical validation{' '}
                            {result.physical_validation}
                          </p>
                        )}
                        {result.electrodes?.map((electrode) => {
                          // Older planar archives used current_A for a per-depth reaction sum.
                          // Use the sealed field dimension even when a different model is open.
                          const perDepth = electrode.current_A_per_m !== undefined ||
                            (!result.electrode_geometry && result.fields?.some(field => field.name === 'phil' && field.dimension === 2))
                          const unit = perDepth ? 'A/m' : 'A'
                          const target = electrode.target_A_per_m ?? electrode.target_A
                          return <p key={electrode.tag}>
                            <strong>{electrode.label}</strong>
                            {result.electrode_geometry === '2Daxi' && ' · full revolution'}
                            <br />current into electrolyte{' '}
                            <span className="measured-value">{(electrode.current_A_per_m ?? electrode.current_A!).toExponential(6)} {unit}</span>
                            {electrode.kinetic_A_m2 && (
                              <>
                                {' '}
                                · local current density{' '}
                                {electrode.kinetic_A_m2.map((v) => v.toPrecision(6)).join(' … ')} A/m²
                              </>
                            )}
                            {electrode.reactions && (
                              <>
                                <br />
                                Main reaction ·{' '}
                                {electrode.main_A_m2?.map((v) => v.toPrecision(6)).join(' … ')} A/m²
                                {electrode.reactions.map((r) => (
                                  <span key={r.tag}>
                                    <br />
                                    {r.label} · {r.current_A_m2.map((v) => v.toPrecision(6)).join(' … ')}{' '}
                                    A/m²
                                  </span>
                                ))}
                                <br />
                                Current efficiency ·{' '}
                                {electrode.efficiency?.map((v) => (100 * v).toPrecision(6)).join(' … ')} %
                                <br />
                                Dissolution rate ·{' '}
                                {electrode.dissolution_m_s?.map((v) => v.toExponential(5)).join(' … ')} m/s
                              </>
                            )}
                            {electrode.dphi_film_V && electrode.eta_eff_V && (
                              <>
                                {' '}
                                · film drop {electrode.dphi_film_V
                                  .map((v) => v.toPrecision(6))
                                  .join(' … ')}{' '}
                                V · effective overpotential{' '}
                                {electrode.eta_eff_V.map((v) => v.toPrecision(6)).join(' … ')} V
                              </>
                            )}
                            {electrode.solved_V !== undefined && electrode.target_A_m2 !== undefined && (
                              <>
                                {' '}
                                · average {electrode.average_A_m2?.toPrecision(7)} A/m² · target{' '}
                                {electrode.target_A_m2} A/m² · solved potential{' '}
                                {electrode.solved_V.toPrecision(7)} V
                              </>
                            )}
                            {electrode.solved_V !== undefined && target !== undefined && (
                              <>
                                {' '}
                                · target <span className="measured-value">{target.toExponential(6)} {unit}</span> · solved potential{' '}
                                <span className="measured-value">{electrode.solved_V.toPrecision(7)} V</span>
                              </>
                            )}
                          </p>
                        })}
                        {result.circuit && (
                          <section aria-label="Series circuit results">
                            <h4>Series loop · 1 m depth</h4>
                            {series?.[0].circuit && <CircuitResponse key={run} frames={series} frame={frame} show={showSample} saved={circuitView} save={saveCircuit} />}
                            <p>
                              Loop current ·{' '}
                              {complexValue(result.circuit[0].current_A, result.circuit[0].imag_current_A)}{' '}
                              A
                            </p>
                            {result.circuit.map((row) => (
                              <p key={row.tag}>
                                {row.label} · {complexValue(row.voltage_V, row.imag_voltage_V)} V
                                {row.loss_W !== undefined && (
                                  <> · winding loss {row.loss_W.toPrecision(7)} W</>
                                )}
                              </p>
                            ))}
                          </section>
                        )}
                        {result.electrochemical_heat && <PropertySection title="Electrochemical heat">
                          <PropertyFacts rows={[
                            ['Solid electrode Joule heat', describe(result.electrochemical_heat.electrode) + ' ' + result.electrochemical_heat.unit],
                            ['Electrolyte Joule heat', describe(result.electrochemical_heat.electrolyte) + ' ' + result.electrochemical_heat.unit],
                            ['Interface activation heat', describe(result.electrochemical_heat.activation) + ' ' + result.electrochemical_heat.unit],
                            ['Total generated', describe(result.electrochemical_heat.generated) + ' ' + result.electrochemical_heat.unit],
                          ]} />
                        </PropertySection>}
                        {!!result.radiation_enclosure?.length && (
                          <PropertySection title="Radiation enclosure">
                            <p>Closed diffuse-gray exchange. Surface means are weighted by area on the solved mesh.</p>
                            <div className="scientificTable portTable" role="region" aria-label="Enclosure surfaces" tabIndex={0}>
                              <table>
                                <thead><tr>
                                  <th scope="col">Surface</th>
                                  <th scope="col" aria-label="Emissivity"><abbr title="Emissivity">ε</abbr></th>
                                  <th scope="col">Area (m²)</th>
                                  <th scope="col" aria-label="Mean temperature (K)">Mean (K)</th>
                                </tr></thead>
                                <tbody>{result.radiation_enclosure.map(zone => <tr key={zone.boundaries.join('/')}>
                                  <th scope="row">{zone.label} · {zone.boundaries.join(', ')}</th>
                                  <td>{describe(zone.emissivity)}</td><td>{describe(zone.area_m2)}</td>
                                  <td>{describe(zone.mean_temperature_K)}</td>
                                </tr>)}</tbody>
                              </table>
                            </div>
                          </PropertySection>
                        )}
                        {result.thermal_reaction && (
                          <PropertySection title="Prescribed-temperature heat reaction">
                            <PropertyFacts rows={[
                              ['Outward heat', 'outward_W_per_m' in result.thermal_reaction
                                ? result.thermal_reaction.outward_W_per_m.toPrecision(6) + ' W/m'
                                : result.thermal_reaction.outward_W.toPrecision(6) + ' W'],
                              ['Boundaries', result.thermal_reaction.boundaries.join(', ')],
                            ]} />
                            <small>Sum of Elmer nodal reactions on the specified boundaries, with shared nodes counted once.</small>
                            {inResults && result.source?.quantity.study === 'time' && !!series && series.length > 1 && (
                              <button type="button" onClick={() => onAnalyze({
                                title: 'Prescribed-temperature heat reaction', evaluateOnOpen: true,
                                spec: {kind: 'thermal-reaction', quantity: 'power', source: {
                                  run: job.run, revision: job.revision, artifact: result.source!.artifact,
                                }},
                              })}>Plot heat reaction history…</button>
                            )}
                          </PropertySection>
                        )}
                        {!!result.thermal_contacts?.length && (
                          <ThermalContacts key={job.run} contacts={result.thermal_contacts} run={job.run}
                            revision={job.revision} source={result.source!} format={format} />
                        )}
                        {series?.[frame].acoustic_power && result.source && (
                          <AcousticPowerBalance key={job.run} report={series[frame].acoustic_power} source={series[frame].source}
                            openSpectrum={inResults && series.length > 1 && series.every(output => output.acoustic_power)
                              ? onAnalyze : undefined}
                            sourceSpectrum={series.every(output => !!output.acoustic_power?.sources?.length)} />
                        )}
                        {!!result.boundary_impedance?.length && (
                          <PropertySection title="Boundary impedance">
                            {result.boundary_impedance.map(boundary => <section key={boundary.tag}>
                              <h4>{boundary.label}</h4>
                              <PropertyFacts rows={[
                                ['Resistance', format(boundary.resistance_Pa_s_m) + ' Pa·s/m'],
                                ['Reactance', format(boundary.reactance_Pa_s_m) + ' Pa·s/m'],
                                [planar ? 'Edges' : 'Faces', boundary.boundaries.join(', ')],
                              ]} />
                              {boundary.citation && <small>{boundary.citation}</small>}
                            </section>)}
                          </PropertySection>
                        )}
                        {result.energy_J !== undefined && (
                          <p>Magnetic energy · full revolution · {result.energy_J.toExponential(6)} J</p>
                        )}
                        {result.energy_J_per_m !== undefined && (
                          <p>
                            Magnetic energy per unit depth · {result.energy_J_per_m.toExponential(6)} J/m
                          </p>
                        )}
                        {result.capacitance_F_per_m !== undefined && (
                          <p>Capacitance per depth · {result.capacitance_F_per_m.toExponential(6)} F/m</p>
                        )}
                        {result.capacitance_F_per_rad !== undefined && (
                          <p>
                            Full revolution · 2π × {result.capacitance_F_per_rad.toExponential(6)} F/rad
                          </p>
                        )}
                        {result.capacitance_F !== undefined && (
                          <p>Terminal capacitance · {result.capacitance_F.toExponential(6)} F</p>
                        )}
                        <PropertySection title="Fields & probes" id={resultAnchor + '-fields'}>
                          {displayedRun === run && displayedSource?.temporal && frameTime !== undefined &&
                            <small>Field catalogue values at the saved time of {describe(frameTime)} s.</small>}
                          <DatasetView
                            workbench={inResults}
                            onAnalyze={onAnalyze}
                            particleControls={inResults ? particleControls : undefined}
                            nativeFields={inResults ? nativeFlowFields(raw, frame) : undefined}
                            shortcuts={inResults ? shortcuts : undefined}
                            historyAxis={(series?.length ?? 0) > 1 ?
                              result.source?.quantity.study === 'time' ? 'time' :
                                result.source?.quantity.study === 'freq' ? 'frequency' : undefined : undefined}
                            timeFrames={result.source?.quantity.study === 'time' ? series?.length : undefined}
                            particleStart={series?.[0]?.source?.quantity.study === 'time'
                              ? series[0].source.quantity.time_s : undefined}
                            key={run}
                            plotted={plotted}
                            plot={(source, location) => {
                              show({
                                project: client.project,
                                revision: job.revision,
                                run,
                                artifact: source.artifact,
                                source,
                              }, location)
                              if (inResults) focusReport()
                            }}
                            data={result}
                            run={run}
                            client={client}
                            artifact={result.source!.artifact}
                            revision={job.revision}
                            particlePath={particlePath}
                            previewPath={(path) => previewPath(path, {
                              project: client.project,
                              revision: job.revision,
                              run,
                              artifact: result.source!.artifact,
                              source: result.source!,
                            })}
                          />
                        </PropertySection>
                      </>
                    )}
                    {result.values && (
                      <PropertySection title="Derived values" id={result.foam ? undefined : resultAnchor + '-values'}>
                        <b>{result.convergence === 'unknown' ? 'Convergence not established' : result.convergence}</b>
                        <p>
                          Verification {result.verification} · physical validation{' '}
                          {result.physical_validation}
                        </p>
                        <h4>Derived values · temperature</h4>
                        {result.volume_method && <p>{result.volume_method}</p>}
                        {Object.entries(result.values).map(([k, v]) => (
                          <div key={k} className="inputRow" title={String(v)}>
                            {k.replace('_', ' ')} <b>{format(v)} K</b>
                          </div>
                        ))}
                        {!series && prior?.result?.values && (
                          <p>
                            Δ volume mean from r{prior.revision} ·{' '}
                            {format(result.values.volume_mean - prior.result.values.volume_mean)} K
                          </p>
                        )}
                        {!series && <button onClick={() => compare(job)}>Pin for comparison</button>}
                        <button
                          onClick={() =>
                            download(
                              new Blob(
                                [
                                  [
                                    ...(series
                                      ? [
                                          'revision,run,frame,time_s,quantity,kelvin',
                                          ...series.flatMap((entry, i) =>
                                            Object.entries(entry.values).map(([key, value]) =>
                                              [
                                                job.revision,
                                                run,
                                                i,
                                                entry.source.quantity.study === 'time'
                                                  ? entry.source.quantity.time_s
                                                  : '',
                                                key,
                                                value,
                                              ].join(','),
                                            ),
                                          ),
                                        ]
                                      : [
                                          'revision,quantity,kelvin',
                                          ...Object.entries(result.values!).map(([key, v]) =>
                                            [job.revision, key, v].join(','),
                                          ),
                                        ]),
                                  ].join('\n'),
                                ],
                                { type: 'text/csv' },
                              ),
                              run + '-temperature.csv',
                            )
                          }
                        >
                          Export table CSV
                        </button>
                        <h4>
                          {axial
                            ? 'Meridional field'
                            : planar
                              ? 'Planar field'
                              : '3D field and 2D solution cuts'}
                        </h4>
                      </PropertySection>
                    )}
                    {!inResults && !result.optical && !result.dose &&
                      (result.source || (area === 'Mesh' && run !== info.mesh)) && (
                      <button className="primary" onClick={() => layer()}>
                        {result.source
                          ? result.source.quantity.field === 'liquid_fraction'
                            ? 'View liquid volume fraction'
                            : result.source.quantity.field === 'flux_density'
                            ? 'View magnetic flux density'
                            : result.source.quantity.field === 'deflection'
                              ? 'View plate deflection'
                              : result.source.quantity.field === 'phil'
                                ? 'View electrolyte potential'
                                : result.source.quantity.field === 'u'
                                  ? 'View dependent variable u'
                                  : result.source.quantity.field === 'concentration'
                                    ? 'View concentration'
                                    : result.source.quantity.field === 'T'
                                      ? 'View temperature'
                                      : result.source.quantity.field === 'transient_acoustic_pressure'
                                        ? 'View instantaneous acoustic pressure'
                                        : result.source.quantity.field === 'pressure'
                                        ? 'View pressure'
                                        : result.source.quantity.field === 'potential'
                                          ? 'View electric potential'
                                          : result.source.quantity.field === 'terminal_potential'
                                            ? 'View unit terminal potential'
                                            : result.source.quantity.study === 'eigen'
                                              ? 'View mode shape'
                                              : result.source.quantity.study === 'freq'
                                                ? result.source.quantity.field === 'pressure_amplitude'
                                                  ? 'View acoustic pressure amplitude'
                                                  : result.source.quantity.field === 'az_amplitude'
                                                    ? 'View magnetic potential amplitude'
                                                    : 'View displacement amplitude'
                                                : 'View displacement magnitude'
                          : 'Show mesh'}
                      </button>
                    )}
                    {area === 'Mesh' && !!result.worst?.length && (
                      <details>
                        <summary>Lowest minSICN · {format(result.worst[0].quality)}</summary>
                        {result.worst.map((cell, i) => {
                          const localSize =
                            reviewed && job.revision === base && info.domains.includes(cell.region)
                              ? info.assignments.find((spec) => spec.kind === 'local.size')
                              : undefined
                          const opener = `size-${cell.region}-${cell.cell}`
                          return (
                            <div className="row wrap" key={i}>
                              <button onClick={() => layer(i)}>
                                D{cell.region} · cell {cell.cell} · {format(cell.quality)}
                              </button>
                              {localSize && (
                                <button
                                  disabled={locked || !!running}
                                  aria-label={'Size domain ' + cell.region + ' for cell ' + cell.cell}
                                  data-editor-opener={opener}
                                  onClick={() => sizeDomain(cell.region, opener)}
                                >
                                  Local size…
                                </button>
                              )}
                            </div>
                          )
                        })}
                      </details>
                    )}
                    {result.deck && (
                      <details>
                        <summary>Native solver input</summary>
                        <pre>{result.deck}</pre>
                      </details>
                    )}
                    <PropertySection title="Export dataset" id={resultAnchor + '-export'}>
                      <button
                        onClick={() =>
                          client
                            .original(run, result.source?.artifact || result.artifact!)
                            .then((blob) =>
                              download(
                                blob,
                                run +
                                  (result.source || result.optical ? '.esm' : '-' + result.artifact + '.npz'),
                              ),
                            )
                            .catch(issue)
                        }
                      >
                        {result.dose ? 'Export spectral exposure · NPZ' : result.source || result.optical ? 'Download native model' : 'Export mesh · NPZ'}
                      </button>
                      <details>
                        <summary>Advanced details · scientific provenance</summary>
                        <pre>{JSON.stringify(job, null, 2)}</pre>
                      </details>
                    </PropertySection>
                  </>
                )}
              </>
            )}
            <details>
              <summary>Advanced details · backend evidence</summary>
              <pre>{JSON.stringify(info.capabilities, null, 2)}</pre>
            </details>
          </>
        )}
      </div>
    </PropertyEditor>
  )
}

// Uniform samples alone can omit narrow features of a piecewise linear table.
function includeKnots(plot: Plot, knots?: Plot): Plot {
  if (!knots) return plot
  const points = new Map(plot.x.map((x, i) => [x, plot.y[i]]))
  knots.x.forEach((x, i) => {
    if (x >= plot.x[0] && x <= plot.x.at(-1)!) points.set(x, knots.y[i])
  })
  const x = [...points.keys()].sort((a, b) => a - b)
  return { ...plot, x, y: x.map(value => points.get(value)!) }
}

function SubmittedSchedules({ title, kind, schedules, artifact, format }: {
  title: string; kind: 'heat' | 'electrical' | 'species' | 'load' | 'pde'; schedules?: SubmittedSchedule[]; artifact?: string; format: Props['format']
}) {
  if (!schedules?.length) return null
  return <PropertySection title={title}>
    {schedules.map(law => {
      const motion = law.unit === 'm'
      const [xUnit, timeScale] = motion ? chartScale('s', law.samples.at(-1)![0]) : ['s', 1] as const
      const [yUnit, valueScale] = motion ? chartScale('m', Math.max(...law.samples.map(row => Math.abs(row[1])))) :
        [law.unit, 1] as const
      return <details key={law.checksum}>
        <summary>{law.species && law.species + ' · '}{law.label} · {law.field}</summary>
        <p>{law.level === 'domain' ? 'Domains' : 'Boundaries'} {law.entities.join(', ')} · {law.table ? law.table + '(t)' : 'Constant'}</p>
        {law.spatial_multiplier !== undefined && <p>Spatial multiplier <code>{law.spatial_multiplier}</code></p>}
        <Graph name={law.field} argument="Time" knots format={format}
          plot={{ x: law.samples.map(row => row[0]*timeScale), y: law.samples.map(row => row[1]*valueScale),
            x_unit: xUnit, y_unit: yUnit }} />
        <button type="button" onClick={() => download(new Blob([
          [(law.species ? 'species,' : '') + 'time_s,value,unit,schedule_sha256,artifact_sha256' +
              (law.spatial_multiplier === undefined ? '' : ',spatial_multiplier'),
            ...law.samples.map(([time, value]) =>
              [...(law.species ? [law.species] : []), time, value, law.unit, law.checksum, artifact,
                ...(law.spatial_multiplier === undefined ? [] : [csvCell(law.spatial_multiplier)])].join(',')),
          ].join('\n'),
        ], {type: 'text/csv'}), [kind, 'schedule', law.species, law.table].filter(Boolean).join('-') + '.csv')}>Export table CSV</button>
      </details>
    })}
  </PropertySection>
}

function Graph({ plot, name, argument, knots, format, selection }: {
  plot: Plot; name: string; argument: string; knots?: boolean; format: Props['format']
  selection?: { index: number; select: (index: number) => void }
}) {
  const [cursor, setCursor] = useState(0)
  const active = selection?.index ?? cursor
  const select = selection?.select ?? setCursor
  const samples = plot.x.map((coordinate, i) => ({ coordinate, value: plot.y[i] }))
  const title = name + (knots ? ' · table' : ' · sampled')
  return (
    <div className="definition-plot">
      <XYChart label={title} argument={argument} argumentUnit={plot.x_unit} unit={plot.y_unit}
        series={[{ label: title, samples }]} active={active} select={select} logarithmic={false} markSamples />
      <output>{argument} = {format(plot.x[active])} {plot.x_unit} · {name} = {format(plot.y[active])} {plot.y_unit}</output>
      <details>
        <summary>{knots ? 'Table points' : 'Samples'} ({samples.length})</summary>
        <table>
          <thead><tr><th>{argument} ({plot.x_unit})</th><th>{name} ({plot.y_unit})</th></tr></thead>
          <tbody>{samples.map(({ coordinate }, i) => <tr key={i} aria-current={active === i}>
            <td><button type="button" onClick={() => select(i)}>{format(coordinate)}</button></td>
            <td>{format(plot.y[i])}</td>
          </tr>)}</tbody>
        </table>
      </details>
    </div>
  )
}

import { PlotControls } from './PlotControls'
import type { Manifest } from './scene'

function ResolvedInlets({ entries, format }: { entries?: ResolvedInlet[]; format: Props['format'] }) {
  if (!entries?.length) return null
  const range = ([low, high]: [number, number]) => low === high ? format(low) : format(low) + ' – ' + format(high)
  return (
    <details>
      <summary>Resolved inlet turbulence</summary>
      {entries.map((entry) => (
        <section key={entry.boundary} aria-label={entry.label || 'Inlet'}>
          <h5>{entry.label || 'Inlet'} · boundary {entry.boundary}</h5>
          <PropertyFacts rows={[
            ['Specification', entry.basis],
            ['Hydraulic diameter', entry.hydraulic_diameter_m == null || entry.length_m == null
              ? '' : format(entry.hydraulic_diameter_m) + ' m'],
            ['Opening', entry.opening_patches ? `${entry.opening_patches} connected inlet patches` : ''],
            ['Length', entry.length_m == null ? '' : format(entry.length_m) + ' m'],
            ['Intensity', entry.intensity == null ? '' : format(100 * entry.intensity) + '%'],
            ['Speed', entry.speed_m_s ? range(entry.speed_m_s) + ' m/s' : ''],
            ['Viscosity ratio', entry.viscosity_ratio == null ? '' : format(entry.viscosity_ratio)],
            ['Modified viscosity ratio (ν̃/ν)', entry.modified_viscosity_ratio == null ? '' : format(entry.modified_viscosity_ratio)],
            ['Molecular ν', entry.molecular_nu_m2_s == null ? '' : format(entry.molecular_nu_m2_s) + ' m²/s'],
            ['k (m²/s²)', entry.values.k ? range(entry.values.k) : ''],
            ['ε (m²/s³)', entry.values.epsilon ? range(entry.values.epsilon) : ''],
            ['ω (1/s)', entry.values.omega ? range(entry.values.omega) : ''],
            ['ν̃ (m²/s)', entry.values.nuTilda ? range(entry.values.nuTilda) : ''],
            ['Initial νₜ (m²/s)', range(entry.values.nut)],
          ]} />
          {entry.intensity != null && <small>k = 1.5(UI)² with a numerical floor of 10⁻¹² m²/s².{' '}
            {entry.viscosity_ratio == null ? 'ε = Cμ¾ k³ᐟ²/L.' : 'νₜ = (νₜ/ν)ν and ω = k/νₜ.'}</small>}
          {entry.values.nuTilda
            ? <p className="muted">νₜ = ν̃ χ³/(χ³ + 7.1³), where χ = ν̃/ν.</p>
            : <p className="muted">ε = Cμ k ω, Cμ = 0.09.
                {entry.viscosity_ratio == null && ' Initial νₜ = k/ω.'}</p>}
        </section>
      ))}
    </details>
  )
}

const volumeRates = new Map([['m³/s', 1], ['L/s', 1000], ['L/min', 60000], ['mL/min', 60e6], ['m³/h', 3600]])

function PlasticStateSummary({ report, source }: { report: PlasticState; source: FieldSource }) {
  if (source.quantity.study !== 'time') return null
  const { time_s, frame } = source.quantity
  function exportState() {
    const header = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'umat_state_sha256',
      'frame', 'time_s', 'elements', 'minimum_equivalent_plastic_strain', 'maximum_equivalent_plastic_strain']
    const row = [source.run, source.revision, source.artifact, source.mesh_hash, report.checksum,
      frame, time_s, report.cells, report.minimum, report.maximum]
    const csv = [header, row].map(values => values.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-plastic-strain-' + (frame+1) + '.csv')
  }
  return <PropertySection title="Native plastic strain">
    <PropertyFacts rows={[
      ['Elements', describe(report.cells)],
      ['Minimum equivalent plastic strain', describe(report.minimum)],
      ['Maximum equivalent plastic strain', describe(report.maximum)],
    ]} />
    <small>Elmer archived one equivalent plastic strain value per element at this time.</small>
    <div className="engineering-actions"><button type="button" onClick={exportState}>Export element summary (CSV)</button></div>
  </PropertySection>
}

type BeamTerminals = {
  clamp: number
  tip: number
  length_m: number
  force_N: number[]
  moment_N_m: number[]
  applied_force_N: number[]
  applied_moment_N_m: number[]
  line_load_N_m?: number[]
  line_force_N?: number[]
  line_moment_N_m?: number[]
  line_loads?: { domain: number; tag: string; label: string; start_m: number; end_m: number; load_N_m: number[] }[]
  force_residual_N: number[]
  moment_residual_N_m: number[]
  tip_displacement_m: number[]
  tip_rotation_rad: number[]
  reaction_sha256: string
  sections?: { domain: number; section: string; label: string; start_m: number; end_m: number;
    area_m2: number; moment2_m4: number; moment3_m4: number; torsion_m4: number; shear_factor: number }[]
}

type ShellResultants = Record<'shell_membrane_force' | 'shell_bending_moment' | 'shell_top' | 'shell_bottom', number[]>

type ShellSection = {
  domain: number; thickness_m: number; area_m2?: number
  resultants?: ShellResultants
  imag_resultants?: ShellResultants
}

const shellRegionQuantities = [
  ['shell_membrane_force', 'Membrane force', 'N/m', 'membrane_N_m'],
  ['shell_bending_moment', 'Bending moment', 'N', 'bending_N'],
  ['shell_top', 'Top-face stress', 'Pa', 'top_Pa'],
  ['shell_bottom', 'Bottom-face stress', 'Pa', 'bottom_Pa'],
] as const

function ShellSections({ sections, source, fields, series }: {
  sections: ShellSection[]; source: FieldSource; fields?: Dataset['fields']
  series?: { shell_sections?: ShellSection[]; source: FieldSource; fields?: Dataset['fields'] }[]
}) {
  const regional = sections.some(section => section.resultants)
  const phasor = sections.some(section => section.imag_resultants)
  const [part, setPart] = useState<'resultants' | 'imag_resultants'>('resultants')
  const timed = source.quantity.study === 'time'
  const frequency = source.quantity.study === 'freq'
  const history = series && series.length > 1 && series.every(frame => frame.shell_sections?.every(row => row.resultants))
    ? series : undefined
  const parts = phasor ? ['resultants', 'imag_resultants'] as const : ['resultants'] as const
  function exportSections(allFrames = false) {
    const labels = parts.flatMap(part => {
      const suffix = phasor ? (part === 'resultants' ? '_re' : '_im') : ''
      return shellRegionQuantities.flatMap(([, , , name]) => ['xx', 'yy', 'xy'].map(axis => name + '_' + axis + suffix))
    })
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'domain', 'thickness_m',
      ...(regional ? ['area_m2', ...labels, 'frame', 'displacement_sha256', 'director_sha256'] : []),
      ...(timed ? ['time_s'] : []), ...(frequency ? ['frequency_Hz'] : [])]
    const originals = allFrames && history ? history : [{ shell_sections: sections, source, fields }]
    const rows = originals.flatMap(({ shell_sections, source, fields }) => {
      const displacement = fields?.find(field => field.name === (frequency ? 'shell_displacement_phasor' : 'shell_displacement'))
      const director = fields?.find(field => field.name === (frequency ? 'shell_director_phasor' : 'shell_director_change'))
      return (shell_sections ?? []).map(row => [source.run, source.revision, source.artifact, source.mesh_hash,
        row.domain, row.thickness_m, ...(regional ? [row.area_m2, ...parts.flatMap(part =>
          shellRegionQuantities.flatMap<string | number>(([key]) => row[part]?.[key] ?? ['', '', ''])),
          displacement?.frame ?? '', displacement?.hash ?? '', director?.hash ?? ''] : []),
        ...(source.quantity.study === 'time' ? [source.quantity.time_s] : []),
        ...(source.quantity.study === 'freq' ? [source.quantity.frequency_Hz] : [])])
    })
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    const suffix = allFrames ? '-shell-section-history.csv' : '-shell-sections.csv'
    download(new Blob([csv], { type: 'text/csv' }), source.run + suffix)
  }
  return <PropertySection title="Shell sections">
    <PropertyFacts rows={sections.map(row => ['Domain ' + row.domain, describe(row.thickness_m*1000) + ' mm'])} />
    {regional && <details>
      <summary>Area-weighted resultants and face stresses</summary>
      {phasor && <label>Phasor component
        <select value={part} onChange={event => setPart(event.target.value === 'imag_resultants' ? 'imag_resultants' : 'resultants')}>
          <option value="resultants">Real</option>
          <option value="imag_resultants">Imaginary</option>
        </select>
      </label>}
      <table>
        <thead><tr><th>Domain</th><th>Quantity</th><th>xx</th><th>yy</th><th>xy</th></tr></thead>
        <tbody>{sections.flatMap(row => {
          const values = row[phasor ? part : 'resultants']
          return values ? shellRegionQuantities.map(([key, label, unit]) => (
            <tr key={row.domain+'/'+key}><td>{row.domain}</td><th scope="row">{label} ({unit})</th>
              {values[key].map((value, index) => <td key={index}>{describe(value)}</td>)}
            </tr>
          )) : []
        })}</tbody>
      </table>
    </details>}
    <div className="engineering-actions">
      <button type="button" onClick={() => exportSections()}>Export shell sections (CSV)</button>
      {history && <button type="button" onClick={() => exportSections(true)}>Export section history (CSV)</button>}
    </div>
  </PropertySection>
}

function BeamResults({ report, source }: { report: BeamTerminals; source: FieldSource }) {
  const quantities: [string, string, string, number[]][] = [
    ['Clamp reaction force', 'clamp_force', 'N', report.force_N],
    ['Clamp reaction moment', 'clamp_moment', 'N*m', report.moment_N_m],
    ['Tip applied force', 'applied_force', 'N', report.applied_force_N],
    ['Tip applied moment', 'applied_moment', 'N*m', report.applied_moment_N_m],
    ...(report.line_load_N_m ? [
      ['Distributed line load', 'line_load', 'N/m', report.line_load_N_m],
    ] as [string, string, string, number[]][] : []),
    ...(report.line_force_N && report.line_moment_N_m ? [
      ['Distributed resultant force', 'line_force', 'N', report.line_force_N],
      ['Distributed moment about clamp', 'line_moment', 'N*m', report.line_moment_N_m],
    ] as [string, string, string, number[]][] : []),
    ['Force residual', 'force_residual', 'N', report.force_residual_N],
    ['Moment residual about clamp', 'moment_residual', 'N*m', report.moment_residual_N_m],
    ['Tip displacement', 'tip_displacement', 'm', report.tip_displacement_m],
    ['Tip rotation', 'tip_rotation', 'rad', report.tip_rotation_rad],
  ]
  function exportTerminals() {
    const rows = [
      'quantity,unit,x,y,z,length_m,clamp_endpoint,tip_endpoint,run,revision,artifact,reaction_sha256',
      ...quantities.map(([, key, unit, values]) => [
        key, unit, ...values, report.length_m, report.clamp, report.tip,
        source.run, source.revision, source.artifact, report.reaction_sha256,
      ].join(',')),
    ]
    download(new Blob([rows.join('\n') + '\n'], { type: 'text/csv' }), source.run + '-beam-endpoints.csv')
  }
  function exportSections() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'domain', 'section_tag', 'label',
      'start_m', 'end_m', 'area_m2', 'moment2_m4', 'moment3_m4', 'torsion_m4', 'shear_factor']
    const rows = (report.sections ?? []).map(row => [
      source.run, source.revision, source.artifact, source.mesh_hash, row.domain, row.section, row.label,
      row.start_m, row.end_m, row.area_m2, row.moment2_m4, row.moment3_m4, row.torsion_m4, row.shear_factor,
    ])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-beam-sections.csv')
  }
  function exportLineLoads() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'reaction_sha256',
      'domain', 'load_tag', 'label', 'start_m', 'end_m', 'qx_N_m', 'qy_N_m', 'qz_N_m']
    const rows = (report.line_loads ?? []).map(row => [
      source.run, source.revision, source.artifact, source.mesh_hash, report.reaction_sha256,
      row.domain, row.tag, row.label, row.start_m, row.end_m, ...row.load_N_m,
    ])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-beam-segment-loads.csv')
  }
  return <PropertySection title="Beam endpoints">
    <small>Clamp {report.clamp} · tip {report.tip} · {describe(report.length_m)} m along the undeformed axis</small>
    <PropertyFacts rows={quantities.filter(([, key]) => !key.startsWith('applied_')).map(([label, , unit, values]) => [
      label, '(' + values.map(describe).join(', ') + ') ' + (unit === 'N*m' ? 'N·m' : unit),
    ])} />
    <div className="engineering-actions"><button type="button" onClick={exportTerminals}>Export beam endpoints (CSV)</button></div>
    {!!report.line_loads?.length && <details>
      <summary>Loaded beam segments</summary>
      {report.line_loads.map(row => <div key={row.domain}>
        <h4>Segment {row.domain} · {row.label}</h4>
        <PropertyFacts rows={[
          ['Distance from clamp', `${describe(row.start_m*1000)} to ${describe(row.end_m*1000)} mm`],
          ['Global line load', '(' + row.load_N_m.map(describe).join(', ') + ') N/m'],
        ]} />
      </div>)}
      <button type="button" onClick={exportLineLoads}>Export beam segment loads (CSV)</button>
    </details>}
    {!!report.sections?.length && <details>
      <summary>Beam segment sections</summary>
      {report.sections.map(row => <div key={row.domain}>
        <h4>Segment {row.domain} · {row.label}</h4>
        <PropertyFacts rows={[
          ['Distance from clamp', `${describe(row.start_m*1000)} to ${describe(row.end_m*1000)} mm`],
          ['Area', describe(row.area_m2*1e6) + ' mm²'],
          ['Second moment about axis 2', describe(row.moment2_m4*1e12) + ' mm⁴'],
          ['Second moment about axis 3', describe(row.moment3_m4*1e12) + ' mm⁴'],
          ['Torsional constant', describe(row.torsion_m4*1e12) + ' mm⁴'],
          ['Shear correction factor', describe(row.shear_factor)],
        ]} />
      </div>)}
      <button type="button" onClick={exportSections}>Export beam sections (CSV)</button>
    </details>}
  </PropertySection>
}

function RigidStopSummary({ report, source }: { report: RigidStopReport; source: FieldSource }) {
  const direction = (report.outward_sign === 1 ? '+' : '−') + report.axis.toUpperCase()
  function exportContact() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'contact_load_sha256', 'displacement_sha256',
      'boundary', 'axis', 'outward_sign', 'state', 'initial_clearance_m', 'minimum_gap_m', 'maximum_gap_m',
      'compressive_force', 'force_unit', 'measure', 'measure_unit', 'mean_pressure_Pa', 'revolved']
    const row = [source.run, source.revision, source.artifact, source.mesh_hash,
      report.contact_load_sha256, report.displacement_sha256, report.boundary, report.axis, report.outward_sign,
      report.status, report.clearance_m, report.minimum_gap_m, report.maximum_gap_m, report.compressive_force,
      report.force_unit, report.measure, report.measure_unit, report.mean_pressure_Pa, report.revolved ? 'Yes' : 'No']
    const csv = [columns, row].map(values => values.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-rigid-stop.csv')
  }
  return <PropertySection title="Rigid stop results">
    <PropertyFacts rows={[
      ['State', report.status.charAt(0).toUpperCase() + report.status.slice(1)],
      ['Boundary', report.boundary + ' · outward ' + direction],
      ['Initial clearance', describe(report.clearance_m) + ' m'],
      ['Remaining clearance', describe(report.minimum_gap_m) + ' … ' + describe(report.maximum_gap_m) + ' m'],
      ['Compressive force', describe(report.compressive_force) + ' ' + report.force_unit],
      ['Mean pressure over the selected face', describe(report.mean_pressure_Pa) + ' Pa'],
    ]} />
    <small>{report.revolved ? 'The reaction and area include the full revolution.' :
      report.force_unit === 'N/m' ? 'Force is reported per metre of section depth.' : 'The reaction is integrated over the selected face.'}</small>
    <div className="engineering-actions"><button type="button" onClick={exportContact}>Export stop results (CSV)</button></div>
  </PropertySection>
}

function contactHeatRows(report: ContactJouleHeatReport, source: FieldSource) {
  const whole = report.revolved || report.spatial
  const entities = report.spatial ? 'faces' : 'edges'
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  const suffix = whole ? '_W' : '_W_per_m'
  const outward = whole ? report.outward_W : report.outward_W_per_m
  const residual = whole ? report.residual_W : report.residual_W_per_m
  const direct = whole ? report.contact_heat_at_prescribed_W : report.contact_heat_at_prescribed_W_per_m
  const total = whole ? report.total_W : report.total_W_per_m
  const power = (pair: ContactJouleHeatReport['pairs'][number]) => (whole ? pair.power_W : pair.power_W_per_m)!
  const fraction = (pair: ContactJouleHeatReport['pairs'][number]) => pair.source_fraction ?? .5
  const { voltage_terminals: terminals, voltage_programs: programs, drive_programs: mixed } = report
  const traceFit = report.pairs.some(pair => pair.maximum_trace_error_V !== undefined)
  const fluxFit = report.pairs.some(pair => pair.maximum_relative_flux_error !== undefined)
  const feedback = report.conductivity_feedback
  const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'potential_sha256',
    'precursor_potential_sha256', 'profile_sha256', 'pair', 'source_' + entities, 'destination_' + entities,
    ...['contact_power', 'source_heat', 'destination_heat', 'total_contact_heat', 'total_outward',
      'balance_residual'].map(name => name + suffix), 'reaction_' + entities, 'source_heat_fraction', 'time_s',
    ...(report.spatial ? ['contact_area_m2'] : []), ...(traceFit ? ['maximum_trace_error_V'] : []),
    ...(fluxFit ? ['maximum_relative_flux_error'] : []),
    ...(report.voltage_table ? ['voltage_table', 'voltage_V', 'reference_voltage_V'] : []),
    ...(programs || mixed ? ['maximum_relative_trace_error'] : []),
    ...(programs ? programs.flatMap((_, i) => [`program_${i+1}_table`, `program_${i+1}_voltage_V`]) : []),
    ...(mixed ? mixed.flatMap(({ quantity }, i) => [`program_${i+1}_table`, `program_${i+1}_${quantity}`]) : []),
    ...(terminals ? ['terminal_difference_V', 'reference_terminal_difference_V', ...terminals.flatMap((_, i) =>
      ['name', 'tag', 'table', 'voltage_V'].map(key => `terminal_${i+1}_${key}`))] : []),
    ...(report.current_density_table ? ['current_density_table', 'current_density_A_m2', 'reference_current_density_A_m2'] : []),
    ...(feedback ? ['conductivity_feedback_solves', 'initially_recovered_contact_power'+suffix,
      'maximum_feedback_potential_change_V', 'feedback_potential_tolerance_V'] : []),
    ...(feedback?.temperature_sha256 ? ['temperature_sha256', 'precursor_temperature_sha256',
      'maximum_feedback_temperature_change_K', 'feedback_temperature_tolerance_K'] : []),
    ...(report.native_current_feedback ? ['temperature_sha256', 'volume_current_sha256'] : []),
    ...(direct === undefined ? [] : ['contact_heat_at_prescribed'+suffix])]
  const rows = report.pairs.map(pair => [source.run, source.revision, source.artifact, source.mesh_hash,
    report.potential_sha256, report.precursor_sha256, pair.profile_sha256, pair.pair, pair.source.join(' '),
    pair.destination.join(' '), power(pair), pair.source_power_W_per_m ?? power(pair)*fraction(pair),
    pair.destination_power_W_per_m ?? power(pair)*(1-fraction(pair)), total,
    outward ?? '', residual ?? '', report.reaction_boundaries?.join(' ') ?? '', fraction(pair), time ?? '',
    ...(report.spatial ? [pair.area_m2] : []), ...(traceFit ? [pair.maximum_trace_error_V] : []),
    ...(fluxFit ? [pair.maximum_relative_flux_error] : []),
    ...(report.voltage_table ? [report.voltage_table, report.voltage_V, report.reference_voltage_V] : []),
    ...(programs || mixed ? [pair.maximum_relative_trace_error] : []),
    ...(programs ? programs.flatMap(program => [program.table, program.voltage_V]) : []),
    ...(mixed ? mixed.flatMap(({ table, value }) => [table, value]) : []),
    ...(terminals ? [report.voltage_V, report.reference_voltage_V, ...terminals.flatMap(terminal =>
      [terminal.label, terminal.tag, terminal.table ?? '', terminal.voltage_V])] : []),
    ...(report.current_density_table ? [report.current_density_table, report.current_density_A_m2, report.reference_current_density_A_m2] : []),
    ...(feedback ? [feedback.iterations, feedback.initial_contact_power,
      feedback.maximum_potential_change_V, feedback.potential_tolerance_V] : []),
    ...(feedback?.temperature_sha256 ? [feedback.temperature_sha256, feedback.precursor_temperature_sha256,
      feedback.maximum_temperature_change_K, feedback.temperature_tolerance_K] : []),
    ...(report.native_current_feedback ? [report.temperature_sha256, report.volume_current_sha256] : []),
    ...(direct === undefined ? [] : [direct])])
  return {columns, rows}
}

function ContactJouleHeat({ report, source, series, format, showFrame }: {
  report: ContactJouleHeatReport; source: FieldSource
  series?: NonNullable<NonNullable<Job['result']>['series']>; format: Props['format']; showFrame: (frame: number) => void
}) {
  const whole = report.revolved || report.spatial
  const unit = whole ? 'W' : 'W/m'
  const outward = whole ? report.outward_W : report.outward_W_per_m
  const residual = whole ? report.residual_W : report.residual_W_per_m
  const direct = whole ? report.contact_heat_at_prescribed_W : report.contact_heat_at_prescribed_W_per_m
  const total = (whole ? report.total_W : report.total_W_per_m)!
  const power = (pair: ContactJouleHeatReport['pairs'][number]) => (whole ? pair.power_W : pair.power_W_per_m)!
  const fraction = (pair: ContactJouleHeatReport['pairs'][number]) => pair.source_fraction ?? .5
  const { voltage_terminals: terminals, voltage_programs: programs, drive_programs: mixed } = report
  const traceFit = report.pairs.some(pair => pair.maximum_trace_error_V !== undefined)
  const feedback = report.conductivity_feedback
  const history = (series ?? []).flatMap((frame, index) => {
    const sample = frame.contact_joule_heat
    const time = frame.source.quantity.study === 'time' ? frame.source.quantity.time_s : undefined
    const power = whole ? sample?.total_W : sample?.total_W_per_m
    return time === undefined || power === undefined || !sample || frame.source.artifact !== source.artifact
      || frame.source.mesh_hash !== source.mesh_hash
      ? [] : [{time, power, sample, source: frame.source, index}]
  })
  const active = Math.max(0, history.findIndex(frame => frame.source.quantity.frame === source.quantity.frame))
  function exportPower(allFrames = false) {
    const tables = allFrames ? history.map(frame => contactHeatRows(frame.sample, frame.source))
      : [contactHeatRows(report, source)]
    const columns = [...new Set(tables.flatMap(table => table.columns))]
    const rows = tables.flatMap(table => {
      const indexed = new Map(table.columns.map((label, index) => [label, index]))
      return table.rows.map(row => columns.map(label => row[indexed.get(label) ?? -1]))
    })
    const csv = [columns, ...rows].map(values => values.map(csvCell).join(',')).join('\r\n')
    const suffix = allFrames ? '-contact-joule-history.csv' : '-contact-joule-heat.csv'
    download(new Blob([csv], { type: 'text/csv' }), source.run + suffix)
  }
  const balance: [string, string][] = outward === undefined || residual === undefined ? [] : [
    ['Outward heat from bulk and contacts', describe(outward) + ' ' + unit],
    ...(direct === undefined ? [] : [
      ['Contact heat removed at prescribed temperatures', describe(direct) + ' ' + unit],
    ] as [string, string][]),
    ['Balance residual', describe(residual) + ' ' + unit],
  ]
  return <PropertySection title="Contact Joule heat">
    <PropertyFacts rows={[
      ['Total heat generated at contacts', describe(total) + ' ' + unit],
      ...(report.native_current_feedback ? [['Electrothermal feedback', 'Coupled at each time step']] as [string, string][] : []),
      ...(feedback ? [
        [feedback.temperature_sha256 ? 'Electrothermal feedback' : 'Conductivity feedback',
          `${feedback.iterations} coupled solves`],
        ['Contact power inferred before feedback', describe(feedback.initial_contact_power) + ' ' + unit],
        ['Final potential change', `${describe(feedback.maximum_potential_change_V)} V`],
        ...(feedback.maximum_temperature_change_K === undefined ? [] :
          [['Final temperature change', `${describe(feedback.maximum_temperature_change_K)} K`]]),
      ] as [string, string][] : []),
      ...(terminals?.map((terminal): [string, string] => [terminal.label + (terminal.table ? ' · ' + terminal.table : ''),
        describe(terminal.voltage_V) + ' V']) ?? []),
      ...(programs?.map((program): [string, string] => [program.table + ' · voltage table',
        describe(program.voltage_V) + ' V']) ?? []),
      ...(mixed?.map(({ table, quantity, value }): [string, string] => quantity === 'voltage_V'
        ? [table + ' · voltage table', describe(value) + ' V']
        : [table + ' · current density table', describe(value) + ' A/m²']) ?? []),
      ...(report.voltage_V !== undefined ? [[terminals ? 'Terminal voltage difference' : 'Drive voltage',
        describe(report.voltage_V) + ' V'] as [string, string]] : []),
      ...((report.spatial || traceFit) && report.reference_voltage_V !== undefined
        ? [[terminals ? 'Reference terminal difference' : 'Reference drive voltage',
          describe(report.reference_voltage_V) + ' V'] as [string, string]] : []),
      ...(report.current_density_A_m2 !== undefined
        ? [['Drive current density', describe(report.current_density_A_m2) + ' A/m²'] as [string, string]] : []),
      ...(report.spatial && report.reference_current_density_A_m2 !== undefined
        ? [['Reference drive current density', describe(report.reference_current_density_A_m2) + ' A/m²'] as [string, string]] : []),
      ...report.pairs.flatMap((pair): [string, string][] => fraction(pair) === .5 && !report.native_current_feedback
        ? [[pair.label + ' · each side', describe(power(pair)/2) + ' ' + unit]]
        : [
            [pair.label + ' · source', describe(pair.source_power_W_per_m ?? power(pair)*fraction(pair)) + ' ' + unit],
            [pair.label + ' · destination', describe(pair.destination_power_W_per_m ?? power(pair)*(1-fraction(pair))) + ' ' + unit],
          ]),
      ...report.pairs.flatMap((pair): [string, string][] => [
        ...(pair.area_m2 === undefined ? [] : [[pair.label + ' · contact area', describe(pair.area_m2) + ' m²'] as [string, string]]),
        ...(pair.maximum_relative_trace_error === undefined ? [] : [[pair.label + ' · maximum relative potential fit error',
          describe(pair.maximum_relative_trace_error*100) + '%'] as [string, string]]),
        ...(pair.maximum_relative_flux_error === undefined ? [] : [[pair.label + ' · heat flux fit error relative to peak',
          describe(pair.maximum_relative_flux_error*100) + '%'] as [string, string]]),
        ...(pair.maximum_trace_error_V === undefined ? [] : [[pair.label +
          (report.reference_voltage_V === undefined && report.reference_current_density_A_m2 === undefined
            ? ' · maximum potential fit error' : ' · maximum potential fit error at reference drive'),
          describe(pair.maximum_trace_error_V) + ' V'] as [string, string]]),
      ]),
      ...balance,
    ]} />
    {report.partition === 'equal' && <small>The contact flux is split equally between the two solids.</small>}
    {report.revolved && <small>Power includes the full revolution.</small>}
    {history.length > 1 && <details>
      <summary>Contact power over time</summary>
      <Graph name="Total contact power" argument="Time" format={format}
        selection={{ index: active, select: index => showFrame(history[index].index) }}
        plot={{ x: history.map(frame => frame.time), y: history.map(frame => frame.power), x_unit: 's', y_unit: unit }} />
    </details>}
    <div className="engineering-actions">
      <button type="button" onClick={() => exportPower()}>Export contact heat (CSV)</button>
      {history.length > 1 && <button type="button" onClick={() => exportPower(true)}>Export contact power history (CSV)</button>}
    </div>
  </PropertySection>
}

function ContactThermalEnergy({ report, source, series, format }: {
  report: ContactThermalEnergyReport; source: FieldSource
  series: NonNullable<NonNullable<Job['result']>['series']>; format: Props['format']
}) {
  const history = series.flatMap(frame => {
    const sample = frame.contact_thermal_energy
    const time = frame.source?.quantity.study === 'time' ? frame.source.quantity.time_s : undefined
    return sample && time !== undefined ? [{time, sample}] : []
  })
  const power = (value: number) => format(value) + ' ' + report.power_unit
  const separateBoundaryTerms = history.some(({sample}) => sample.balance?.prescribed_inward !== undefined)
  const tabulated = report.storage_method === 'tabulated_heat_capacity'
  const radiation = history.some(({sample}) => sample.balance?.radiative_outward !== undefined)
  function exportEnergy() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'time_s', 'reference_time_s',
      'temperature_sha256', 'stored_heat', 'energy_unit', 'storage_rate', 'power_unit',
      'bulk_joule', 'contact_joule', 'volumetric', 'outward', 'residual', 'bdf_order', 'substeps',
      ...(tabulated ? ['storage_method', 'enthalpy_rate'] : []),
      ...(separateBoundaryTerms ? ['temperature_outward', 'prescribed_inward', 'convective_outward',
        'shared_surface_outward'] : []), ...(radiation ? ['radiative_outward'] : [])]
    const rows = history.map(({time, sample}) => [
      source.run, source.revision, source.artifact, source.mesh_hash, time, sample.reference_time_s,
      sample.temperature_sha256, sample.stored, sample.energy_unit, sample.storage_rate, sample.power_unit,
      sample.balance?.bulk_joule, sample.balance?.contact_joule, sample.balance?.volumetric,
      sample.balance?.outward, sample.balance?.residual, sample.bdf, sample.substeps,
      ...(tabulated ? [sample.storage_method, sample.enthalpy_rate] : []),
      ...(separateBoundaryTerms ? [sample.balance?.temperature_outward, sample.balance?.prescribed_inward,
        sample.balance?.convective_outward, sample.balance?.shared_surface_outward] : []),
      ...(radiation ? [sample.balance?.radiative_outward] : []),
    ])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type: 'text/csv'}), source.run + '-transient-heat-balance.csv')
  }
  return <PropertySection title="Transient heat balance">
    <PropertyFacts rows={[
      ['Heat change since ' + format(report.reference_time_s) + ' s', format(report.stored) + ' ' + report.energy_unit],
      ...(report.storage_rate === null ? [] : [[(tabulated ? 'Native storage rate' : 'Storage rate') +
        ' · BDF' + report.bdf, power(report.storage_rate)] as [string, string]]),
      ...(report.enthalpy_rate == null ? [] : [['Stored enthalpy rate · BDF' + report.bdf,
        power(report.enthalpy_rate)] as [string, string]]),
      ...(report.balance ? [
        ['Bulk Joule heat', power(report.balance.bulk_joule)], ['Contact Joule heat', power(report.balance.contact_joule)],
        ['Volumetric heat source', power(report.balance.volumetric)],
        ...(report.balance.temperature_outward === undefined ? [] : [
          ['Prescribed temperature · outward', power(report.balance.temperature_outward)],
          ['Prescribed flux · inward', power(report.balance.prescribed_inward!)],
          ['Convection · outward', power(report.balance.convective_outward!)],
        ]),
        ...(report.balance.radiative_outward === undefined ? [] : [
          ['Radiation · outward', power(report.balance.radiative_outward)],
        ]),
        ['Net outward heat', power(report.balance.outward)],
        ['Balance residual', power(report.balance.residual)],
      ] as [string, string][] : []),
    ]} />
    {report.storage_rate === null ? <p>{report.substeps > 1 ? 'The native time derivative requires intermediate solver steps.'
      : 'BDF' + report.bdf + ' requires ' + report.bdf + ' earlier saved temperatures.'}</p>
      : !report.balance && <p>Additional boundary or volumetric heat contributions are required to close the balance.</p>}
    {history.length > 1 && <details>
      <summary>Stored heat over time</summary>
      <Graph name="Heat change" argument="Time" format={format} plot={{
        x:history.map(row => row.time), y:history.map(row => row.sample.stored), x_unit:'s', y_unit:report.energy_unit,
      }} />
    </details>}
    <button type="button" onClick={exportEnergy}>Export heat balance (CSV)</button>
  </PropertySection>
}

function BulkJouleHeat({ report, source }: { report: BulkJouleHeatReport; source: FieldSource }) {
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  const frequency = source.quantity.study === 'freq' ? source.quantity.frequency_Hz : undefined
  const verifiedBalance = report.outward !== undefined && report.residual !== undefined
  function exportPower() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'joule_heating_sha256', 'domain',
      'generated_power', 'unit', ...(time === undefined ? [] : ['frame', 'time_s']),
      ...(frequency === undefined ? [] : ['frame', 'frequency_Hz']),
      ...(verifiedBalance ? ['outward_power', 'residual', 'reaction_boundaries'] : [])]
    const rows = [...report.domains, {domain: 'total', power: report.generated}].map(row => [
      source.run, source.revision, source.artifact, source.mesh_hash, report.checksum, row.domain, row.power, report.unit,
      ...(time === undefined ? [] : [source.quantity.frame, time]),
      ...(frequency === undefined ? [] : [source.quantity.frame, frequency]),
      ...(verifiedBalance ? row.domain === 'total' ? [report.outward, report.residual, report.reaction_boundaries?.join(' ')]
        : ['', '', ''] : []),
    ])
    const csv = [columns,...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    const frame = time === undefined && frequency === undefined ? '' : '-frame' + (source.quantity.frame + 1)
    download(new Blob([csv], {type:'text/csv'}), source.run + frame + '-bulk-joule-heat.csv')
  }
  return <PropertySection title={frequency === undefined ? 'Bulk Joule heat' : 'Induction heat balance'}>
    <PropertyFacts rows={[
      ...report.domains.map<[string, string]>(row => ['Domain ' + row.domain, describe(row.power) + ' ' + report.unit]),
      ['Total generated', describe(report.generated) + ' ' + report.unit],
      ...(time === undefined ? [] : [['Time', describe(time) + ' s'] as [string, string]]),
      ...(frequency === undefined ? [] : [['Frequency', describe(frequency) + ' Hz'] as [string, string]]),
      ...(verifiedBalance ? [
        ['Outward heat', describe(report.outward!) + ' ' + report.unit],
        ['Residual', describe(report.residual!) + ' ' + report.unit],
      ] as [string, string][] : []),
    ]} />
    <small>{frequency === undefined ? 'Volume integral of the native heat source used by Heat Transfer.'
      : report.feedback ? 'The magnetic and thermal fields converge together using the conductivity table at this frequency.'
        : 'Cycle-averaged loss feeds stationary conduction at this frequency.'}
      {frequency !== undefined && ' Outward heat is the signed sum at the prescribed-temperature edges.'}</small>
    <div className="engineering-actions"><button type="button" onClick={exportPower}>Export Joule heat (CSV)</button></div>
  </PropertySection>
}

function ElectricalContacts({ contacts, source, potentialHash, losses }: {
  contacts: ElectricalContact[]; source: FieldSource; potentialHash?: string; losses?: Record<string, number>
}) {
  const [selected, select] = useState(contacts[0].pair)
  const contact = contacts.find(row => row.pair === selected) ?? contacts[0]
  const measureUnit = (row: ElectricalContact) => row.current_unit === 'A' ? 'm²' : 'm'
  const powerUnit = (row: ElectricalContact) => row.current_unit === 'A' ? 'W' : 'W/m'
  const loss = losses?.[contact.pair]
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  const law = contact.resistance_result
  const hasLaw = contacts.some(row => row.resistance_result)
  function exportContacts() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'potential_sha256', 'pair', 'label',
      'source_boundaries', 'destination_boundaries', 'contact_measure', 'measure_unit', 'resistance_ohm_m2',
      'source_V', 'destination_V', 'voltage_jump_V', 'current_density_A_m2', 'current', 'current_unit',
      'ohmic_power', 'power_unit', ...(time === undefined ? [] : ['time_s']),
      ...(hasLaw ? ['resistance_table', 'source_temperature_min_K', 'source_temperature_max_K',
        'resistance_min_ohm_m2', 'resistance_max_ohm_m2'] : [])]
    const rows = contacts.map(row => [source.run, source.revision, source.artifact, source.mesh_hash, potentialHash,
      row.pair, row.label, row.source.join(' '), row.destination.join(' '), row.measure, measureUnit(row),
      row.resistance_ohm_m2, row.source_V, row.destination_V, row.source_V - row.destination_V,
      row.current_density_A_m2, row.current, row.current_unit, losses?.[row.pair],
      losses?.[row.pair] === undefined ? '' : powerUnit(row), ...(time === undefined ? [] : [time]),
      ...(hasLaw ? [row.resistance_result?.table, ...(row.resistance_result?.temperature_range_K ?? ['', '']),
        ...(row.resistance_result?.resistance_range_ohm_m2 ?? ['', ''])] : [])])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-electrical-contacts.csv')
  }
  return <PropertySection title="Electrical contact">
    {time !== undefined && <p>Time {describe(time)} s</p>}
    {contacts.length > 1 && <EngineeringField label="Contact pair">
      <select value={contact.pair} onChange={event => select(event.target.value)}>
        {contacts.map(row => <option key={row.pair} value={row.pair}>{row.label}</option>)}
      </select>
    </EngineeringField>}
    <PropertyFacts rows={[
      ['Contact boundaries', contact.source.join(', ') + ' → ' + contact.destination.join(', ')],
      [contact.revolved ? 'Revolved contact area' : contact.current_unit === 'A' ? 'Contact area' : 'Contact length',
        describe(contact.measure) + ' ' + measureUnit(contact)],
      [law ? 'Mean areal resistance' : 'Areal resistance', describe(contact.resistance_ohm_m2) + ' Ω·m²'],
      ...(law ? [
        ['Resistance law', law.table + '(T)'],
        ['Source temperature range', law.temperature_range_K.map(describe).join(' – ') + ' K'],
        ['Areal resistance range', law.resistance_range_ohm_m2.map(describe).join(' – ') + ' Ω·m²'],
      ] as [string, string][] : []),
      ['Source potential', describe(contact.source_V) + ' V'],
      ['Destination potential', describe(contact.destination_V) + ' V'],
      ['Voltage jump', describe(contact.source_V - contact.destination_V) + ' V'],
      ['Current density', describe(contact.current_density_A_m2) + ' A/m²'],
      ['Current', describe(contact.current) + ' ' + contact.current_unit],
      ['Contact Joule loss', loss === undefined ? '' : describe(loss) + ' ' + powerUnit(contact)],
    ]} />
    <small>Positive current goes from source to destination. Joule loss uses the local voltage jump
      integrated over the finer contact mesh.</small>
    <div className="engineering-actions">
      <button type="button" onClick={exportContacts}>Export electrical contacts (CSV)</button>
    </div>
  </PropertySection>
}

function ThermalContacts({ contacts, run, revision, source, format }: {
  contacts: ThermalContactReport[]; run: string; revision: number; source: FieldSource; format: (value: number) => string
}) {
  const [selected, select] = useState(contacts[0].pair)
  const contact = contacts.find(row => row.pair === selected) ?? contacts[0]
  const multiple = contacts.length > 1
  const revolved = contact.revolved === true
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  function exportContacts() {
    const columns = ['run', 'revision', 'artifact_sha256', 'temperature_sha256', 'source',
      'destination', 'resistance_m2K_W', 'source_K', 'destination_K', 'temperature_jump_K',
      'contact_measure', 'measure_unit', 'heat_flux_W_m2', 'heat_rate', 'rate_unit', ...(time !== undefined ? ['time_s'] : []),
      ...(multiple ? ['pair', 'label'] : []), ...(revolved ? ['revolved'] : [])]
    const rows = contacts.map(row => [run, revision, source.artifact, source.field_hash,
      row.source.join(' '), row.destination.join(' '), row.resistance_m2K_W, row.source_K, row.destination_K,
      row.source_K - row.destination_K, row.measure, row.rate_unit === 'W' ? 'm^2' : 'm', row.heat_flux_W_m2,
      row.heat_rate, row.rate_unit, ...(time !== undefined ? [time] : []), ...(multiple ? [row.pair, row.label ?? ''] : []),
      ...(revolved ? [row.revolved === true] : [])])
    const csv = [columns, ...rows].map(row => (multiple ? row.map(csvCell) : row).join(',')).join(multiple ? '\r\n' : '\n')
    const frame = time === undefined ? run : `${run}-frame${source.quantity.frame + 1}`
    const name = multiple ? `${frame}-thermal-contacts.csv` : `${frame}-${contact.pair}-thermal-contact.csv`
    download(new Blob([csv], { type: 'text/csv' }), name)
  }
  return <PropertySection title="Thermal contact">
    {time !== undefined && <p>Time {format(time)} s</p>}
    {multiple && <EngineeringField label="Contact pair">
      <select value={contact.pair} onChange={event => select(event.target.value)}>
        {contacts.map(row => <option key={row.pair} value={row.pair}>{row.label ?? row.pair}</option>)}
      </select>
    </EngineeringField>}
    <PropertyFacts rows={[
      ['Contact boundaries', `${contact.source.join(', ')} → ${contact.destination.join(', ')}`],
      [revolved ? 'Revolved contact area' : contact.rate_unit === 'W' ? 'Contact area' : 'Contact length',
        format(contact.measure) + (contact.rate_unit === 'W' ? ' m²' : ' m')],
      ['Areal resistance', format(contact.resistance_m2K_W) + ' m²·K/W'],
      ['Source temperature', format(contact.source_K) + ' K'],
      ['Destination temperature', format(contact.destination_K) + ' K'],
      ['Temperature jump', format(contact.source_K - contact.destination_K) + ' K'],
      ['Heat flux', format(contact.heat_flux_W_m2) + ' W/m²'],
      ['Heat rate', format(contact.heat_rate) + ' ' + contact.rate_unit],
    ]} />
    <small>Positive heat flux goes from source to destination. The calculation uses the mean temperature on each side.</small>
    <button type="button" onClick={exportContacts}>{multiple ? 'Export contacts CSV' : 'Export contact CSV'}</button>
  </PropertySection>
}

function nativeFlowFields(result: Job['result'], frame: number): NativeCatalogueField[] {
  const foam = result?.foam
  const anchor = result?.source
  if (!foam || !anchor) return []
  const source = { run: anchor.run, revision: anchor.revision, artifact: anchor.artifact }
  const final = !result.series || frame === result.series.length - 1
  const cellFrame = foam.cell_frames?.find(sample => sample.frame === frame)
  const cells: [string, string, string][] = [
    ['speed', 'Speed', 'm/s'], ['p', 'Static pressure', 'Pa'],
    ['ux', 'Velocity X', 'm/s'], ['uy', 'Velocity Y', 'm/s'], ['uz', 'Velocity Z', 'm/s'],
  ]
  if (foam.tank) cells.unshift(['alpha', 'Liquid volume fraction', '1'], ['rho', 'Mixture density', 'kg/m^3'])
  else cells.splice(2, 0, ['p_kinematic', 'Kinematic pressure', 'm^2/s^2'])
  const turbulence = foam.turbulence ?? {}
  if (turbulence.k_m2_s2) cells.push(['k', 'Turbulent kinetic energy', 'm^2/s^2'])
  if (turbulence.nut_m2_s) cells.push(['nut', 'Turbulent kinematic viscosity', 'm^2/s'])
  if (turbulence.nu_tilda_m2_s) cells.push(['nuTilda', 'Modified turbulent kinematic viscosity', 'm^2/s'])
  if (turbulence.epsilon_m2_s3) cells.push(['epsilon', 'Turbulent dissipation', 'm^2/s^3'])
  if (turbulence.omega_per_s) cells.push(['omega', 'Specific turbulent dissipation', '1/s'])
  const fields: NativeCatalogueField[] = foam.cell_hash ? cells.map(([symbol, label, unit]) => ({
    id: 'cell:' + symbol, label, symbol, unit, association: 'cell', method: 'Native OpenFOAM cell values',
    ...(final || cellFrame ? { analysis: {
      title: label + ' · Native cells', evaluateOnOpen: true,
      spec: { kind: 'cells', source, frame: cellFrame?.frame, expressions: [symbol],
        view: { normal: 2, percent: 50, palette: 'Viridis', index: 0, edges: false } },
    } } : { unavailable: 'Native cell values were not retained at this time. Choose a saved cell output.' }),
  })) : []
  const wall = foam.wall
  if (wall?.status !== 'available') return fields
  const wallFrame = wall.frames?.find(sample => sample.frame === frame)
  const wallQuantities = [
    { symbol: 'wallShearStress', label: 'Wall shear magnitude', unit: 'Pa', quantity: 'shear' as const },
    { symbol: 'yPlus', label: 'Wall y⁺', unit: '1', quantity: 'y_plus' as const },
  ]
  for (const { symbol, label, unit, quantity } of wallQuantities) {
    const boundary = wall.boundaries.find(item => quantity === 'shear' || item.y_plus)
    if (!boundary) continue
    fields.push({
      id: 'face:' + symbol, label, symbol, unit, association: 'face', method: 'Native OpenFOAM no-slip wall faces',
      ...(final || wallFrame ? { analysis: {
        title: label, evaluateOnOpen: true,
        spec: { kind: 'wall', source, frame: wallFrame?.frame, boundary: boundary.boundary, quantity },
      } } : { unavailable: 'Native face values were not retained at this time. Choose a saved wall output.' }),
    })
  }
  return fields
}

function LoadContinuation({ history, source }: { history: LoadIncrement[]; source: FieldSource }) {
  function exportSteps() {
    const columns = ['run', 'revision', 'artifact_sha256', 'mesh_sha256', 'load_fraction',
      'nonlinear_iterations', 'last_relative_change']
    const rows = history.map(sample => [source.run, source.revision, source.artifact, source.mesh_hash,
      sample.factor, sample.iterations, sample.relative_change])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-load-continuation.csv')
  }
  return <PropertySection title="Load continuation">
    <div className="scientificTable" tabIndex={0} role="region" aria-label="Converged stationary increments">
      <table>
        <thead><tr><th scope="col">Load fraction</th><th scope="col">Iterations</th>
          <th scope="col">Last relative change</th></tr></thead>
        <tbody>{history.map(sample => <tr key={sample.factor}>
          <th scope="row">{describe(100*sample.factor)}%</th>
          <td>{sample.iterations ?? '—'}</td>
          <td>{sample.relative_change === undefined ? '—' : describe(sample.relative_change)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportSteps}>Export increments (CSV)</button>
  </PropertySection>
}

function SupportReactions({ report, run, revision, source, openHistory }: {
  report: SupportReactionsReport; run: string; revision: number; source: FieldSource
  openHistory?: (draft: AnalysisDraft) => void
}) {
  const [quantity, selectQuantity] = useState<'force' | 'moment'>('force')
  const base = report.origin_m
  const [origin, setOrigin] = useState<ReactionVector>(base ?? [0, 0, 0])
  const [draft, setDraft] = useState(() => origin.map(String))
  const axes = ['X', 'Y', 'Z']
  const time = source.quantity.study === 'time' ? source.quantity.time_s : undefined
  const forceAxes = report.revolved ? [1] : report.per_depth ? [0, 1] : [0, 1, 2]
  const momentAxes = report.per_depth ? [2] : [0, 1, 2]
  const originAxes = report.per_depth ? [0, 1] : [0, 1, 2]
  const missing: ReactionForce = [null, null, null]
  const parsed = draft.map(Number) as ReactionVector
  const valid = draft.every((value, i) => value.trim() && Number.isFinite(parsed[i]))
  const moment = quantity === 'moment' && !!base
  const visibleAxes = moment ? momentAxes : forceAxes
  const unit = moment ? report.per_depth ? 'N·m/m' : 'N·m' : report.per_depth ? 'N/m' : 'N'
  const rows = report.values.map(row => ({
    tag: row.tag, label: row.label, boundaries: row.boundaries, force: row.force_N ?? row.force_N_per_m ?? missing,
    moment: row.moment_N_m ?? row.moment_N_m_per_m,
  }))
  const shared = report.shared_N ?? report.shared_N_per_m
  if (shared?.some(value => value !== null)) rows.push({
    tag: '', label: 'Shared constrained nodes', boundaries: [], force: shared,
    moment: report.shared_moment_N_m ?? report.shared_moment_N_m_per_m,
  })
  const historyChoices = rows.flatMap(row => forceAxes.filter(i => row.force[i] !== null).map(i => {
    const support = row.tag || 'shared'
    const axis = (['x', 'y', 'z'] as const)[i]
    return { key: support + '/' + axis, support, axis, label: row.label + ' · ' + axes[i] }
  }))
  const [history, selectHistory] = useState('')
  const target = historyChoices.find(item => item.key === history) ?? historyChoices[0]

  function momentAtOrigin(row: (typeof rows)[number]): ReactionForce {
    if (!base || !row.moment) return missing
    const [x, y, z] = origin.map((value, i) => value - base[i])
    const [fx, fy, fz] = row.force.map(value => value ?? 0)
    const [mx, my, mz] = row.moment
    const shifted = [mx - (y*fz - z*fy), my - (z*fx - x*fz), mz - (x*fy - y*fx)] as ReactionVector
    return shifted.map(value => Number.isFinite(value) ? value : null) as ReactionForce
  }

  function exportReactions() {
    const dimensions = report.per_depth ? '_per_m' : ''
    const columns = ['run', 'revision', 'artifact', 'mesh_sha256', 'field', 'field_sha256',
      'support', 'label', 'boundaries', ...forceAxes.map(i => 'F' + axes[i].toLowerCase() + '_N' + dimensions)]
    if (base) columns.push(...originAxes.map(i => 'origin_' + axes[i].toLowerCase() + '_m'),
      ...momentAxes.map(i => 'M' + axes[i].toLowerCase() + '_N_m' + dimensions))
    if (report.configuration) columns.push('configuration')
    if (time !== undefined) columns.push('frame', 'time_s')
    const values = rows.map(row => {
      const moments = momentAtOrigin(row)
      return [run, revision, source.artifact, source.mesh_hash, report.field, report.checksum,
        row.tag, row.label, row.boundaries.join(' '), ...forceAxes.map(i => row.force[i] ?? ''),
        ...(base ? [...originAxes.map(i => origin[i]), ...momentAxes.map(i => moments[i] ?? '')] : []),
        ...(report.configuration ? [report.configuration] : []),
        ...(time === undefined ? [] : [source.quantity.frame, time])]
    })
    const csv = [columns, ...values].map(row => row.map(csvCell).join(',')).join('\r\n')
    const frame = time === undefined ? '' : '-frame' + (source.quantity.frame + 1)
    download(new Blob([csv], { type: 'text/csv' }), run + frame + '-support-reactions.csv')
  }

  return <details>
    <summary>Support reactions</summary>
    {time !== undefined && <p>Time {describe(time)} s</p>}
    <p>Elmer nodal reactions exerted by the supports on the model.
      Shared constrained components are counted together.
      {report.per_depth && ' Forces and moments are per metre of section depth.'}
      {report.revolved && ' The axial resultant covers the full revolution about Y.'}</p>
    {base && <div className="engineering-form">
      <EngineeringField label="Reaction quantity">
        <select value={quantity} onChange={event => selectQuantity(event.target.value === 'moment' ? 'moment' : 'force')}>
          <option value="force">Force</option><option value="moment">Moment</option>
        </select>
      </EngineeringField>
      {moment && <form className="engineering-form" aria-label="Moment reference" onSubmit={event => {
        event.preventDefault()
        if (valid) setOrigin(parsed)
      }}>
        <p>Reference origin (m) · {origin.map(describe).join(', ')}. Moments use the {report.configuration === 'deformed' ? 'deformed' : 'reference'} coordinates.</p>
        {originAxes.map(i => <EngineeringField key={axes[i]} label={`Origin ${axes[i]} (m)`}>
          <input type="number" step="any" required value={draft[i]}
            onChange={event => setDraft(draft.map((value, j) => j === i ? event.target.value : value))} />
        </EngineeringField>)}
        <button type="submit" disabled={!valid || origin.every((value, i) => value === parsed[i])}>Apply origin</button>
      </form>}
    </div>}
    <div className="scientificTable portTable" tabIndex={0} role="region"
      aria-label={moment ? 'Support reaction moments in newton metres' + (report.per_depth ? ' per metre' : '')
        : 'Support reaction forces in newtons' + (report.per_depth ? ' per metre' : '')}>
      <table>
        <thead><tr><th scope="col">Support</th>{visibleAxes.map(i => <th key={i} scope="col">{axes[i]} ({unit})</th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={row.tag || 'shared'}>
          <th scope="row">{row.label}
            {!!row.boundaries.length && <small> · {row.boundaries.join(', ')}</small>}</th>
          {visibleAxes.map(i => {
            const value = (moment ? momentAtOrigin(row) : row.force)[i]
            return <td key={i}>{value === null ? <span aria-label="No separate reaction">—</span> : value.toPrecision(5)}</td>
          })}
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportReactions}>Export reactions (CSV)</button>
    {openHistory && target && <div className="engineering-form">
      <EngineeringField label="History component">
        <select value={target.key} onChange={event => selectHistory(event.target.value)}>
          {historyChoices.map(item => <option key={item.key} value={item.key}>{item.label}</option>)}
        </select>
      </EngineeringField>
      <button type="button" onClick={() => openHistory({ title: target.label + ' reaction',
        evaluateOnOpen: true, spec: { kind: 'support-reaction', support: target.support, axis: target.axis,
          source: { run, revision, artifact: source.artifact } } })}>Plot force history</button>
    </div>}
  </details>

}

function ConductiveBalance({ report, source }: { report: ConductiveHeatBalance; source: FieldSource }) {
  const [selected, select] = useState('all')
  const [sharedOnly, showSharedOnly] = useState(false)
  const unit = report.unit ?? 'W'
  const planar = unit === 'W/m'
  const scale = planar ? 'W_per_m' : 'W'
  const exterior = report.unit === 'W/m' ? report.exterior_outward_W_per_m : report.exterior_outward_W
  const imbalance = report.unit === 'W/m' ? report.max_interface_imbalance_W_per_m : report.max_interface_imbalance_W
  const domains = report.domains.map(row => ({
    ...row, outward: 'net_outward_W_per_m' in row ? row.net_outward_W_per_m : row.net_outward_W,
  }))
  const boundaries = report.boundaries.map(row => ({
    ...row, measure: 'length_m' in row ? row.length_m : row.area_m2,
    outward: 'outward_W_per_m' in row ? row.outward_W_per_m : row.outward_W,
  }))
  const singleDomain = domains.length === 1
  const domain = singleDomain ? domains[0] : domains.find(row => String(row.domain) === selected)
  const domainLaws = new Map(domains.map(row => [row.domain, row.conductivity_law]))
  const sides = boundaries.filter(row =>
    (!domain || row.domain === domain.domain) && (!sharedOnly || row.neighbor !== null))

  function exportBalance() {
    const prefix = [source.run, source.revision, source.artifact,
      report.temperature.name, report.temperature.hash, report.temperature.mesh]
    const columns = ['run', 'revision', 'artifact', 'temperature_field', 'temperature_sha256', 'mesh_sha256',
      'scope', 'domain', 'boundary', 'neighbor_domain', planar ? 'length_m' : 'area_m2', 'outward_' + scale, 'conductivity_law']
    const rows = [
      [...prefix, 'exterior', '', '', '', '', exterior, ''],
      ...domains.map(row => [...prefix, 'domain', row.domain, '', '', '', row.outward, row.conductivity_law]),
      ...boundaries.map(row => [...prefix, 'boundary-side', row.domain, row.boundary,
        row.neighbor ?? '', row.measure, row.outward, domainLaws.get(row.domain) ?? '']),
    ]
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-conductive-heat-balance.csv')
  }

  return <details>
    <summary>Conductive heat balance</summary>
    <p>Fourier heat flow uses each material’s conductivity and the one-sided temperature gradient.
      Positive values leave the listed domain.
      {planar && ' Heat rates are per metre of out-of-plane depth.'}
      {report.revolved && ' Areas and heat rates cover the full revolution.'}</p>
    {!singleDomain && <EngineeringField label="Domain">
      <select value={selected} onChange={event => select(event.target.value)}>
        <option value="all">All domains</option>
        {report.domains.map(row => <option key={row.domain} value={row.domain}>Domain {row.domain} · {conductivityLawLabels[row.conductivity_law]}</option>)}
      </select>
    </EngineeringField>}
    <PropertyFacts rows={[
      [domain ? 'Net outward' : 'Net on exterior', describe(domain?.outward ?? exterior) + ' ' + unit],
      ...(domain ? [['Conductivity', conductivityLawLabels[domain.conductivity_law]] as [string, string]] : []),
      ...(!domain && imbalance !== null
        ? [['Largest shared-boundary imbalance', describe(imbalance) + ' ' + unit] as [string, string]] : []),
    ]} />
    {imbalance !== null &&
      <label><input type="checkbox" checked={sharedOnly} onChange={event => showSharedOnly(event.target.checked)} />
        {' '}Shared boundaries only</label>}
    <div className="scientificTable portTable" role="region" aria-label="Conductive heat across boundary sides" tabIndex={0}>
      <table>
        <thead><tr>{['Domain', 'Boundary', 'Other side', planar ? 'Length (m)' : 'Area (m²)', `Outward heat (${unit})`].map(label =>
          <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{sides.map(row => <tr key={`${row.domain}/${row.boundary}/${row.neighbor}`}>
          <th scope="row">{row.domain}</th><td>{row.boundary}</td><td>{row.neighbor ?? 'Exterior'}</td>
          <td>{describe(row.measure)}</td><td>{describe(row.outward)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportBalance}>Export conductive balance (CSV)</button>
  </details>
}

function AcousticPowerBalance({ report, source, openSpectrum, sourceSpectrum }: {
  report: AcousticPowerReport; source: FieldSource; openSpectrum?: (draft: AnalysisDraft) => void; sourceSpectrum: boolean
}) {
  const [domain, selectDomain] = useState('all')
  const [sharedOnly, showSharedOnly] = useState(false)
  const domains = [...new Set(report.boundaries.map(row => row.domain))]
  const sides = report.boundaries.filter(row =>
    (domain === 'all' || String(row.domain) === domain) && (!sharedOnly || row.neighbor !== null))
  const frequency = source.quantity.study === 'freq' ? source.quantity.frequency_Hz : undefined
  const unit = report.unit ?? 'W'
  const planar = unit === 'W/m'
  const units = planar ? 'W_per_m' : 'W'
  const exterior = report.exterior_active_W_per_m ?? report.exterior_active_W
  const absorbed = report.absorbed_W_per_m ?? report.absorbed_W
  const residual = report.active_balance_residual_W_per_m ?? report.active_balance_residual_W
  const suppliedActive = report.supplied_active_W_per_m ?? report.supplied_active_W
  const suppliedReactive = report.supplied_reactive_W_per_m ?? report.supplied_reactive_W
  const injection = report.sources ?? []
  const plotInjection = !!openSpectrum && sourceSpectrum
  const interfaceError = report.max_interface_imbalance_W_per_m ?? report.max_interface_imbalance_W
  const reading = (value?: number) => value === undefined ? '' : describe(value) + ' ' + unit
  const cell = (value?: number) => value === undefined ? '—' : describe(value)

  const address = { run: source.run, revision: source.revision, artifact: source.artifact }

  function sideSpectrum(row: AcousticPowerReport['boundaries'][number]) {
    openSpectrum?.({ title: `Acoustic power · Domain ${row.domain} · Boundary ${row.boundary}`,
      evaluateOnOpen: true, spec: { kind: 'acoustic-power', source: address, quantity: 'active',
        domain: row.domain, boundary: row.boundary } })
  }

  function plotSource(domain?: number) {
    openSpectrum?.({ title: domain === undefined ? 'Total acoustic source work' : `Acoustic source work · Domain ${domain}`,
      evaluateOnOpen: true, spec: { kind: 'acoustic-power', source: address, quantity: 'source-active', domain } })
  }

  function exportPower() {
    const header = ['run', 'revision', 'artifact', 'pressure_field', 'pressure_sha256', 'mesh_sha256', 'frequency_Hz',
      'exterior_active_' + units, 'absorbed_' + units, 'active_balance_residual_' + units,
      'domain', 'boundary', 'neighbor_domain', 'density_kg_m3', planar ? 'length_m' : 'area_m2',
      'active_' + units, 'reactive_' + units]
    const prefix = [source.run, source.revision, source.artifact, report.pressure.name,
      report.pressure.hash, report.pressure.mesh, frequency ?? '', exterior ?? '',
      absorbed ?? '', residual ?? '']
    const rows = report.boundaries.map(row => [...prefix, row.domain, row.boundary, row.neighbor ?? '',
      row.density_kg_m3, row.length_m ?? row.area_m2 ?? '',
      row.active_W_per_m ?? row.active_W ?? '', row.reactive_W_per_m ?? row.reactive_W ?? ''])
    const csv = [header, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-acoustic-power.csv')
  }

  function exportSources() {
    const header = ['run', 'revision', 'artifact', 'pressure_sha256', 'mesh_sha256', 'frequency_Hz',
      'source', 'source_tag', 'domain', 'source_real_per_s', 'source_imag_per_s',
      planar ? 'area_m2' : 'volume_m3', 'active_' + units, 'reactive_' + units]
    const rows = injection.map(row => [source.run, source.revision, source.artifact, report.pressure.hash,
      report.pressure.mesh, frequency, row.label, row.tag, row.domain, row.source_real_per_s,
      row.source_imag_per_s, row.area_m2 ?? row.volume_m3, row.active_W_per_m ?? row.active_W,
      row.reactive_W_per_m ?? row.reactive_W])
    const csv = [header, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), source.run + '-acoustic-source-work.csv')
  }

  return <details>
    <summary>Acoustic power balance</summary>
    <p>Active and reactive power use the pressure gradient on the selected side. Positive values point outward.
      {report.revolved && ' Areas and powers cover the full revolution.'}</p>
    <PropertyFacts rows={[
      ['Frequency', frequency === undefined ? '' : describe(frequency) + ' Hz'],
      ['Net exterior active power', reading(exterior)],
      ['Absorbed in the fluid', reading(absorbed)],
      ['Active power supplied by sources', reading(suppliedActive)],
      ['Reactive power supplied by sources', reading(suppliedReactive)],
      ['Active power balance residual', reading(residual)],
      ['Largest interface imbalance', reading(interfaceError ?? undefined)],
    ]} />
    {injection.length > 0 && <>
      <p>Source work integrates pressure times conjugate volume injection over each selected domain, with the peak phasor factor of ½.</p>
      <div className="scientificTable" role="region" aria-label="Monopole source work" tabIndex={0}>
        <table>
          <thead><tr>{['Source', 'Domain', 'Active (' + unit + ')', 'Reactive (' + unit + ')',
            ...(plotInjection ? ['Spectrum'] : [])].map(label =>
            <th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody>{injection.map(row => <tr key={row.tag + '/' + row.domain}>
            <th scope="row">{row.label}</th><td>{row.domain}</td>
            <td>{cell(row.active_W_per_m ?? row.active_W)}</td><td>{cell(row.reactive_W_per_m ?? row.reactive_W)}</td>
            {plotInjection && <td><button type="button" onClick={() => plotSource(row.domain)}
              aria-label={`Plot source work for domain ${row.domain}`}>Plot</button></td>}
          </tr>)}</tbody>
        </table>
      </div>
      <button type="button" onClick={exportSources}>Export source work (CSV)</button>
      {plotInjection && <button type="button" onClick={() => plotSource()}>Plot total source work</button>}
    </>}
    {domains.length > 1 && <>
      <EngineeringField label="Fluid domain">
        <select value={domain} onChange={event => selectDomain(event.target.value)}>
          <option value="all">All domains</option>
          {domains.map(id => <option value={id} key={id}>Domain {id}</option>)}
        </select>
      </EngineeringField>
      <label><input type="checkbox" checked={sharedOnly} onChange={event => showSharedOnly(event.target.checked)} />
        {' '}Interfaces only</label>
    </>}
    <div className="scientificTable portTable acousticPowerTable" role="region" aria-label="Acoustic power across boundary sides" tabIndex={0}>
      <table>
        <thead><tr>{['Domain', 'Boundary', 'Other side', planar ? 'Length (m)' : 'Area (m²)',
          'Active (' + unit + ')', 'Reactive (' + unit + ')', ...(openSpectrum ? ['Spectrum'] : [])].map(label =>
          <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{sides.map(row => <tr key={`${row.domain}/${row.boundary}/${row.neighbor}`}>
          <th scope="row">{row.domain}</th><td>{row.boundary}</td><td>{row.neighbor ?? 'Exterior'}</td>
          <td>{cell(row.length_m ?? row.area_m2)}</td>
          <td>{cell(row.active_W_per_m ?? row.active_W)}</td><td>{cell(row.reactive_W_per_m ?? row.reactive_W)}</td>
          {openSpectrum && <td><button type="button" onClick={() => sideSpectrum(row)}
            aria-label={`Plot power spectrum for domain ${row.domain}, boundary ${row.boundary}`}>Plot</button></td>}
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportPower}>Export acoustic power (CSV)</button>
    {openSpectrum && absorbed !== undefined && <button type="button" onClick={() => openSpectrum({
      title: 'Absorbed acoustic power', evaluateOnOpen: true,
      spec: { kind: 'acoustic-power', source: address, quantity: 'absorption' },
    })}>Plot absorbed power</button>}
  </details>
}

function ElectricalBalance({ report, run, revision, artifact }: {
  report: ElectricalBalanceReport; run: string; revision: number; artifact: string
}) {
  const [selected, select] = useState('all')
  const [sharedOnly, showSharedOnly] = useState(false)
  const current = report.unit === 'A' || report.unit === 'A/m'
  const quantity = current ? 'Current' : 'Displacement flux'
  const integrated = current ? 'Bulk ohmic power' : 'Stored electric energy'
  const domain = report.domains.find(row => String(row.domain) === selected)
  const sides = report.boundaries.filter(side =>
    (!domain || side.domain === domain.domain) && (!sharedOnly || side.neighbor !== null))
  const value = (number: number, unit: string) => (number === 0 ? '0' : number.toPrecision(5)) + ' ' + unit

  function exportBalance() {
    const prefix = [run, revision, artifact, report.potential.field, report.potential.checksum, report.potential.mesh]
    const columns = ['run', 'revision', 'artifact', 'potential_field', 'potential_sha256', 'mesh_sha256',
      'scope', 'domain', 'boundary', 'neighbor_domain', 'outward', 'outward_unit', 'integral', 'integral_unit']
    const rows = [
      [...prefix, 'exterior', '', '', '', report.exterior_outward, report.unit, report.integral, report.integral_unit],
      ...report.domains.map(row => [...prefix, 'domain', row.domain, '', '', row.net_outward, report.unit,
        row.integral, report.integral_unit]),
      ...report.boundaries.map(row => [...prefix, 'boundary-side', row.domain, row.boundary, row.neighbor ?? '',
        row.outward, report.unit, '', '']),
    ]
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), run + '-electrical-balance.csv')
  }

  return <details>
    <summary>{current ? 'Current balance' : 'Electric charge balance'}</summary>
    <p>Recovered from the archived potential within each material. Positive values point out of the listed domain.
      Each shared boundary has a row for each side.
      {report.unit.endsWith('/m') && ' Planar values are per metre of out-of-plane depth.'}
      {report.revolved && ' Values cover the full revolution.'}</p>
    <EngineeringField label="Domain">
      <select value={selected} onChange={event => select(event.target.value)}>
        <option value="all">All domains</option>
        {report.domains.map(row => <option key={row.domain} value={row.domain}>Domain {row.domain}</option>)}
      </select>
    </EngineeringField>
    <PropertyFacts rows={[
      [domain ? 'Net outward' : 'Net on exterior', value(domain?.net_outward ?? report.exterior_outward, report.unit)],
      [integrated, value(domain?.integral ?? report.integral, report.integral_unit)],
    ]} />
    <label><input type="checkbox" checked={sharedOnly} onChange={event => showSharedOnly(event.target.checked)} />
      {' '}Shared boundaries only</label>
    <div className="scientificTable portTable" tabIndex={0} role="region" aria-label="Electrical boundary sides">
      <table>
        <thead><tr><th scope="col">Boundary side</th><th scope="col">{quantity} ({report.unit})</th></tr></thead>
        <tbody>{sides.map(side => <tr key={[side.domain, side.boundary, side.neighbor].join('-')}>
          <th scope="row">Boundary {side.boundary} · Domain {side.domain}
            {side.neighbor !== null && <small> → Domain {side.neighbor}</small>}</th>
          <td>{side.outward === 0 ? '0' : side.outward.toPrecision(5)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <button type="button" onClick={exportBalance}>Export full balance (CSV)</button>
  </details>
}

function FlowBalance({ report, transient, time, run, revision, artifact, onAnalyze, onSectionHistory }: {
  report: FlowBalanceReport
  transient: boolean
  time?: number
  run: string
  revision: number
  artifact: string
  onAnalyze?: (draft: AnalysisDraft) => void
  onSectionHistory?: (draft: AnalysisDraft) => void
}) {
  const [rate, chooseRate] = useState('m³/s')
  const [referenceText, changeReference] = useState('300')
  const volume = report.unit === 'm^3/s'
  const [speciesChoice, selectSpecies] = useState<PortSpecies>('c')
  const readings = (row: FlowBalanceReport['boundaries'][number] | undefined, key: PortSpecies) =>
    row?.species?.[key] ?? (key === 'c' && row?.advective !== undefined
      ? { advective: row.advective, mixed_mol_m3: row.mixed_mol_m3 ?? null } : undefined)
  const speciesList = (['c', 'c2'] as const).filter(key => report.boundaries.some(row => readings(row, key)))
  const selected = speciesList.includes(speciesChoice) ? speciesChoice : speciesList[0]
  const species = !!selected
  const thermal = report.boundaries.some(row => 'mixed_K' in row)
  const molarUnit = volume ? 'mol/s' : 'mol/(m·s)'
  const density = report.density_kg_m3
  const capacity = report.heat_capacity_J_kg_K
  const heatUnit = volume ? 'W' : 'W/m'
  const hasHeat = !!(thermal && density && capacity && report.boundaries.every(row => row.temperature_flow !== undefined))
  const reference = referenceText !== '' && Number.isFinite(Number(referenceText)) && Number(referenceText) >= 0
    ? Number(referenceText) : undefined
  const heatRate = (row: FlowBalanceReport['boundaries'][number]) =>
    hasHeat && reference !== undefined && row.temperature_flow !== undefined && density && capacity
      ? density * capacity * (row.temperature_flow - reference * row.outward) : undefined
  const rates = volume ? new Map(volumeRates) : new Map([['m²/s', 1]])
  if (density && density > 0 && Number.isFinite(density)) {
    rates.set(volume ? 'kg/s' : 'kg/(m·s)', density)
    rates.set(volume ? 'g/s' : 'g/(m·s)', density * 1000)
    rates.set(volume ? 'mg/s' : 'mg/(m·s)', density * 1e6)
  }
  const unit = rates.has(rate) ? rate : volume ? 'm³/s' : 'm²/s'
  const scale = rates.get(unit)!
  const flowText = (value: number) => (value * scale).toPrecision(5)
  const mixedPorts = report.boundaries.filter(row => row.outward !== 0 || row.mixed_K != null || row.backflow ||
    speciesList.some(key => readings(row, key)?.mixed_mol_m3 != null))
  const compact = mixedPorts.length > 0 && report.boundaries.length > 6 && mixedPorts.length < report.boundaries.length
  const [showAll, expand] = useState(false)
  const visible = compact && !showAll ? mixedPorts : report.boundaries
  const uniquePort = (sign: number) => {
    const ports = mixedPorts.filter(row => sign * row.outward > 0 && !row.backflow)
    return ports.length === 1 ? String(ports[0].boundary) : ''
  }
  const [from, chooseFrom] = useState(() => uniquePort(-1))
  const [to, chooseTo] = useState(() => uniquePort(1))
  const rowName = (row: FlowBalanceReport['boundaries'][number]) =>
    [row.label, 'Boundary ' + row.boundary].filter(Boolean).join(' · ')
  const inlet = report.boundaries.find((row) => String(row.boundary) === from)
  const outlet = report.boundaries.find((row) => String(row.boundary) === to)
  const drop = inlet && outlet && inlet !== outlet ? inlet.pressure_Pa - outlet.pressure_Pa : undefined
  const changes: [string, string][] = []
  if (drop !== undefined && inlet && outlet) {
    const roundoff = 8 * Number.EPSILON * Math.max(Math.abs(inlet.pressure_Pa), Math.abs(outlet.pressure_Pa))
    changes.push(['Pressure drop', Math.abs(drop) <= roundoff ? '≈ 0 Pa' : drop.toPrecision(6) + ' Pa'])
    if (inlet.mixed_K != null && outlet.mixed_K != null)
      changes.push(['Temperature change', (outlet.mixed_K - inlet.mixed_K).toPrecision(6) + ' K'])
    if (selected) {
      const fromConcentration = readings(inlet, selected)?.mixed_mol_m3
      const toConcentration = readings(outlet, selected)?.mixed_mol_m3
      if (fromConcentration != null && toConcentration != null)
        changes.push(['Concentration change', (toConcentration - fromConcentration).toPrecision(6) + ' mol/m³'])
    }
  }
  function exportBalance() {
    const columns = ['run', 'revision', 'artifact', 'boundary', 'label', 'outward_flow', 'flow_unit', 'mean_pressure_Pa']
    if (time !== undefined) columns.push('time_s')
    if (density) columns.push('density_kg_m3')
    if (report.pressure_reference_m) columns.push('reference_pressure_Pa', 'reference_x_m', 'reference_y_m', 'reference_z_m')
    if (thermal) columns.push('mixed_K', 'bidirectional')
    if (hasHeat) columns.push('outward_advected_heat', 'heat_unit', 'reference_temperature_K', 'heat_capacity_J_kg_K')
    for (const key of speciesList) {
      const suffix = key === 'c' ? '' : '_c2'
      columns.push('outward_advective' + suffix, 'molar_unit' + suffix, 'mixed_mol_m3' + suffix)
    }
    if (species && !thermal) columns.push('bidirectional')
    const inputs = Object.entries(report.inputs ?? {})
    columns.push(...inputs.map(([key]) => key))
    const rows = report.boundaries.map((row) => [
      run, revision, artifact, row.boundary, row.label || '', row.outward * scale, unit === 'm³/s' || unit === 'm²/s' ? report.unit : unit, row.pressure_Pa,
      ...(time !== undefined ? [time] : []),
      ...(density ? [density] : []),
      ...(report.pressure_reference_m ? [0, ...report.pressure_reference_m] : []),
      ...(thermal ? [row.mixed_K ?? '', row.backflow] : []),
      ...(hasHeat ? [heatRate(row) ?? '', heatUnit, reference ?? '', capacity] : []),
      ...speciesList.flatMap(key => [readings(row, key)?.advective ?? '', molarUnit,
        readings(row, key)?.mixed_mol_m3 ?? '']),
      ...(species && !thermal ? [row.backflow] : []),
      ...inputs.map(([, hash]) => hash),
    ])
    const csv = [columns, ...rows].map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), run + '-boundary-flow.csv')
  }
  return (
    <details>
      <summary>Boundary flow and pressure</summary>
      <p>{time !== undefined ? `Time ${describe(time)} s. ` : transient ? 'Final saved time. ' : ''}Positive flow leaves the domain.
        {report.unit === 'm^2/s' ? ' Planar flow is reported per unit depth.' : ''}
        {report.revolved && ' Full revolution about Y. The axis has zero area. Velocity X is radial and Y is axial.'}
        {report.revolved !== undefined && ' Integrated from linear Elmer boundary elements.'}
      </p>
      {rates.size > 1 && <EngineeringField label="Flow unit" hint={density ? 'Archived density ' + density + ' kg/m³' : undefined}>
        <select value={unit} onChange={e => chooseRate(e.target.value)}>
          {Array.from(rates.keys(), label => <option key={label}>{label}</option>)}
        </select>
      </EngineeringField>}
      <PropertyFacts rows={[
        ['Net outward flow', flowText(report.net_outward) + ' ' + unit],
        ...(report.pressure_reference_m ? [['Pressure reference', '0 Pa at (' +
          report.pressure_reference_m.map(describe).join(', ') + ') m'] as [string, string]] : []),
        ...(report.pressure_drop_Pa == null ? [] : [['Flow-weighted pressure drop', report.pressure_drop_Pa.toPrecision(5) + ' Pa'] as [string, string]]),
      ]} />
      {onAnalyze && <button type="button" onClick={() => onAnalyze({
        title: 'Boundary flow over time',
        spec: { kind: 'foam-flow', source: { run, revision, artifact }, quantity: 'flow',
          boundaries: [inlet?.boundary ?? report.boundaries[0].boundary] },
      })}>Plot native boundary history…</button>}
      {compact && <label><input type="checkbox" checked={showAll} onChange={event => {
        const all = event.target.checked
        expand(all)
        if (!all) {
          if (inlet && !mixedPorts.includes(inlet)) chooseFrom(uniquePort(-1))
          if (outlet && !mixedPorts.includes(outlet)) chooseTo(uniquePort(1))
        }
      }} /> Show all {report.boundaries.length} boundaries</label>}
      <div className={`scientificTable portTable${onSectionHistory ? ' sectionHistoryTable' : ''}`} tabIndex={0}
        role="region" aria-label="Boundary fluxes and mean pressure">
        <table>
          <thead><tr><th scope="col">Boundary</th><th scope="col">Flow <span>({unit})</span></th><th scope="col">Mean p <span>(Pa)</span></th>
            {onSectionHistory && <th scope="col">History</th>}</tr></thead>
          <tbody>{visible.map((row) => (
            <tr key={row.boundary}>
              <th scope="row" title={rowName(row)}>{row.label ? row.boundary + ' · ' + row.label : 'Boundary ' + row.boundary}</th>
              <td>{flowText(row.outward)}</td>
              <td>{row.pressure_Pa.toPrecision(5)}</td>
              {onSectionHistory && <td><button type="button" aria-label={`Plot history for ${rowName(row)}`}
                onClick={() => onSectionHistory({
                  title: `Flow history · ${rowName(row)}`, evaluateOnOpen: true,
                  spec: { kind: 'section-port', source: { run, revision, artifact }, boundary: row.boundary, quantity: 'flow',
                    reference_temperature_K: hasHeat ? reference : undefined },
                })}>Plot</button></td>}
            </tr>
          ))}</tbody>
        </table>
      </div>
      {(species || thermal) && <>
        <h4>{thermal ? 'Flow-weighted temperature' : 'Species carried by the flow'}</h4>
        {hasHeat && <EngineeringField label="Heat reference temperature" hint="K">
          <input type="number" min="0" step="any" value={referenceText}
            onChange={event => changeReference(event.target.value)} />
        </EngineeringField>}
        {speciesList.length > 1 && <EngineeringField label="Species">
          <select value={selected} onChange={event => selectSpecies(event.target.value as PortSpecies)}>
            {speciesList.map(key => <option key={key}>{key}</option>)}
          </select>
        </EngineeringField>}
        <div className="scientificTable portTable" tabIndex={0} role="region" aria-label={thermal ? 'Mixed temperature' : 'Advective species transport'}>
          <table>
            <thead><tr><th scope="col">Boundary</th>{species && <th scope="col">Rate <span>({molarUnit})</span></th>}
              <th scope="col">Mixed <span>({thermal ? 'K' : 'mol/m³'})</span></th>
              {hasHeat && <th scope="col">Advected heat <span>({heatUnit})</span></th>}</tr></thead>
            <tbody>{visible.map(row => (
              <tr key={row.boundary}>
                <th scope="row" title={rowName(row)}>{row.label ? row.boundary + ' · ' + row.label : 'Boundary ' + row.boundary}</th>
                {selected && <td>{readings(row, selected)?.advective.toPrecision(5)}</td>}
                <td>{row.backflow ? 'Two-way' : (row.mixed_K ?? (selected && readings(row, selected)?.mixed_mol_m3))?.toPrecision(6) ?? '—'}</td>
                {hasHeat && <td>{heatRate(row)?.toPrecision(6) ?? '—'}</td>}
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p>{thermal ? 'Temperature weighted by volume flow. This gives the mixing temperature for constant density and heat capacity.'
            : 'Outward molar rate from advection alone. Concentration weighted by volume flow.'} Mixed values are omitted for negligible or two-way flow.</p>
        {hasHeat && reference !== undefined && <PropertyFacts rows={[
          ['Net outward advected heat', report.boundaries.reduce((sum, row) => sum + (heatRate(row) ?? 0), 0).toPrecision(6) + ' ' + heatUnit],
        ]} />}
      </>}
      {report.boundaries.length > 1 && (
        <details className="engineering-form">
          <summary>Compare two boundaries</summary>
          <EngineeringField label={thermal || species ? 'From boundary' : 'Pressure at'}>
            <select value={from} onChange={(e) => chooseFrom(e.target.value)}>
              <option value="">Select boundary</option>
              {visible.map((row) => <option key={row.boundary} value={row.boundary}>{rowName(row)}</option>)}
            </select>
          </EngineeringField>
          <EngineeringField label={thermal || species ? 'To boundary' : 'Minus pressure at'}>
            <select value={to} onChange={(e) => chooseTo(e.target.value)}>
              <option value="">Select boundary</option>
              {visible.map((row) => <option key={row.boundary} value={row.boundary}>{rowName(row)}</option>)}
            </select>
          </EngineeringField>
          {changes.length ? <PropertyFacts rows={changes} /> : <output>Choose two distinct boundaries.</output>}
          <p className="muted">Pressure drop uses the first area mean minus the second.
            {(species || thermal) && ' Mixed values show the change from the first to the second boundary.'}</p>
        </details>
      )}
      {compact && !showAll && <p className="muted">Showing flow ports. CSV includes all boundaries.</p>}
      <button onClick={exportBalance}>Export boundary values (CSV)</button>
    </details>
  )
}

export function AssetView({
  meshRuns,
  meshReference, pinMesh,
  series,
  show,
  client,
  base,
  layer,
  close,
  owner,
  restore,
  save,
  rememberMesh,
  openSavedPlot, savedPlotChanged,
  particlePath, streamlines, nodeLocation, clearLocation, onAnalyze,
}: {
  onAnalyze: (draft: AnalysisDraft) => void
  nodeLocation?: import('./scene').NodeLocation
  clearLocation: () => void
  series?: SavedFrame[]
  meshRuns?: Row[]
  meshReference?: MeshComparisonReference
  pinMesh?: (reference?: MeshComparisonReference) => void
  show: (layer: Layer) => void
  client: Client
  base: number
  layer: Layer
  owner: (id: string) => void
  close: () => void
  restore?: ResultView
  save?: (view: ResultView) => void
  rememberMesh?: (view: ResultView) => void
  openSavedPlot: (view: ResultView) => void
  savedPlotChanged: () => void
  particlePath?: ParticlePath
  streamlines?: import('./scene').StreamlineOverlay
}) {
  const camera = useRef<Camera | undefined>(restore?.camera),
    epoch = useRef(0)
  const [requestFrame, capture] = useState<FrameRequest>()
  const wholeMeshPose = useRef<Camera | undefined>(undefined)
  const initialAppearance = (): Style => ({
    ...initialStyle, mode: layer.source || isQuality(restore?.layer.metric ?? layer.metric) ? 'Temperature' : 'Mesh',
    ...(layer.source?.difference && { palette: 'Blue–red', centerK: 0, limits: 'symmetric' }),
    ...restore?.style,
  })
  const [style, setStyle] = useState<Style>(initialAppearance)
  const [animation, saveAnimation] = useState(restore?.animation)
  const surfaceEdges = useRef(style.edges)
  const [ids, choose] = useState<number[]>([])
  const initialDisplay = (): Layer => {
    if (!restore && !nodeLocation && !layer.cut && !layer.deformation &&
        document.documentElement.dataset.tutorial === 'twin-driver' &&
        layer.source?.quantity.field === 'pressure_amplitude')
      return { ...layer, cut: { normal: [0,1,0], position: .5, contours: 0, outline: false } }
    if (!restore && !nodeLocation && !layer.cut && !layer.deformation &&
        ((document.documentElement.dataset.tutorial === 'cold-plate' && layer.source?.quantity.field === 'T') ||
         (document.documentElement.dataset.tutorial === 'gas-mixer' && layer.source?.quantity.field === 'concentration')))
      return { ...layer, cut: { normal: [0,0,1], position: .5, contours: 0, outline: false } }
    return restore?.layer ?? layer
  }
  const [display, project] = useState(initialDisplay)
  const [clearedLocation, clearSavedLocation] = useState<import('./scene').NodeLocation>()
  const matchingView = restore && restore.layer.run === display.run && restore.layer.artifact === display.artifact &&
    sameQuantity(restore.layer.source, display.source) ? restore : undefined
  const savedLocation = matchingView?.annotation
  const location = nodeLocation ?? savedLocation
  const marker = location !== clearedLocation && !display.cut && !display.volume && !display.deformation && !display.mirrored
    ? location : undefined
  const surfacePose = useRef<Camera | undefined>(undefined)
  const [manifest, report] = useState<Manifest>()
  const [pose, setPose] = useState(restore?.camera)
  const poseKey = JSON.stringify(pose)
  const evaluation = display.source?.evaluation ?? manifest?.plotEvaluation
  const changeFrame = useCallback((source: FieldSource) => {
    show({ project: source.project, revision: source.revision, artifact: source.artifact, run: source.run, source })
  }, [show])
  const lastPath = useRef<ParticlePath | undefined>(undefined)
  useEffect(() => {
    if (particlePath?.reveal && lastPath.current !== particlePath) {
      if (display.cut) {
        project({ ...display, cut: undefined })
        report(undefined)
        camera.current = surfacePose.current
        choose([])
        epoch.current++
      }
      setStyle(current => ({ ...current, visible: true, edges: display.cut ? surfaceEdges.current : current.edges }))
    }
    lastPath.current = particlePath
  }, [particlePath, display])
  const previousLocation = useRef(nodeLocation)
  useEffect(() => {
    if (nodeLocation && previousLocation.current !== nodeLocation &&
      (display.cut || display.mirrored || display.deformation)) {
      project({ ...layer, cut: undefined, mirrored: undefined, deformation: undefined })
      report(undefined)
      choose([])
      camera.current = undefined
      epoch.current++
      setStyle(current => ({ ...current, edges: surfaceEdges.current, visible: true, mode: 'Temperature' }))
    }
    previousLocation.current = nodeLocation
  }, [nodeLocation, display, layer])
  // Keep the canvas and VTK session for this archive. Reset the plot controls
  // and references before accepting any frames for a different quantity.
  const quantity = plotQuantity(layer.source)
  const sequence = useMemo(() => {
    const source = display.source
    if (!series || !source || source.difference || source.temporal) return
    const frames = selectedFrames(series, source)
    const timeline = playback(frames, source)
    if (timeline) return {frames, timeline}
  }, [series, display.source])
  const previousQuantity = useRef(quantity)
  useLayoutEffect(() => {
    if (quantity === previousQuantity.current) return
    previousQuantity.current = quantity
    epoch.current++
    camera.current = restore?.camera
    surfacePose.current = wholeMeshPose.current = undefined
    surfaceEdges.current = style.edges
  }, [quantity, restore, style.edges])
  if (plotQuantity(display.source) !== quantity) {
    project(initialDisplay())
    setStyle(initialAppearance())
    setPose(restore?.camera)
    capture(undefined)
    choose([])
    report(undefined)
  } else if (display.source?.quantity.frame !== layer.source?.quantity.frame) {
    project({ ...layer, cut: display.cut, deformation: display.deformation, volume: display.volume })
    report(undefined)
    choose([])
  }
  function snapshotView(): ResultView {
    const { palette, limits, centerK, axes, edges, divisions, contourLevels, flow, volumeStyle } = style
    return { layer: display, camera: camera.current, style: { palette, limits, centerK, axes, edges, divisions, contourLevels, flow, volumeStyle },
      animation, annotation: marker,
      annotationRef: marker === savedLocation && !clearedLocation ? matchingView?.annotationRef : undefined }
  }
  useEffect(() => {
    if (display.source && manifest) save?.(snapshotView())
  }, [display, manifest, style, poseKey, save, animation, marker, matchingView?.annotationRef, clearedLocation])
  return (
    <>
      <PlotControls
        meshRuns={meshRuns}
        meshReference={meshReference}
        pinMesh={pinMesh && (reference => pinMesh(reference && { ...reference, camera: camera.current }))}
        key={quantity}
        playback={sequence && display.source && !display.volume && <FramePlayer frames={sequence.frames} series={sequence.timeline} active={display.source}
          loaded={!!manifest} change={changeFrame} capture={capture} layer={display} style={style} fixed={Array.isArray(style.limits)}
          options={animation} remember={saveAnimation}
          limits={limits => setStyle(current => ({...current, limits}))} />}
        client={client}
        layer={display}
        camera={pose}
        openSavedPlot={openSavedPlot}
        savedPlotChanged={savedPlotChanged}
        manifest={manifest}
        style={{ ...style, nodeLocation: marker }}
        flow={style.flow}
        setFlow={flow => setStyle(current => ({ ...current, flow }))}
        volumeStyle={style.volumeStyle}
        setVolumeStyle={volumeStyle => setStyle(current => ({ ...current, volumeStyle }))}
        divisions={style.divisions}
        contourLevels={style.contourLevels}
        setContours={(divisions, contourLevels) => setStyle(current => ({ ...current, divisions, contourLevels }))}
        geometry={close}
        highlightQuality={(qualityFocus) => {
          if (isQuality(display.metric)) setStyle((current) => ({ ...current, qualityFocus }))
        }}
        update={({ scale, ...options }) => {
          if (options.mirrored !== undefined) {
            camera.current = undefined
            setPose(undefined)
            project({ ...display, mirrored: options.mirrored })
            report(undefined)
            choose([])
            epoch.current++
            return
          }
          if ('deformation' in options && manifest?.surface === 'domain' && !!options.deformation !== !!display.deformation) {
            if (options.deformation) {
              wholeMeshPose.current = camera.current
              camera.current = undefined
            } else {
              camera.current = wholeMeshPose.current
              wholeMeshPose.current = undefined
            }
            setPose(camera.current)
          }
          if (!display.source && options.cut?.normal.join() !== display.cut?.normal.join()) {
            // Keep the camera for the uncut mesh separately from the isolated cell view.
            if (!display.cut) surfacePose.current = display.qualityBins ? wholeMeshPose.current : camera.current
            camera.current = options.cut || options.qualityBins ? undefined : surfacePose.current
            wholeMeshPose.current = options.cut ? undefined : surfacePose.current
          } else if (options.qualityBins && !display.qualityBins) {
            wholeMeshPose.current = camera.current
            camera.current = undefined
          } else if (!options.qualityBins && display.qualityBins) {
            camera.current = wholeMeshPose.current
            wholeMeshPose.current = undefined
          }
          if (!display.cut && !display.metric) surfaceEdges.current = style.edges
          const sectionsMoved = (options.cut?.additional || display.cut?.additional) &&
            (String(options.cut?.additional) !== String(display.cut?.additional) ||
             JSON.stringify(options.cut?.additionalNormals) !== JSON.stringify(display.cut?.additionalNormals) ||
             options.cut?.position !== display.cut?.position)
          if (display.source && (options.cut?.normal.join() !== display.cut?.normal.join() ||
              sectionsMoved ||
              (options.cut?.level != null) !== (display.cut?.level != null))) {
            if (!display.cut) surfacePose.current = camera.current
            camera.current = options.cut ? undefined : surfacePose.current
            setPose(camera.current)
          }
          const next = {
            ...layer,
            cut: undefined,
            volume: undefined,
            deformation: options.cut || options.volume ? undefined : display.deformation,
            ...options,
          }
          project(next)
          if (sceneKey(display) !== sceneKey(next)) report(undefined)
          choose([])
          epoch.current++
          setStyle({
            ...initialStyle,
            divisions: style.divisions,
            contourLevels: style.contourLevels,
            flow: style.flow,
            volumeStyle: style.volumeStyle,
            limits: style.limits,
            palette: style.palette,
            centerK: style.centerK,
            ...scale,
            mode: layer.source || options.metric ? 'Temperature' : 'Mesh',
            axes: style.axes,
            edges: options.cut ? !!(options.cut.contours || options.cut.outline)
              : !options.metric && surfaceEdges.current,
          })
        }}
      />
      <Viewport
        client={client}
        current={base}
        layer={display}
        epoch={epoch}
        camera={camera}
        selected={ids}
        onScene={report}
        requestFrame={requestFrame}
        seriesLimits={sequence?.timeline.limits}
        onPick={(_, hits, intent) => choose(combine(ids, hits, intent))}
        inspectOwner={owner}
        describeOwner={(id) => id.slice(0, 8)}
        setCamera={(c) => {
          camera.current = c
          if (display.source) setPose(c)
          else rememberMesh?.(snapshotView())
        }}
        clearLocation={() => { clearSavedLocation(location); clearLocation() }}
        analyzePoint={display.source && !display.source.difference && !display.source.temporal && evaluation ? (start_m, end_m) => {
          const source = display.source!
          const { run, artifact, revision, mesh_hash, quantity } = source
          onAnalyze({
            title: fieldTitle(source) + (end_m ? ' · line profile' : ' · point probe'),
            spec: {
              kind: 'profile', start_m, end_m, count: 65,
              source: {
                run, artifact, revision, mesh: mesh_hash, ...evaluation,
                frame: quantity.study === 'stationary' ? undefined : quantity.frame,
              },
            },
          })
        } : undefined}
        style={{ ...style, particlePath, streamlines: display.cut || display.volume || display.deformation || display.mirrored
          ? undefined : streamlines, nodeLocation: marker }}
        setStyle={setStyle}
        record={!!layer.source || !!display.metric}
        geometry={close}
      />
    </>
  )
}
