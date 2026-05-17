"""Paper trading engine with full A-share rule enforcement.

Buy Rules (reject with reason):
  suspended_buy_blocked        Stock is suspended
  price_missing                Current price is missing
  limit_price_missing          No limit up price available
  price_above_limit_up         Order price exceeds limit up (data anomaly)
  limit_up_buy_blocked         Stock is at limit up, cannot buy
  invalid_lot_size             Quantity not multiple of 100
  insufficient_cash            Not enough cash to cover order
  single_position_limit_exceeded  Position would exceed 25% of account
  total_position_limit_exceeded   Total positions would exceed 80% of account

Sell Rules (reject with reason):
  suspended_sell_blocked       Stock is suspended
  price_missing                Current price is missing
  limit_down_sell_blocked      Stock is at limit down, cannot sell
  insufficient_available_shares  Not enough shares held
  t1_sell_blocked              Shares bought today cannot be sold (T+1)
  invalid_lot_size             Quantity not multiple of 100

Account management:
  - Each AI role has 200,000 CNY initial capital
  - Commission: 0.0005 (万五)
  - Slippage: 0.001 (0.1%)
  - T+1: bought shares are frozen, available next trading day
  - 做T: existing shares can be sold; new same-day buys are frozen
"""

from datetime import datetime

from app.models.paper import (
    PaperAccount, PaperPosition, PaperOrder, PaperTrade, ConditionOrder,
)


class PaperTradingService:
    """Paper trading engine enforcing all A-share rules in simulation.

    Works with model objects directly. No database session required.
    """

    COMMISSION_RATE = 0.0005
    SLIPPAGE_RATE = 0.001
    SINGLE_POSITION_LIMIT = 0.25
    TOTAL_POSITION_LIMIT = 0.80

    def __init__(self, account: PaperAccount):
        self.account = account
        self.positions: dict[str, PaperPosition] = {}
        self._next_order_id = 1
        self._next_trade_id = 1
        self._next_condition_id = 1

    # ------------------------------------------------------------------
    # Order submission (validation)
    # ------------------------------------------------------------------

    async def submit_order(
        self,
        stock_code: str,
        action: str,
        quantity: int,
        price: float,
        current_date: datetime,
        limit_up_price: float | None = None,
        limit_down_price: float | None = None,
        is_suspended: bool = False,
        condition_order_id: int | None = None,
    ) -> tuple[PaperOrder | None, str | None]:
        """Submit an order. Returns (order, reject_reason).

        On rejection ``order`` is None and ``reject_reason`` is a string key.
        On success ``order`` is a ``PaperOrder`` with status ``submitted``.
        """
        reject = self._validate_order(
            stock_code, action, quantity, price,
            limit_up_price, limit_down_price, is_suspended,
        )
        if reject:
            return None, reject

        order = PaperOrder(
            id=self._next_id("order"),
            account_id=self.account.id if self.account.id else 0,
            condition_order_id=condition_order_id,
            stock_code=stock_code,
            action=action,
            quantity=quantity,
            price=price,
            order_time=current_date,
            status="submitted",
            reject_reason=None,
            adjust_type="none",
        )
        return order, None

    def _validate_order(
        self,
        stock_code: str,
        action: str,
        quantity: int,
        price: float,
        limit_up_price: float | None,
        limit_down_price: float | None,
        is_suspended: bool,
    ) -> str | None:
        """Run validation checks. Returns a reject reason string or None."""
        # --- shared checks ---
        if not price or price <= 0:
            return "price_missing"

        if quantity <= 0 or quantity % 100 != 0:
            return "invalid_lot_size"

        # --- buy checks ---
        if action == "buy":
            if is_suspended:
                return "suspended_buy_blocked"
            if limit_up_price is None:
                return "limit_price_missing"
            if price > limit_up_price:
                return "price_above_limit_up"
            if price >= limit_up_price:
                return "limit_up_buy_blocked"

            cost = quantity * price
            if cost > self.account.cash:
                return "insufficient_cash"

            if cost > self.account.total_value * self.SINGLE_POSITION_LIMIT:
                return "single_position_limit_exceeded"

            existing_market_value = sum(
                p.market_value for p in self.positions.values()
            )
            if existing_market_value + cost > self.account.total_value * self.TOTAL_POSITION_LIMIT:
                return "total_position_limit_exceeded"

            return None

        # --- sell checks ---
        if action == "sell":
            if is_suspended:
                return "suspended_sell_blocked"
            if limit_down_price is None:
                return "limit_price_missing"
            if price < limit_down_price:
                return "price_below_limit_down"
            if price <= limit_down_price:
                return "limit_down_sell_blocked"

            position = self.positions.get(stock_code)
            if not position or position.total_shares < quantity:
                return "insufficient_available_shares"
            if position.available_shares < quantity:
                return "t1_sell_blocked"

            return None

        return f"unknown_action:{action}"

    # ------------------------------------------------------------------
    # Order execution
    # ------------------------------------------------------------------

    async def execute_order(self, order: PaperOrder) -> PaperTrade:
        """Execute a submitted order. Applies slippage & commission."""
        if order.status != "submitted":
            raise ValueError(f"Cannot execute order in status: {order.status}")

        if order.action == "buy":
            trade = self._execute_buy(order)
        else:
            trade = self._execute_sell(order)

        order.status = "filled"
        self._recalc_total_value()
        return trade

    def _execute_buy(self, order: PaperOrder) -> PaperTrade:
        executed_price = round(order.price * (1 + self.SLIPPAGE_RATE), 2)
        cost = order.quantity * executed_price
        commission = round(cost * self.COMMISSION_RATE, 2)
        total_cost = cost + commission

        self.account.cash -= total_cost

        position = self.positions.get(order.stock_code)
        if not position:
            position = PaperPosition(
                account_id=self.account.id if self.account.id else 0,
                stock_code=order.stock_code,
                total_shares=0,
                available_shares=0,
                frozen_shares=0,
                avg_cost=0.0,
                market_value=0.0,
            )
            self.positions[order.stock_code] = position

        new_total_cost = position.avg_cost * position.total_shares + cost
        position.total_shares += order.quantity
        position.frozen_shares += order.quantity
        position.avg_cost = (
            round(new_total_cost / position.total_shares, 3)
            if position.total_shares > 0 else 0.0
        )
        position.market_value = round(executed_price * position.total_shares, 2)

        return PaperTrade(
            id=self._next_id("trade"),
            order_id=order.id,
            account_id=self.account.id if self.account.id else 0,
            stock_code=order.stock_code,
            action="buy",
            quantity=order.quantity,
            price=executed_price,
            fee=commission,
            slippage=round(order.price * self.SLIPPAGE_RATE, 2),
            trade_time=order.order_time,
            adjust_type="none",
        )

    def _execute_sell(self, order: PaperOrder) -> PaperTrade:
        executed_price = round(order.price * (1 - self.SLIPPAGE_RATE), 2)
        proceeds = order.quantity * executed_price
        commission = round(proceeds * self.COMMISSION_RATE, 2)
        net_proceeds = proceeds - commission

        self.account.cash += net_proceeds

        position = self.positions[order.stock_code]
        position.total_shares -= order.quantity
        position.available_shares -= order.quantity

        if position.total_shares == 0:
            del self.positions[order.stock_code]
        else:
            position.market_value = round(
                executed_price * position.total_shares, 2
            )

        return PaperTrade(
            id=self._next_id("trade"),
            order_id=order.id,
            account_id=self.account.id if self.account.id else 0,
            stock_code=order.stock_code,
            action="sell",
            quantity=order.quantity,
            price=executed_price,
            fee=commission,
            slippage=round(order.price * self.SLIPPAGE_RATE, 2),
            trade_time=order.order_time,
            adjust_type="none",
        )

    # ------------------------------------------------------------------
    # Convenience: submit + execute in one call
    # ------------------------------------------------------------------

    async def buy(
        self,
        stock_code: str,
        quantity: int,
        price: float,
        current_date: datetime,
        limit_up_price: float | None = None,
        is_suspended: bool = False,
    ) -> tuple[PaperTrade | None, str | None]:
        """Submit and execute a buy order in one step.

        Returns (trade, reject_reason). On failure trade is None.
        """
        order, reject = await self.submit_order(
            stock_code, "buy", quantity, price, current_date,
            limit_up_price=limit_up_price, is_suspended=is_suspended,
        )
        if reject:
            return None, reject
        trade = await self.execute_order(order)
        return trade, None

    async def sell(
        self,
        stock_code: str,
        quantity: int,
        price: float,
        current_date: datetime,
        limit_down_price: float | None = None,
        is_suspended: bool = False,
    ) -> tuple[PaperTrade | None, str | None]:
        """Submit and execute a sell order in one step.

        Returns (trade, reject_reason). On failure trade is None.
        """
        order, reject = await self.submit_order(
            stock_code, "sell", quantity, price, current_date,
            limit_down_price=limit_down_price, is_suspended=is_suspended,
        )
        if reject:
            return None, reject
        trade = await self.execute_order(order)
        return trade, None

    # ------------------------------------------------------------------
    # Condition order processing
    # ------------------------------------------------------------------

    async def check_condition_order(
        self,
        condition: ConditionOrder,
        current_price: float,
        current_date: datetime,
        limit_up_price: float | None = None,
        limit_down_price: float | None = None,
        is_suspended: bool = False,
    ) -> tuple[PaperOrder | None, PaperTrade | None, str | None]:
        """Check and process a condition order.

        If the trigger condition is met, attempts to submit (and execute)
        the order. Execution may still be blocked by market conditions.

        Returns (order, trade, reject_reason).
        """
        triggered = False
        if condition.trigger_direction == "gte" and current_price >= condition.trigger_price:
            triggered = True
        elif condition.trigger_direction == "lte" and current_price <= condition.trigger_price:
            triggered = True

        if not triggered:
            condition.status = "waiting"
            return None, None, None

        condition.status = "triggered"

        order, reject = await self.submit_order(
            stock_code=condition.stock_code,
            action=condition.action,
            quantity=condition.quantity,
            price=current_price,
            current_date=current_date,
            limit_up_price=limit_up_price,
            limit_down_price=limit_down_price,
            is_suspended=is_suspended,
            condition_order_id=condition.id,
        )

        if reject or order is None:
            condition.status = "rejected"
            return order, None, reject

        trade = await self.execute_order(order)
        condition.status = "filled"
        return order, trade, None

    # ------------------------------------------------------------------
    # T+1 settlement
    # ------------------------------------------------------------------

    async def end_of_day_settlement(self):
        """Move frozen shares to available shares after market close."""
        for position in self.positions.values():
            position.available_shares += position.frozen_shares
            position.frozen_shares = 0

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _next_id(self, kind: str) -> int:
        if kind == "order":
            val = self._next_order_id
            self._next_order_id += 1
            return val
        val = self._next_trade_id
        self._next_trade_id += 1
        return val

    def _recalc_total_value(self):
        total_mv = sum(p.market_value for p in self.positions.values())
        self.account.total_value = round(self.account.cash + total_mv, 2)
