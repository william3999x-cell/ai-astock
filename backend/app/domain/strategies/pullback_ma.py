"""Pullback-to-MA strategy.

Scores stocks pulling back to MA20 support after an uptrend.
Looks for:
  - price near MA20 (within 3 %)
  - previous uptrend (close above MA20 in most of the prior N days)
  - volume contraction on pullback
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class PullbackMAStrategy(BaseStrategy):
    name = "pullback_ma"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.ma_distance_pct = self.config.get("ma_distance_pct", 0.03)
        self.max_volume_ratio = self.config.get("max_volume_ratio", 0.8)
        self.uptrend_lookback = self.config.get("uptrend_lookback", 10)
        self.score_near_ma20 = self.config.get("score_near_ma20", 0.40)
        self.score_contraction = self.config.get("score_contraction", 0.30)
        self.score_uptrend = self.config.get("score_uptrend", 0.30)

    # ------------------------------------------------------------------
    def score(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> dict:
        if len(bars) < self.uptrend_lookback + 1 or len(features) < 1:
            return self._empty("insufficient data")

        latest_feat = features[-1]
        latest_bar = bars[-1]

        if latest_feat.ma20 is None:
            return self._empty("MA20 not available")

        # -- Price near MA20 --
        ma20 = latest_feat.ma20
        distance = abs(latest_bar.close - ma20) / ma20
        near_ma20 = distance <= self.ma_distance_pct

        # -- Volume contraction --
        vol_ratio = latest_feat.volume_ratio
        contraction = vol_ratio is not None and 0 < vol_ratio <= self.max_volume_ratio

        # -- Previous uptrend (close above MA20) --
        paired = list(zip(bars, features))
        recent_pairs = paired[-(self.uptrend_lookback + 1) : -1]  # exclude today
        uptrend_days = sum(
            1 for b, f in recent_pairs if f.ma20 is not None and b.close > f.ma20
        )
        uptrend_ratio = uptrend_days / len(recent_pairs) if recent_pairs else 0.0
        in_uptrend = uptrend_ratio >= 0.7  # >= 70 % of prior days above MA20

        # -- score --
        score = 0.0
        if near_ma20:
            score += self.score_near_ma20
        if contraction:
            score += self.score_contraction
        if in_uptrend:
            score += self.score_uptrend

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        if near_ma20:
            reasons.append(f"price near MA20 (distance {distance:.2%})")
        if contraction:
            reasons.append(f"volume contraction (ratio {vol_ratio:.2f}x)")
        if in_uptrend:
            reasons.append(
                f"prior uptrend ({uptrend_days}/{len(recent_pairs)} days above MA20)"
            )

        # -- risk tags --
        risk_tags = []
        if near_ma20 and not contraction:
            risk_tags.append("support_test")
        if not in_uptrend:
            risk_tags.append("trend_uncertain")

        return self._result(score, reasons, risk_tags)

    # ------------------------------------------------------------------
    #  helpers
    # ------------------------------------------------------------------
    def _empty(self, reason: str) -> dict:
        return {"score": 0.0, "signal_type": "hold", "reasons": [reason], "risk_tags": []}

    def _result(self, score: float, reasons: list, risk_tags: list) -> dict:
        if score >= 0.65:
            st = "buy_watch"
        elif score >= 0.40:
            st = "hold"
        else:
            st = "hold"
        return {"score": round(score, 4), "signal_type": st, "reasons": reasons, "risk_tags": risk_tags}
