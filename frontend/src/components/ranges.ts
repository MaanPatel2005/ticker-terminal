/** Chart time ranges. Must match backend app/services/ranges.py. */
export const RANGES = ['1D', '1W', '1M', '3M', 'YTD', '1Y', '5Y', 'ALL'] as const
export type Range = (typeof RANGES)[number]

/** What a change over the range is compared against, in words. */
export const RANGE_LABEL: Record<Range, string> = {
  '1D': 'today',
  '1W': 'past week',
  '1M': 'past month',
  '3M': 'past 3 months',
  YTD: 'year to date',
  '1Y': 'past year',
  '5Y': 'past 5 years',
  ALL: 'all time',
}

export const INTRADAY_RANGES: ReadonlySet<Range> = new Set(['1D', '1W', '1M'])
