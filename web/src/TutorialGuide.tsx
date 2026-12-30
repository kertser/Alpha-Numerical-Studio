import type { ReactNode } from 'react'
import './tutorial-guide.css'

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

export type LessonProgress = { lesson: string; completed: string[] }

export function restoreProgress(guide?: Guide, saved?: LessonProgress): LessonProgress | undefined {
  if (!guide) return
  const completed = saved?.lesson === guide.title && Array.isArray(saved.completed) ? saved.completed : []
  // A revised procedure must not inherit checkmarks by position.
  return { lesson: guide.title, completed: guide.steps.filter(step => completed.includes(step)) }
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
                save({ lesson: guide.title, completed: checked ? completed.filter(s => s !== step) : [...completed, step] })} />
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
