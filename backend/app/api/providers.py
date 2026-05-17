"""Provider health and data sync API."""

from datetime import datetime

from fastapi import APIRouter

from app.dependencies import (
    get_provider_health,
    get_sync_tasks,
    add_sync_task,
)

router = APIRouter(prefix="/api", tags=["providers"])


@router.get("/providers/health")
async def provider_health():
    health = get_provider_health()
    return {
        "success": True,
        "data": [
            {
                "provider_name": name,
                "status": h.get("status", "unknown"),
                "last_check_at": h.get("last_check_at"),
                "consecutive_failures": h.get("consecutive_failures", 0),
                "error_message": h.get("error_message"),
            }
            for name, h in health.items()
        ],
        "error": None,
    }


@router.post("/data-sync/run")
async def trigger_data_sync():
    task = {
        "id": len(get_sync_tasks()) + 1,
        "status": "triggered",
        "created_at": datetime.now().isoformat(),
    }
    add_sync_task(task)
    return {
        "success": True,
        "data": {"message": "Sync triggered", "task_id": task["id"]},
        "error": None,
    }
