import { createContext, useContext, useId, useState, type ReactNode } from 'react'
import { ChevronDown, ChevronLeft, ChevronRight, X } from 'lucide-react'
import { createPortal } from 'react-dom'
import type { AnalysisDraft } from './AnalysisWorkbench'
import './tutorial-guide.css'

// The mounted dataset owns source identity and capabilities. The guide only
// hosts its controls, so changing archives cannot retain stale lesson links.
export const LessonActions = createContext<HTMLElement | null>(null)

export function prepareLesson(lesson: AnalysisDraft) {
  const spec = lesson.spec
  const select = spec.kind === 'integral' && (spec.level === 'boundary' || spec.magnetic_force) && !spec.entities.length
  return { ...lesson, evaluateOnOpen: !select }
}

export function LessonPlots({ lessons, revision, open }: {
  lessons: AnalysisDraft[]
  revision: number
  open: (lesson: AnalysisDraft) => void
}) {
  const slot = useContext(LessonActions)
  if (!slot || !lessons.length) return null
  return createPortal(<div className="lesson-plots">
    <b>Selected solution · r{revision}</b>
    <div className="engineering-actions">
      {lessons.map(lesson => {
        const draft = prepareLesson(lesson)
        return <button key={lesson.title} type="button" onClick={() => {
          slot.closest<HTMLElement>('[popover]')?.hidePopover()
          open(draft)
        }}>{lesson.title}{draft.evaluateOnOpen ? '' : '…'}</button>
      })}
    </div>
  </div>, slot)
}

type Guide = {
  title: string
  physics: string
  objective: string
  steps: string[]
  expected: string
  category: string
}

export function readGuide(): Guide | undefined {
  const raw = document.documentElement.dataset.lesson
  if (!raw) return
  try {
    const guide = JSON.parse(raw)
    if (
      Array.isArray(guide?.steps) && guide.steps.length > 0 &&
      guide.steps.every((s: unknown) => typeof s === 'string') &&
      ['title', 'physics', 'objective', 'expected', 'category'].every((k) => typeof guide[k] === 'string')
    ) {
      return guide
    }
  } catch {
    // A missing or mismatched Manager guide must never block opening the project.
  }
}

export type LessonProgress = { lesson: string; completed: string[]; viewing?: string }

export function restoreProgress(guide?: Guide, saved?: LessonProgress): LessonProgress | undefined {
  if (!guide) return
  const completed = saved?.lesson === guide.title && Array.isArray(saved.completed) ? saved.completed : []
  // A revised procedure must not inherit checkmarks by position.
  const viewing = saved?.lesson === guide.title && saved.viewing && guide.steps.includes(saved.viewing)
    ? saved.viewing : undefined
  return { lesson: guide.title, completed: guide.steps.filter(step => completed.includes(step)), viewing }
}

function toggleStep(progress: LessonProgress, step: string) {
  const { completed } = progress
  return { ...progress, viewing: undefined, completed: completed.includes(step)
    ? completed.filter(item => item !== step) : [...completed, step] }
}

// Use the same progress record and the same step texts as the docked guide.
// Looking ahead never checks a step or changes model selection.
export function TutorialStep({ guide, progress, save, mount }: {
  mount: (node: HTMLDivElement | null) => void
  guide: Guide; progress: LessonProgress; save: (progress: LessonProgress) => void
}) {
  const id = useId()
  const [preview, browse] = useState<number>()
  const next = guide.steps.findIndex(step => !progress.completed.includes(step))
  const count = guide.steps.length
  const restored = progress.viewing ? guide.steps.indexOf(progress.viewing) : -1
  const index = preview ?? (restored >= 0 ? restored : next < 0 ? count - 1 : next)
  function visit(index?: number) {
    browse(index)
    save({ ...progress, viewing: index === undefined ? undefined : guide.steps[index] })
  }
  const step = guide.steps[index]
  const checked = progress.completed.includes(step)
  return (
    <>
      <button type="button" className="lesson-trigger" popoverTarget={id}
        title="Review tutorial steps without leaving the current editor">
        {next < 0 ? 'Checked ' + count + '/' + count : 'Step ' + (index + 1) + '/' + count}
        <ChevronDown aria-hidden="true" />
      </button>
      <section id={id} popover="auto" className="tool-options lesson-step" aria-label="Tutorial steps"
        onToggle={event => { if (event.newState === 'closed') browse(undefined) }}>
        <header>
          <b>{guide.title}</b>
          <button type="button" aria-label="Close steps" popoverTarget={id} popoverTargetAction="hide"><X /></button>
        </header>
        <nav aria-label="Browse steps">
          <button type="button" aria-label="Previous step" disabled={index === 0}
            onClick={() => visit(index - 1)}><ChevronLeft /></button>
          <b>Step {index + 1} of {count}</b>
          <button type="button" aria-label="Next step" disabled={index === count - 1}
            onClick={() => visit(index + 1)}><ChevronRight /></button>
        </nav>
        <p aria-live="polite">{step}</p>
        <div className="engineering-actions">
          <label>
            <input type="checkbox" checked={checked} onChange={() => {
              browse(index)
              save(toggleStep(progress, step))
            }} /> Completed
          </label>
          {next >= 0 && index !== next && (
            <button type="button" onClick={() => visit()}>Go to step {next + 1}</button>
          )}
        </div>
        <div ref={mount} />
        <details>
          <summary>Expected result with original inputs</summary>
          <p>{guide.expected}</p>
        </details>
      </section>
    </>
  )
}

export function TutorialGuide({ guide, children, progress, save }: {
  guide: Guide; children: ReactNode; progress: LessonProgress; save: (progress: LessonProgress) => void
}) {
  const { completed } = progress
  const next = guide.steps.findIndex(step => !completed.includes(step))
  return (
    <section className="tutorial-guide" aria-label="Tutorial guide">
      <small>{guide.category} · {guide.physics}</small>
      <h2>{guide.title}</h2>
      <p>{guide.objective}</p>
      <nav aria-label="Tutorial tools">{children}</nav>
      <div className="tutorial-progress">
        <h3>Procedure</h3>
        <span role="status">{completed.length} of {guide.steps.length} checked</span>
      </div>
      <ol>
        {guide.steps.map((step, i) => {
          const checked = completed.includes(step)
          return <li key={i} aria-current={next === i ? 'step' : undefined}>
            <label>
              <input type="checkbox" checked={checked} onChange={() =>
                save(toggleStep(progress, step))} />
              <span><b>{i+1}.</b> {step}</span>
            </label>
          </li>
        })}
      </ol>
      <h3>Expected result with original inputs</h3>
      <p>{guide.expected}</p>
    </section>
  )
}
