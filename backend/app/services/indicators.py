"""Technical indicators computed from closing prices with pandas.

Conventions match common charting platforms:
- SMA: simple rolling mean.
- EMA: alpha = 2 / (n + 1), seeded with the SMA of the first n values.
- RSI: Wilder's method. The first average gain/loss is a simple mean of the
  first n changes; after that each average is smoothed with alpha = 1 / n.
- MACD: EMA(12) - EMA(26), signal = EMA(9) of MACD, histogram = MACD - signal.
- Bollinger Bands: SMA(20) +/- 2 population standard deviations.
Values are NaN until enough data exists (the "warm-up" period).
"""

import numpy as np
import pandas as pd


def sma(close: pd.Series, window: int) -> pd.Series:
    return close.rolling(window=window, min_periods=window).mean()


def _seeded_smoothing(values: np.ndarray, period: int, alpha: float) -> np.ndarray:
    """Recursive smoothing seeded with the mean of the first `period` valid values.

    Leading NaNs are skipped, so this also works on a series that is itself an
    indicator with a warm-up (like the MACD line feeding the signal line).
    """
    out = np.full(len(values), np.nan)
    valid = np.flatnonzero(~np.isnan(values))
    if len(valid) < period:
        return out
    first = valid[0]
    seed_end = first + period  # exclusive
    out[seed_end - 1] = values[first:seed_end].mean()
    for i in range(seed_end, len(values)):
        out[i] = alpha * values[i] + (1 - alpha) * out[i - 1]
    return out


def ema(close: pd.Series, span: int) -> pd.Series:
    values = _seeded_smoothing(close.to_numpy(dtype=float), span, 2 / (span + 1))
    return pd.Series(values, index=close.index)


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff().to_numpy(dtype=float)
    gains = np.where(delta > 0, delta, 0.0)
    losses = np.where(delta < 0, -delta, 0.0)
    gains[0] = losses[0] = np.nan  # no change before the first bar

    avg_gain = _seeded_smoothing(gains, period, 1 / period)
    avg_loss = _seeded_smoothing(losses, period, 1 / period)

    with np.errstate(divide="ignore", invalid="ignore"):
        result = 100 - 100 / (1 + avg_gain / avg_loss)
    result = np.where(avg_loss == 0, np.where(avg_gain == 0, 50.0, 100.0), result)
    result = np.where(np.isnan(avg_gain), np.nan, result)
    return pd.Series(result, index=close.index)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> dict[str, pd.Series]:
    line = ema(close, fast) - ema(close, slow)
    signal_line = ema(line, signal)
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
