"""SQLAlchemy declarative base and shared mixins."""

from datetime import datetime
from sqlalchemy import Column, Integer, DateTime, String, func
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class AuditMixin:
    """Shared audit columns: source tracking and timestamps."""
    source = Column(String(64), nullable=False, default="unknown")
    fetched_at = Column(DateTime, nullable=False, default=func.now())
    raw_hash = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=func.now(), server_default=func.now())
    updated_at = Column(DateTime, nullable=False, default=func.now(), onupdate=func.now())
