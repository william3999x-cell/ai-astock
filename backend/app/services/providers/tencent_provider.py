"""Tencent Finance provider — supplemental market data.

Provides: turnover rate, PE, PB, market cap, limit up/down prices.
Does NOT override primary K-line OHLC from mootdx.
"""

import json
from datetime import date, datetime
import httpx
from app.services.providers.base import BaseProvider, ProviderResult, SimpleRateLimiter


class TencentFinanceProvider(BaseProvider):
    """Supplemental data from Tencent Finance public API.

    Provides fields: turnover_rate, pe, pb, market_cap, limit_up/down_price.
    These supplement mootdx K-line data without replacing it.
    """

    name = "tencent_finance"

    def __init__(self):
        self._limiter = SimpleRateLimiter(max_per_minute=60)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    async def health_check(self) -> bool:
        try:
            result = await self.fetch_snapshot("000001")
            return result.success and len(result.data) > 0
        except Exception:
            return False

    async def fetch_snapshot(self, stock_code: str) -> ProviderResult:
        """Fetch real-time snapshot: PE, PB, market cap, limit prices, turnover."""
        self._limiter.wait()
        try:
            client = await self._get_client()
            market = "sh" if stock_code.startswith(("6", "9")) else "sz"
            full_code = f"{market}{stock_code}"
            url = f"http://qt.gtimg.cn/q={full_code}"
            resp = await client.get(url)
            resp.raise_for_status()
            text = resp.text

            if "~" not in text or "unknown" in text.lower():
                return ProviderResult(provider_name=self.name, success=False,
                                       error="No data in response", error_type="field_change")

            fields = text.split("~")
            if len(fields) < 50:
                return ProviderResult(provider_name=self.name, success=False,
                                       error="Insufficient fields", error_type="field_change")

            data = [{
                "stock_code": stock_code,
                "stock_name": fields[1],
                "current_price": float(fields[3]) if fields[3] else None,
                "change_pct": float(fields[32]) if fields[32] else None,
                "pe": float(fields[39]) if fields[39] else None,
                "market_cap": float(fields[45]) if fields[45] else None,
                "turnover_rate": float(fields[38]) if fields[38] else None,
                "volume_ratio": float(fields[49]) if fields[49] else None,
                "limit_up": float(fields[47]) if fields[47] else None,
                "limit_down": float(fields[48]) if fields[48] else None,
            }]
            return ProviderResult(provider_name=self.name, success=True, data=data)
        except Exception as e:
            return ProviderResult(provider_name=self.name, success=False,
                                   error=str(e), error_type="network")

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None
