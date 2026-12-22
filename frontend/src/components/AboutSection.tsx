import { useState } from 'react'

import type { CompanyProfile } from '../api/company'
import { formatCompact, formatNumber, formatPercentValue } from '../lib/format'
import { HelpTip } from './HelpTip'

/** Company or fund description plus a few facts. */
export function AboutSection({ profile }: { profile: CompanyProfile }) {
  const [expanded, setExpanded] = useState(false)
  const long = (profile.description?.length ?? 0) > 320

  const facts: { label: string; value: React.ReactNode }[] =
    profile.type === 'etf'
      ? [
          { label: 'Category', value: profile.category ?? '—' },
          {
            label: 'Expense ratio',
            value: (
              <span className="inline-flex items-center gap-1">
                {formatPercentValue(profile.stats.expense_ratio)}
                <HelpTip term="expense_ratio" />
              </span>
            ),
          },
          {
            label: 'Fund assets',
            value: (
              <span className="inline-flex items-center gap-1">
                {formatCompact(profile.stats.fund_assets, { dollars: true })}
                <HelpTip term="fund_assets" />
              </span>
            ),
          },
        ]
      : [
          {
            label: 'Sector',
            value: (
              <span className="inline-flex items-center gap-1">
                {profile.sector ?? '—'} <HelpTip term="sector" />
              </span>
            ),
          },
          { label: 'Industry', value: profile.industry ?? '—' },
          { label: 'Employees', value: formatNumber(profile.employees, 0) },
          { label: 'Headquarters', value: profile.headquarters ?? '—' },
        ]

  return (
    <section aria-labelledby="about" className="mt-12">
      <h2 id="about" className="text-xl font-medium">
        About
      </h2>
      {profile.description && (
        <div className="mt-3 max-w-3xl">
          <p className={`text-[15px] text-secondary ${expanded || !long ? '' : 'line-clamp-3'}`}>
            {profile.description}
          </p>
          {long && (
            <button
              type="button"
              onClick={() => setExpanded((e) => !e)}
              className="mt-1 text-sm text-text underline decoration-hairline-strong underline-offset-4 hover:decoration-text"
            >
              {expanded ? 'Show less' : 'Show more'}
            </button>
          )}
        </div>
      )}
      <dl className="mt-6 grid grid-cols-2 gap-x-8 gap-y-5 sm:grid-cols-4">
        {facts.map((fact) => (
          <div key={fact.label}>
            <dt className="text-sm text-secondary">{fact.label}</dt>
            <dd className="num mt-1 text-[15px]">{fact.value}</dd>
          </div>
        ))}
        {profile.website && (
          <div>
            <dt className="text-sm text-secondary">Website</dt>
            <dd className="mt-1 truncate text-[15px]">
              <a
                href={profile.website}
                target="_blank"
                rel="noopener noreferrer"
                className="underline decoration-hairline-strong underline-offset-4 hover:decoration-text"
              >
                {profile.website.replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')}
              </a>
            </dd>
          </div>
        )}
      </dl>
    </section>
  )
}
