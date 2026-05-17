"""Paper trading models: accounts, orders, trades, positions, condition orders."""

from sqlalchemy import (Column, Integer, String, Float, Date, DateTime,
                        Boolean, ForeignKey, UniqueConstraint, Text, JSON)
from app.models.base import Base


class PaperAccount(Base):
    __tablename__ = "paper_account"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False)
    ai_role_id = Column(Integer, ForeignKey("ai_role.id"), nullable=True)
    initial_cash = Column(Float, nullable=False, default=200000.0)
    cash = Column(Float, nullable=False, default=200000.0)
    total_value = Column(Float, nullable=False, default=200000.0)
    status = Column(String(16), nullable=False, default="active")


class ConditionOrder(Base):
    __tablename__ = "condition_order"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("paper_account.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    condition_type = Column(String(32), nullable=False)  # breakout/pullback/stop_loss/take_profit/abnormal_event
    trigger_price = Column(Float, nullable=False)
    trigger_direction = Column(String(8), nullable=False)  # gte/lte
    action = Column(String(16), nullable=False)  # buy/sell
    quantity = Column(Integer, nullable=False)
    valid_until = Column(DateTime, nullable=True)
    status = Column(String(16), nullable=False, default="created")
    # created/waiting/triggered/submitted/filled/rejected/expired/cancelled
    ai_decision_id = Column(Integer, ForeignKey("ai_decision_snapshot.id"), nullable=True)


class PaperOrder(Base):
    __tablename__ = "paper_order"

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("paper_account.id"), nullable=False)
    condition_order_id = Column(Integer, ForeignKey("condition_order.id"), nullable=True)
    stock_code = Column(String(16), nullable=False)
    action = Column(String(8), nullable=False)  # buy/sell
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    order_time = Column(DateTime, nullable=False)
    status = Column(String(16), nullable=False, default="submitted")
    # submitted/filled/rejected/cancelled
    reject_reason = Column(String(64), nullable=True)
    adjust_type = Column(String(8), nullable=False, default="none")


class PaperTrade(Base):
    __tablename__ = "paper_trade"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey("paper_order.id"), nullable=False)
    account_id = Column(Integer, ForeignKey("paper_account.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    action = Column(String(8), nullable=False)
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    fee = Column(Float, nullable=False, default=0.0)
    slippage = Column(Float, nullable=False, default=0.0)
    trade_time = Column(DateTime, nullable=False)
    adjust_type = Column(String(8), nullable=False, default="none")


class PaperPosition(Base):
    __tablename__ = "paper_position"
    __table_args__ = (
        UniqueConstraint("account_id", "stock_code", name="uq_paper_position"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    account_id = Column(Integer, ForeignKey("paper_account.id"), nullable=False)
    stock_code = Column(String(16), nullable=False)
    total_shares = Column(Integer, nullable=False, default=0)
    available_shares = Column(Integer, nullable=False, default=0)
    frozen_shares = Column(Integer, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0.0)
    market_value = Column(Float, nullable=False, default=0.0)
