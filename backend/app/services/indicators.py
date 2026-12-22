"""Technical indicators computed from closing prices with pandas.

Conventions match common charting platforms:
- SMA: simple rolling mean.
- EMA: exponential moving average, span-based (alpha = 2 / (n + 1)).
- RSI: Wilder's smoothing (alpha = 1 / n).
- MACD: EMA(12) - EMA(26), signal = EMA(9) of MACD, histogram = MACD - signal.
- Bollinger Bands: SMA(20) +/- 2 population standard deviations.
Values are NaN until enough data exists (the "warm-up" period).
"""

import pandas as pd


def sma(close: pd.Series, window: int) -> pd.Series:
    return close.rolling(window=window, min_periods=window).mean()


def ema(close: pd.Series, span: int) -> pd.Series:
    return close.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss
    result = 100 - 100 / (1 + rs)
    # No losses at all -> RSI is 100 (division by zero above gives NaN/inf).
    result = result.where(avg_loss != 0, 100.0)
    return result.where(avg_gain.notna())


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> dict[str, pd.Series]:
    line = ema(close, fast) - ema(close, slow)
    signal_line = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return {"macd": line, "macd_signal": signal_line, "macd_hist": line - signal_line}


def bollinger(close: pd.Series, window: int = 20, num_std: float = 2.0) -> dict[str, pd.Series]:
    middle = sma(close, window)
    std = close.rolling(window=window, min_periods=window).std(ddof=0)
    return {
        "bb_upper": middle + num_std * std,
        "bb_middle": middle,
        "bb_lower": middle - num_std * std,
    }


# Public indicator names accepted by the API -> the series they produce.
AVAILABLE: dict[str, list[str]] = {
    "sma20": ["sma20"],
    "sma50": ["sma50"],
    "sma200": ["sma200"],
    "ema20": ["ema20"],
    "bbands": ["bb_upper", "bb_middle", "bb_lower"],
    "rsi": ["rsi"],
    "macd": ["macd", "macd_signal", "macd_hist"],
}


def compute(close: pd.Series, names: list[str]) -> dict[str, pd.Series]:
    """Compute the requested indicators. Raises KeyError for unknown names."""
    out: dict[str, pd.Series] = {}
    for name in names:
        if name not in AVAILABLE:
            raise KeyError(name)
        if name.startswith("sma"):
            out[name] = sma(close, int(name[3:]))
        elif name.startswith("ema"):
            out[name] = ema(close, int(name[3:]))
        elif name == "bbands":
            out.update(bollinger(close))
        elif name == "rsi":
            out["rsi"] = rsi(close)
        elif name == "macd":
            out.update(macd(close))
    return out
