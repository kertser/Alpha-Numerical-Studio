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
      Array.isArray(guide?.steps) &&
      guide.steps.every((s: unknown) => typeof s === 'string') &&
      ['title', 'physics', 'objective', 'expected', 'category'].every((k) => typeof guide[k] === 'string')
    ) {
      return guide
    }
  } catch {
    // A missing or mismatched Manager guide must never block opening the project.
  }
}

export function TutorialGuide({ guide, children }: { guide: Guide; children: ReactNode }) {
  return (
    <section className="tutorial-guide" aria-label="Tutorial guide">
      <small>
        {guide.category} · {guide.physics}
      </small>
      <h2>{guide.title}</h2>
      <p>{guide.objective}</p>
      <nav aria-label="Tutorial tools">{children}</nav>
      <h3>Procedure</h3>
      <ol>
        {guide.steps.map((step, i) => (
          <li key={i}>{step}</li>
        ))}
      </ol>
      <h3>Expected result with original inputs</h3>
      <p>{guide.expected}</p>
    </section>
  )
}
