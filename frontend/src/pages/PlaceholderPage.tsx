interface Props {
  title: string
  phase: number
}

/** Stand-in for pages that later phases will build. */
export function PlaceholderPage({ title, phase }: Props) {
  return (
    <section>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="mt-2 text-sm text-muted">Coming in Phase {phase}. See PLAN.md for details.</p>
    </section>
  )
}
