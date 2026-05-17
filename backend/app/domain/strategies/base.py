"""Base strategy class for the P0 built-in strategies."""

from typing import Optional


class BaseStrategy:
    """Base class for all strategies.

    Subclasses must implement the ``score`` method.
    Each strategy receives a stock code, a list of sorted daily bars,
    a list of technical features (aligned to bars by date), and an
    optional extra dict with context such as market cap, sector info
    or hot-concept data.

    Returns
    -------
    dict
        {
            "score": float,       # 0.0 – 1.0
            "signal_type": str,   # buy_watch | sell_watch | hold | avoid
            "reasons": list[str],
            "risk_tags": list[str],
        }
    """

    name: str = "base"
    version: str = "1.0"

    def score(
        self,
        stock_code: str,
        bars: list,
        features: list,
        extra: Optional[dict] = None,
    ) -> dict:
        raise NotImplementedError
