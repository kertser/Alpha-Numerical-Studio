import type { Sampling } from './DomainMonitor'
import type { HeatMonitorPlan } from './BoundaryHeatMonitor'
import { PropertyFacts } from './EngineeringForm'
import { describe } from './ScientificChart'

export type Schedule =
  | { kind: 'stationary' | 'modes'; count: number; analysis?: string }
  | { kind: 'frequency'; coordinates: number[] }
  | { kind: 'time'; monitor?: Sampling; heat_monitors?: HeatMonitorPlan[]; coordinates: number[]; interval_s: number; requested_step_s: number; adaptive: boolean }
  | { kind: 'rays' }

export function OutputSchedule({ schedule }: { schedule: Schedule }) {
  switch (schedule.kind) {
    case 'rays':
      return <PropertyFacts rows={[[ 'Saved outputs', 'Ray paths and detector results' ]]} />
    case 'stationary':
      return <PropertyFacts rows={[[ 'Saved outputs', '1 stationary solution' ]]} />
    case 'modes':
      return <PropertyFacts rows={[[ 'Requested outputs', `${schedule.count} ${schedule.analysis === 'buckling'
        ? 'buckling modes' : 'mode shapes'}` ]]} />
    case 'frequency':
      return <PropertyFacts rows={[
        ['Saved outputs', `${schedule.coordinates.length} complex response frames`],
        ['Frequencies', schedule.coordinates.map((hz) => describe(hz)).join(', ') + ' Hz'],
      ]} />
    case 'time': {
      const times = schedule.coordinates
      const plan = schedule.monitor
      return <PropertyFacts rows={[
        ['Saved outputs', `${times.length} frames · ${describe(times[0])} to ${describe(times[times.length - 1])} s`],
        ...(plan ? [
          ['Monitor', plan.field + ' · all domains'] as [string, string],
          ['Scalar samples', plan.count + ' · every ' + describe(plan.interval_s) + ' s'] as [string, string],
        ] : []),
        ...(schedule.heat_monitors ?? []).map(monitor => [monitor.label,
          `${monitor.count} boundary heat samples · every ${describe(monitor.interval_s)} s`] as [string, string]),
        ['Output interval', describe(schedule.interval_s) + ' s'],
        [schedule.adaptive ? 'Requested solver step' : 'Solver step', describe(schedule.requested_step_s) + ' s'],
      ]} />
    }
  }
}
