import math

import pandas as pd
import pytest

from app.services import indicators


def values(series: pd.Series) -> list[float | None]:
    return [None if math.isnan(v) else round(v, 4) for v in series]


def test_sma() -> None:
    close = pd.Series([1.0, 2, 3, 4, 5])
    assert values(indicators.sma(close, 3)) == [None, None, 2.0, 3.0, 4.0]


def test_ema_is_seeded_with_the_sma() -> None:
    # span 3 -> alpha 0.5. Seed = SMA(1, 2, 3) = 2, then 4 * 0.5 + 2 * 0.5 = 3, then 4
    close = pd.Series([1.0, 2, 3, 4, 5])
    assert values(indicators.ema(close, 3)) == [None, None, 2.0, 3.0, 4.0]


def test_ema_skips_leading_gaps() -> None:
    close = pd.Series([float("nan"), float("nan"), 1.0, 2, 3, 4])
    assert values(indicators.ema(close, 3)) == [None, None, None, None, 2.0, 3.0]


def test_rsi_seeds_with_simple_averages_like_wilder() -> None:
    # Regression from code review: 14 moves alternating +1/-1 starting with +1.
    # Average gain = average loss = 0.5, so Wilder's first RSI is exactly 50.
    closes = [10.0]
    for i in range(14):
        closes.append(closes[-1] + (1 if i % 2 == 0 else -1))
    result = indicators.rsi(pd.Series(closes), 14)
    assert result.iloc[14] == pytest.approx(50.0)

    # One more +2 move: gain = (0.5 * 13 + 2) / 14, loss = 0.5 * 13 / 14
    closes.append(closes[-1] + 2)
    result = indicators.rsi(pd.Series(closes), 14)
    avg_gain, avg_loss = (0.5 * 13 + 2) / 14, (0.5 * 13) / 14
    assert result.iloc[15] == pytest.approx(100 - 100 / (1 + avg_gain / avg_loss))


def test_rsi_is_50_for_flat_prices() -> None:
    assert (indicators.rsi(pd.Series([5.0] * 20), 14).dropna() == 50).all()


def test_rsi_is_100_when_price_only_rises() -> None:
    close = pd.Series([float(i) for i in range(1, 31)])
    result = indicators.rsi(close, 14).dropna()
    assert len(result) > 0
    assert (result == 100).all()


def test_rsi_is_0_when_price_only_falls() -> None:
    close = pd.Series([float(i) for i in range(30, 0, -1)])
    assert (indicators.rsi(close, 14).dropna() == 0).all()


def test_rsi_stays_between_0_and_100_and_warms_up() -> None:
    close = pd.Series([10, 11, 10.5, 12, 11, 13, 12.5, 12, 14, 13, 15, 14, 16, 15, 17, 16.0])
    result = indicators.rsi(close, 14)
    assert result.iloc[:14].isna().all()
    assert result.dropna().between(0, 100).all()


def test_macd_is_zero_for_flat_prices() -> None:
    out = indicators.macd(pd.Series([50.0] * 40))
    assert set(out) == {"macd", "macd_signal", "macd_hist"}
    assert out["macd"].dropna().abs().max() == pytest.approx(0)
    assert out["macd_hist"].dropna().abs().max() == pytest.approx(0)


def test_bollinger_bands_collapse_on_flat_prices_and_widen_with_volatility() -> None:
    flat = indicators.bollinger(pd.Series([5.0] * 25))
    assert flat["bb_upper"].iloc[-1] == flat["bb_lower"].iloc[-1] == 5.0

    noisy = indicators.bollinger(pd.Series([5.0, 7.0] * 13))
    assert noisy["bb_upper"].iloc[-1] > noisy["bb_middle"].iloc[-1] > noisy["bb_lower"].iloc[-1]


def test_compute_expands_grouped_indicators() -> None:
    out = indicators.compute(pd.Series([float(i) for i in range(60)]), ["sma20", "bbands", "macd"])
    assert set(out) == {
        "sma20",
        "bb_upper",
        "bb_middle",
        "bb_lower",
        "macd",
        "macd_signal",
        "macd_hist",
    }


def test_compute_rejects_unknown_names() -> None:
    with pytest.raises(KeyError):
        indicators.compute(pd.Series([1.0]), ["sma7"])
