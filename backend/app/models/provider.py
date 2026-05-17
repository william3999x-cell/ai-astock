"""Provider health and sync task models."""

from sqlalchemy import Column, Integer, String, DateTime, Text, JSON
from app.models.base import Base, AuditMixin


class ProviderHealth(Base):
    __tablename__ = "provider_health"

    id = Column(Integer, primary_key=True, autoincrement=True)
    provider_name = Column(String(64), nullable=False, unique=True)
    status = Column(String(16), nullable=False, default="unknown")  # unknown/checking/healthy/degraded/failed/disabled
    last_check_at = Column(DateTime, nullable=True)
    last_success_at = Column(DateTime, nullable=True)
    consecutive_failures = Column(Integer, nullable=False, default=0)
    error_message = Column(Text, nullable=True)
    error_type = Column(String(32), nullable=True)  # anti_crawl/field_change/timeout/network
    degraded_at = Column(DateTime, nullable=True)


class SyncTaskLog(Base):
    __tablename__ = "sync_task_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_name = Column(String(128), nullable=False)
    provider_name = Column(String(64), nullable=False)
    started_at = Column(DateTime, nullable=False)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String(16), nullable=False, default="running")  # running/success/partial/failed
    total_symbols = Column(Integer, nullable=True)
    success_count = Column(Integer, nullable=True)
    failed_count = Column(Integer, nullable=True)
    failed_symbols = Column(JSON, nullable=True)  # list of {stock_code, error}
    error_message = Column(Text, nullable=True)
