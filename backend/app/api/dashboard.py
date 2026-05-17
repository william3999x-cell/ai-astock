"""Dashboard overview API."""

from fastapi import APIRouter

from app.dependencies import (
    get_provider_health,
    get_latest_scan_run,
    get_current_watchlist,
    get_ai_decisions,
    get_all_paper_accounts,
    get_sync_tasks,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/overview")
async def dashboard_overview():
    health = get_provider_health()
    scan = get_latest_scan_run()
    watchlist = get_current_watchlist()
    ai_decisions = get_ai_decisions()
    accounts = get_all_paper_accounts()
    sync_tasks = get_sync_tasks()

    provider_status = {
        name: h.get("status", "unknown") for name, h in health.items()
    }

    last_sync = sync_tasks[-1] if sync_tasks else None

    return {
        "success": True,
        "data": {
            "provider_health": provider_status,
            "today_sync_status": last_sync.get("status", "not_run") if last_sync else "not_run",
            "scan_batches_today": scan.get("batches", 0) if scan else 0,
            "watchlist_count": len(watchlist),
            "ai_decisions_today": sum(len(v) for v in ai_decisions.values()),
            "paper_accounts": [
                {
                    "id": a.id,
                    "name": a.name,
                    "cash": a.cash,
                    "total_value": a.total_value,
                }
                for a in accounts
            ],
        },
        "error": None,
    }
