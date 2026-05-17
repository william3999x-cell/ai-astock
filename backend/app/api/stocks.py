"""Stock analysis API."""

from fastapi import APIRouter

from app.dependencies import (
    strategy_signal_service,
    get_latest_signals,
)

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("/{stock_code}/analysis")
async def stock_analysis(stock_code: str):
    signals = [
        s for s in get_latest_signals()
        if s.get("stock_code") == stock_code
    ]

    return {
        "success": True,
        "data": {
            "stock_code": stock_code,
            "stock_name": "",
            "basic_info": {"exchange": "", "list_date": None, "is_st": False},
            "latest_bar": None,
            "technical_features": None,
            "strategy_signals": signals,
            "ai_decisions": [],
            "risk_tags": [],
        },
        "error": None,
    }
