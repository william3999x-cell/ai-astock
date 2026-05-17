"""THS Hotspot provider — 同花顺概念板块热点 reference data.

Provides: hot sector/concept rankings. Reference only, NOT a sole trading signal.
"""

from datetime import datetime
import httpx
from app.services.providers.base import BaseProvider, ProviderResult, SimpleRateLimiter


class ThsHotspotProvider(BaseProvider):
    """同花顺概念板块热点 — reference data only.

    Used for: market sentiment context, NOT as sole buy/sell signal.
    """

    name = "ths_hotspot"

    def __init__(self):
        self._limiter = SimpleRateLimiter(max_per_minute=20)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    async def health_check(self) -> bool:
        try:
            result = await self.fetch_hot_concepts()
            return result.success
        except Exception:
            return False

    async def fetch_hot_concepts(self) -> ProviderResult:
        """Fetch current hot sector/concept rankings from Eastmoney push2 API."""
        self._limiter.wait()
        try:
            client = await self._get_client()
            url = (
                "https://push2.eastmoney.com/api/qt/clist/get"
                "?pn=1&pz=50&po=1&np=1&fltt=2&invt=2"
                "&fid=f3&fs=m:90+t:3&fields=f2,f3,f4,f8,f12,f14,f20"
            )
            resp = await client.get(url, headers={"Referer": "https://quote.eastmoney.com/"})
            resp.raise_for_status()
            body = resp.json()
            items = body.get("data", {}).get("diff", [])
            data = [{
                "concept_code": item.get("f12", ""),
                "concept_name": item.get("f14", ""),
                "change_pct": item.get("f3", 0),
                "market_cap": item.get("f20", 0),
                "rank": i + 1,
            } for i, item in enumerate(items) if item.get("f14")]
            return ProviderResult(provider_name=self.name, success=True, data=data)
        except Exception as e:
            return ProviderResult(provider_name=self.name, success=False,
                                   error=str(e), error_type="network")

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None
