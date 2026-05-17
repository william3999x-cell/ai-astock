"""Report API."""

from datetime import date

from fastapi import APIRouter

from app.dependencies import (
    report_engine,
    get_generated_reports,
    add_report,
    get_provider_health,
    get_latest_scan_run,
    get_current_watchlist,
    get_latest_signals,
    get_ai_decisions,
    get_all_paper_accounts,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("")
async def list_reports():
    reports = get_generated_reports()
    return {"success": True, "data": reports, "error": None}


@router.post("/generate")
async def generate_report(report_type: str = "daily_after_market"):
    today = date.today()

    if report_type == "daily_after_market":
        provider_status = {
            name: h.get("status") == "healthy" for name, h in get_provider_health().items()
        }
        scan = get_latest_scan_run() or {}
        watchlist = get_current_watchlist()
        signals = get_latest_signals()

        # Flatten AI decisions across all roles
        all_decisions = []
        for role_name, decisions in get_ai_decisions().items():
            all_decisions.extend(decisions)

        accounts = [
            {"name": a.name, "cash": a.cash, "total_value": a.total_value}
            for a in get_all_paper_accounts()
        ]

        content = report_engine.generate_daily_report(
            report_date=today,
            provider_status=provider_status,
            sync_result={},
            scan_result={"total_stocks": scan.get("total_stocks", 0), "candidates_count": scan.get("candidates_count", 0)},
            watchlist=watchlist,
            strategy_signals=signals,
            ai_decisions=all_decisions,
            paper_accounts=accounts,
        )
        title = f"盘后报告 — {today.isoformat()}"

    elif report_type == "biweekly_strategy":
        content = report_engine.generate_biweekly_report(
            start_date=today,
            end_date=today,
            evaluations=[],
        )
        title = f"双周策略报告 — {today.isoformat()}"

    else:
        content = f"# {report_type}\n\nReport type not supported yet."
        title = report_type

    report_entry = {
        "id": len(get_generated_reports()) + 1,
        "title": title,
        "report_type": report_type,
        "created_at": today.isoformat(),
        "content_markdown": content,
    }
    add_report(report_entry)

    return {
        "success": True,
        "data": {"message": f"Report generated: {report_type}", "report": report_entry},
        "error": None,
    }
