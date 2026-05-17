"""AI decision API."""

from datetime import datetime

from fastapi import APIRouter

from app.dependencies import (
    ai_decision_service,
    get_current_watchlist,
    get_all_paper_services,
    get_ai_decisions,
    set_ai_decisions,
)

router = APIRouter(prefix="/api/ai-decisions", tags=["ai-decisions"])


@router.get("")
async def list_ai_decisions():
    decisions = get_ai_decisions()
    all_decisions = []
    for role_name, role_decisions in decisions.items():
        all_decisions.extend(role_decisions)
    return {"success": True, "data": all_decisions, "error": None}


@router.post("/run")
async def trigger_ai_analysis():
    watchlist = get_current_watchlist()

    if not watchlist:
        return {
            "success": True,
            "data": {"message": "No watchlist items to analyze. Run scan and watchlist refresh first."},
            "error": None,
        }

    # Build features map (empty for now — in production this comes from DB)
    features_map: dict[str, dict] = {}

    # Build positions by role from paper trading accounts
    positions_by_role: dict[str, list] = {}
    for svc in get_all_paper_services():
        role_name = svc.account.name
        positions_by_role[role_name] = [
            {
                "stock_code": p.stock_code,
                "total_shares": p.total_shares,
                "available_shares": p.available_shares,
                "avg_cost": p.avg_cost,
                "market_value": p.market_value,
            }
            for p in svc.positions.values()
        ]

    visible_data_until = datetime.now()

    results = await ai_decision_service.run_all_roles(
        watchlist=watchlist,
        features_map=features_map,
        positions_by_role=positions_by_role,
        visible_data_until=visible_data_until,
    )

    set_ai_decisions(results)

    total_decisions = sum(len(v) for v in results.values())
    return {
        "success": True,
        "data": {
            "message": f"AI analysis completed: {total_decisions} decisions across {len(results)} roles",
            "roles": list(results.keys()),
            "decision_count": total_decisions,
        },
        "error": None,
    }
