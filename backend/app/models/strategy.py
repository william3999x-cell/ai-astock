"""Strategy, scan, and watchlist models."""

from sqlalchemy import (Column, Integer, String, Float, Date, DateTime,
                        Boolean, Text, JSON, ForeignKey, UniqueConstraint)
from app.models.base import Base, AuditMixin


# ── Market Scan ──

class MarketScanRun(Base):
    __tablename__ = "market_scan_run"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scan_date = Column(Date, nullable=False)
    status = Column(String(16), nullable=False, default="running")  # running/done/partial/failed
    total_stocks = Column(Integer, nullable=True)
    candidates_count = Column(Integer, nullable=True)
    failed_count = Column(Integer, nullable=True)
    failed_stocks = Column(JSON, nullable=True)


class MarketScanCandidate(Base):
    __tablename__ = "market_scan_candidate"
    __table_args__ = (
        UniqueConstraint("scan_run_id", "stock_code", name="uq_scan_candidate"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    scan_run_id = Column(Integer, ForeignKey("market_scan_run.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    stock_name = Column(String(32), nullable=True)
    risk_tags = Column(JSON, nullable=True)  # ["ST", "new_stock", "suspended", "low_liquidity"]
    rule_hits = Column(JSON, nullable=True)  # ["rule_breakout", "rule_volume", ...]
    score = Column(Float, nullable=True)


# ── Strategy ──

class Strategy(Base):
    __tablename__ = "strategy"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False, unique=True)
    status = Column(String(16), nullable=False, default="active")  # active/watching/frozen/deprecated
    description = Column(Text, nullable=True)


class StrategyVersion(Base):
    __tablename__ = "strategy_version"
    __table_args__ = (
        UniqueConstraint("strategy_id", "version", name="uq_strategy_version"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_id = Column(Integer, ForeignKey("strategy.id"), nullable=False)
    version = Column(String(16), nullable=False)
    config_json = Column(JSON, nullable=False)
    weight = Column(Float, nullable=False, default=1.0)
    is_active = Column(Boolean, nullable=False, default=True)


class StrategySignal(Base):
    __tablename__ = "strategy_signal"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scan_run_id = Column(Integer, ForeignKey("market_scan_run.id"), nullable=False)
    strategy_version_id = Column(Integer, ForeignKey("strategy_version.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    trade_date = Column(Date, nullable=False)
    signal_type = Column(String(16), nullable=False)  # buy_watch/sell_watch/hold/avoid
    score = Column(Float, nullable=False, default=0.0)
    confidence = Column(Float, nullable=True)
    reasons = Column(JSON, nullable=True)
    risk_tags = Column(JSON, nullable=True)
    adjust_type = Column(String(8), nullable=False, default="qfq")


# ── Watchlist ──

class WatchlistItem(Base):
    __tablename__ = "watchlist_item"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    watch_date = Column(Date, nullable=False)
    source_type = Column(String(32), nullable=False)  # scan/strategy/holding/condition_order/abnormal/manual
    watch_reason = Column(Text, nullable=True)
    watch_score = Column(Float, nullable=True)
    ai_priority_score = Column(Float, nullable=True)
    status = Column(String(24), nullable=False, default="active")
    # active/ai_selected/condition_order/holding/abnormal_tracking/expired
    scan_run_id = Column(Integer, ForeignKey("market_scan_run.id"), nullable=True)
    strategy_signal_ids = Column(JSON, nullable=True)
