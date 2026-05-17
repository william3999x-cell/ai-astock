"""Strategy performance evaluation from paper trading history."""

from statistics import mean
from typing import Any


class EvaluationEngine:
    """Score strategy performance based on paper trading history.

    Metrics:
      total_return       cumulative return (fraction).
      win_rate           winning trades / total trades.
      profit_loss_ratio  average win / average loss.
      max_drawdown       peak-to-trough decline (fraction).
      total_trades       total number of trades in the period.
      benchmark_return   comparison index return (if provided).

    Constraints:
      - Strategies are NEVER physically deleted.
      - 20 consecutive underperforming weeks -> suggest deprecation (user confirms).
      - Insufficient sample (< MIN_TRADES_FOR_EVALUATION) -> cannot determine failure.
    """

    MIN_TRADES_FOR_EVALUATION = 10

    # ------------------------------------------------------------------
    # Single-strategy evaluation
    # ------------------------------------------------------------------

    def evaluate_strategy(
        self,
        trades: list[dict],
        equity_curve: list[dict],
        benchmark_returns: list[float] | None = None,
    ) -> dict:
        """Evaluate one strategy's performance.

        Parameters
        ----------
        trades : list[dict]
            Each dict must have ``action`` (buy/sell), ``price``, ``quantity``.
        equity_curve : list[dict]
            Each dict must have ``total_value`` and optionally ``date``/``timestamp``.
        benchmark_returns : list[float], optional
            Daily benchmark returns (fraction) aligned with equity curve.

        Returns
        -------
        dict with keys:
          total_trades, win_rate, profit_loss_ratio, total_return,
          max_drawdown, benchmark_return, suggestion, sample_insufficient.
        """
        total_trades = len(trades)
        sample_insufficient = total_trades < self.MIN_TRADES_FOR_EVALUATION

        total_return = self._calc_total_return(equity_curve)
        win_rate = self._calc_win_rate(trades)
        profit_loss_ratio = self._calc_profit_loss_ratio(trades)
        max_drawdown = self._calc_max_drawdown(equity_curve)
        benchmark_return = (
            self._calc_benchmark_return(benchmark_returns)
            if benchmark_returns else None
        )

        return {
            "total_trades": total_trades,
            "win_rate": win_rate,
            "profit_loss_ratio": profit_loss_ratio,
            "total_return": total_return,
            "max_drawdown": max_drawdown,
            "benchmark_return": benchmark_return,
            "sample_insufficient": sample_insufficient,
            "suggestion": self.generate_suggestion({
                "total_trades": total_trades,
                "win_rate": win_rate,
                "profit_loss_ratio": profit_loss_ratio,
                "total_return": total_return,
                "max_drawdown": max_drawdown,
                "benchmark_return": benchmark_return,
                "sample_insufficient": sample_insufficient,
            }),
        }

    # ------------------------------------------------------------------
    # Batch evaluation
    # ------------------------------------------------------------------

    def evaluate_all_strategies(
        self,
        strategy_trades: dict[str, list],
        equity_curves: dict[str, list],
    ) -> list[dict]:
        """Evaluate all strategies and return ranked results.

        Parameters
        ----------
        strategy_trades : dict[str, list]
            Maps strategy name -> list of trade dicts.
        equity_curves : dict[str, list]
            Maps strategy name -> list of equity curve dicts.

        Returns
        -------
        list[dict] sorted by total_return descending.
        """
        results: list[dict] = []
        for name in strategy_trades:
            trades = strategy_trades[name]
            curve = equity_curves.get(name, [])
            result = self.evaluate_strategy(trades, curve)
            result["strategy_name"] = name
            results.append(result)

        results.sort(key=lambda r: r.get("total_return", -999), reverse=True)
        return results

    # ------------------------------------------------------------------
    # Suggestion generation
    # ------------------------------------------------------------------

    def generate_suggestion(
        self,
        evaluation: dict,
        consecutive_weak_weeks: int = 0,
    ) -> str:
        """Generate keep / watch / freeze / deprecate suggestion.

        - 20+ consecutive weak weeks -> 'deprecate_suggested'
        - Sample insufficient -> 'insufficient_data'
        - Positive total return -> 'keep'
        - else -> 'watch'
        """
        if evaluation.get("sample_insufficient"):
            return "insufficient_data"

        if consecutive_weak_weeks >= 20:
            return "deprecate_suggested"

        total_return = evaluation.get("total_return", 0)
        if total_return is not None and total_return > 0:
            return "keep"

        return "watch"

    # ------------------------------------------------------------------
    # Metric calculators
    # ------------------------------------------------------------------

    @staticmethod
    def _calc_total_return(equity_curve: list[dict]) -> float:
        """Cumulative return from first to last equity value."""
        if not equity_curve:
            return 0.0
        first = equity_curve[0].get("total_value", 0)
        last = equity_curve[-1].get("total_value", 0)
        if not first:
            return 0.0
        return (last - first) / first

    @staticmethod
    def _calc_win_rate(trades: list[dict]) -> float:
        """Fraction of sell trades with profit > 0."""
        sells = [t for t in trades if t.get("action") == "sell"]
        if not sells:
            return 0.0
        wins = sum(1 for t in sells if t.get("pnl", 0) > 0)
        return wins / len(sells)

    @staticmethod
    def _calc_profit_loss_ratio(trades: list[dict]) -> float:
        """Average winning PnL / average losing PnL (absolute)."""
        sells = [t for t in trades if t.get("action") == "sell"]
        wins = [t.get("pnl", 0) for t in sells if t.get("pnl", 0) > 0]
        losses = [t.get("pnl", 0) for t in sells if t.get("pnl", 0) < 0]

        if not wins or not losses:
            return 0.0

        avg_win = mean(wins)
        avg_loss = abs(mean(losses))
        if avg_loss == 0:
            return 0.0
        return round(avg_win / avg_loss, 4)

    @staticmethod
    def _calc_max_drawdown(equity_curve: list[dict]) -> float:
        """Maximum peak-to-trough decline (fraction)."""
        if not equity_curve:
            return 0.0

        peak = equity_curve[0].get("total_value", 0)
        max_dd = 0.0

        for point in equity_curve:
            value = point.get("total_value", 0)
            if value > peak:
                peak = value
            dd = (peak - value) / peak if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd

        return max_dd

    @staticmethod
    def _calc_benchmark_return(benchmark_returns: list[float]) -> float:
        """Compute cumulative benchmark return from daily returns."""
        if not benchmark_returns:
            return 0.0
        cumulative = 1.0
        for r in benchmark_returns:
            cumulative *= 1 + r
        return cumulative - 1.0
