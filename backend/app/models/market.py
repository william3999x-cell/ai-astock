"""Market data models: stocks, daily bars, minute bars, extra snapshots."""

from sqlalchemy import (Column, Integer, BigInteger, String, Float,
                        Date, DateTime, Boolean, UniqueConstraint, Index)
from app.models.base import Base, AuditMixin


class StockBasic(Base, AuditMixin):
    __tablename__ = "stock_basic"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False, unique=True, index=True)
    stock_name = Column(String(32), nullable=False)
    exchange = Column(String(8), nullable=False)  # sh/sz/bj
    list_date = Column(Date, nullable=True)
    is_st = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)


class DailyMarketBar(Base, AuditMixin):
    __tablename__ = "daily_market_bar"
    __table_args__ = (
        UniqueConstraint("stock_code", "trade_date", "adjust_type", "source",
                         name="uq_daily_bar"),
        Index("ix_daily_bar_code_date", "stock_code", "trade_date"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    trade_date = Column(Date, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(BigInteger, nullable=False)
    amount = Column(Float, nullable=False)
    adjust_type = Column(String(8), nullable=False, default="none")  # none/qfq/hfq


class MinuteMarketBar(Base, AuditMixin):
    __tablename__ = "minute_market_bar"
    __table_args__ = (
        UniqueConstraint("stock_code", "trade_datetime", "adjust_type", "source",
                         name="uq_minute_bar"),
        Index("ix_minute_bar_code_time", "stock_code", "trade_datetime"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    trade_datetime = Column(DateTime, nullable=False)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(BigInteger, nullable=False)
    amount = Column(Float, nullable=False)
    adjust_type = Column(String(8), nullable=False, default="none")


class MarketExtraSnapshot(Base, AuditMixin):
    __tablename__ = "market_extra_snapshot"
    __table_args__ = (
        UniqueConstraint("stock_code", "trade_date", "source", name="uq_extra_snapshot"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    trade_date = Column(Date, nullable=False)
    turnover_rate = Column(Float, nullable=True)
    pe = Column(Float, nullable=True)
    pb = Column(Float, nullable=True)
    market_cap = Column(Float, nullable=True)
    limit_up_price = Column(Float, nullable=True)
    limit_down_price = Column(Float, nullable=True)


class HotStockReference(Base, AuditMixin):
    __tablename__ = "hot_stock_reference"

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    trade_date = Column(Date, nullable=False)
    hot_reason = Column(String(256), nullable=True)
    hot_rank = Column(Integer, nullable=True)
    source_name = Column(String(64), nullable=False, default="ths_hotspot")
