"""Watchlist Engine — manages the buffer between coarse scan and AI refinement.

Watchlist is the P0 formal entity that gates AI analysis scope.
AI can only analyze stocks that are in the watchlist.
"""

from datetime import date


class WatchlistEngine:
    """Manages the watchlist — the buffer between scan and AI.

    Input: scan candidates + strategy signals + current holdings + condition orders + abnormal events
    Output: ranked watchlist with AI priority scores, top 50 for AI analysis
    """

    MAX_AI_ANALYSIS = 50

    def __init__(self):
        pass

    def build_watchlist(
        self,
        scan_candidates: list[dict],
        strategy_signals: list[dict],
        holdings: list[str],
        condition_order_stocks: list[str],
        abnormal_stocks: list[str],
    ) -> list[dict]:
        """Build the watchlist from all input sources.

        Returns list of watchlist items with computed priority scores.
        """
        items: dict[str, dict] = {}

        # 1. Add scan candidates
        for c in scan_candidates:
            code = c["stock_code"]
            items[code] = {
                "stock_code": code,
                "stock_name": c.get("stock_name", ""),
                "source_type": "scan",
                "watch_reason": f"Scan rules: {', '.join(c.get('rule_hits', []))}",
                "watch_score": c.get("scan_score", 0.0),
                "ai_priority_score": 0.0,
                "risk_tags": c.get("risk_tags", []),
                "strategy_hits": [],
                "watch_date": date.today().isoformat(),
            }

        # 2. Merge strategy signals (add to existing or create new)
        for sig in strategy_signals:
            code = sig["stock_code"]
            if code in items:
                items[code]["strategy_hits"].append(sig.get("strategy_name", ""))
                # Boost watch score by strategy signal score
                boost = sig.get("score", 0) * 0.5  # Strategy boost weight
                items[code]["watch_score"] = min(
                    1.0, items[code]["watch_score"] + boost
                )
                items[code]["source_type"] = "strategy"
            else:
                items[code] = {
                    "stock_code": code,
                    "stock_name": sig.get("stock_name", ""),
                    "source_type": "strategy",
                    "watch_reason": f"Strategy: {sig.get('strategy_name', '')}",
                    "watch_score": sig.get("score", 0.0),
                    "ai_priority_score": 0.0,
                    "risk_tags": sig.get("risk_tags", []),
                    "strategy_hits": [sig.get("strategy_name", "")],
                    "watch_date": date.today().isoformat(),
                }

        # 3. Force-add holdings
        for code in holdings:
            if code not in items:
                items[code] = {
                    "stock_code": code,
                    "stock_name": "",
                    "source_type": "holding",
                    "watch_reason": "Current holding",
                    "watch_score": 0.5,
                    "ai_priority_score": 0.0,
                    "risk_tags": [],
                    "strategy_hits": [],
                    "watch_date": date.today().isoformat(),
                }

        # 4. Force-add condition order stocks
        for code in condition_order_stocks:
            if code not in items:
                items[code] = {
                    "stock_code": code,
                    "stock_name": "",
                    "source_type": "condition_order",
                    "watch_reason": "Active condition order",
                    "watch_score": 0.5,
                    "ai_priority_score": 0.0,
                    "risk_tags": [],
                    "strategy_hits": [],
                    "watch_date": date.today().isoformat(),
                }

        # 5. Force-add abnormal event stocks
        for code in abnormal_stocks:
            if code not in items:
                items[code] = {
                    "stock_code": code,
                    "stock_name": "",
                    "source_type": "abnormal",
                    "watch_reason": "Abnormal price/volume event",
                    "watch_score": 0.6,
                    "ai_priority_score": 0.0,
                    "risk_tags": [],
                    "strategy_hits": [],
                    "watch_date": date.today().isoformat(),
                }

        return list(items.values())

    def compute_ai_priority(self, items: list[dict]) -> list[dict]:
        """Compute AI priority scores and rank watchlist.

        Priority formula:
          watch_score * 0.5 + strategy_count * 0.2 + (1.0 if holding else 0) * 0.3
        """
        for item in items:
            strategy_count = len(item.get("strategy_hits", []))
            is_holding = 1.0 if item.get("source_type") == "holding" else 0.0
            is_abnormal = 1.0 if item.get("source_type") == "abnormal" else 0.0
            item["ai_priority_score"] = (
                item.get("watch_score", 0) * 0.5
                + min(strategy_count, 3) / 3 * 0.2
                + is_holding * 0.2
                + is_abnormal * 0.1
            )

        # Sort by ai_priority_score descending
        items.sort(key=lambda x: x["ai_priority_score"], reverse=True)
        return items

    def select_top_n(self, items: list[dict], n: int = 50) -> list[dict]:
        """Select top N stocks by AI priority for AI analysis."""
        self.compute_ai_priority(items)
        return items[:n]
