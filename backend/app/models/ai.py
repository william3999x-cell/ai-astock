"""AI decision models: roles, decision snapshots."""

from sqlalchemy import (Column, Integer, String, Float, DateTime, Text, JSON,
                        ForeignKey)
from app.models.base import Base


class AIRole(Base):
    __tablename__ = "ai_role"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False, unique=True)
    style = Column(String(128), nullable=False)  # aggressive/technical/risk_control
    prompt_version = Column(String(16), nullable=False, default="v1")
    model_name = Column(String(32), nullable=False)


class AIDecisionSnapshot(Base):
    __tablename__ = "ai_decision_snapshot"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ai_role_id = Column(Integer, ForeignKey("ai_role.id"), nullable=False)
    watchlist_item_id = Column(Integer, ForeignKey("watchlist_item.id"), nullable=True)
    as_of_time = Column(DateTime, nullable=False)
    visible_data_until = Column(DateTime, nullable=False)
    prompt_version = Column(String(16), nullable=False)
    model_name = Column(String(32), nullable=False)
    input_snapshot = Column(JSON, nullable=True)
    output_json = Column(JSON, nullable=True)
    validation_status = Column(String(16), nullable=False, default="pending")
    # pending/valid/invalid_schema/rejected_by_risk/executed/failed
    reject_reason = Column(Text, nullable=True)
