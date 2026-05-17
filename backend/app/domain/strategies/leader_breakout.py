"""Leader breakthrough strategy.

Scores stocks making new highs with volume confirmation.
Looks for:
  - close near day high
  - volume > 1.5 x 20-day volume average
  - price above MA20 and MA60
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class LeaderBreakoutStrategy(BaseStrategy):
    name = "leader_breakout"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.close_to_high_ratio = self.config.get("close_to_high_ratio", 0.98)
        self.volume_ma_period = self.config.get("volume_ma_period", 20)
        self.volume_ratio_threshold = self.config.get("volume_ratio_threshold", 1.5)
        self.score_close_high = self.config.get("score_close_high", 0.30)
        self.score_volume_surge = self.config.get("score_volume_surge", 0.30)
        self.score_above_ma20 = self.config.get("score_above_ma20", 0.20)
        self.score_above_ma60 = self.config.get("score_above_ma60", 0.20)

    # ------------------------------------------------------------------
    def score(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> dict:
        if len(bars) < self.volume_ma_period + 1 or len(features) < 1:
            return self._empty("insufficient data")

        latest_bar = bars[-1]
        latest_feat = features[-1]

        # -- condition checks --
        near_high = latest_bar.close >= latest_bar.high * self.close_to_high_ratio

        # Volume vs 20-day MA (exclude today)
        recent_volumes = [b.volume for b in bars[-(self.volume_ma_period + 1) : -1]]
        avg_volume = sum(recent_volumes) / len(recent_volumes) if recent_volumes else 0
        volume_surge = (
            avg_volume > 0
            and latest_bar.volume > avg_volume * self.volume_ratio_threshold
        )

        above_ma20 = latest_feat.ma20 is not None and latest_bar.close > latest_feat.ma20
        above_ma60 = latest_feat.ma60 is not None and latest_bar.close > latest_feat.ma60

        # -- score --
        score = self.score_above_ma60 if above_ma60 else 0.0
        if above_ma20:
            score += self.score_above_ma20
        if near_high:
            score += self.score_close_high
        if volume_surge:
            score += self.score_volume_surge

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        if near_high:
            reasons.append(f"close near day high (close={latest_bar.close:.2f} high={latest_bar.high:.2f})")
        if volume_surge:
            ratio = latest_bar.volume / avg_volume if avg_volume > 0 else 0
            reasons.append(f"volume surge {ratio:.1f}x 20d avg")
        if above_ma20:
            reasons.append(f"price above MA20 ({latest_feat.ma20:.2f})")
        if above_ma60:
            reasons.append(f"price above MA60 ({latest_feat.ma60:.2f})")

        # -- risk tags --
        risk_tags = []
        if near_high and volume_surge:
            risk_tags.append("chase_high")
        if latest_bar.close >= latest_bar.high * 0.995:
            risk_tags.append("near_limit_up")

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
