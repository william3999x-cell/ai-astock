"""Paper trading API."""

from datetime import datetime

from fastapi import APIRouter, Query

from app.dependencies import (
    get_paper_account,
    get_paper_service,
    get_all_paper_accounts,
)

router = APIRouter(prefix="/api/paper-trading", tags=["paper-trading"])


def _account_dict(a):
    svc = get_paper_service(a.id)
    return {
        "id": a.id,
        "name": a.name,
        "cash": round(a.cash, 2),
        "total_value": round(a.total_value, 2),
        "total_return": round((a.total_value - 200_000.0) / 200_000.0, 4) if a.total_value else 0.0,
        "status": "active",
    }


def _position_dict(p):
    return {
        "stock_code": p.stock_code,
        "total_shares": p.total_shares,
        "available_shares": p.available_shares,
        "frozen_shares": p.frozen_shares,
        "avg_cost": p.avg_cost,
        "market_value": p.market_value,
    }


@router.get("/accounts")
async def list_accounts():
    accounts = get_all_paper_accounts()
    return {"success": True, "data": [_account_dict(a) for a in accounts], "error": None}


@router.get("/positions")
async def list_positions(account_id: int = Query(None)):
    if account_id:
        svc = get_paper_service(account_id)
        if svc is None:
            return {"success": False, "data": [], "error": f"Account {account_id} not found"}
        positions = [_position_dict(p) for p in svc.positions.values()]
        return {"success": True, "data": positions, "error": None}

    all_positions = []
    for a in get_all_paper_accounts():
        svc = get_paper_service(a.id)
        if svc:
            for p in svc.positions.values():
                all_positions.append({
                    "account_id": a.id,
                    "account_name": a.name,
                    **_position_dict(p),
                })
    return {"success": True, "data": all_positions, "error": None}


@router.get("/orders")
async def list_orders(account_id: int = Query(None)):
    return {"success": True, "data": [], "error": None}


@router.get("/trades")
async def list_trades(account_id: int = Query(None)):
    return {"success": True, "data": [], "error": None}
