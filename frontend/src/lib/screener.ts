import type { ScreenerField, ScreenerFilters } from '../api/screener'
import type { GlossaryTerm } from '../help/glossary'

/**
 * How each filterable field is shown and typed in. `scale` converts the number
 * people type into the API's unit, e.g. market cap in billions of dollars.
 */
export interface FieldSpec {
  field: ScreenerField
  label: string
  unit: string
  scale: number
  term?: GlossaryTerm
}

export const FIELDS: FieldSpec[] = [
  { field: 'market_cap', label: 'Market cap', unit: '$B', scale: 1e9, term: 'market_cap' },
  { field: 'price', label: 'Price', unit: '$', scale: 1 },
  { field: 'pe_ratio', label: 'P/E ratio', unit: 'x', scale: 1, term: 'pe_ratio' },
  { field: 'forward_pe', label: 'Forward P/E', unit: 'x', scale: 1, term: 'forward_pe' },
  { field: 'dividend_yield', label: 'Dividend yield', unit: '%', scale: 1, term: 'dividend_yield' },
  { field: 'beta', label: 'Beta', unit: '', scale: 1, term: 'beta' },
  { field: 'avg_volume', label: 'Avg volume', unit: 'M', scale: 1e6, term: 'avg_volume' },
  { field: 'change_1d', label: 'Change today', unit: '%', scale: 1, term: 'price_change' },
  { field: 'change_1m', label: 'Change 1M', unit: '%', scale: 1, term: 'period_return' },
  { field: 'change_ytd', label: 'Change YTD', unit: '%', scale: 1, term: 'period_return' },
  { field: 'change_1y', label: 'Change 1Y', unit: '%', scale: 1, term: 'period_return' },
  { field: 'from_high', label: 'From 52-week high', unit: '%', scale: 1, term: 'from_high' },
]

export interface Preset {
  id: string
  label: string
  term: GlossaryTerm
  filters: ScreenerFilters
}

/** Common screening strategies as starting points. Each is explained in the glossary. */
export const PRESETS: Preset[] = [
  {
    id: 'large',
    label: 'Mega caps',
    term: 'preset_mega_cap',
    filters: { sectors: [], ranges: { market_cap: { min: 200e9 } } },
  },
  {
    id: 'value',
    label: 'Value',
    term: 'preset_value',
    filters: { sectors: [], ranges: { pe_ratio: { min: 0.01, max: 15 } } },
  },
  {
    id: 'dividend',
    label: 'Dividend',
    term: 'preset_dividend',
    filters: { sectors: [], ranges: { dividend_yield: { min: 3 } } },
  },
  {
    id: 'momentum',
    label: 'Momentum',
    term: 'preset_momentum',
    filters: { sectors: [], ranges: { change_3m: { min: 15 }, from_high: { min: -5 } } },
  },
  {
    id: 'near-high',
    label: 'Near 52-week high',
    term: 'from_high',
    filters: { sectors: [], ranges: { from_high: { min: -2 } } },
  },
  {
    id: 'low-vol',
    label: 'Low volatility',
    term: 'preset_low_volatility',
    filters: { sectors: [], ranges: { beta: { max: 0.7 } } },
  },
]

export const EMPTY_FILTERS: ScreenerFilters = { sectors: [], ranges: {} }

/** Count of active conditions, for the "Clear" button. */
export function activeFilterCount(filters: ScreenerFilters): number {
  const ranges = Object.values(filters.ranges).filter(
    (r) => r && (r.min != null || r.max != null),
  ).length
  return ranges + (filters.sectors.length ? 1 : 0)
}
