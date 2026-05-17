"""Technical feature model."""

from sqlalchemy import Column, Integer, String, Float, Date, UniqueConstraint, Index
from app.models.base import Base, AuditMixin


class TechnicalFeatureDaily(Base, AuditMixin):
    __tablename__ = "technical_feature_daily"
    __table_args__ = (
        UniqueConstraint("stock_code", "trade_date", "adjust_type",
                         name="uq_tech_feature"),
        Index("ix_tech_feature_code_date", "stock_code", "trade_date"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(16), nullable=False)
    trade_date = Column(Date, nullable=False)
    adjust_type = Column(String(8), nullable=False, default="qfq")

    ma5 = Column(Float, nullable=True)
    ma10 = Column(Float, nullable=True)
    ma20 = Column(Float, nullable=True)
    ma60 = Column(Float, nullable=True)
    change_pct = Column(Float, nullable=True)
    amount = Column(Float, nullable=True)
    turnover_rate = Column(Float, nullable=True)
    volume_ratio = Column(Float, nullable=True)
    volatility = Column(Float, nullable=True)
    atr14 = Column(Float, nullable=True)
    rsi14 = Column(Float, nullable=True)
