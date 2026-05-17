"""Small-cap elasticity strategy.

Scores small-cap stocks (< 10 B yuan) with high volatility and
volume expansion.
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class SmallCapElasticityStrategy(BaseStrategy):
    name = "small_cap_elasticity"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.max_market_cap = self.config.get("max_market_cap", 10_000_000_000)  # 10B
        self.min_volatility = self.config.get("min_volatility", 0.02)
        self.min_volume_ratio = self.config.get("min_volume_ratio", 1.2)
        self.score_low_cap = self.config.get("score_low_cap", 0.30)
        self.score_high_volatility = self.config.get("score_high_volatility", 0.35)
        self.score_volume_surge = self.config.get("score_volume_surge", 0.35)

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

        extra = extra or {}
        latest_feat = features[-1]

        # -- condition checks --
        market_cap = extra.get("market_cap")
        low_cap = market_cap is not None and 0 < market_cap <= self.max_market_cap

        volatility = latest_feat.volatility
        high_vol = volatility is not None and volatility >= self.min_volatility

        vol_ratio = latest_feat.volume_ratio
        vol_surge = vol_ratio is not None and vol_ratio >= self.min_volume_ratio

        # -- score --
        score = 0.0
        if low_cap:
            score += self.score_low_cap
        if high_vol:
            score += self.score_high_volatility
        if vol_surge:
            score += self.score_volume_surge

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        if low_cap:
            reasons.append(f"small cap ({market_cap / 1e8:.1f}亿)")
        if high_vol:
            reasons.append(f"high volatility ({volatility:.2%})")
        if vol_surge:
            reasons.append(f"volume ratio {vol_ratio:.2f}x")

        # -- risk tags --
        risk_tags = []
        if market_cap is not None and market_cap < 5_000_000_000:
            risk_tags.append("micro_cap")
        if market_cap is not None and market_cap < 10_000_000_000:
            risk_tags.append("small_cap_risk")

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
