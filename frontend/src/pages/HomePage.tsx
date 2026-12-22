export function HomePage() {
  return (
    <section>
      <h1 className="text-xl font-semibold">Welcome to Ticker Terminal</h1>
      <p className="mt-2 max-w-2xl text-sm text-muted">
        A personal market terminal for learning trading, finance, and full-stack engineering. Data
        is free and delayed. This is not financial advice.
      </p>
      <div className="mt-6 grid max-w-2xl grid-cols-3 gap-3">
        {['Quotes & charts', 'Paper trading', 'Screener & alerts'].map((title) => (
          <div key={title} className="rounded border border-border bg-surface p-4">
            <div className="text-sm font-medium">{title}</div>
            <div className="num mt-1 text-xs text-muted">coming soon</div>
          </div>
        ))}
      </div>
    </section>
  )
}
