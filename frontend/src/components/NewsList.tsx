import { ExternalLink } from 'lucide-react'

import type { NewsItem } from '../api/company'
import { formatRelative } from '../lib/format'

interface Props {
  items: NewsItem[] | undefined
  isError: boolean
  isPending: boolean
}

/** Headlines with source and age. Each opens the publisher's article in a new tab. */
export function NewsList({ items, isError, isPending }: Props) {
  if (isPending) {
    return (
      <ul aria-label="Loading news" className="divide-y divide-hairline">
        {Array.from({ length: 4 }, (_, i) => (
          <li key={i} className="py-4">
            <span className="block h-4 w-3/4 rounded bg-raised" />
            <span className="mt-2 block h-3 w-32 rounded bg-raised" />
          </li>
        ))}
      </ul>
    )
  }
  if (isError || !items?.length) {
    return (
      <p className="py-4 text-sm text-muted">
        Headlines are unavailable right now. A free Finnhub key in{' '}
        <code className="font-mono text-xs">backend/.env</code> adds a second news source
      </p>
    )
  }
  return (
    <ul className="divide-y divide-hairline">
      {items.map((item) => (
        <li key={item.id}>
          <a
            href={item.url}
            target="_blank"
            rel="noopener noreferrer"
            className="group -mx-3 block rounded-lg px-3 py-4 transition-colors duration-150 ease-soft hover:bg-raised"
          >
            <span className="flex items-start gap-2 text-[15px] leading-snug">
              <span className="flex-1">{item.headline}</span>
              <ExternalLink
                size={14}
                strokeWidth={1.5}
                aria-hidden
                className="mt-1 shrink-0 text-muted opacity-0 transition-opacity duration-150 group-hover:opacity-100"
              />
            </span>
            <span className="mt-1 block font-mono text-xs text-muted">
              {item.source} · {formatRelative(new Date(item.published_at))}
            </span>
          </a>
        </li>
      ))}
    </ul>
  )
}
