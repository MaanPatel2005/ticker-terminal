import { Link } from 'react-router'

/** Wordmark plus a flat OHLC-bar glyph (open tick left, close tick right). */
export function Logo() {
  return (
    <Link
      to="/"
      aria-label="Ticker Terminal home"
      className="flex shrink-0 items-center gap-2 rounded-md text-text"
    >
      <svg viewBox="0 0 20 20" className="h-5 w-5 text-accent" aria-hidden>
        <path
          d="M10 2.5v15M5 7h5M10 13h5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="square"
        />
      </svg>
      <span className="text-base font-medium">Ticker Terminal</span>
    </Link>
  )
}
