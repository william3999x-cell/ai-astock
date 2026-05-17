"""Market scan API."""

from datetime import datetime

from fastapi import APIRouter

from app.dependencies import (
    market_scan_engine,
    get_latest_scan_run,
    get_scan_candidates,
    set_latest_scan_run,
    set_scan_candidates,
)

router = APIRouter(prefix="/api/market-scan", tags=["market-scan"])


@router.get("/runs")
async def list_scan_runs():
    run = get_latest_scan_run()
    runs = [run] if run else []
    return {"success": True, "data": runs, "error": None}


@router.post("/run")
async def trigger_scan():
    candidates = get_scan_candidates()

    # If we have no real data, produce a meaningful empty scan
    # In production, this would query bars/features from the database
    candidates_from_engine = await market_scan_engine.scan_batch(
        stock_list=[], bars_map={}, features_map={},
    )

    run = {
        "id": (get_latest_scan_run()["id"] + 1) if get_latest_scan_run() else 1,
        "run_at": datetime.now().isoformat(),
        "total_stocks": 0,
        "candidates_count": len(candidates_from_engine),
        "status": "completed",
    }
    set_latest_scan_run(run)
    set_scan_candidates(candidates_from_engine)

    return {
        "success": True,
        "data": {"message": "Scan completed", "run_id": run["id"], "candidates_count": run["candidates_count"]},
        "error": None,
    }
