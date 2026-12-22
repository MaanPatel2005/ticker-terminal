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
  pe_ratio: {
    title: 'P/E ratio',
    what: 'Price-to-earnings: how many dollars investors pay for each dollar of the company’s yearly profit.',
    how: 'Share price ÷ earnings per share over the last 12 months.',
    why: 'A quick way to compare how expensive stocks are. A high P/E usually means investors expect fast growth.',
    watch:
      'Compare within an industry. Software and utilities normally trade at very different P/Es.',
  },
  forward_pe: {
    title: 'Forward P/E',
    what: 'P/E using analysts’ estimate of next year’s earnings instead of last year’s.',
    why: 'A forward P/E well below the trailing P/E means earnings are expected to grow.',
    watch: 'Estimates are guesses and are often revised.',
  },
  eps: {
    title: 'Earnings per share (EPS)',
    what: 'The company’s profit divided by its number of shares.',
    how: 'Net income ÷ shares outstanding. “Diluted” EPS also counts options and convertibles that could become shares.',
    why: 'Earnings growth per share is what tends to drive a stock price over the long run.',
    watch: 'Buybacks raise EPS by shrinking the share count even when profit is flat.',
  },
  dividend_yield: {
    title: 'Dividend yield',
    what: 'Yearly dividends paid per share as a percent of the share price.',
    how: 'Annual dividend per share ÷ share price × 100.',
    why: 'Shows how much cash income a stock pays you while you hold it.',
    watch: 'A very high yield can mean the price fell because a dividend cut is expected.',
  },
  beta: {
    title: 'Beta',
    what: 'How much a stock tends to move compared with the whole market.',
    how: 'A beta of 1 moves with the market, 1.5 moves about 50% more, 0.5 about half as much.',
    why: 'A quick read on risk: high-beta stocks swing harder in both directions.',
    watch: 'It is based on past prices and can change.',
  },
  avg_volume: {
    title: 'Average volume',
    what: 'The typical number of shares traded per day, usually over the last three months.',
    why: 'The baseline for judging whether today’s volume is unusual. Higher volume also means easier buying and selling.',
  },
  expense_ratio: {
    title: 'Expense ratio',
    what: 'The yearly fee an ETF charges, as a percent of the money you have invested.',
    why: 'Fees come straight out of your return every year, so lower is better for similar funds.',
  },
  fund_assets: {
    title: 'Fund assets',
    what: 'The total market value of everything an ETF holds.',
    why: 'Larger funds tend to trade more easily and are less likely to close.',
  },
  income_statement: {
    title: 'Income statement',
    what: 'Shows revenue, costs, and profit over a period, a quarter or a year.',
    why: 'Answers “is this business growing, and is it profitable?”',
  },
  balance_sheet: {
    title: 'Balance sheet',
    what: 'A snapshot of what a company owns (assets) and owes (liabilities) on one date.',
    how: 'Assets = liabilities + shareholders’ equity.',
    why: 'Shows financial strength: how much cash there is and how much debt.',
  },
  cash_flow_statement: {
    title: 'Cash flow statement',
    what: 'Tracks the actual cash coming in and going out over a period.',
    why: 'Profit includes accounting estimates. Cash flow shows whether the business really produces cash.',
  },
  revenue: {
    title: 'Revenue',
    what: 'Money from selling products and services before any costs. Also called sales or the “top line”.',
    why: 'Revenue growth shows demand for what the company sells.',
  },
  gross_profit: {
    title: 'Gross profit',
    what: 'Revenue minus the direct cost of making what was sold.',
    how: 'Gross margin = gross profit ÷ revenue.',
    why: 'High gross margins leave more room to fund research, marketing, and profit.',
  },
  operating_income: {
    title: 'Operating income',
    what: 'Profit from the core business after operating costs like salaries, research, and marketing.',
    why: 'Shows how profitable the business itself is, before interest and taxes.',
  },
  net_income: {
    title: 'Net income',
    what: 'Profit left after every cost, interest payment, and tax. The “bottom line”.',
    why: 'It is the profit that belongs to shareholders and the basis for EPS and P/E.',
    watch: 'One-off items like asset sales can make a single quarter look unusually good or bad.',
  },
  free_cash_flow: {
    title: 'Free cash flow',
    what: 'Cash from operations minus capital expenditures.',
    how: 'Operating cash flow − capital expenditures.',
    why: 'The cash a company can use for dividends, buybacks, paying down debt, or acquisitions.',
  },
  capex: {
    title: 'Capital expenditures',
    what: 'Cash spent on long-lived assets like factories, equipment, and data centers.',
    why: 'Shows how much the company is reinvesting to grow. Shown as negative because cash leaves the company.',
  },
  shareholders_equity: {
    title: 'Shareholders’ equity',
    what: 'What would be left for shareholders if all assets were sold and all debts paid.',
    how: 'Total assets − total liabilities.',
    why: 'The basis for return on equity and price-to-book ratios.',
    watch: 'Large buybacks can push equity low or even negative at very profitable companies.',
  },
  market_hours: {
    title: 'Market hours',
    what: 'US stock exchanges trade 9:30 AM to 4:00 PM Eastern on weekdays, except market holidays. Pre-market runs from 4:00 AM and after-hours until 8:00 PM.',
    why: 'Prices outside regular hours move on thin volume, so they can jump more than usual.',
  },
  index: {
    title: 'Stock index',
    what: 'A number that tracks the combined price of a group of stocks, like the 500 large companies in the S&P 500.',
    why: 'Indexes are the scoreboard for “the market” and the benchmark most investors compare themselves with.',
    watch: 'You cannot buy an index directly. ETFs like SPY or QQQ track them.',
  },
  vix: {
    title: 'VIX',
    what: 'The Cboe Volatility Index: how much movement options traders expect from the S&P 500 over the next 30 days.',
    why: 'Often called the fear gauge. It tends to rise when stocks fall sharply. Readings around 12 to 20 are calm, above 30 is stressed.',
    watch: 'It measures expected movement in either direction, not which way the market will go.',
  },
  breadth: {
    title: 'Market breadth',
    what: 'How many stocks rose versus fell today.',
    why: 'An index can rise on a few giant companies while most stocks fall. Breadth shows whether a move is broad or narrow.',
  },
  movers: {
    title: 'Top movers',
    what: 'The S&P 500 stocks with the biggest percentage gains and losses since the previous close.',
    why: 'Large moves usually have a story behind them, such as earnings, news, or an analyst call. They are a quick way to see what is driving the day.',
  },
  most_active: {
    title: 'Most active',
    what: 'The stocks with the highest number of shares traded today.',
    why: 'Heavy trading shows where attention and money are flowing.',
    watch: 'Low-priced stocks trade more shares for the same dollar amount.',
  },
  heat_map: {
    title: 'Heat map',
    what: 'Every S&P 500 stock as a tile, grouped by sector and colored by today’s change: green for up, red for down, deeper for bigger moves.',
    why: 'Shows at a glance whether the whole market moved together or only certain sectors.',
  },
  sector_returns: {
    title: 'Sector performance',
    what: 'Returns of the 11 S&P 500 sectors over a period, measured with their SPDR sector ETFs.',
    why: 'Leading sectors hint at what investors expect. Defensive sectors like utilities and staples often lead when investors are cautious.',
  },
  yield_curve: {
    title: 'Yield curve',
    what: 'The interest rates on US Treasury bonds from 1 month to 30 years, plotted from shortest to longest.',
    why: 'Normally longer bonds pay more. The shape shows what bond investors expect for growth, inflation, and Fed policy.',
    watch:
      'When short rates rise above long rates the curve is “inverted”, which has come before many recessions, though with a long and variable delay.',
  },
  yield_spread: {
    title: '10-year minus 2-year spread',
    what: 'The 10-year Treasury yield minus the 2-year yield, in percentage points.',
    why: 'Below zero means the curve is inverted, one of the most watched recession signals.',
  },
  fed_funds: {
    title: 'Fed funds rate',
    what: 'The interest rate banks charge each other overnight, which the Federal Reserve steers to set monetary policy.',
    why: 'It drives borrowing costs across the economy. Higher rates usually weigh on stock valuations, especially growth stocks.',
  },
  cpi: {
    title: 'Inflation (CPI)',
    what: 'How much the prices of a typical basket of consumer goods and services rose versus a year earlier.',
    how: 'Consumer Price Index this month ÷ the same month last year − 1.',
    why: 'The Fed targets about 2% inflation. Higher inflation usually means higher interest rates.',
  },
  unemployment: {
    title: 'Unemployment rate',
    what: 'The share of people in the labor force who are looking for work but do not have a job.',
    why: 'A rising rate can signal a slowing economy. A very low rate can push wages and inflation up.',
  },
  gdp: {
    title: 'Real GDP growth',
    what: 'How fast the economy’s total output grew in a quarter, adjusted for inflation and shown at a yearly pace.',
    why: 'Two negative quarters in a row is a common rule of thumb for a recession.',
    watch: 'First estimates are often revised months later.',
  },
  treasury_10y: {
    title: '10-year Treasury yield',
    what: 'The interest rate the US government pays to borrow for 10 years.',
    why: 'A benchmark for mortgages and corporate loans, and a key input when investors value stocks. Rising yields make stocks comparatively less attractive.',
  },
  paper_trading: {
    title: 'Paper trading',
    what: 'Practice trading with pretend money and real (delayed) prices. Nothing you do here buys or sells real shares.',
    why: 'You can learn how orders, fees, and gains and losses work without risking anything.',
    watch: 'Real trading adds emotions, taxes, and fills that can differ from the quoted price.',
  },
  market_order: {
    title: 'Market order',
    what: 'An order to buy or sell right away at the best available price.',
    why: 'It is the simplest order and almost always fills.',
    watch:
      'You do not control the exact price. Here, orders placed while the market is closed wait and fill at the next open, which can be far from today’s close.',
  },
  buying_power: {
    title: 'Buying power',
    what: 'The cash you can use for new buys.',
    how: 'Cash minus the estimated cost of buy orders that are still waiting to fill.',
    why: 'Keeps you from spending the same cash twice on queued orders.',
  },
  commission: {
    title: 'Commission',
    what: 'A fee charged on each order that fills. Change it in Settings.',
    why: 'Fees eat into returns, especially for small or frequent trades. Many brokers charge $0 today, but fees and spreads still exist elsewhere.',
  },
  account_value: {
    title: 'Account value',
    what: 'Everything the account is worth right now.',
    how: 'Cash + the current market value of all positions.',
    why: 'The number to compare with your starting cash to see how you are doing.',
  },
  total_return: {
    title: 'Total return',
    what: 'How much the account has gained or lost since you started or last reset.',
    how: 'Account value − starting cash, and that as a percent of starting cash.',
    why: 'The overall scorecard. Compare it with what the S&P 500 did over the same time.',
  },
  avg_cost: {
    title: 'Average cost',
    what: 'The average price you paid per share, across every buy.',
    how: 'Total spent on shares (excluding commissions) ÷ shares bought.',
    why: 'Your break-even price. Above it you have a gain, below it a loss.',
  },
  unrealized_pnl: {
    title: 'Unrealized gain/loss',
    what: 'The gain or loss on shares you still own, if you sold them at today’s price.',
    how: '(Current price − average cost) × shares.',
    why: 'It is a paper gain until you sell, so it can still change.',
  },
  realized_pnl: {
    title: 'Realized gain/loss',
    what: 'The gain or loss locked in by selling shares, after commissions.',
    how: '(Sell price − average cost) × shares sold − commission.',
    why: 'Realized gains are what taxes apply to in a real account.',
  },
  order_status: {
    title: 'Order status',
    what: 'Pending: waiting to fill (for example until the market opens). Filled: done. Cancelled: you stopped it. Rejected: it could not fill, for example not enough cash.',
    why: 'Checking your orders tells you what actually happened, which can differ from what you asked for.',
  },
  limit_order: {
    title: 'Limit order',
    what: 'An order that only fills at your price or better: a buy at or below the limit, a sell at or above it.',
    why: 'You control the price you pay. Useful when you want a stock, but only below a certain price.',
    watch: 'If the price never reaches your limit, the order never fills.',
  },
  stop_order: {
    title: 'Stop order',
    what: 'An order that waits until the price crosses your stop price, then becomes a market order. A sell stop below the current price is a “stop-loss”.',
    why: 'Limits how much you can lose on a position without watching the screen all day.',
    watch:
      'Once triggered it fills at the next available price, which can be well past your stop if the price gaps, as it can at the open.',
  },
  time_in_force: {
    title: 'Time in force',
    what: 'How long an order stays active. Day: it expires at the close of the trading session. GTC (good ’til cancelled): it waits until it fills or you cancel it.',
    why: 'A day order cannot surprise you next week; a GTC order keeps working without re-entering it.',
  },
  short_selling: {
    title: 'Short selling',
    what: 'Selling shares you borrowed, hoping to buy them back later for less. You profit if the price falls.',
    how: 'Profit = price you shorted at − price you cover at, times shares, minus commissions.',
    why: 'Lets you bet against a stock or hedge a position you own.',
    watch: 'A price can rise without limit, so losses on a short have no ceiling.',
  },
  cover: {
    title: 'Cover',
    what: 'Buying back shares you sold short, which closes (or shrinks) the short position.',
    why: 'Covering locks in the gain or loss on the short.',
  },
  short_collateral: {
    title: 'Short collateral',
    what: 'Cash set aside while you are short. Here it is 150% of the current value of your short positions.',
    how: 'The proceeds from the short (100%) plus 50% of your own cash, like the US Reg T rule.',
    why: 'Covers the cost of buying the shares back if the price rises. It goes up as the shorted stock rises.',
  },
  benchmark: {
    title: 'Benchmark',
    what: 'What you compare your results with. Here it is SPY, an ETF that tracks the S&P 500, measured over the same period as your account.',
    how: 'Both lines show percent return since you started (or last reset). SPY is measured from its last close before that moment.',
    why: 'Answers the key question for any strategy: would you have done better just buying the index?',
    watch: 'A few days or weeks is mostly noise. Comparisons mean more over months.',
  },
  screener: {
    title: 'Stock screener',
    what: 'A filter over all S&P 500 stocks: set conditions like “P/E below 15” or “dividend yield above 3%” and see which stocks match.',
    how: 'The data is rebuilt every weekday after the close (prices, returns, and fundamentals), so results reflect the last close.',
    why: 'Narrows 500 companies down to a short list worth researching. It is a starting point, not a buy list.',
  },
  period_return: {
    title: 'Return over a period',
    what: 'How much the price changed over the last month, since January 1 (YTD), or over the last year.',
    why: 'Compares recent performance across stocks. Strong recent returns are the basis of momentum strategies.',
    watch: 'Price return only: dividends are not included.',
  },
  from_high: {
    title: 'Distance from the 52-week high',
    what: 'How far the price is below its highest point of the past year. 0% means it is at the high.',
    why: 'Stocks near their highs show strength; stocks far below can be beaten down, cheap, or in trouble.',
  },
  preset_mega_cap: {
    title: 'Mega caps',
    what: 'Companies worth at least $200 billion.',
    why: 'The largest companies drive most of the S&P 500’s moves, because the index weights by market cap.',
  },
  preset_value: {
    title: 'Value screen',
    what: 'Profitable companies with a P/E ratio of 15 or less: cheap relative to their earnings.',
    why: 'Value investing bets that cheap stocks are often mispriced and will catch up.',
    watch: 'A low P/E can be a “value trap” when earnings are about to fall.',
  },
  preset_dividend: {
    title: 'Dividend screen',
    what: 'Stocks with a dividend yield of at least 3%.',
    why: 'Income investors look for steady cash payments on top of price changes.',
    watch: 'Very high yields can signal that a dividend cut is coming.',
  },
  preset_momentum: {
    title: 'Momentum screen',
    what: 'Stocks up at least 15% in three months and within 5% of their 52-week high.',
    why: 'Momentum strategies bet that recent winners keep winning for a while, a pattern seen in many markets.',
    watch: 'Momentum can reverse sharply when the market turns.',
  },
  preset_low_volatility: {
    title: 'Low-volatility screen',
    what: 'Stocks with a beta of 0.7 or less: historically they moved much less than the market.',
    why: 'Defensive investors use them to smooth out swings in a portfolio.',
  },
  price_alert: {
    title: 'Price alert',
    what: 'A notification when a stock reaches a price you set, or moves more than a percent you choose in one day.',
    how: 'Alerts are checked every minute during market hours with delayed prices. Each fires once, then switches off until you re-arm it.',
    why: 'You can plan entries and exits ahead of time instead of watching the screen.',
    watch: 'With delayed data, the price may already be past your level when the alert arrives.',
  },
  forecast: {
    title: 'Forecast',
    what: 'A statistical guess at future values, made only from the series’ own past values.',
    how: 'Four models each project the series forward. Each one is also tested on the past (a backtest) so you can see how wrong it usually is.',
    why: 'Comparing simple and complex models shows how predictable a series really is.',
    watch:
      'Stock prices are close to a random walk: when no model beats “Naive”, that is the expected result, not a bug. This is not investment advice.',
  },
  model_naive: {
    title: 'Naive forecast',
    what: 'Every future value equals the last known value.',
    why: 'It is the benchmark. A model that cannot beat “nothing changes” adds nothing.',
    watch:
      'For stock prices it is very hard to beat, because price changes are mostly unpredictable.',
  },
  model_drift: {
    title: 'Drift forecast',
    what: 'Continues the average change so far: a straight line from the first value to the last, extended.',
    how: 'Slope = (last − first) ÷ (number of steps). The forecast adds one slope per step ahead.',
    why: 'Captures a long-run trend, such as a stock that has risen steadily for a year.',
    watch: 'The trend depends entirely on the start and end points of the history.',
  },
  model_ets: {
    title: 'Exponential smoothing',
    what: 'A weighted average where recent values count more, plus a trend that fades out over time (Holt’s method with a damped trend).',
    how: 'The model learns how fast to forget old data (the level and trend weights) and how quickly the trend dies out (damping).',
    why: 'Adapts to recent changes while not assuming a trend will continue forever.',
    watch: 'It reacts to the latest moves, so one unusual month can shift the whole forecast.',
  },
  model_arima: {
    title: 'ARIMA',
    what: 'AutoRegressive Integrated Moving Average: models each change as a mix of recent changes and recent surprises, plus a steady drift.',
    how: 'Tries ARIMA(p,1,q) for p and q from 0 to 2 and keeps the one with the lowest AIC, a score that rewards fit and penalizes complexity.',
    why: 'Picks up short-term momentum or mean reversion when a series has it.',
    watch: 'More parameters can mean fitting noise. Check whether it beats Naive in the backtest.',
  },
  prediction_interval: {
    title: 'Prediction interval',
    what: 'The shaded range the model expects the actual value to fall inside, here 80% of the time.',
    how: 'Built from the size of the model’s past errors; it widens further ahead because errors add up.',
    why: 'A forecast without a range hides how uncertain it is.',
    watch: 'The range assumes the future behaves like the past. Crises break that assumption.',
  },
  backtest: {
    title: 'Backtest',
    what: 'A replay: pretend it is an earlier date, forecast using only what was known then, and compare with what actually happened.',
    how: 'Repeated at up to five earlier dates (a rolling origin), each one horizon apart, and the errors are averaged.',
    why: 'Fit on the past is easy. Only out-of-sample errors show how a model would really have done.',
    watch: 'Five tests is a small sample: a model can win by luck.',
  },
  mae: {
    title: 'MAE (mean absolute error)',
    what: 'The average size of the forecast error, in the series’ own units (dollars, percentage points).',
    how: 'Average of |actual − forecast| over every backtest step.',
    why: 'Easy to read: “typically off by $9”. The lowest MAE is marked as the best model.',
  },
  rmse: {
    title: 'RMSE (root mean squared error)',
    what: 'Like MAE, but big misses count extra because errors are squared before averaging.',
    how: '√(average of (actual − forecast)²).',
    why: 'If RMSE is much bigger than MAE, the model sometimes misses badly.',
  },
  mape: {
    title: 'MAPE (mean absolute percentage error)',
    what: 'The average error as a percent of the actual value.',
    how: 'Average of |actual − forecast| ÷ |actual| × 100.',
    why: 'Lets you compare accuracy across series with different scales.',
    watch:
      'Undefined when an actual value is zero and misleading near zero, as with yield spreads.',
  },
  interval_coverage: {
    title: 'Interval hit rate',
    what: 'How often the actual value landed inside the 80% prediction interval during the backtest.',
    why: 'Near 80% means the ranges are honest. Much lower means the model is overconfident; close to 100% means the ranges are wider than they need to be.',
    watch:
      'One extreme period, such as the 2020 pandemic jumps in unemployment and GDP, can make the ranges very wide for years afterwards.',
  },
  forecast_skill: {
    title: 'Skill vs naive',
    what: 'How much smaller a model’s error is than the naive forecast’s.',
    how: '1 − (model MAE ÷ naive MAE). +20% means 20% less error; negative means worse than naive.',
    why: 'The fairest single number for “is this model worth using here?”.',
  },
  decomposition: {
    title: 'Trend and seasonality',
    what: 'Splits a series into a slow trend, a pattern that repeats every year (or quarter), and what is left over.',
    how: 'STL (Seasonal-Trend decomposition using Loess). Strength runs from 0 (none) to 1 (dominant): 1 − variance(remainder) ÷ variance(component + remainder).',
    why: 'Shows whether movements are a lasting trend, a regular seasonal swing, or noise.',
    watch:
      'Many official series, such as unemployment, are already seasonally adjusted, so their seasonal part is close to zero.',
  },
} satisfies Record<string, GlossaryEntry>

export type GlossaryTerm = keyof typeof GLOSSARY
