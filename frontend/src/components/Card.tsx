import type { ReactNode } from 'react'

interface Props {
  title?: string
  children: ReactNode
  className?: string
}

/** Soft rounded container used for side panels and secondary content. */
export function Card({ title, children, className = '' }: Props) {
  return (
    <section className={`rounded-2xl border border-border bg-canvas p-5 ${className}`}>
      {title && <h2 className="mb-3 text-base font-semibold">{title}</h2>}
      {children}
    </section>
  )
}
