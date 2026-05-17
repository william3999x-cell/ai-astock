"""Report model."""

from sqlalchemy import Column, Integer, String, DateTime, Text
from app.models.base import Base


class Report(Base):
    __tablename__ = "report"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_type = Column(String(32), nullable=False)  # daily_after_market/biweekly_strategy
    title = Column(String(256), nullable=False)
    content_markdown = Column(Text, nullable=False)
    generated_at = Column(DateTime, nullable=False)
    report_date = Column(String(16), nullable=False)
    status = Column(String(16), nullable=False, default="generated")  # generated/draft/published
    data_summary = Column(Text, nullable=True)
