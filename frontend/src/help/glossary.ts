/**
 * Content for every "?" HelpTip. Each entry explains what a term is, how it is
 * calculated (when that helps), why traders care, and a common pitfall.
 * Keys are typed, so <HelpTip term="..."> fails to compile for a missing entry.
 */

export interface GlossaryEntry {
  title: string
  what: string
  how?: string
  why: string
  watch?: string
}

export const GLOSSARY = {
  price_change: {
    title: 'Price change',
    what: 'How much the price moved over the selected range, in dollars and percent.',
    how: 'For 1D it is the last price minus the previous close. For longer ranges it is the last price minus the first price in the range.',
    why: 'Percent change lets you compare moves across stocks with very different prices.',
    watch: 'A big percent move on a quiet day can come from a single news item. Check the volume.',
  },
  previous_close: {
    title: 'Previous close',
    what: 'The last regular-session price from the prior trading day.',
    why: 'Daily change is measured from it, so it is the reference point most quotes use.',
  },
  open: {
    title: 'Open',
    what: 'The first trade price when the regular session started at 9:30 AM ET.',
    why: 'A gap between the previous close and the open shows how overnight news was received.',
  },
  day_range: {
    title: "Day's range",
    what: 'The lowest and highest prices traded so far in today’s session.',
    why: 'Where the price sits inside the range hints at who is in control today, buyers near the high or sellers near the low.',
  },
  week52_range: {
    title: '52-week range',
    what: 'The lowest and highest prices over the past year.',
    why: 'Traders watch for prices near a yearly high (strength) or low (weakness), and some screens filter on it.',
    watch: 'A stock near its low is not automatically cheap. It may be falling for a reason.',
  },
  volume: {
    title: 'Volume',
    what: 'The number of shares traded during the session.',
    why: 'Moves on high volume are more convincing because many participants took part.',
    watch: 'Compare to the stock’s usual volume, not to other stocks.',
  },
  market_cap: {
    title: 'Market cap',
    what: 'The total market value of a company’s shares.',
    how: 'Share price × shares outstanding.',
    why: 'It sorts companies into large, mid and small caps, which tend to behave differently.',
    watch: 'Market cap is not the price of buying the whole company. Debt and cash also matter.',
  },
  delayed_data: {
    title: 'Delayed data',
    what: 'Prices here come from free sources and can lag the real market by up to about 15 minutes.',
    why: 'Real-time feeds cost money. Delayed data is fine for learning and for daily charts.',
    watch: 'Paper trades will fill at delayed prices, which is a lesson in slippage on its own.',
  },
  etf: {
    title: 'ETF',
    what: 'An exchange-traded fund: a basket of securities that trades like a single stock.',
    why: 'ETFs like SPY let you buy a whole index or sector in one trade, and they are the usual benchmark for a portfolio.',
    watch: 'Check the expense ratio. Small yearly fees add up over time.',
  },
  sector: {
    title: 'Sector',
    what: 'A group of companies in the same part of the economy, such as technology or energy. The S&P 500 uses 11 GICS sectors.',
    why: 'Money rotates between sectors as the economy changes, so sector moves show what the market is betting on.',
  },
  line_chart: {
    title: 'Line chart',
    what: 'Connects each period’s closing price into one line.',
    why: 'The clearest way to read the trend at a glance.',
  },
  candlestick: {
    title: 'Candlestick',
    what: 'Each candle shows one period’s open, high, low and close (OHLC).',
    how: 'The thick body spans open to close. Thin wicks reach the high and low. Green means it closed above the open, red below.',
    why: 'Candles show how the price got there, not just where it ended, such as a long lower wick when buyers stepped in.',
  },
  sma: {
    title: 'Simple moving average (SMA)',
    what: 'The average closing price over the last N periods, recalculated each period.',
    how: 'SMA 20 = sum of the last 20 closes ÷ 20.',
    why: 'Smooths out noise to show the trend. The 50 and 200-day lines are watched widely, and a price above them is often read as an uptrend.',
    watch: 'Moving averages lag. They confirm a trend after it starts rather than predict it.',
  },
  ema: {
    title: 'Exponential moving average (EMA)',
    what: 'A moving average that gives more weight to recent prices.',
    how: 'Each value = price × k + previous EMA × (1 − k), where k = 2 ÷ (N + 1).',
    why: 'Reacts faster than an SMA of the same length, so short-term traders often prefer it.',
    watch: 'Faster also means more false signals in a choppy market.',
  },
  bollinger: {
    title: 'Bollinger Bands',
    what: 'A 20-period SMA with bands two standard deviations above and below it.',
    why: 'Bands widen when the price is volatile and squeeze when it is calm. A squeeze often comes before a big move.',
    watch:
      'Touching a band is not a sell or buy signal on its own. Strong trends can ride a band for weeks.',
  },
  rsi: {
    title: 'Relative Strength Index (RSI)',
    what: 'A 0 to 100 gauge of how strong recent gains are compared to recent losses, usually over 14 periods.',
    how: 'RSI = 100 − 100 ÷ (1 + average gain ÷ average loss), using Wilder’s smoothing.',
    why: 'Above 70 is often called overbought and below 30 oversold, which can flag a stretched move.',
    watch: 'In a strong trend RSI can stay above 70 or below 30 for a long time.',
  },
  macd: {
    title: 'MACD',
    what: 'Moving Average Convergence Divergence: the gap between a 12 and a 26-period EMA, plus a 9-period signal line.',
    how: 'MACD = EMA 12 − EMA 26. Signal = EMA 9 of MACD. The bars are MACD − signal.',
    why: 'Crossovers of the MACD and signal lines are a common momentum signal, and the bars show momentum growing or fading.',
    watch: 'It is built from moving averages, so it lags too.',
  },
} satisfies Record<string, GlossaryEntry>

export type GlossaryTerm = keyof typeof GLOSSARY
