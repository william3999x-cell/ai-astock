"""Minute replay API."""

from datetime import datetime

from fastapi import APIRouter

from app.dependencies import (
    minute_replay_engine,
    get_paper_service,
    get_replay_sessions,
    add_replay_session,
)

router = APIRouter(prefix="/api/minute-replay", tags=["minute-replay"])


@router.get("/sessions")
async def list_replay_sessions():
    sessions = get_replay_sessions()
    return {"success": True, "data": sessions, "error": None}


@router.post("/run")
async def trigger_replay():
    # Create a replay session for the first paper account (激进龙头AI)
    svc = get_paper_service(1)
    if svc is None:
        return {
            "success": False,
            "data": None,
            "error": "No paper trading account found. Initialize accounts first.",
        }

    now = datetime.now()
    session = minute_replay_engine.create_session(
        account_id=1,
        start_time=now,
    )

    session_dict = {
        "id": session.id,
        "account_id": session.account_id,
        "start_time": session.start_time.isoformat(),
        "end_time": session.end_time.isoformat() if session.end_time else None,
        "visible_data_until": session.visible_data_until.isoformat() if session.visible_data_until else None,
        "status": session.status,
    }
    add_replay_session(session_dict)

    return {
        "success": True,
        "data": {"message": "Replay session created", "session": session_dict},
        "error": None,
    }
