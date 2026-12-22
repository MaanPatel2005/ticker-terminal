import type { YieldCurves } from '../api/overview'
import { formatDate } from '../lib/format'

const W = 800
const H = 300
const PAD = { top: 16, right: 56, bottom: 36, left: 16 }

/** Line style per curve: the latest curve carries the accent, older ones step back. */
const STYLE = [
  { stroke: 'var(--accent)', width: 2.5, dash: undefined },
  { stroke: 'var(--secondary)', width: 1.5, dash: undefined },
  { stroke: 'var(--muted)', width: 1.5, dash: '5 4' },
]

/**
 * Treasury yields by maturity (x) for several dates. Maturities are spaced
 * evenly, the way most yield-curve charts draw them, so short tenors stay readable.
 */
export function YieldCurveChart({ data }: { data: YieldCurves }) {
  const tenors = data.curves[0]?.points.map((p) => p.tenor) ?? []
  const values = data.curves.flatMap((c) => c.points.map((p) => p.value)).filter((v) => v != null)
  if (!tenors.length || !values.length) return null

  const lo = Math.floor(Math.min(...values) * 2) / 2 - 0.25
  const hi = Math.ceil(Math.max(...values) * 2) / 2 + 0.25
  const x = (i: number) => PAD.left + (i / (tenors.length - 1)) * (W - PAD.left - PAD.right)
  const y = (v: number) => PAD.top + ((hi - v) / (hi - lo)) * (H - PAD.top - PAD.bottom)
  // Gridlines on every half percent inside the plotted range.
  const first = Math.ceil(lo * 2) / 2
  const ticks = Array.from(
    { length: Math.floor((hi - first) / 0.5) + 1 },
    (_, i) => first + i * 0.5,
  )

  return (
    <figure>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label="Treasury yield curve"
        className="h-auto w-full"
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="var(--hairline)" />
            <text
              x={W - PAD.right + 8}
              y={y(t) + 4}
              fontSize="11"
              fill="var(--muted)"
              className="font-mono"
            >
              {t.toFixed(1)}%
            </text>
          </g>
        ))}
        {tenors.map((t, i) => (
          <text
            key={t}
            x={x(i)}
            y={H - 12}
            fontSize="11"
            textAnchor="middle"
            fill="var(--muted)"
            className="font-mono"
          >
            {t}
          </text>
        ))}
        {[...data.curves].reverse().map((curve, ri) => {
          const style = STYLE[data.curves.length - 1 - ri] ?? STYLE[2]
          const pts = curve.points
            .map((p, i) => (p.value == null ? null : `${x(i)},${y(p.value)}`))
            .filter(Boolean)
            .join(' ')
          return (
            <polyline
              key={curve.label}
              points={pts}
              fill="none"
              stroke={style.stroke}
              strokeWidth={style.width}
              strokeDasharray={style.dash}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
          )
        })}
        {data.curves[0].points.map((p, i) =>
          p.value == null ? null : (
            <circle key={p.tenor} cx={x(i)} cy={y(p.value)} r="3.5" fill="var(--accent)">
              <title>{`${p.tenor}: ${p.value.toFixed(2)}%`}</title>
            </circle>
          ),
        )}
      </svg>
      <figcaption className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {data.curves.map((curve, i) => (
          <span key={curve.label} className="inline-flex items-center gap-2 text-secondary">
            <svg width="20" height="6" aria-hidden>
              <line
                x1="0"
                x2="20"
                y1="3"
                y2="3"
                stroke={STYLE[i]?.stroke}
                strokeWidth={STYLE[i]?.width}
                strokeDasharray={STYLE[i]?.dash}
              />
            </svg>
            {curve.label}{' '}
            <span className="font-mono text-xs text-muted">{formatDate(curve.date)}</span>
          </span>
        ))}
      </figcaption>
    </figure>
  )
}
