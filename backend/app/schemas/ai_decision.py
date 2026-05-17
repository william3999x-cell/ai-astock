"""Pydantic models for AI decision JSON schema validation."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ConditionOrderSpec(BaseModel):
    """Specification for a condition order to be placed on the paper trading account.

    Used within an AIDecisionOutput to describe the desired trigger-based order.
    """

    condition_type: str = Field(
        ...,
        pattern="^(breakout|pullback|stop_loss|take_profit|abnormal_event)$",
    )
    trigger_price: float
    trigger_direction: str = Field(..., pattern="^(gte|lte)$")
    valid_until: Optional[datetime] = None


class TakeProfitPlan(BaseModel):
    """Take-profit plan associated with an AI decision."""

    type: str = Field(..., pattern="^(fixed_ratio|atr_based)$")
    price: Optional[float] = None
    ratio: Optional[float] = None


class StopLossPlan(BaseModel):
    """Stop-loss plan associated with an AI decision."""

    type: str = Field(..., pattern="^(fixed_ratio|atr_based)$")
    price: Optional[float] = None
    ratio: Optional[float] = None


class AIDecisionOutput(BaseModel):
    """Structured output that every AI role must produce for a single stock.

    This is the canonical JSON schema that all AI-generated decisions
    must conform to. Outputs that fail validation are rejected and recorded
    with ``validation_status = "invalid_schema"``.
    """

    action: str = Field(
        ...,
        pattern="^(buy_watch|buy_condition|sell_watch|sell_condition|hold|avoid)$",
    )
    stock_code: str = Field(..., min_length=6, max_length=6)
    confidence: float = Field(..., ge=0.0, le=1.0)
    position_ratio: Optional[float] = Field(None, ge=0.0, le=0.25)
    condition_order: Optional[ConditionOrderSpec] = None
    take_profit_plan: Optional[TakeProfitPlan] = None
    stop_loss_plan: Optional[StopLossPlan] = None
    reasons: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    invalid_if: list[str] = Field(default_factory=list)
