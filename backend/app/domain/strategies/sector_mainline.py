"""Sector/mainline strategy.

Scores stocks that belong to hot concepts / sectors.
Relies on the ``extra`` dict for concept and sector data provided
by the caller (e.g. from ThsHotspotProvider or a sector-daily table).

Expected ``extra`` keys
-----------------------
hot_concepts : list[str]
    Concept labels the stock belongs to.
concept_scores : dict[str, float]
    Score per concept (0-1).
sector : str
    Primary sector name (informational).
"""

from typing import Optional

from app.domain.strategies.base import BaseStrategy


class SectorMainlineStrategy(BaseStrategy):
    name = "sector_mainline"
    version = "1.0"

    def __init__(self, config: Optional[dict] = None):
        self.config = config or {}
        self.min_concept_score = self.config.get("min_concept_score", 0.6)
        self.score_in_hot_concept = self.config.get("score_in_hot_concept", 0.50)
        self.score_sector_momentum = self.config.get("score_sector_momentum", 0.50)

    # ------------------------------------------------------------------
    def score(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> dict:
        extra = extra or {}
        hot_concepts = extra.get("hot_concepts", [])
        concept_scores = extra.get("concept_scores", {})
        sector = extra.get("sector", "")

        if not hot_concepts:
            return {"score": 0.0, "signal_type": "hold", "reasons": ["no hot concept data"], "risk_tags": []}

        # Does this stock appear in any sufficiently hot concept?
        best_concept_score = 0.0
        matched_concepts = []
        for concept in hot_concepts:
            cs = concept_scores.get(concept, 0.0)
            if cs > best_concept_score:
                best_concept_score = cs
            if cs >= self.min_concept_score:
                matched_concepts.append(concept)

        in_hot_concept = len(matched_concepts) > 0

        # -- score --
        score = 0.0
        if in_hot_concept:
            score += self.score_in_hot_concept
        # Sector momentum: the average / max concept score contributes
        if best_concept_score > 0:
            score += self.score_sector_momentum * best_concept_score

        score = min(score, 1.0)

        # -- reasons --
        reasons = []
        if in_hot_concept:
            reasons.append(f"in hot concept(s): {', '.join(matched_concepts[:3])}")
        if best_concept_score > 0:
            reasons.append(f"best concept score {best_concept_score:.2f}")
        if sector:
            reasons.append(f"sector: {sector}")

        # -- risk tags --
        risk_tags = []
        if in_hot_concept and best_concept_score >= 0.9:
            risk_tags.append("concept_overheated")
        elif in_hot_concept:
            risk_tags.append("concept_chase")

        return self._result(score, reasons, risk_tags)

    # ------------------------------------------------------------------
    #  helpers
    # ------------------------------------------------------------------
    def _result(self, score: float, reasons: list, risk_tags: list) -> dict:
        if score >= 0.65:
            st = "buy_watch"
        elif score >= 0.40:
            st = "hold"
        else:
            st = "hold"
        return {"score": round(score, 4), "signal_type": st, "reasons": reasons, "risk_tags": risk_tags}
