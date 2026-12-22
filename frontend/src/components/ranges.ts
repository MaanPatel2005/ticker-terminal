/** Chart time ranges shown under every chart. */
export const RANGES = ['1D', '1W', '1M', '3M', 'YTD', '1Y', 'ALL'] as const
export type Range = (typeof RANGES)[number]
