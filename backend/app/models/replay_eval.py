"""Replay and evaluation models."""

from sqlalchemy import Column, Integer, String, Float, Date, DateTime, JSON, ForeignKey, Text
from app.models.base import Base


class ReplaySession(Base):
    __tablename__ = "replay_session"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("paper_account.id"), nullable=False)
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=True)
    visible_data_until = Column(DateTime, nullable=False)
    status = Column(String(16), nullable=False, default="running")  # running/paused/done/failed


class AbnormalEventLog(Base):
    __tablename__ = "abnormal_event_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    replay_session_id = Column(Integer, ForeignKey("replay_session.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    event_time = Column(DateTime, nullable=False)
    event_type = Column(String(32), nullable=False)  # price_spike/volume_spike/near_limit/stop_loss/breakout
    event_detail = Column(JSON, nullable=True)
    ai_reeval_triggered = Column(Integer, nullable=False, default=0)  # boolean: 0 or 1


class StrategyEvaluation(Base):
    __tablename__ = "strategy_evaluation"

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_version_id = Column(Integer, ForeignKey("strategy_version.id"), nullable=False)
    ai_role_id = Column(Integer, ForeignKey("ai_role.id"), nullable=True)
    eval_start_date = Column(Date, nullable=False)
    eval_end_date = Column(Date, nullable=False)
    total_return = Column(Float, nullable=True)
    win_rate = Column(Float, nullable=True)
    profit_loss_ratio = Column(Float, nullable=True)
    max_drawdown = Column(Float, nullable=True)
    total_trades = Column(Integer, nullable=True)
    benchmark_return = Column(Float, nullable=True)
    suggestion = Column(String(16), nullable=True)  # keep/watch/freeze/deprecate
    detail_json = Column(JSON, nullable=True)
