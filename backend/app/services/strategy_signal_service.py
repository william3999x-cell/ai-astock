"""Strategy signal service.

Runs all registered P0 strategies over a stock and merges their
output into a single actionable signal.
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class StrategySignalService:
    """Orchestrate multiple strategies and produce merged signals."""

    def __init__(
        self,
        strategies: list,
        weights: Optional[dict] = None,
    ):
        self.strategies = strategies
        self.weights = weights or {s.name: 1.0 for s in strategies}
        self._ensure_weights()

    # ------------------------------------------------------------------
    #  public API
    # ------------------------------------------------------------------
    def run_strategies(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> list[dict]:
        """Run *all* registered strategies on a single stock.

        Returns a list of signal dicts (one per strategy), each
        augmented with ``strategy_name``, ``strategy_version`` and
        ``weight``.
        """
        results: list[dict] = []
        for strategy in self.strategies:
            weight = self.weights.get(strategy.name, 1.0)
            try:
                result = strategy.score(stock_code, bars, features, extra)
            except Exception as exc:
                result = {
                    "score": 0.0,
                    "signal_type": "hold",
                    "reasons": [f"strategy error: {exc}"],
                    "risk_tags": ["strategy_error"],
                }
            result["strategy_name"] = strategy.name
            result["strategy_version"] = strategy.version
            result["weight"] = weight
            results.append(result)

        return results

    def merge_signals(self, signals: list[dict]) -> dict:
        """Merge multiple strategy signals into one weighted result.

        Priority order:
          1. Strong ``avoid`` (score >= 0.5) overrides everything.
          2. Otherwise, weighted average score determines type.
        """
        if not signals:
            return {"score": 0.0, "signal_type": "hold", "reasons": [], "risk_tags": []}

        # -- aggregated avoid/sell-watch override --
        strong_avoids = [
            s for s in signals
            if s["signal_type"] == "avoid" and s.get("score", 0) >= 0.5
        ]

        # -- weighted score --
        total_weight = sum(s.get("weight", 1.0) for s in signals) or 1.0
        weighted_score = (
            sum(s["score"] * s.get("weight", 1.0) for s in signals) / total_weight
        )
        weighted_score = round(min(weighted_score, 1.0), 4)

        # -- collect reasons & risk-tags --
        all_reasons: list[str] = []
        all_risk_tags: set[str] = set()
        for s in signals:
            all_reasons.extend(s.get("reasons", []))
            all_risk_tags.update(s.get("risk_tags", []))

        # -- avoid override --
        if strong_avoids:
            return {
                "score": max(s["score"] for s in strong_avoids),
                "signal_type": "avoid",
                "reasons": all_reasons,
                "risk_tags": sorted(all_risk_tags),
            }

        # -- threshold-based type --
        threshold = self._resolve_threshold(weighted_score)
        return {
            "score": weighted_score,
            "signal_type": threshold,
            "reasons": all_reasons,
            "risk_tags": sorted(all_risk_tags),
        }

    # ------------------------------------------------------------------
    #  internals
    # ------------------------------------------------------------------
    def _ensure_weights(self) -> None:
        for s in self.strategies:
            if s.name not in self.weights:
                self.weights[s.name] = 1.0

    @staticmethod
    def _resolve_threshold(score: float) -> str:
        if score >= 0.65:
            return "buy_watch"
        if score >= 0.40:
            return "hold"
        if score >= 0.20:
            return "sell_watch"
        return "hold"
