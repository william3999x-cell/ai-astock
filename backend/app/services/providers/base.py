"""Base provider interface and rate limiter."""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class ProviderResult:
    provider_name: str
    success: bool
    data: list[dict] = field(default_factory=list)
    error: str | None = None
    error_type: str | None = None  # anti_crawl/timeout/field_change/network
    fetched_at: datetime = field(default_factory=datetime.now)


class SimpleRateLimiter:
    """Simple rate limiter — max calls per minute."""

    def __init__(self, max_per_minute: int = 30):
        self.max_per_minute = max_per_minute
        self._calls: list[float] = []

    def wait(self):
        now = time.time()
        self._calls = [t for t in self._calls if now - t < 60]
        if len(self._calls) >= self.max_per_minute:
            sleep_time = 60 - (now - self._calls[0]) + 0.5
            time.sleep(max(0, sleep_time))
        self._calls.append(time.time())


class BaseProvider(ABC):
    """Abstract base for all data providers."""

    name: str = "base"

    @abstractmethod
    async def health_check(self) -> bool:
        """Return True if provider is reachable."""

    async def fetch_daily_bars(
        self, stock_code: str, start_date: date, end_date: date
    ) -> ProviderResult:
        """Fetch daily bars. Override in subclasses."""
        raise NotImplementedError

    async def fetch_minute_bars(
        self, stock_code: str, trade_date: date
    ) -> ProviderResult:
        """Fetch minute bars. Override in subclasses."""
        raise NotImplementedError

    async def fetch_stock_basic(self, stock_code: str) -> ProviderResult:
        """Fetch stock basic info. Override in subclasses."""
        raise NotImplementedError
