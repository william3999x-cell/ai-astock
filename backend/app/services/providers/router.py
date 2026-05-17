"""Provider router — manages data source fallback chains.

Layer strategy:
  Market data: mootdx (primary) → tencent_finance (secondary)
  Hot concepts: ths_hotspot (reference only, never sole signal)
"""

from datetime import date
from app.services.providers.base import ProviderResult
from app.services.providers.mootdx_provider import MootdxProvider
from app.services.providers.tencent_provider import TencentFinanceProvider
from app.services.providers.ths_provider import ThsHotspotProvider


class ProviderRouter:
    """Routes data requests through primary → secondary fallback chains."""

    def __init__(self):
        self.mootdx = MootdxProvider()
        self.tencent = TencentFinanceProvider()
        self.ths = ThsHotspotProvider()

    # ── Daily bars: mootdx → tencent_finance ──

    async def fetch_daily_bars(
        self, stock_code: str, start_date: date, end_date: date
    ) -> ProviderResult:
        result = await self.mootdx.fetch_daily_bars(stock_code, start_date, end_date)
        if result.success:
            return result
        # Fallback to tencent (returns snapshot, not historical bars)
        snap = await self.tencent.fetch_snapshot(stock_code)
        return snap

    # ── Minute bars: mootdx only (P0) ──

    async def fetch_minute_bars(
        self, stock_code: str, trade_date: date
    ) -> ProviderResult:
        return await self.mootdx.fetch_minute_bars(stock_code, trade_date)

    # ── Stock snapshot extra fields: tencent ──

    async def fetch_snapshot(self, stock_code: str) -> ProviderResult:
        return await self.tencent.fetch_snapshot(stock_code)

    # ── Hot concepts: ths ──

    async def fetch_hot_concepts(self) -> ProviderResult:
        return await self.ths.fetch_hot_concepts()

    # ── Health checks ──

    async def check_all(self) -> dict[str, bool]:
        """Check health of all providers."""
        results = {}
        for prov in [self.mootdx, self.tencent, self.ths]:
            try:
                results[prov.name] = await prov.health_check()
            except Exception:
                results[prov.name] = False
        return results

    async def close(self):
        await self.tencent.close()
        await self.ths.close()
