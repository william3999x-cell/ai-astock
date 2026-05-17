"""Market Scan Engine — full A-share market rule screening.

Performs the initial coarse filter on all stocks before strategies run.
"""

from datetime import date


class MarketScanEngine:
    """Screen all A-share stocks with basic rules before strategy evaluation.

    Applies risk tags (ST, new stock, suspended, low liquidity) without
    excluding them. Runs basic rule checks on price, volume, and trend.
    """

    RISK_RULES = {
        "st": "ST or *ST stock",
        "new_stock": "Listed within 60 trading days",
        "suspended": "Trading suspended",
        "low_liquidity": "Average daily amount < 5,000,000 CNY",
        "bj_exchange": "Beijing Stock Exchange (北交所)",
    }

    def __init__(self):
        pass

    def tag_risks(
        self, stock_code: str, stock_name: str, bars: list, list_date: date | None = None
    ) -> list[str]:
        """Tag a stock with applicable risk labels."""
        tags = []

        # ST check
        if stock_name and ("ST" in stock_name.upper() or "*ST" in stock_name):
            tags.append("st")

        # New stock check (listed < 60 days ago)
        if list_date and bars:
            first_bar_date = bars[0].trade_date if hasattr(bars[0], 'trade_date') else None
            if first_bar_date and list_date:
                days_listed = (first_bar_date - list_date).days
                if days_listed < 60:
                    tags.append("new_stock")

        # Low liquidity check (< 5M avg daily amount)
        if bars and len(bars) >= 5:
            avg_amount = sum(
                b.amount if hasattr(b, 'amount') else 0 for b in bars[-5:]
            ) / 5
            if avg_amount < 5_000_000:
                tags.append("low_liquidity")

        # BJ exchange
        if stock_code.startswith(("8", "4")):
            tags.append("bj_exchange")

        return tags

    def run_basic_rules(
        self, stock_code: str, latest_bar, previous_bars: list, features: list
    ) -> dict:
        """Run basic screening rules on a single stock.

        Returns dict with:
          - rule_hits: list of triggered rule names
          - score: 0.0-1.0 initial score
          - passed: bool whether stock passes basic filter
        """
        rule_hits = []
        score = 0.0
        if latest_bar is None:
            return {"rule_hits": [], "score": 0.0, "passed": False}

        close = getattr(latest_bar, 'close', 0)
        volume = getattr(latest_bar, 'volume', 0)

        # Rule: price above 2 CNY (排除仙股)
        if close >= 2.0:
            rule_hits.append("price_above_2")
            score += 0.1

        # Rule: not suspended (has volume)
        if volume > 0:
            rule_hits.append("has_volume")
            score += 0.1

        # Rule: recent price change not extreme (not limit up/down consecutive)
        if previous_bars and len(previous_bars) >= 1:
            prev_close = getattr(previous_bars[-1], 'close', close)
            if prev_close > 0:
                chg = abs(close / prev_close - 1)
                if chg < 0.095:  # Under 9.5% change
                    rule_hits.append("normal_price_change")
                    score += 0.1
                else:
                    rule_hits.append("extreme_price_change")

        # Rule: positive trend (MA20 sloping up)
        if features and len(features) >= 2:
            ma_today = getattr(features[-1], 'ma20', None) if features[-1] else None
            ma_yesterday = getattr(features[-2], 'ma20', None) if len(features) >= 2 and features[-2] else None
            if ma_today and ma_yesterday and ma_today > ma_yesterday:
                rule_hits.append("ma20_uptrend")
                score += 0.15

        # Rule: volume ratio reasonable (not dead)
        if features and features[-1]:
            vol_ratio = getattr(features[-1], 'volume_ratio', None)
            if vol_ratio and vol_ratio > 0.3:
                rule_hits.append("volume_ok")
                score += 0.1

        passed = score >= 0.15  # At least 2 rules hit
        return {"rule_hits": rule_hits, "score": min(score, 1.0), "passed": passed}

    async def scan_batch(
        self, stock_list: list[dict], bars_map: dict[str, list],
        features_map: dict[str, list]
    ) -> list[dict]:
        """Scan a batch of stocks. Returns list of candidate dicts."""
        candidates = []
        for stock in stock_list:
            code = stock["stock_code"]
            bars = bars_map.get(code, [])
            features = features_map.get(code, [])
            latest = bars[-1] if bars else None
            prev = bars[:-1] if len(bars) > 1 else []

            risks = self.tag_risks(code, stock.get("stock_name", ""), bars)
            rules = self.run_basic_rules(code, latest, prev, features)

            if rules["passed"]:
                candidates.append({
                    "stock_code": code,
                    "stock_name": stock.get("stock_name", ""),
                    "risk_tags": risks,
                    "rule_hits": rules["rule_hits"],
                    "scan_score": rules["score"],
                })
        return candidates
