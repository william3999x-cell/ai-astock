"""MooTDX provider — primary market data source (通达信)."""

from datetime import date, datetime
from app.services.providers.base import BaseProvider, ProviderResult, SimpleRateLimiter


class MootdxProvider(BaseProvider):
    """Real market data via mootdx / 通达信 protocol.

    Provides: daily K-lines, minute K-lines, stock list, F10 data.
    Depends on: mootdx Python package + accessible TDX server.
    """

    name = "mootdx"

    def __init__(self, bestip: str = "", bestport: int = 7709):
        self._bestip = bestip
        self._bestport = bestport
        self._client = None
        self._limiter = SimpleRateLimiter(max_per_minute=30)

    def _get_client(self):
        if self._client is None:
            try:
                from mootdx.quotes import Quotes
                self._client = Quotes.factory(
                    market="std",
                    multithread=False,
                    bestip=self._bestip or None,
                    bestport=self._bestport or 7709,
                )
            except ImportError:
                raise RuntimeError("mootdx package not installed. Run: pip install mootdx")
        return self._client

    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            bars = client.bars(symbol="000001", frequency=9, offset=0, count=1)
            return bars is not None and len(bars) > 0
        except Exception:
            return False

    async def fetch_daily_bars(
        self, stock_code: str, start_date: date, end_date: date
    ) -> ProviderResult:
        self._limiter.wait()
        try:
            client = self._get_client()
            import pandas as pd
            df = client.bars(symbol=stock_code, frequency=9, offset=0, count=500)
            if df is None or len(df) == 0:
                return ProviderResult(provider_name=self.name, success=False,
                                       error="No data returned", error_type="timeout")

            # Standardize columns
            col_map = {"open": "open", "high": "high", "low": "low", "close": "close",
                       "volume": "volume", "amount": "amount", "date": "trade_date"}
            if isinstance(df, pd.DataFrame):
                df = df.rename(columns=col_map)
                data = df.to_dict(orient="records")
            else:
                data = []
            return ProviderResult(provider_name=self.name, success=True, data=data)
        except Exception as e:
            return ProviderResult(provider_name=self.name, success=False,
                                   error=str(e), error_type="network")

    async def fetch_minute_bars(
        self, stock_code: str, trade_date: date
    ) -> ProviderResult:
        self._limiter.wait()
        try:
            client = self._get_client()
            import pandas as pd
            df = client.minutes(symbol=stock_code, date=str(trade_date))
            if df is None or len(df) == 0:
                return ProviderResult(provider_name=self.name, success=False,
                                       error="No minute data", error_type="timeout")
            data = df.to_dict(orient="records") if isinstance(df, pd.DataFrame) else []
            return ProviderResult(provider_name=self.name, success=True, data=data)
        except Exception as e:
            return ProviderResult(provider_name=self.name, success=False,
                                   error=str(e), error_type="network")

    async def fetch_stock_basic(self, stock_code: str) -> ProviderResult:
        self._limiter.wait()
        try:
            client = self._get_client()
            import pandas as pd
            # Get stock list and filter
            df = client.stocks(market=0)  # 0=all
            if df is None or len(df) == 0:
                return ProviderResult(provider_name=self.name, success=False,
                                       error="No stock list", error_type="timeout")
            row = df[df["code"] == stock_code]
            data = row.to_dict(orient="records") if len(row) > 0 else []
            return ProviderResult(provider_name=self.name, success=True, data=data)
        except Exception as e:
            return ProviderResult(provider_name=self.name, success=False,
                                   error=str(e), error_type="network")
