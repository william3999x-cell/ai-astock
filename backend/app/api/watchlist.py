"""Watchlist API."""

from fastapi import APIRouter, Query

from app.dependencies import (
    watchlist_engine,
    get_current_watchlist,
    get_scan_candidates,
    get_latest_signals,
    set_current_watchlist,
    get_all_paper_services,
)

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("")
async def get_watchlist(status: str = Query(None), sort: str = Query("ai_priority_score")):
    items = get_current_watchlist()

    if status:
        items = [i for i in items if i.get("source_type") == status]

    if sort == "ai_priority_score":
        items = sorted(items, key=lambda x: x.get("ai_priority_score", 0), reverse=True)
    elif sort == "watch_score":
        items = sorted(items, key=lambda x: x.get("watch_score", 0), reverse=True)

    return {"success": True, "data": items, "error": None}


@router.post("/refresh")
async def refresh_watchlist():
    candidates = get_scan_candidates()
    signals = get_latest_signals()

    # Gather holdings from paper accounts
    holdings: list[str] = []
    for svc in get_all_paper_services():
        holdings.extend(svc.positions.keys())

    items = watchlist_engine.build_watchlist(
        scan_candidates=candidates,
        strategy_signals=signals,
        holdings=list(set(holdings)),
        condition_order_stocks=[],
        abnormal_stocks=[],
    )
    ranked = watchlist_engine.select_top_n(items, n=50)
    set_current_watchlist(ranked)

    return {
        "success": True,
        "data": {"message": f"Watchlist refreshed: {len(ranked)} items"},
        "error": None,
    }
