"""Volume-strength strategy.

Scores stocks with abnormal volume and positive price strength.
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class VolumeStrengthStrategy(BaseStrategy):
    name = "volume_strength"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.min_volume_ratio = self.config.get("min_volume_ratio", 2.0)
        self.min_change_pct = self.config.get("min_change_pct", 0.01)
        self.score_volume = self.config.get("score_volume", 0.40)
        self.score_change = self.config.get("score_change", 0.30)
        self.score_above_ma10 = self.config.get("score_above_ma10", 0.30)

    # ------------------------------------------------------------------
    def score(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> dict:
        if len(features) < 1:
            return self._empty("insufficient feature data")

        latest_feat = features[-1]
        latest_bar = bars[-1] if bars else None

        # -- condition checks --
        vol_ratio = latest_feat.volume_ratio
        strong_volume = vol_ratio is not None and vol_ratio >= self.min_volume_ratio

        change_pct = latest_feat.change_pct
        positive_change = change_pct is not None and change_pct >= self.min_change_pct

        above_ma10 = (
            latest_bar is not None
            and latest_feat.ma10 is not None
            and latest_bar.close > latest_feat.ma10
        )

        # -- score --
        score = 0.0
        if strong_volume:
            score += self.score_volume
        if positive_change:
            score += self.score_change
        if above_ma10:
            score += self.score_above_ma10

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        if strong_volume:
            reasons.append(f"strong volume ratio {vol_ratio:.2f}x")
        if positive_change:
            reasons.append(f"positive change {change_pct:.2%}")
        if above_ma10:
            reasons.append(f"price above MA10 ({latest_feat.ma10:.2f})")

        # -- risk tags --
        risk_tags = []
        if change_pct is not None and change_pct > 0.05:
            risk_tags.append("chase_high")
        if vol_ratio is not None and vol_ratio > 4.0:
            risk_tags.append("volume_extreme")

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
