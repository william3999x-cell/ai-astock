"""Tests for PaperTradingService — A-share rule enforcement in simulation.

Covers every buy/sell reject reason and key business logic:
  - T+1 constraint
  - 做T trading
  - Commission & slippage
  - Limit up/down blocks
  - Suspension blocks
  - Lot size validation
  - Cash & position limits
  - Condition order triggering still subject to market checks
  - End-of-day settlement
"""

from datetime import datetime

import pytest

from app.models.paper import (
    PaperAccount, PaperPosition, PaperOrder, PaperTrade, ConditionOrder,
)
from app.services.paper_trading_service import PaperTradingService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_account(initial_cash: float = 200_000.0) -> PaperAccount:
    return PaperAccount(
        id=1,
        name="test-role",
        ai_role_id=1,
        initial_cash=initial_cash,
        cash=initial_cash,
        total_value=initial_cash,
        status="active",
    )


def make_position(
    account: PaperAccount,
    stock_code: str,
    total: int,
    available: int,
    frozen: int = 0,
    avg_cost: float = 10.0,
    price: float = 10.0,
) -> PaperPosition:
    return PaperPosition(
        account_id=account.id,
        stock_code=stock_code,
        total_shares=total,
        available_shares=available,
        frozen_shares=frozen,
        avg_cost=avg_cost,
        market_value=round(price * total, 2),
    )


TODAY = datetime(2026, 5, 17, 14, 30)
TOMORROW = datetime(2026, 5, 18, 14, 30)


# ===================================================================
# BUY TESTS
# ===================================================================


class TestBuy:
    """Positive and negative buy paths."""

    async def test_buy_valid(self):
        """Successfully buy 1000 shares at 10.00."""
        acct = make_account()
        svc = PaperTradingService(acct)
        trade, reject = await svc.buy(
            "000001", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        assert reject is None, f"unexpected reject: {reject}"
        assert trade is not None
        assert trade.action == "buy"
        assert trade.quantity == 1000
        assert trade.stock_code == "000001"

        pos = svc.positions["000001"]
        assert pos.total_shares == 1000
        assert pos.frozen_shares == 1000
        assert pos.available_shares == 0

        expected_cost = 1000 * 10.0 * (1 + svc.SLIPPAGE_RATE)
        expected_commission = round(expected_cost * svc.COMMISSION_RATE, 2)
        expected_total = expected_cost + expected_commission
        assert abs(acct.cash - (200_000 - expected_total)) < 0.01

    async def test_buy_multiple_increases_frozen(self):
        """Two buys of same stock on same day accumulate frozen shares."""
        acct = make_account()
        svc = PaperTradingService(acct)
        await svc.buy("000001", 500, 10.0, TODAY, limit_up_price=11.0)
        await svc.buy("000001", 300, 10.5, TODAY, limit_up_price=11.55)

        pos = svc.positions["000001"]
        assert pos.total_shares == 800
        assert pos.frozen_shares == 800
        assert pos.available_shares == 0
        assert pos.avg_cost > 0

    async def test_price_missing(self):
        """Price is None → price_missing."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.buy("000001", 1000, 0.0, TODAY, limit_up_price=11.0)
        assert reject == "price_missing"

        _, reject = await svc.buy("000001", 1000, -1.0, TODAY, limit_up_price=11.0)
        assert reject == "price_missing"

    async def test_lot_size_invalid(self):
        """Quantity not multiple of 100 → invalid_lot_size."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.buy("000001", 50, 10.0, TODAY, limit_up_price=11.0)
        assert reject == "invalid_lot_size"

        _, reject = await svc.buy("000001", 0, 10.0, TODAY, limit_up_price=11.0)
        assert reject == "invalid_lot_size"

    async def test_limit_up_buy_blocked(self):
        """Price >= limit_up_price → limit_up_buy_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.buy(
            "000001", 1000, 11.0, TODAY, limit_up_price=11.0,
        )
        assert reject == "limit_up_buy_blocked"

        _, reject = await svc.buy(
            "000001", 1000, 11.5, TODAY, limit_up_price=11.0,
        )
        # price > limit_up triggers price_above first
        assert reject == "price_above_limit_up"

    async def test_limit_price_missing(self):
        """No limit_up_price → limit_price_missing."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.buy("000001", 1000, 10.0, TODAY, limit_up_price=None)
        assert reject == "limit_price_missing"

    async def test_suspended_buy_blocked(self):
        """Suspended stock → suspended_buy_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.buy(
            "000001", 1000, 10.0, TODAY,
            limit_up_price=11.0, is_suspended=True,
        )
        assert reject == "suspended_buy_blocked"

    async def test_insufficient_cash(self):
        """Not enough cash to cover order → insufficient_cash."""
        acct = make_account(initial_cash=5000.0)
        svc = PaperTradingService(acct)
        _, reject = await svc.buy(
            "000001", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        assert reject == "insufficient_cash"

    async def test_single_position_limit_exceeded(self):
        """Order cost > 25% of total_value → single_position_limit_exceeded."""
        acct = make_account()
        svc = PaperTradingService(acct)
        # 25% of 200k = 50k; buying 600 shares at 100 = 60k → exceeds
        _, reject = await svc.buy(
            "000001", 600, 100.0, TODAY, limit_up_price=110.0,
        )
        assert reject == "single_position_limit_exceeded"

    async def test_total_position_limit_exceeded(self):
        """Total position market value would exceed 80% of account."""
        # Use a smaller account and cheap stocks to make calculation simpler
        acct = make_account(initial_cash=100000.0)
        svc = PaperTradingService(acct)
        # 25% single limit = 25000, 80% total limit = 80000
        # Each buy: 200 shares at 100 = 20000 (under 25k single limit)
        await svc.buy("000001", 200, 100.0, TODAY, limit_up_price=110.0)
        await svc.buy("000002", 200, 100.0, TODAY, limit_up_price=110.0)
        await svc.buy("000003", 200, 100.0, TODAY, limit_up_price=110.0)
        # Total existing mv ≈ 60060, adding 20000 = 80060 > 80000 → limit exceeded
        _, reject = await svc.buy(
            "000004", 200, 100.0, TODAY, limit_up_price=110.0,
        )
        assert reject == "total_position_limit_exceeded"


# ===================================================================
# SELL TESTS
# ===================================================================


class TestSell:
    """Positive and negative sell paths."""

    async def test_sell_available_shares(self):
        """Sell existing available shares."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        trade, reject = await svc.sell(
            "000001", 400, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject is None, f"unexpected reject: {reject}"
        assert trade is not None
        assert trade.action == "sell"
        assert trade.quantity == 400

        pos = svc.positions["000001"]
        assert pos.total_shares == 600
        assert pos.available_shares == 600

    async def test_t1_sell_blocked(self):
        """Shares bought today (frozen) cannot be sold → t1_sell_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=0, frozen=1000,
        )
        _, reject = await svc.sell(
            "000001", 500, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject == "t1_sell_blocked"

    async def test_t1_mixed_sell_available_only(self):
        """Partial T+1: selling only available shares succeeds."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=300, frozen=700,
        )
        trade, reject = await svc.sell(
            "000001", 300, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject is None
        assert trade.quantity == 300

    async def test_t1_partial_exceeds_available_fails(self):
        """Trying to sell more than available but <= total → t1_sell_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=300, frozen=700,
        )
        _, reject = await svc.sell(
            "000001", 500, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject == "t1_sell_blocked"

    async def test_insufficient_available_shares(self):
        """No position at all → insufficient_available_shares."""
        acct = make_account()
        svc = PaperTradingService(acct)
        _, reject = await svc.sell(
            "000001", 100, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject == "insufficient_available_shares"

    async def test_limit_down_sell_blocked(self):
        """Price <= limit_down_price → limit_down_sell_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        _, reject = await svc.sell(
            "000001", 100, 9.0, TODAY, limit_down_price=9.0,
        )
        assert reject == "limit_down_sell_blocked"

    async def test_suspended_sell_blocked(self):
        """Suspended stock → suspended_sell_blocked."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        _, reject = await svc.sell(
            "000001", 100, 11.0, TODAY,
            limit_down_price=9.0, is_suspended=True,
        )
        assert reject == "suspended_sell_blocked"

    async def test_price_below_limit_down_rejected(self):
        """Price < limit_down_price is also rejected (data anomaly)."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        _, reject = await svc.sell(
            "000001", 100, 8.5, TODAY, limit_down_price=9.0,
        )
        assert reject == "price_below_limit_down"

    async def test_sell_closes_position(self):
        """Selling last shares removes the position."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=500, available=500,
        )
        await svc.sell("000001", 500, 11.0, TODAY, limit_down_price=9.0)
        assert "000001" not in svc.positions


# ===================================================================
# 做T TRADING
# ===================================================================


class TestDoT:
    """做T: same-stock buy & sell on the same day with existing shares."""

    async def test_do_t_sell_then_buy(self):
        """Sell existing shares, then buy back same stock (new shares frozen)."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )

        # Sell 500 available shares
        sell_trade, reject = await svc.sell(
            "000001", 500, 11.0, TODAY, limit_down_price=9.0,
        )
        assert reject is None
        pos = svc.positions["000001"]
        assert pos.total_shares == 500
        assert pos.available_shares == 500

        # Buy 300 shares — these should be frozen
        buy_trade, reject = await svc.buy(
            "000001", 300, 10.5, TODAY, limit_up_price=11.55,
        )
        assert reject is None
        pos = svc.positions["000001"]
        assert pos.total_shares == 800
        assert pos.available_shares == 500
        assert pos.frozen_shares == 300


# ===================================================================
# COMMISSION & SLIPPAGE
# ===================================================================


class TestFees:
    """Commission and slippage calculations."""

    async def test_commission_rate(self):
        """Commission = quantity * executed_price * 0.0005."""
        acct = make_account()
        svc = PaperTradingService(acct)
        trade, _ = await svc.buy(
            "000001", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        executed_price = 10.0 * 1.001  # 10.01
        expected_fee = round(1000 * executed_price * 0.0005, 2)
        assert trade.fee == expected_fee, f"fee={trade.fee} != {expected_fee}"

    async def test_slippage_buy(self):
        """Buy slippage = price * 0.001 added to execution price."""
        acct = make_account()
        svc = PaperTradingService(acct)
        trade, _ = await svc.buy(
            "000001", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        expected_price = round(10.0 * 1.001, 2)
        assert trade.price == expected_price, f"{trade.price} != {expected_price}"
        expected_slippage = round(10.0 * 0.001, 2)
        assert trade.slippage == expected_slippage

    async def test_slippage_sell(self):
        """Sell slippage = price * 0.001 subtracted from execution price."""
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        trade, _ = await svc.sell(
            "000001", 500, 11.0, TODAY, limit_down_price=9.0,
        )
        expected_price = round(11.0 * 0.999, 2)
        assert trade.price == expected_price, f"{trade.price} != {expected_price}"


# ===================================================================
# END-OF-DAY SETTLEMENT
# ===================================================================


class TestSettlement:
    """T+1 settlement moves frozen shares to available."""

    async def test_frozen_become_available(self):
        """After settlement, frozen shares move to available."""
        acct = make_account()
        svc = PaperTradingService(acct)
        await svc.buy("000001", 500, 10.0, TODAY, limit_up_price=11.0)
        assert svc.positions["000001"].frozen_shares == 500
        assert svc.positions["000001"].available_shares == 0

        await svc.end_of_day_settlement()
        assert svc.positions["000001"].frozen_shares == 0
        assert svc.positions["000001"].available_shares == 500

    async def test_settled_shares_can_be_sold_next_day(self):
        """After settlement, previously frozen shares are sellable."""
        acct = make_account()
        svc = PaperTradingService(acct)
        await svc.buy("000001", 500, 10.0, TODAY, limit_up_price=11.0)
        await svc.end_of_day_settlement()

        # Next day: sell
        trade, reject = await svc.sell(
            "000001", 300, 11.0, TOMORROW, limit_down_price=9.0,
        )
        assert reject is None
        assert trade.quantity == 300


# ===================================================================
# CONDITION ORDER
# ===================================================================


class TestConditionOrder:
    """Condition orders trigger but still subject to market checks."""

    async def test_condition_triggered_and_executed(self):
        """Condition triggers and order executes."""
        acct = make_account()
        svc = PaperTradingService(acct)
        condition = ConditionOrder(
            id=1, account_id=acct.id, stock_code="000001",
            condition_type="breakout", trigger_price=10.5,
            trigger_direction="gte", action="buy", quantity=1000,
            status="created",
        )
        order, trade, reject = await svc.check_condition_order(
            condition, current_price=11.0, current_date=TODAY,
            limit_up_price=12.0,
        )
        assert order is not None, f"rejected: {reject}"
        assert trade is not None
        assert condition.status == "filled"

    async def test_condition_not_triggered(self):
        """Condition not triggered → no action."""
        acct = make_account()
        svc = PaperTradingService(acct)
        condition = ConditionOrder(
            id=1, account_id=acct.id, stock_code="000001",
            condition_type="breakout", trigger_price=10.5,
            trigger_direction="gte", action="buy", quantity=1000,
            status="created",
        )
        order, trade, reject = await svc.check_condition_order(
            condition, current_price=10.0, current_date=TODAY,
            limit_up_price=12.0,
        )
        assert order is None and trade is None and reject is None
        assert condition.status == "waiting"

    async def test_condition_triggered_but_limit_up_blocks(self):
        """Condition triggers but order is blocked by limit up."""
        acct = make_account()
        svc = PaperTradingService(acct)
        condition = ConditionOrder(
            id=1, account_id=acct.id, stock_code="000001",
            condition_type="breakout", trigger_price=10.5,
            trigger_direction="gte", action="buy", quantity=1000,
            status="created",
        )
        order, trade, reject = await svc.check_condition_order(
            condition, current_price=10.5, current_date=TODAY,
            limit_up_price=10.5,  # stock at limit up
        )
        assert order is None
        assert trade is None
        assert reject == "limit_up_buy_blocked"
        assert condition.status == "rejected"

    async def test_condition_triggered_but_cash_insufficient(self):
        """Condition triggers but insufficient cash."""
        acct = make_account(initial_cash=1000.0)
        svc = PaperTradingService(acct)
        condition = ConditionOrder(
            id=1, account_id=acct.id, stock_code="000001",
            condition_type="breakout", trigger_price=10.5,
            trigger_direction="gte", action="buy", quantity=1000,
            status="created",
        )
        order, trade, reject = await svc.check_condition_order(
            condition, current_price=11.0, current_date=TODAY,
            limit_up_price=12.0,
        )
        assert order is None
        assert reject == "insufficient_cash"
        assert condition.status == "rejected"


# ===================================================================
# ACCOUNT VALUE TRACKING
# ===================================================================


class TestAccountValue:
    """Total value = cash + sum(position market values)."""

    async def test_total_value_after_buy(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        await svc.buy("000001", 1000, 10.0, TODAY, limit_up_price=11.0)

        mv = svc.positions["000001"].market_value
        expected = round(acct.cash + mv, 2)
        assert acct.total_value == expected, f"{acct.total_value} != {expected}"

    async def test_total_value_after_sell(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        await svc.sell("000001", 500, 11.0, TODAY, limit_down_price=9.0)

        mv = svc.positions["000001"].market_value if "000001" in svc.positions else 0
        expected = round(acct.cash + mv, 2)
        assert acct.total_value == expected


# ===================================================================
# SUBMIT + EXECUTE TWO-STEP
# ===================================================================


class TestTwoStepFlow:
    """submit_order then execute_order as separate steps."""

    async def test_submit_and_execute_buy(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        order, reject = await svc.submit_order(
            "000001", "buy", 1000, 10.0, TODAY,
            limit_up_price=11.0,
        )
        assert reject is None
        assert order.status == "submitted"

        trade = await svc.execute_order(order)
        assert order.status == "filled"
        assert trade.quantity == 1000

    async def test_submit_and_execute_sell(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        svc.positions["000001"] = make_position(
            acct, "000001", total=1000, available=1000,
        )
        order, reject = await svc.submit_order(
            "000001", "sell", 500, 11.0, TODAY,
            limit_down_price=9.0,
        )
        assert reject is None
        assert order.status == "submitted"

        trade = await svc.execute_order(order)
        assert order.status == "filled"
        assert trade.quantity == 500

    async def test_execute_rejected_order_raises(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        order, _ = await svc.submit_order(
            "000001", "buy", 1000, 10.0, TODAY,
            limit_up_price=11.0,
        )
        await svc.execute_order(order)  # first execution OK

        with pytest.raises(ValueError, match="Cannot execute order in status"):
            await svc.execute_order(order)  # second should fail (status=filled)


# ===================================================================
# ADJUST TYPE
# ===================================================================


class TestAdjustType:
    """Default adjust_type is 'none' for trading (non-复权 price)."""

    async def test_order_adjust_type_none(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        order, _ = await svc.submit_order(
            "000001", "buy", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        assert order.adjust_type == "none"

    async def test_trade_adjust_type_none(self):
        acct = make_account()
        svc = PaperTradingService(acct)
        trade, _ = await svc.buy(
            "000001", 1000, 10.0, TODAY, limit_up_price=11.0,
        )
        assert trade.adjust_type == "none"


# ===================================================================
# POSITION-LIMIT EDGE CASES
# ===================================================================


class TestPositionLimits:
    """Edge cases for single/total position limits."""

    async def test_exactly_at_single_limit(self):
        """Order cost exactly at 25% should be allowed."""
        acct = make_account()  # 200k total, 25% = 50k
        svc = PaperTradingService(acct)
        trade, reject = await svc.buy(
            "000001", 500, 100.0, TODAY,  # 50k exactly
            limit_up_price=110.0,
        )
        assert reject is None, f"unexpected reject: {reject}"
        assert trade is not None

    async def test_multiple_buys_under_total_limit(self):
        """Several buys each under single limit, total under 80%, should all succeed."""
        acct = make_account()
        svc = PaperTradingService(acct)
        # Each buy is 30k (under 50k single limit), total would be 90k (under 160k)
        for code in ("000001", "000002", "000003"):
            tr, rej = await svc.buy(code, 300, 100.0, TODAY, limit_up_price=110.0)
            assert rej is None, f"buy {code} rejected: {rej}"
        assert len(svc.positions) == 3
