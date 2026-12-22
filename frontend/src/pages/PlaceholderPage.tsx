interface Props {
  title: string
  phase: number
}

/** Stand-in for pages that later phases build. */
export function PlaceholderPage({ title, phase }: Props) {
  return (
    <section className="max-w-2xl py-4">
      <h1 className="text-3xl font-medium">{title}</h1>
      <p className="mt-3 text-secondary">
        {phase > 0 ? `Planned for Phase ${phase}` : 'This page does not exist'}
      </p>
    </section>
  )
}
