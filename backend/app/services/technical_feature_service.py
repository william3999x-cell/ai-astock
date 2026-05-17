"""Technical indicator computation service."""

import math
from statistics import stdev
from app.models.market import DailyMarketBar
from app.models.technical import TechnicalFeatureDaily

SQRT_252 = math.sqrt(252.0)


def _sma(values: list[float], window: int) -> float | None:
    if len(values) < window:
        return None
    return sum(values[-window:]) / window


def _wilder(prev: float, value: float, period: int) -> float:
    return (prev * (period - 1) + value) / period


def compute_features(
    stock_code: str,
    bars: list[DailyMarketBar],
) -> list[TechnicalFeatureDaily]:
    if not bars:
        return []
    sorted_bars = sorted(bars, key=lambda b: b.trade_date)
    adjust_type = sorted_bars[0].adjust_type or "qfq"

    closes = [b.close for b in sorted_bars]
    highs = [b.high for b in sorted_bars]
    lows = [b.low for b in sorted_bars]
    volumes = [b.volume for b in sorted_bars]
    amounts = [b.amount for b in sorted_bars]
    n = len(sorted_bars)

    # Daily returns in decimal form (change / prev_close, for volatility std)
    pct_changes = [None] * n
    for i in range(1, n):
        if closes[i - 1] != 0:
            pct_changes[i] = (closes[i] - closes[i - 1]) / closes[i - 1]

    # Gains/losses (absolute) for RSI
    gains = [0.0] * n
    losses = [0.0] * n
    for i in range(1, n):
        chg = closes[i] - closes[i - 1]
        if chg > 0:
            gains[i] = chg
        elif chg < 0:
            losses[i] = -chg

    # True Range for ATR
    tr = [0.0] * n
    for i in range(n):
        if i == 0:
            tr[i] = highs[i] - lows[i]
        else:
            tr[i] = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )

    results: list[TechnicalFeatureDaily] = []
    rsi_avg_gain: float | None = None
    rsi_avg_loss: float | None = None
    atr_value: float | None = None

    for i in range(n):
        bar = sorted_bars[i]
        feat = TechnicalFeatureDaily(
            stock_code=stock_code,
            trade_date=bar.trade_date,
            adjust_type=adjust_type,
        )

        # Moving averages
        feat.ma5 = _sma(closes[:i + 1], 5)
        feat.ma10 = _sma(closes[:i + 1], 10)
        feat.ma20 = _sma(closes[:i + 1], 20)
        feat.ma60 = _sma(closes[:i + 1], 60)

        # Daily change percentage
        if i == 0 or pct_changes[i] is None:
            feat.change_pct = None
        else:
            feat.change_pct = pct_changes[i] * 100.0

        # Amount (pass-through from bar)
        feat.amount = amounts[i]

        # Turnover rate (not computed from daily bars)
        feat.turnover_rate = None

        # Volume ratio: current volume / 5-day average volume
        if i >= 4:
            avg_vol = sum(volumes[i - 4:i + 1]) / 5.0
            feat.volume_ratio = volumes[i] / avg_vol if avg_vol != 0 else None
        else:
            feat.volume_ratio = None

        # 20-day annualized volatility
        if i >= 20:
            window_rets = pct_changes[i - 19:i + 1]
            valid_rets = [r for r in window_rets if r is not None]
            if len(valid_rets) >= 2:
                feat.volatility = stdev(valid_rets) * SQRT_252
            else:
                feat.volatility = None
        else:
            feat.volatility = None

        # ATR14
        if i == 13:
            atr_value = sum(tr[:14]) / 14.0
        elif i > 13 and atr_value is not None:
            atr_value = _wilder(atr_value, tr[i], 14)
        if i >= 13 and atr_value is not None:
            feat.atr14 = atr_value
        else:
            feat.atr14 = None

        # RSI14 (Wilder smoothing)
        if i == 14:
            rsi_avg_gain = sum(gains[1:15]) / 14.0
            rsi_avg_loss = sum(losses[1:15]) / 14.0
        elif i > 14 and rsi_avg_gain is not None and rsi_avg_loss is not None:
            rsi_avg_gain = _wilder(rsi_avg_gain, gains[i], 14)
            rsi_avg_loss = _wilder(rsi_avg_loss, losses[i], 14)

        if i >= 14 and rsi_avg_gain is not None and rsi_avg_loss is not None:
            if rsi_avg_gain == 0 and rsi_avg_loss == 0:
                feat.rsi14 = 50.0
            elif rsi_avg_loss == 0:
                feat.rsi14 = 100.0
            elif rsi_avg_gain == 0:
                feat.rsi14 = 0.0
            else:
                rs = rsi_avg_gain / rsi_avg_loss
                feat.rsi14 = 100.0 - 100.0 / (1.0 + rs)
        else:
            feat.rsi14 = None

        results.append(feat)

    return results


def compute_features_batch(
    stock_bars: dict[str, list[DailyMarketBar]],
) -> dict[str, list[TechnicalFeatureDaily]]:
    return {code: compute_features(code, bars) for code, bars in stock_bars.items()}
