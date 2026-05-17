"""Strategy library API."""

from fastapi import APIRouter

from app.dependencies import (
    strategy_signal_service,
    get_latest_signals,
    set_latest_signals,
    _strategies,
)

router = APIRouter(prefix="/api/strategies", tags=["strategies"])


@router.get("")
async def list_strategies():
    strategy_descriptions = {
        "龙头突破": "突破新高+放量确认+均线上方",
        "小盘弹性": "小市值+高弹性+成交量放大",
        "放量强势": "异常放量+价格强势+短期趋势",
        "回踩均线": "回调至均线支撑+缩量企稳",
        "异常放量风险": "极端放量+价格停滞（潜在出货）",
        "板块主线联动": "热点板块+个股领先+产业链联动",
    }
    return {
        "success": True,
        "data": [
            {
                "name": s.name,
                "status": "active",
                "version": s.version,
                "description": strategy_descriptions.get(s.name, ""),
            }
            for s in _strategies
        ],
        "error": None,
    }


@router.get("/signals")
async def list_signals():
    signals = get_latest_signals()

    # If we have no signals, generate them from available scan/watchlist data
    # This keeps the API honest about its data source
    return {"success": True, "data": signals, "error": None}
