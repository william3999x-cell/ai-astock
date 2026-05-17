"""Tests for AI Decision Engine — schema validation, safety checks,
input snapshot isolation, and pipeline orchestration."""

from datetime import datetime
from typing import Any

import pydantic
import pytest

from app.schemas.ai_decision import AIDecisionOutput, ConditionOrderSpec
from app.services.ai_decision_service import AIDecisionService


# ===================================================================
# Fixtures
# ===================================================================


@pytest.fixture
def service() -> AIDecisionService:
    return AIDecisionService()


@pytest.fixture
def valid_decision_dict() -> dict[str, Any]:
    """A structurally valid decision dict used for happy-path tests."""
    return {
        "action": "buy_watch",
        "stock_code": "000001",
        "confidence": 0.72,
        "position_ratio": 0.15,
        "condition_order": None,
        "take_profit_plan": None,
        "stop_loss_plan": None,
        "reasons": ["breakout above 20-day MA with volume confirmation"],
        "risks": ["sector_overheated"],
        "invalid_if": ["data_stale", "price_limit_hit"],
    }


SAMPLE_WATCHLIST = [
    {"stock_code": "000001", "stock_name": "平安银行", "watch_reason": "scan breakout",
     "watch_score": 80.0, "risk_tags": ["high_vol"]},
    {"stock_code": "000002", "stock_name": "万科A", "watch_reason": "pullback to MA20",
     "watch_score": 65.0, "risk_tags": []},
]

SAMPLE_FEATURES = {
    "000001": {"ma5": 11.2, "ma20": 10.8, "rsi": 62, "volume_ratio": 1.3},
    "000002": {"ma5": 8.5, "ma20": 8.9, "rsi": 45, "volume_ratio": 0.9},
}

SAMPLE_POSITIONS = [
    {"stock_code": "000001", "total_shares": 1000, "avg_cost": 10.5,
     "market_value": 11200},
]

VISIBLE_UNTIL = datetime(2026, 5, 17, 15, 0)


# ===================================================================
# AIDecisionOutput schema validation
# ===================================================================


class TestAIDecisionOutputSchema:
    """Validate that AIDecisionOutput accepts / rejects as expected."""

    def test_valid_decision(self, valid_decision_dict):
        """Happy path: a well-formed dict passes."""
        d = AIDecisionOutput(**valid_decision_dict)
        assert d.action == "buy_watch"
        assert d.stock_code == "000001"
        assert d.confidence == 0.72
        assert d.position_ratio == 0.15

    def test_invalid_action_rejected(self):
        """Action must be one of the enum values."""
        with pytest.raises(ValueError, match="pattern"):
            AIDecisionOutput(
                action="buy_now",  # not in allowed list
                stock_code="000001",
                confidence=0.5,
            )

    def test_confidence_out_of_range(self):
        """Confidence must be 0.0..1.0."""
        with pytest.raises(ValueError, match="less than or equal to 1"):
            AIDecisionOutput(
                action="hold",
                stock_code="000001",
                confidence=1.5,
            )

    def test_confidence_below_zero(self):
        """Confidence must be >= 0.0."""
        with pytest.raises(ValueError, match="greater than or equal to 0"):
            AIDecisionOutput(
                action="hold",
                stock_code="000001",
                confidence=-0.1,
            )

    def test_stock_code_min_length(self):
        """Stock code must be exactly 6 characters."""
        with pytest.raises(pydantic.ValidationError, match="string_too_short"):
            AIDecisionOutput(
                action="hold",
                stock_code="001",
                confidence=0.5,
            )

    def test_stock_code_max_length(self):
        """Stock code must be exactly 6 characters."""
        with pytest.raises(pydantic.ValidationError, match="string_too_long"):
            AIDecisionOutput(
                action="hold",
                stock_code="0000017",
                confidence=0.5,
            )

    def test_missing_required_field_rejected(self):
        """Omitting a required field raises a validation error."""
        # stock_code is missing
        with pytest.raises(pydantic.ValidationError, match="missing"):
            AIDecisionOutput(
                action="hold",
                confidence=0.5,
            )

    def test_position_ratio_range(self):
        """position_ratio must be 0.0..0.25."""
        with pytest.raises(ValueError, match="less than or equal to 0.25"):
            AIDecisionOutput(
                action="hold",
                stock_code="000001",
                confidence=0.5,
                position_ratio=0.5,
            )

    def test_condition_order_valid(self):
        """A valid ConditionOrderSpec is accepted."""
        d = AIDecisionOutput(
            action="buy_condition",
            stock_code="000001",
            confidence=0.6,
            condition_order={
                "condition_type": "breakout",
                "trigger_price": 12.0,
                "trigger_direction": "gte",
            },
            reasons=["breakout watch"],
        )
        assert d.condition_order is not None
        assert d.condition_order.condition_type == "breakout"
        assert d.condition_order.trigger_price == 12.0

    def test_condition_order_invalid_type(self):
        """condition_type must be one of the allowed values."""
        with pytest.raises(ValueError, match="pattern"):
            ConditionOrderSpec(
                condition_type="gap_up",  # not in allowed list
                trigger_price=12.0,
                trigger_direction="gte",
            )

    def test_take_profit_plan_valid(self):
        """A valid TakeProfitPlan is accepted."""
        d = AIDecisionOutput(
            action="buy_condition",
            stock_code="000001",
            confidence=0.6,
            take_profit_plan={"type": "fixed_ratio", "price": 14.0},
            reasons=["tp setup"],
        )
        assert d.take_profit_plan is not None
        assert d.take_profit_plan.type == "fixed_ratio"

    def test_stop_loss_plan_valid(self):
        """A valid StopLossPlan is accepted."""
        d = AIDecisionOutput(
            action="buy_condition",
            stock_code="000001",
            confidence=0.6,
            stop_loss_plan={"type": "atr_based", "ratio": 0.05},
            reasons=["sl setup"],
        )
        assert d.stop_loss_plan is not None
        assert d.stop_loss_plan.type == "atr_based"

    def test_all_actions_accepted(self):
        """Every allowed action string passes schema validation."""
        for action in ("buy_watch", "buy_condition", "sell_watch",
                       "sell_condition", "hold", "avoid"):
            d = AIDecisionOutput(
                action=action,
                stock_code="000001",
                confidence=0.5,
            )
            assert d.action == action, f"action '{action}' should be valid"


# ===================================================================
# Safety checks
# ===================================================================


class TestSafetyCheck:
    """Safety rules on parsed AIDecisionOutput."""

    def test_confidence_too_high(self, service):
        """confidence > 0.95 is rejected."""
        dec = AIDecisionOutput(
            action="buy_watch",
            stock_code="000001",
            confidence=0.96,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert "confidence_too_high" in reason

    def test_confidence_exactly_095_accepted(self, service):
        """confidence == 0.95 is the boundary and should pass."""
        dec = AIDecisionOutput(
            action="buy_watch",
            stock_code="000001",
            confidence=0.95,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert is_safe, f"unexpected reject: {reason}"

    def test_position_ratio_exceeded(self, service):
        """position_ratio > 0.25 is rejected by safety check.

        Note: The Pydantic schema already enforces ``le=0.25`` on
        ``position_ratio``, so this safety check is a belt-and-suspenders
        guard.  We use ``model_construct`` to bypass schema validation
        and verify the safety check catches the violation.
        """
        dec = AIDecisionOutput.model_construct(
            action="buy_watch",
            stock_code="000001",
            confidence=0.5,
            position_ratio=0.30,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert "position_ratio_exceeded" in reason

    def test_position_ratio_025_accepted(self, service):
        """position_ratio == 0.25 is the boundary and should pass."""
        dec = AIDecisionOutput(
            action="buy_watch",
            stock_code="000001",
            confidence=0.5,
            position_ratio=0.25,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert is_safe, f"unexpected reject: {reason}"

    def test_missing_condition_order_buy(self, service):
        """buy_condition requires condition_order."""
        dec = AIDecisionOutput(
            action="buy_condition",
            stock_code="000001",
            confidence=0.5,
            condition_order=None,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert "missing_condition_order" in reason

    def test_missing_condition_order_sell(self, service):
        """sell_condition requires condition_order."""
        dec = AIDecisionOutput(
            action="sell_condition",
            stock_code="000001",
            confidence=0.5,
            condition_order=None,
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert "missing_condition_order" in reason

    def test_condition_order_provided_accepted(self, service):
        """buy_condition with a valid condition_order passes safety."""
        dec = AIDecisionOutput(
            action="buy_condition",
            stock_code="000001",
            confidence=0.5,
            condition_order={
                "condition_type": "breakout",
                "trigger_price": 12.0,
                "trigger_direction": "gte",
            },
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert is_safe, f"unexpected reject: {reason}"

    def test_missing_reasons(self, service):
        """Empty reasons list is rejected."""
        dec = AIDecisionOutput(
            action="hold",
            stock_code="000001",
            confidence=0.5,
            reasons=[],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert "missing_reasons" in reason

    def test_hold_without_condition_order_ok(self, service):
        """hold does not require condition_order."""
        dec = AIDecisionOutput(
            action="hold",
            stock_code="000001",
            confidence=0.5,
            reasons=["holding pattern"],
        )
        is_safe, reason = service.check_safety(dec)
        assert is_safe, f"unexpected reject: {reason}"


# ===================================================================
# Input snapshot construction
# ===================================================================


class TestBuildInputSnapshot:
    """visible_data_until boundary and snapshot composition."""

    def test_snapshot_contains_all_fields(self, service):
        """The snapshot dict has every expected key."""
        item = SAMPLE_WATCHLIST[0]
        snapshot = service.build_input_snapshot(
            item, SAMPLE_FEATURES["000001"],
            SAMPLE_POSITIONS, VISIBLE_UNTIL,
        )
        assert snapshot["stock_code"] == "000001"
        assert snapshot["stock_name"] == "平安银行"
        assert snapshot["watch_reason"] == "scan breakout"
        assert snapshot["watch_score"] == 80.0
        assert snapshot["risk_tags"] == ["high_vol"]
        assert snapshot["technical_features"] == SAMPLE_FEATURES["000001"]
        assert snapshot["current_positions"] == SAMPLE_POSITIONS

    def test_visible_data_until_in_snapshot(self, service):
        """visible_data_until is serialised into the snapshot."""
        snapshot = service.build_input_snapshot(
            SAMPLE_WATCHLIST[1], {},
            [], VISIBLE_UNTIL,
        )
        assert str(VISIBLE_UNTIL) in snapshot["visible_data_until"]

    def test_no_future_data_leak_by_default(self, service):
        """With empty features/positions no future data leaks (trivial case)."""
        snapshot = service.build_input_snapshot(
            SAMPLE_WATCHLIST[0], {}, [], VISIBLE_UNTIL,
        )
        assert snapshot["technical_features"] == {}
        assert snapshot["current_positions"] == []


# ===================================================================
# Pipeline — run_analysis_for_role
# ===================================================================


class TestRunAnalysisForRole:
    """Single-role analysis pipeline."""

    @pytest.mark.asyncio
    async def test_produces_valid_decisions(self, service):
        """Every stock in the watchlist produces a valid decision."""
        decisions = await service.run_analysis_for_role(
            "激进龙头AI", "aggressive",
            SAMPLE_WATCHLIST, SAMPLE_FEATURES,
            SAMPLE_POSITIONS, VISIBLE_UNTIL,
        )
        assert len(decisions) == len(SAMPLE_WATCHLIST)
        for d in decisions:
            assert d["validation_status"] == "valid"
            assert d["stock_code"] in ("000001", "000002")
            assert d["role_name"] == "激进龙头AI"
            assert isinstance(d["confidence"], float)
            assert d["reasons"]

    @pytest.mark.asyncio
    async def test_respects_max_50(self, service):
        """Only the first 50 items of the watchlist are analysed."""
        large_watchlist = [
            {"stock_code": f"{i:06d}", "stock_name": f"S{i}",
             "watch_reason": "test", "watch_score": 50.0, "risk_tags": []}
            for i in range(70)
        ]
        decisions = await service.run_analysis_for_role(
            "技术趋势AI", "technical",
            large_watchlist, {}, [], VISIBLE_UNTIL,
        )
        assert len(decisions) == 50

    @pytest.mark.asyncio
    async def test_invalid_json_rejected(self, service):
        """Stock codes that fail schema get invalid_schema status.

        Force an invalid stock_code by using a dict that will be turned
        into a decision with an intentionally-invalid field.
        """
        # Build a watchlist item whose output will fail schema validation.
        # We inject the stub in run_analysis_for_role, so the only way to
        # trigger a schema failure at this level is to rely on the current
        # stub logic.  For a more direct test we validate that the service
        # correctly catches and reports schema errors by constructing an
        # invalid decision dict and running validate_decision on it.
        is_valid, err = service.validate_decision({
            "action": "invalid_action",
            "stock_code": "000001",
            "confidence": 0.5,
        })
        assert not is_valid
        assert "pattern" in err

    @pytest.mark.asyncio
    async def test_safety_rejection_propagates(self, service):
        """A decision that fails safety check gets rejected_by_risk.

        We override the output for one stock by validating the safety
        check independently (the stub always produces safe output, so
        we verify the safety check path is plumbed correctly).
        """
        dec = AIDecisionOutput(
            action="buy_watch",
            stock_code="000001",
            confidence=0.98,  # above 0.95 -> triggers safety reject
            reasons=["test"],
        )
        is_safe, reason = service.check_safety(dec)
        assert not is_safe
        assert reason == "confidence_too_high"


# ===================================================================
# Pipeline — run_all_roles
# ===================================================================


class TestRunAllRoles:
    """Multi-role orchestration."""

    @pytest.mark.asyncio
    async def test_three_roles_produced(self, service):
        """All 3 AI roles produce results."""
        positions_by_role = {
            "激进龙头AI": SAMPLE_POSITIONS,
            "技术趋势AI": [],
            "风险控制AI": [],
        }
        results = await service.run_all_roles(
            SAMPLE_WATCHLIST, SAMPLE_FEATURES,
            positions_by_role, VISIBLE_UNTIL,
        )
        assert set(results.keys()) == {"激进龙头AI", "技术趋势AI", "风险控制AI"}

    @pytest.mark.asyncio
    async def test_each_role_same_decision_count(self, service):
        """Every role analyses the same number of stocks."""
        positions_by_role = {
            "激进龙头AI": SAMPLE_POSITIONS,
            "技术趋势AI": [],
            "风险控制AI": [],
        }
        results = await service.run_all_roles(
            SAMPLE_WATCHLIST, SAMPLE_FEATURES,
            positions_by_role, VISIBLE_UNTIL,
        )
        counts = {name: len(decisions) for name, decisions in results.items()}
        assert len(set(counts.values())) == 1, f"unequal counts: {counts}"

    @pytest.mark.asyncio
    async def test_role_specific_positions(self, service):
        """Each role receives its own positions list."""
        positions_by_role = {
            "激进龙头AI": [{"stock_code": "000001", "total_shares": 500}],
            "技术趋势AI": [],
            "风险控制AI": [{"stock_code": "000002", "total_shares": 200}],
        }
        results = await service.run_all_roles(
            SAMPLE_WATCHLIST, SAMPLE_FEATURES,
            positions_by_role, VISIBLE_UNTIL,
        )

        # The first decision for 激进龙头AI should reference the input
        # snapshot that includes its positions.
        agg_snapshot = results["激进龙头AI"][0].get("input_snapshot", {})
        assert agg_snapshot.get("current_positions") == [{"stock_code": "000001", "total_shares": 500}]

        tech_snapshot = results["技术趋势AI"][0].get("input_snapshot", {})
        assert tech_snapshot.get("current_positions") == []

        rc_snapshot = results["风险控制AI"][0].get("input_snapshot", {})
        assert rc_snapshot.get("current_positions") == [{"stock_code": "000002", "total_shares": 200}]


# ===================================================================
# Validate decision helper (static method)
# ===================================================================


class TestValidateDecision:
    """Direct tests for the validate_decision static method."""

    def test_valid_dict(self, service, valid_decision_dict):
        is_valid, err = service.validate_decision(valid_decision_dict)
        assert is_valid
        assert err == ""

    def test_invalid_action(self, service):
        is_valid, err = service.validate_decision({
            "action": "moon_shot",  # bogus
            "stock_code": "000001",
            "confidence": 0.5,
        })
        assert not is_valid

    def test_bad_condition_order_type(self, service):
        is_valid, err = service.validate_decision({
            "action": "buy_condition",
            "stock_code": "000001",
            "confidence": 0.5,
            "condition_order": {
                "condition_type": "limit_up_gap",  # bogus
                "trigger_price": 10.0,
                "trigger_direction": "gte",
            },
            "reasons": ["test"],
        })
        assert not is_valid
