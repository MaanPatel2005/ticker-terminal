/**
 * The ETF that tracks each index, so an index card can open a chartable page.
 * Each fund must track the same index as the quote shown on the card.
 */
export const INDEX_ETF: Record<string, string> = {
  '^GSPC': 'SPY', // S&P 500
  '^IXIC': 'ONEQ', // Nasdaq Composite (QQQ tracks the Nasdaq-100, a different index)
  '^DJI': 'DIA', // Dow Jones Industrial Average
  '^RUT': 'IWM', // Russell 2000
}
