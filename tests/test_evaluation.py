"""Tests for EvaluationEngine — return, win rate, drawdown, suggestion logic."""

import pytest

from app.services.evaluation_service import EvaluationEngine


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_trade(action: str, price: float, quantity: int = 100, pnl: float = 0.0) -> dict:
    return {
        "action": action,
        "price": price,
        "quantity": quantity,
        "pnl": pnl,
    }


def make_equity_curve(values: list[float]) -> list[dict]:
    return [{"total_value": v} for v in values]


# ===================================================================
# METRIC TESTS
# ===================================================================


class TestTotalReturn:
    """Cumulative return calculation."""

    def test_total_return_positive(self):
        """10% gain from 100k to 110k -> 0.1."""
        curve = make_equity_curve([100_000, 110_000])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 11.0, pnl=1000)],
            equity_curve=curve,
        )
        assert result["total_return"] == pytest.approx(0.1)

    def test_total_return_negative(self):
        """10% loss from 100k to 90k -> -0.1."""
        curve = make_equity_curve([100_000, 90_000])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 9.0, pnl=-1000)],
            equity_curve=curve,
        )
        assert result["total_return"] == pytest.approx(-0.1)

    def test_total_return_zero(self):
        """Flat equity curve -> 0.0 return."""
        curve = make_equity_curve([100_000, 100_000])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 10.0, pnl=0)],
            equity_curve=curve,
        )
        assert result["total_return"] == pytest.approx(0.0)

    def test_total_return_empty_curve(self):
        """Empty equity curve -> 0.0 return."""
        result = EvaluationEngine().evaluate_strategy(
            trades=[], equity_curve=[],
        )
        assert result["total_return"] == 0.0


class TestWinRate:
    """Winning trades / total trades."""

    def test_win_rate_100_percent(self):
        """All sell trades with positive pnl -> 1.0."""
        trades = [
            make_trade("sell", 11.0, pnl=100),
            make_trade("sell", 12.0, pnl=200),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 110_000]))
        assert result["win_rate"] == 1.0

    def test_win_rate_50_percent(self):
        """Half of sell trades have positive pnl -> 0.5."""
        trades = [
            make_trade("sell", 11.0, pnl=100),
            make_trade("sell", 9.0, pnl=-100),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 105_000]))
        assert result["win_rate"] == 0.5

    def test_win_rate_zero(self):
        """No sell trades with positive pnl -> 0.0."""
        trades = [
            make_trade("sell", 9.0, pnl=-100),
            make_trade("sell", 8.0, pnl=-200),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 90_000]))
        assert result["win_rate"] == 0.0

    def test_win_rate_no_sells(self):
        """No sell trades -> 0.0 win rate."""
        trades = [make_trade("buy", 10.0)]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 100_000]))
        assert result["win_rate"] == 0.0


class TestProfitLossRatio:
    """Average winning PnL / average losing PnL."""

    def test_profit_loss_ratio_positive(self):
        """Avg win 200 / abs(avg loss 100) -> 2.0."""
        trades = [
            make_trade("sell", 11.0, pnl=200),
            make_trade("sell", 9.0, pnl=-100),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 105_000]))
        assert result["profit_loss_ratio"] == 2.0

    def test_profit_loss_ratio_no_losses(self):
        """No losing trades -> 0.0 (can't compute)."""
        trades = [
            make_trade("sell", 11.0, pnl=100),
            make_trade("sell", 12.0, pnl=200),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 110_000]))
        assert result["profit_loss_ratio"] == 0.0

    def test_profit_loss_ratio_no_wins(self):
        """No winning trades -> 0.0."""
        trades = [
            make_trade("sell", 9.0, pnl=-100),
        ]
        result = EvaluationEngine().evaluate_strategy(trades, make_equity_curve([100_000, 90_000]))
        assert result["profit_loss_ratio"] == 0.0


class TestMaxDrawdown:
    """Peak-to-trough decline."""

    def test_max_drawdown_no_decline(self):
        """Monotonically increasing -> 0.0 drawdown."""
        curve = make_equity_curve([100_000, 105_000, 110_000])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 10.0, pnl=100)],
            equity_curve=curve,
        )
        assert result["max_drawdown"] == 0.0

    def test_max_drawdown_with_decline(self):
        """100k -> 110k -> 90k -> 105k: max drawdown = (110-90)/110 ~ 0.1818."""
        curve = make_equity_curve([100_000, 110_000, 90_000, 105_000])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 10.0, pnl=100)],
            equity_curve=curve,
        )
        assert result["max_drawdown"] == pytest.approx(0.181818, rel=1e-4)

    def test_max_drawdown_full_loss(self):
        """100k -> 0: max drawdown = 1.0."""
        curve = make_equity_curve([100_000, 0])
        result = EvaluationEngine().evaluate_strategy(
            trades=[make_trade("sell", 0, pnl=-100_000)],
            equity_curve=curve,
        )
        assert result["max_drawdown"] == 1.0

    def test_max_drawdown_empty_curve(self):
        """Empty curve -> 0.0."""
        result = EvaluationEngine().evaluate_strategy([], [])
        assert result["max_drawdown"] == 0.0


# ===================================================================
# SAMPLE SIZE TESTS
# ===================================================================


class TestInsufficientSample:
    """Strategies with fewer than MIN_TRADES trades should flag insufficiency."""

    def test_insufficient_sample_below_threshold(self):
        """9 trades (below 10) -> sample_insufficient=True."""
        trades = [make_trade("sell", 10.0, pnl=10) for _ in range(9)]
        result = EvaluationEngine().evaluate_strategy(
            trades, make_equity_curve([100_000, 105_000]),
        )
        assert result["sample_insufficient"] is True
        assert result["total_trades"] == 9

    def test_sufficient_sample_at_threshold(self):
        """10 trades (at threshold) -> sample_insufficient=False."""
        trades = [make_trade("sell", 10.0, pnl=10) for _ in range(10)]
        result = EvaluationEngine().evaluate_strategy(
            trades, make_equity_curve([100_000, 105_000]),
        )
        assert result["sample_insufficient"] is False
        assert result["total_trades"] == 10


# ===================================================================
# SUGGESTION TESTS
# ===================================================================


class TestSuggestion:
    """keep / watch / freeze / deprecate suggestion logic."""

    def test_suggestion_keep_on_positive_return(self):
        """Positive return with sufficient samples -> keep."""
        trades = [make_trade("sell", 10.0, pnl=50) for _ in range(10)]
        curve = make_equity_curve([100_000, 105_000])
        result = EvaluationEngine().evaluate_strategy(trades, curve)
        assert result["suggestion"] == "keep"

    def test_suggestion_watch_on_negative_return(self):
        """Negative return with sufficient samples -> watch."""
        trades = [make_trade("sell", 10.0, pnl=-50) for _ in range(10)]
        curve = make_equity_curve([100_000, 95_000])
        result = EvaluationEngine().evaluate_strategy(trades, curve)
        assert result["suggestion"] == "watch"

    def test_suggestion_insufficient_data(self):
        """Below MIN_TRADES -> insufficient_data, regardless of return."""
        trades = [make_trade("sell", 10.0, pnl=100) for _ in range(3)]
        curve = make_equity_curve([100_000, 110_000])
        result = EvaluationEngine().evaluate_strategy(trades, curve)
        assert result["suggestion"] == "insufficient_data"

    def test_suggestion_deprecate_after_20_weak_weeks(self):
        """20+ consecutive weak weeks -> deprecate_suggested."""
        engine = EvaluationEngine()
        eval_result = {
            "total_return": -0.05,
            "win_rate": 0.4,
            "total_trades": 50,
            "sample_insufficient": False,
        }
        suggestion = engine.generate_suggestion(eval_result, consecutive_weak_weeks=20)
        assert suggestion == "deprecate_suggested"

    def test_suggestion_not_deprecate_under_20_weeks(self):
        """Under 20 weak weeks but negative -> watch, not deprecate."""
        engine = EvaluationEngine()
        eval_result = {
            "total_return": -0.05,
            "win_rate": 0.4,
            "total_trades": 50,
            "sample_insufficient": False,
        }
        suggestion = engine.generate_suggestion(eval_result, consecutive_weak_weeks=15)
        assert suggestion == "watch"


# ===================================================================
# STRATEGY DELETION CONSTRAINT
# ===================================================================


class TestStrategyNeverDeleted:
    """Strategies are never physically deleted — only suggested for deprecation."""

    def test_evaluation_does_not_delete(self):
        """Evaluation returns suggestion but does not have a delete mechanism."""
        trades = [make_trade("sell", 10.0, pnl=-50) for _ in range(10)]
        curve = make_equity_curve([100_000, 95_000])
        result = EvaluationEngine().evaluate_strategy(trades, curve)

        # The output is a suggestion dict — not a deletion action
        assert "suggestion" in result
        assert "deprecate" in result["suggestion"] or result["suggestion"] in (
            "keep", "watch", "insufficient_data",
        )
        # Verify no delete-related keys exist
        assert "delete" not in result
        assert "removed" not in result

    def test_deprecate_is_suggestion_only(self):
        """Deprecate_suggested is just a string status — requires user confirm."""
        engine = EvaluationEngine()
        suggestion = engine.generate_suggestion(
            {"total_return": -0.1, "total_trades": 20, "sample_insufficient": False},
            consecutive_weak_weeks=20,
        )
        assert suggestion == "deprecate_suggested"
        # Suggestion string is advisory; actual deprecation is handled by caller


# ===================================================================
# BENCHMARK COMPARISON TESTS
# ===================================================================


class TestBenchmark:
    """Benchmark comparison logic."""

    def test_benchmark_return_positive(self):
        """Daily returns [0.01, 0.02] -> cumulative ~3.02%."""
        engine = EvaluationEngine()
        result = engine._calc_benchmark_return([0.01, 0.02])
        assert result == pytest.approx(0.0302, rel=1e-4)

    def test_benchmark_return_negative(self):
        """Daily returns [-0.01, -0.02] -> cumulative ~-2.98%."""
        engine = EvaluationEngine()
        result = engine._calc_benchmark_return([-0.01, -0.02])
        assert result == pytest.approx(-0.0298, rel=1e-4)

    def test_benchmark_return_empty(self):
        """Empty benchmark list -> 0.0."""
        engine = EvaluationEngine()
        result = engine._calc_benchmark_return([])
        assert result == 0.0

    def test_benchmark_in_evaluation(self):
        """evaluate_strategy with benchmark_returns."""
        trades = [make_trade("sell", 10.0, pnl=100) for _ in range(10)]
        curve = make_equity_curve([100_000, 110_000])
        result = EvaluationEngine().evaluate_strategy(
            trades, curve, benchmark_returns=[0.01, 0.01],
        )
        assert result["benchmark_return"] is not None
        assert result["benchmark_return"] > 0


# ===================================================================
# BATCH EVALUATION TESTS
# ===================================================================


class TestBatchEvaluation:
    """evaluate_all_strategies ranking."""

    def test_batch_returns_sorted(self):
        """Strategies sorted by total_return descending."""
        engine = EvaluationEngine()
        strategies = {
            "strategy_a": [make_trade("sell", 10.0, pnl=50) for _ in range(10)],
            "strategy_b": [make_trade("sell", 10.0, pnl=100) for _ in range(10)],
        }
        curves = {
            "strategy_a": make_equity_curve([100_000, 105_000]),
            "strategy_b": make_equity_curve([100_000, 110_000]),
        }
        results = engine.evaluate_all_strategies(strategies, curves)
        assert len(results) == 2
        assert results[0]["strategy_name"] == "strategy_b"  # higher return first
        assert results[1]["strategy_name"] == "strategy_a"

    def test_batch_empty_input(self):
        """Empty strategy dict -> empty results list."""
        engine = EvaluationEngine()
        results = engine.evaluate_all_strategies({}, {})
        assert results == []
