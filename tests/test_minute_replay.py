"""Tests for MinuteReplayEngine — future-data prevention, condition orders,
abnormal events, AI re-evaluation timing."""

from datetime import datetime, timedelta

import pytest

from app.models.paper import ConditionOrder
from app.services.minute_replay_service import MinuteReplayEngine


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_minute_bar(
    stock_code: str = "000001",
    time: datetime | None = None,
    close: float = 10.0,
    change_pct: float = 0.0,
    volume_ratio: float = 1.0,
    limit_up: float | None = None,
    limit_down: float | None = None,
) -> dict:
    return {
        "stock_code": stock_code,
        "time": time or datetime(2026, 5, 17, 9, 35),
        "close": close,
        "change_pct": change_pct,
        "volume_ratio": volume_ratio,
        "limit_up": limit_up,
        "limit_down": limit_down,
    }


def make_condition(
    stock_code: str = "000001",
    trigger_price: float = 10.5,
    trigger_direction: str = "gte",
    action: str = "buy",
    quantity: int = 1000,
    status: str = "created",
) -> ConditionOrder:
    return ConditionOrder(
        id=1,
        account_id=1,
        stock_code=stock_code,
        condition_type="breakout",
        trigger_price=trigger_price,
        trigger_direction=trigger_direction,
        action=action,
        quantity=quantity,
        status=status,
    )


# ===================================================================
# REPLAY SESSION TESTS
# ===================================================================


class TestSessionCreation:
    """Replay session lifecycle."""

    def test_create_session_sets_visible_data_until(self):
        """visible_data_until should equal start_time on creation."""
        engine = MinuteReplayEngine()
        now = datetime(2026, 5, 17, 9, 30)
        session = engine.create_session(account_id=1, start_time=now)
        assert session.id is not None
        assert session.start_time == now
        assert session.visible_data_until == now
        assert session.status == "running"

    def test_create_session_is_active(self):
        """Created session should appear in active_sessions."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        assert session.id in engine.active_sessions


# ===================================================================
# VISIBLE_DATA_UNTIL TESTS
# ===================================================================


class TestVisibleDataUntil:
    """visible_data_until must never advance ahead of current minute."""

    async def test_visible_data_until_advances(self):
        """After replaying a minute, visible_data_until equals that minute."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        t1 = datetime(2026, 5, 17, 9, 31)
        bar = make_minute_bar(time=t1)
        result = await engine.replay_minute(session.id, bar)
        assert result["visible_data_until"] == t1

    async def test_future_bar_not_accessible(self):
        """Only the current bar's time is visible; can't see future bars."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        t1 = datetime(2026, 5, 17, 9, 31)
        bar = make_minute_bar(time=t1)
        state = engine._get_state(session.id)
        assert len(state.minute_bars) == 0

        # Process minute 1
        await engine.replay_minute(session.id, bar)

        # Should not have future bars in state
        assert len(state.minute_bars) == 1
        assert state.session.visible_data_until == t1

        # Replaying a bar in the past should be skipped
        past = datetime(2026, 5, 17, 9, 30)
        past_bar = make_minute_bar(time=past)
        result = await engine.replay_minute(session.id, past_bar)
        assert result.get("skipped") is True

    async def test_visible_data_until_never_ahead(self):
        """visible_data_until should never exceed the current bar time."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        t1 = datetime(2026, 5, 17, 9, 31)
        bar = make_minute_bar(time=t1)
        await engine.replay_minute(session.id, bar)
        state = engine._get_state(session.id)
        assert state.session.visible_data_until <= t1
        assert state.session.visible_data_until == t1


# ===================================================================
# CONDITION ORDER TESTS
# ===================================================================


class TestConditionOrder:
    """Condition order price triggers use 不复权 (adjust_type='none')."""

    async def test_condition_order_triggers_at_correct_price(self):
        """Order with trigger_direction='gte' triggers when price >= trigger."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond = make_condition(trigger_price=10.5, trigger_direction="gte")
        state.conditions.append(cond)

        bar = make_minute_bar(time=datetime(2026, 5, 17, 9, 31), close=10.5)
        triggers = engine.check_condition_orders(session.id, bar)
        assert len(triggers) == 1
        assert triggers[0]["condition_id"] == cond.id
        assert triggers[0]["current_price"] == 10.5

    async def test_condition_order_does_not_trigger_below_threshold(self):
        """Order with trigger_direction='gte' does not trigger below trigger."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond = make_condition(trigger_price=10.5, trigger_direction="gte")
        state.conditions.append(cond)

        bar = make_minute_bar(time=datetime(2026, 5, 17, 9, 31), close=10.4)
        triggers = engine.check_condition_orders(session.id, bar)
        assert len(triggers) == 0

    async def test_condition_order_lte_triggers_below_price(self):
        """Order with trigger_direction='lte' triggers when price <= trigger."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond = make_condition(trigger_price=9.5, trigger_direction="lte")
        state.conditions.append(cond)

        bar = make_minute_bar(time=datetime(2026, 5, 17, 9, 31), close=9.5)
        triggers = engine.check_condition_orders(session.id, bar)
        assert len(triggers) == 1

    async def test_condition_order_triggers_only_target_stock(self):
        """Only conditions for the current bar's stock code should trigger."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond_a = make_condition(stock_code="000001", trigger_price=10.0, trigger_direction="gte")
        cond_b = make_condition(stock_code="000002", trigger_price=10.0, trigger_direction="gte")
        state.conditions.extend([cond_a, cond_b])

        bar = make_minute_bar(stock_code="000001", close=10.0)
        triggers = engine.check_condition_orders(session.id, bar)
        assert len(triggers) == 1
        assert triggers[0]["stock_code"] == "000001"

    # ------------------------------------------------------------------
    # Condition order: 不复权 price
    # ------------------------------------------------------------------

    async def test_condition_order_uses_unadjusted_price(self):
        """Condition order trigger uses 不复权 (raw close) price, adjust_type='none'."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond = make_condition(trigger_price=10.5, trigger_direction="gte")
        state.conditions.append(cond)

        bar = make_minute_bar(time=datetime(2026, 5, 17, 9, 31), close=10.5)
        triggers = engine.check_condition_orders(session.id, bar)
        assert len(triggers) == 1
        assert triggers[0]["current_price"] == 10.5


# ===================================================================
# ABNORMAL EVENT TESTS
# ===================================================================


class TestAbnormalEvents:
    """Abnormal event detection rules."""

    def test_price_spike_detection(self):
        """5-minute change_pct > 3.0 triggers price_spike event."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(change_pct=3.5)
        events = engine.check_abnormal_events("000001", bar)
        assert "price_spike" in events

    def test_price_spike_no_false_positive(self):
        """change_pct <= 3.0 does not trigger price_spike."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(change_pct=2.9)
        events = engine.check_abnormal_events("000001", bar)
        assert "price_spike" not in events

    def test_volume_surge_detection(self):
        """volume_ratio > 3.0 triggers volume_surge event."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(volume_ratio=3.5)
        events = engine.check_abnormal_events("000001", bar)
        assert "volume_surge" in events

    def test_volume_surge_no_false_positive(self):
        """volume_ratio <= 3.0 does not trigger volume_surge."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(volume_ratio=2.5)
        events = engine.check_abnormal_events("000001", bar)
        assert "volume_surge" not in events

    def test_near_limit_up_detection(self):
        """close >= limit_up * 0.99 triggers near_limit_up."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(close=9.9, limit_up=10.0)
        events = engine.check_abnormal_events("000001", bar, limit_up=10.0)
        assert "near_limit_up" in events

    def test_near_limit_down_detection(self):
        """close <= limit_down * 1.01 triggers near_limit_down."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(close=5.05, limit_down=5.0)
        events = engine.check_abnormal_events("000001", bar, limit_down=5.0)
        assert "near_limit_down" in events

    def test_multiple_events_simultaneously(self):
        """A single bar can trigger multiple event types."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(
            close=9.95, change_pct=4.0, volume_ratio=4.0, limit_up=10.0,
        )
        events = engine.check_abnormal_events("000001", bar, limit_up=10.0)
        assert "price_spike" in events
        assert "volume_surge" in events
        assert "near_limit_up" in events


# ===================================================================
# ABNORMAL EVENT WAIT TESTS
# ===================================================================


class TestAbnormalWait:
    """2-minute trade block after abnormal event."""

    async def test_trade_blocked_after_abnormal_event(self):
        """Trade is blocked in the minute an abnormal event occurs."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        bar = make_minute_bar(
            time=datetime(2026, 5, 17, 9, 31),
            close=10.0, change_pct=4.0,
        )
        result = await engine.replay_minute(session.id, bar)
        assert result.get("trade_blocked") is True
        assert len(result["abnormal_events"]) > 0

    async def test_trade_blocked_for_2_minutes(self):
        """Trade remains blocked for 2 minutes after abnormal event."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)

        # Minute 1: abnormal event
        t1 = datetime(2026, 5, 17, 9, 31)
        await engine.replay_minute(session.id, make_minute_bar(
            time=t1, close=10.0, change_pct=4.0,
        ))

        # Minute 2: still blocked (1 minute elapsed)
        t2 = datetime(2026, 5, 17, 9, 32)
        result = await engine.replay_minute(session.id, make_minute_bar(
            time=t2, close=10.1, change_pct=0.5,
        ))
        assert result.get("trade_blocked") is True

    async def test_trade_unblocked_after_2_minutes(self):
        """Trade is allowed after 2-minute wait period."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)

        # Minute 1: abnormal event at 9:31
        t1 = datetime(2026, 5, 17, 9, 31)
        await engine.replay_minute(session.id, make_minute_bar(
            time=t1, close=10.0, change_pct=4.0,
        ))

        # Skip minutes 2 and 3 (the block clears at or after 2 min)
        t_after = datetime(2026, 5, 17, 9, 34)
        result = await engine.replay_minute(session.id, make_minute_bar(
            time=t_after, close=10.2, change_pct=0.5,
        ))

        state = engine._get_state(session.id)
        assert "000001" not in state.abnormal_blocks

    async def test_no_trade_block_without_abnormal(self):
        """Normal bars should not block trading."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        bar = make_minute_bar(time=datetime(2026, 5, 17, 9, 31), close=10.0)
        result = await engine.replay_minute(session.id, bar)
        assert result.get("trade_blocked") is None or result.get("trade_blocked") is False
        assert len(result["abnormal_events"]) == 0


# ===================================================================
# AI REEVALUATION TESTS
# ===================================================================


class TestAIReevaluation:
    """30-minute AI re-evaluation trigger and scope."""

    async def test_ai_reeval_triggers_first_time(self):
        """First ever call should trigger AI re-evaluation."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 9, 30),
        )
        assert needed is True

    async def test_ai_reeval_triggers_after_30_minutes(self):
        """Re-evaluation should fire after 30+ minutes."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        state.last_ai_reeval = datetime(2026, 5, 17, 9, 30)

        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 10, 1),
        )
        assert needed is True

    async def test_ai_reeval_does_not_trigger_early(self):
        """Before 30 minutes, re-evaluation should not fire."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        state.last_ai_reeval = datetime(2026, 5, 17, 9, 30)

        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 9, 45),
        )
        assert needed is False

    async def test_ai_reeval_scope_includes_holdings(self):
        """Re-evaluation scope includes held stocks."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        state.holdings.add("000001")
        state.holdings.add("000002")

        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 9, 30),
        )
        assert "000001" in stocks
        assert "000002" in stocks

    async def test_ai_reeval_scope_includes_condition_orders(self):
        """Re-evaluation scope includes stocks with active condition orders."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        cond = make_condition(stock_code="000003", status="created")
        state.conditions.append(cond)

        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 9, 30),
        )
        assert "000003" in stocks

    async def test_ai_reeval_scope_includes_abnormal_stocks(self):
        """Re-evaluation scope includes stocks with abnormal events."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        bar = make_minute_bar(
            stock_code="000004",
            time=datetime(2026, 5, 17, 9, 31),
            close=10.0, change_pct=4.0,
        )
        await engine.replay_minute(session.id, bar)

        # replay_minute already triggered first reeval at 9:31; call at 10:01
        # to get past the 30-minute window and check scope
        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 10, 1),
        )
        assert needed is True
        assert "000004" in stocks

    async def test_ai_reeval_scope_conditions_and_abnormal_only(self):
        """Re-evaluation scope does NOT include ALL stocks — only relevant ones."""
        engine = MinuteReplayEngine()
        session = engine.create_session(1, datetime(2026, 5, 17, 9, 30))
        state = engine._get_state(session.id)
        state.holdings.add("000001")

        needed, stocks = engine.should_trigger_ai_reeval(
            session.id, datetime(2026, 5, 17, 9, 30),
        )
        assert "000001" in stocks
        assert "999999" not in stocks


# =================================================================--
# NEGATIVE / EDGE CASE TESTS
# ===================================================================


class TestEdgeCases:
    """Boundary conditions and error cases."""

    def test_invalid_session_raises(self):
        """Accessing a non-existent session should raise ValueError."""
        engine = MinuteReplayEngine()
        with pytest.raises(ValueError, match="Session .* not found"):
            engine._get_state(999)

    def test_price_spike_negative_change(self):
        """Negative change_pct below -3.0 also triggers price_spike."""
        engine = MinuteReplayEngine()
        bar = make_minute_bar(change_pct=-4.0)
        events = engine.check_abnormal_events("000001", bar)
        assert "price_spike" in events
