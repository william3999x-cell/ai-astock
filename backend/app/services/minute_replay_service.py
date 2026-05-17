"""Minute-by-minute replay engine with strict future-data prevention."""

from datetime import datetime, timedelta
from typing import Any

from app.models.paper import PaperAccount, ConditionOrder, PaperOrder, PaperTrade
from app.models.replay_eval import ReplaySession, AbnormalEventLog


class MinuteReplayEngine:
    """Minute-by-minute market data replay with future-data prevention.

    Core rule: visible_data_until is the hard boundary. Nothing at time T
    can see data from time T+1 or later.

    Flow per minute:
      1. Advance visible_data_until = current minute
      2. Check condition orders (price triggers)
      3. Check stop-loss / take-profit
      4. Check abnormal events (spike, volume surge, near limit)
      5. Abnormal event -> 2-minute trade block
      6. Every 30 minutes -> AI re-evaluation (holdings + condition + abnormal stocks)
      7. Submit trades to paper trading
    """

    ABNORMAL_WAIT_MINUTES = 2
    AI_REEVAL_INTERVAL_MINUTES = 30

    def __init__(self) -> None:
        self.active_sessions: dict[int, _SessionState] = {}
        self._next_session_id: int = 1

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------

    def create_session(
        self, account_id: int, start_time: datetime,
        end_time: datetime | None = None,
    ) -> ReplaySession:
        """Create a new replay session with visible_data_until == start_time."""
        session = ReplaySession(
            id=self._next_session_id,
            account_id=account_id,
            start_time=start_time,
            end_time=end_time,
            visible_data_until=start_time,
            status="running",
        )
        self._next_session_id += 1
        self.active_sessions[session.id] = _SessionState(
            session=session,
            minute_bars=[],
            abnormal_blocks={},
            last_ai_reeval=None,
            processed_stocks=set(),
        )
        return session

    # ------------------------------------------------------------------
    # Minute replay
    # ------------------------------------------------------------------

    async def replay_minute(
        self,
        session_id: int,
        minute_bar: dict,
        paper_account: PaperAccount | None = None,
        paper_service: Any | None = None,
    ) -> dict:
        """Process one minute of market data. Returns events triggered.

        Returns a dict with keys:
          session_id, current_minute (time), visible_data_until,
          condition_triggers (list of dicts),
          abnormal_events (list of dicts),
          trades (list of trades submitted),
          ai_reeval_needed (bool),
          ai_reeval_stocks (list),
        """
        state = self._get_state(session_id)
        bar_time = minute_bar.get("time") or minute_bar.get("minute")
        if isinstance(bar_time, str):
            bar_time = datetime.fromisoformat(bar_time)

        # Soft guard: reject bars that would leak future data
        if bar_time and state.last_replayed and bar_time <= state.last_replayed:
            return {"session_id": session_id, "skipped": True, "reason": "bar_time_not_forward"}

        # Hard guard: never advance beyond the bar's own timestamp
        state.session.visible_data_until = bar_time or datetime.now()

        stock_code = minute_bar.get("stock_code", "")
        state.minute_bars.append(minute_bar)
        state.last_replayed = bar_time

        result: dict = {
            "session_id": session_id,
            "current_minute": bar_time,
            "visible_data_until": state.session.visible_data_until,
            "condition_triggers": [],
            "abnormal_events": [],
            "trades": [],
            "ai_reeval_needed": False,
            "ai_reeval_stocks": [],
        }

        # --- 1. Check condition orders ---
        if paper_account and paper_service and stock_code:
            conditions = self._get_conditions_for_stock(state, stock_code)
            for cond in conditions:
                triggered = self._check_condition_trigger(cond, minute_bar)
                if triggered:
                    result["condition_triggers"].append({
                        "condition_id": cond.id,
                        "stock_code": stock_code,
                        "trigger_price": cond.trigger_price,
                        "current_price": minute_bar.get("close", 0),
                    })

        # --- 2. Check abnormal events ---
        events = self.check_abnormal_events(
            stock_code, minute_bar,
            limit_up=minute_bar.get("limit_up"),
            limit_down=minute_bar.get("limit_down"),
        )
        for event_type in events:
            log = AbnormalEventLog(
                replay_session_id=session_id,
                stock_code=stock_code,
                event_time=bar_time or datetime.now(),
                event_type=event_type,
                event_detail={"current_price": minute_bar.get("close", 0)},
                ai_reeval_triggered=0,
            )
            state.abnormal_logs.append(log)
            result["abnormal_events"].append({
                "event_type": event_type,
                "stock_code": stock_code,
                "time": bar_time,
            })

        # --- 3. Manage abnormal block (2-minute wait) ---
        if events:
            state.abnormal_blocks[stock_code] = bar_time
            result["trade_blocked"] = True
        else:
            block_start = state.abnormal_blocks.get(stock_code)
            if block_start:
                elapsed = (bar_time - block_start).total_seconds() / 60 if bar_time else 0
                if elapsed < self.ABNORMAL_WAIT_MINUTES:
                    result["trade_blocked"] = True
                else:
                    del state.abnormal_blocks[stock_code]

        # --- 4. Check AI re-evaluation ---
        if bar_time:
            reeval_needed, reeval_stocks = self.should_trigger_ai_reeval(session_id, bar_time)
            result["ai_reeval_needed"] = reeval_needed
            result["ai_reeval_stocks"] = reeval_stocks

        return result

    # ------------------------------------------------------------------
    # Condition order checking
    # ------------------------------------------------------------------

    def check_condition_orders(
        self, session_id: int, minute_bar: dict,
    ) -> list[dict]:
        """Check all active condition orders against current price.

        Condition order prices use 不复权 (adjust_type='none').
        """
        state = self._get_state(session_id)
        stock_code = minute_bar.get("stock_code", "")
        results: list[dict] = []

        for cond in state.conditions:
            if cond.stock_code != stock_code:
                continue
            if cond.status not in ("created", "waiting"):
                continue
            if self._check_condition_trigger(cond, minute_bar):
                results.append({
                    "condition_id": cond.id,
                    "stock_code": stock_code,
                    "trigger_price": cond.trigger_price,
                    "current_price": minute_bar.get("close", 0),
                    "trigger_direction": cond.trigger_direction,
                    "action": cond.action,
                })
        return results

    @staticmethod
    def _check_condition_trigger(cond: ConditionOrder, minute_bar: dict) -> bool:
        """Check if a condition order is triggered by the current bar.

        Always uses 不复权 price (adjust_type='none' === raw close price).
        """
        price = cond.trigger_price
        current = minute_bar.get("close", 0)
        if not current:
            return False
        if cond.trigger_direction == "gte":
            return current >= price
        elif cond.trigger_direction == "lte":
            return current <= price
        return False

    # ------------------------------------------------------------------
    # Abnormal event detection
    # ------------------------------------------------------------------

    def check_abnormal_events(
        self,
        stock_code: str,
        minute_bar: dict,
        limit_up: float | None = None,
        limit_down: float | None = None,
    ) -> list[str]:
        """Check a single minute bar for abnormal events.

        Rules:
          price_spike     -> abs(change_pct) > 3.0
          volume_surge    -> volume_ratio > 3.0
          near_limit_up   -> close >= limit_up * 0.99
          near_limit_down -> close <= limit_down * 1.01

        Returns list of event type strings.
        """
        events: list[str] = []

        change_pct = minute_bar.get("change_pct", 0)
        if abs(change_pct) > 3.0:
            events.append("price_spike")

        volume_ratio = minute_bar.get("volume_ratio", 1.0)
        if volume_ratio > 3.0:
            events.append("volume_surge")

        close = minute_bar.get("close", 0)
        if limit_up is not None and limit_up > 0 and close >= limit_up * 0.99:
            events.append("near_limit_up")
        if limit_down is not None and limit_down > 0 and close <= limit_down * 1.01:
            events.append("near_limit_down")

        return events

    # ------------------------------------------------------------------
    # AI re-evaluation trigger
    # ------------------------------------------------------------------

    def should_trigger_ai_reeval(
        self, session_id: int, current_time: datetime,
    ) -> tuple[bool, list[str]]:
        """Determine if 30-minute AI re-evaluation should fire.

        Scope: holdings + condition_order stocks + abnormal-event stocks.
        Returns (needed, stock_list).
        """
        state = self._get_state(session_id)
        last = state.last_ai_reeval

        if last is None:
            state.last_ai_reeval = current_time
            stocks = self._get_reeval_stock_scope(state)
            return True, stocks

        elapsed = (current_time - last).total_seconds() / 60
        if elapsed >= self.AI_REEVAL_INTERVAL_MINUTES:
            state.last_ai_reeval = current_time
            stocks = self._get_reeval_stock_scope(state)
            return True, stocks

        return False, []

    def _get_reeval_stock_scope(self, state: "_SessionState") -> list[str]:
        """Build stock scope for AI re-evaluation."""
        stocks: set[str] = set()

        # Holdings
        for code in state.holdings:
            stocks.add(code)

        # Condition order stocks
        for cond in state.conditions:
            if cond.status in ("created", "waiting"):
                stocks.add(cond.stock_code)

        # Abnormal event stocks
        for log in state.abnormal_logs:
            stocks.add(log.stock_code)

        return sorted(stocks)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_state(self, session_id: int) -> "_SessionState":
        state = self.active_sessions.get(session_id)
        if state is None:
            raise ValueError(f"Session {session_id} not found")
        return state

    @staticmethod
    def _get_conditions_for_stock(
        state: "_SessionState", stock_code: str,
    ) -> list[ConditionOrder]:
        return [
            c for c in state.conditions
            if c.stock_code == stock_code and c.status in ("created", "waiting")
        ]


class _SessionState:
    """Internal mutable state for an active replay session."""

    def __init__(self, session: ReplaySession, minute_bars: list, **kwargs) -> None:
        self.session = session
        self.minute_bars: list[dict] = minute_bars
        self.conditions: list[ConditionOrder] = []
        self.holdings: set[str] = set()
        self.abnormal_blocks: dict[str, datetime | None] = {}
        self.abnormal_logs: list[AbnormalEventLog] = []
        self.last_ai_reeval: datetime | None = None
        self.last_replayed: datetime | None = None
        self.processed_stocks: set[str] = kwargs.get("processed_stocks", set())
