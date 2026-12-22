interface Props {
  title: string
  phase: number
}

/** Stand-in for pages that later phases will build. */
export function PlaceholderPage({ title, phase }: Props) {
  return (
    <section className="max-w-2xl">
      <h1 className="text-4xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-3 text-base text-muted">
        {phase > 0
          ? `Coming in Phase ${phase}. See PLAN.md for details.`
          : "We couldn't find that page."}
      </p>
    </section>
  )
}
