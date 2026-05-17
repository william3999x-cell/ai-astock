"""Data Center Service — historical data import, standardization, dedup."""

import csv
import hashlib
import json
from datetime import date, datetime
from pathlib import Path

from app.models.market import DailyMarketBar


class DataCenterService:
    """Unified data import and standardization.

    P0 priority: per-stock single-file import.
    Supports: CSV files with OHLCV data.
    Recognizes adjust_type: qfq (前复权), hfq (后复权), none (不复权).
    """

    # Standard column name mappings (flexible input → standard output)
    COLUMN_MAP = {
        "date": "trade_date", "trade_date": "trade_date", "day": "trade_date",
        "open": "open", "high": "high", "low": "low", "close": "close",
        "volume": "volume", "vol": "volume",
        "amount": "amount", "turnover": "amount", "money": "amount",
    }

    REQUIRED_COLUMNS = {"trade_date", "open", "high", "low", "close", "volume"}

    def __init__(self, data_root: str | Path):
        self.data_root = Path(data_root)

    def detect_adjust_type(self, filepath: Path) -> str:
        """Detect adjust type from filename or directory structure.

        Heuristic:
        - filename contains 'qfq' or '前复权' → qfq
        - filename contains 'hfq' or '后复权' → hfq
        - otherwise → none (不复权)
        """
        name = filepath.name.lower()
        if "qfq" in name or "前复权" in name:
            return "qfq"
        if "hfq" in name or "后复权" in name:
            return "hfq"
        return "none"

    def read_bar_file(self, filepath: Path) -> tuple[list[dict], str]:
        """Read a single stock bar file. Returns (rows, error_message).

        Supports CSV. Auto-detects encoding (utf-8, gbk).
        """
        encodings = ["utf-8", "gbk", "gb2312", "gb18030"]
        for encoding in encodings:
            try:
                with open(filepath, encoding=encoding) as f:
                    reader = csv.DictReader(f)
                    raw_rows = list(reader)
                    if not raw_rows:
                        continue
                    rows = self._standardize_rows(raw_rows)
                    missing = self.REQUIRED_COLUMNS - set(rows[0].keys())
                    if missing:
                        return [], f"Missing required columns: {missing}"
                    return rows, ""
            except (UnicodeDecodeError, UnicodeError):
                continue
            except Exception as e:
                return [], str(e)
        return [], f"Failed to decode file with any encoding: {encodings}"

    def _standardize_rows(self, raw_rows: list[dict]) -> list[dict]:
        """Standardize column names and types."""
        result = []
        for row in raw_rows:
            clean = {}
            for key, value in row.items():
                std_key = self.COLUMN_MAP.get(key.strip().lower(), key.strip().lower())
                clean[std_key] = value
            result.append(clean)
        return result

    def parse_bar_rows(
        self, rows: list[dict], stock_code: str, adjust_type: str, source: str
    ) -> list[DailyMarketBar]:
        """Parse standardized dict rows into DailyMarketBar objects."""
        bars = []
        for row in rows:
            try:
                trade_date_str = str(row.get("trade_date", ""))
                if "T" in trade_date_str:
                    trade_date_str = trade_date_str.split("T")[0]
                trade_date_val = date.fromisoformat(trade_date_str)

                bar = DailyMarketBar(
                    stock_code=stock_code,
                    trade_date=trade_date_val,
                    open=float(row["open"]),
                    high=float(row["high"]),
                    low=float(row["low"]),
                    close=float(row["close"]),
                    volume=int(float(row.get("volume", 0))),
                    amount=float(row.get("amount", 0)) if row.get("amount") else 0.0,
                    adjust_type=adjust_type,
                    source=source,
                    fetched_at=datetime.now(),
                    raw_hash=self._hash_row(row),
                )
                bars.append(bar)
            except (ValueError, KeyError) as e:
                continue  # Skip malformed rows
        return bars

    def _hash_row(self, row: dict) -> str:
        """Compute a hash of the raw row for dedup."""
        content = json.dumps(row, sort_keys=True, default=str)
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def deduplicate_bars(self, bars: list[DailyMarketBar]) -> list[DailyMarketBar]:
        """Dedup by (stock_code, trade_date, adjust_type, source)."""
        seen = set()
        result = []
        for bar in bars:
            key = (bar.stock_code, bar.trade_date, bar.adjust_type, bar.source)
            if key not in seen:
                seen.add(key)
                result.append(bar)
        return result
