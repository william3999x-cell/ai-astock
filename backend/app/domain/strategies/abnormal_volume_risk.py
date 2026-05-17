"""Abnormal-volume risk strategy.

Flags stocks with suspicious volume patterns — extreme volume
without proportional price progress (potential distribution).
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class AbnormalVolumeRiskStrategy(BaseStrategy):
    name = "abnormal_volume_risk"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.min_volume_ratio = self.config.get("min_volume_ratio", 2.5)
        self.max_change_pct = self.config.get("max_change_pct", 0.02)
        self.score_high_volume = self.config.get("score_high_volume", 0.50)
        self.score_no_progress = self.config.get("score_no_progress", 0.50)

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

        vol_ratio = latest_feat.volume_ratio
        abnormal_volume = vol_ratio is not None and vol_ratio >= self.min_volume_ratio

        change_pct = latest_feat.change_pct
        no_progress = change_pct is not None and abs(change_pct) <= self.max_change_pct

        # Without abnormal volume there is no risk to flag.
        if not abnormal_volume:
            return self._empty("no abnormal volume detected")

        # -- score (risk) --
        score = self.score_high_volume
        if no_progress:
            score += self.score_no_progress

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        reasons.append(f"abnormal volume {vol_ratio:.2f}x above baseline")
        if no_progress:
            reasons.append(f"price lacks progress (change {change_pct:.2%})")
        if no_progress:
            reasons.append("potential distribution (high volume, low price progress)")

        # -- risk tags --
        risk_tags = []
        if no_progress:
            risk_tags.append("potential_distribution")
        risk_tags.append("churning")

        return self._result(score, reasons, risk_tags)

    # ------------------------------------------------------------------
    #  helpers
    # ------------------------------------------------------------------
    def _empty(self, reason: str) -> dict:
        return {"score": 0.0, "signal_type": "hold", "reasons": [reason], "risk_tags": []}

    def _result(self, score: float, reasons: list, risk_tags: list) -> dict:
        if score >= 0.65:
            st = "avoid"
        elif score >= 0.40:
            st = "sell_watch"
        else:
            st = "hold"
        return {"score": round(score, 4), "signal_type": st, "reasons": reasons, "risk_tags": risk_tags}
