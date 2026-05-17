"""Shared service singletons and in-memory state stores.

All API routers import service instances from here so they share
the same in-memory state across requests.
"""

from datetime import datetime

from app.domain.strategies.leader_breakout import LeaderBreakoutStrategy
from app.domain.strategies.small_cap_elasticity import SmallCapElasticityStrategy
from app.domain.strategies.volume_strength import VolumeStrengthStrategy
from app.domain.strategies.pullback_ma import PullbackMAStrategy
from app.domain.strategies.abnormal_volume_risk import AbnormalVolumeRiskStrategy
from app.domain.strategies.sector_mainline import SectorMainlineStrategy
from app.models.paper import PaperAccount
from app.services.ai_decision_service import AIDecisionService
from app.services.data_center_service import DataCenterService
from app.services.evaluation_service import EvaluationEngine
from app.services.market_scan_service import MarketScanEngine
from app.services.minute_replay_service import MinuteReplayEngine
from app.services.paper_trading_service import PaperTradingService
from app.services.provider_health_service import ProviderHealthService
from app.services.report_service import ReportEngine
from app.services.strategy_signal_service import StrategySignalService
from app.services.watchlist_service import WatchlistEngine


# ---------------------------------------------------------------------------
# Strategy instances
# ---------------------------------------------------------------------------
_strategies = [
    LeaderBreakoutStrategy(),
    SmallCapElasticityStrategy(),
    VolumeStrengthStrategy(),
    PullbackMAStrategy(),
    AbnormalVolumeRiskStrategy(),
    SectorMainlineStrategy(),
]

# ---------------------------------------------------------------------------
# Core service singletons
# ---------------------------------------------------------------------------
strategy_signal_service = StrategySignalService(strategies=_strategies)
market_scan_engine = MarketScanEngine()
watchlist_engine = WatchlistEngine()
ai_decision_service = AIDecisionService(llm_api_key="", llm_model="claude-sonnet-4-6")
evaluation_engine = EvaluationEngine()
report_engine = ReportEngine()
minute_replay_engine = MinuteReplayEngine()
provider_health_service = ProviderHealthService(db_session_factory=None)
data_center_service = DataCenterService(data_root="./data")

# ---------------------------------------------------------------------------
# Paper trading accounts (3 AI roles, 200k CNY each)
# ---------------------------------------------------------------------------
_paper_accounts: dict[int, PaperAccount] = {}
_paper_services: dict[int, PaperTradingService] = {}

for i, role in enumerate(AIDecisionService.AI_ROLES, start=1):
    acct = PaperAccount(id=i, name=role["name"], cash=200_000.0, total_value=200_000.0)
    svc = PaperTradingService(account=acct)
    _paper_accounts[i] = acct
    _paper_services[i] = svc


def get_paper_account(account_id: int) -> PaperAccount | None:
    return _paper_accounts.get(account_id)


def get_paper_service(account_id: int) -> PaperTradingService | None:
    return _paper_services.get(account_id)


def get_all_paper_accounts() -> list[PaperAccount]:
    return list(_paper_accounts.values())


def get_all_paper_services() -> list[PaperTradingService]:
    return list(_paper_services.values())


# ---------------------------------------------------------------------------
# In-memory state stores (bridges between API endpoints)
# ---------------------------------------------------------------------------
# Scan results
_latest_scan_run: dict | None = None
_scan_candidates: list[dict] = []

# Watchlist
_current_watchlist: list[dict] = []

# Strategy signals
_latest_signals: list[dict] = []

# AI decisions per role
_ai_decisions: dict[str, list[dict]] = {}

# Reports
_generated_reports: list[dict] = []

# Provider health snapshots
_provider_health: dict[str, dict] = {
    "mootdx": {"status": "unknown", "last_check_at": None, "consecutive_failures": 0, "error_message": None},
    "tencent_finance": {"status": "unknown", "last_check_at": None, "consecutive_failures": 0, "error_message": None},
    "ths_hotspot": {"status": "unknown", "last_check_at": None, "consecutive_failures": 0, "error_message": None},
}

# Sync tasks
_sync_tasks: list[dict] = []

# Replay sessions
_replay_sessions: list[dict] = []


# ---------------------------------------------------------------------------
# State accessors
# ---------------------------------------------------------------------------

def get_latest_scan_run() -> dict | None:
    return _latest_scan_run


def set_latest_scan_run(run: dict) -> None:
    global _latest_scan_run
    _latest_scan_run = run


def get_scan_candidates() -> list[dict]:
    return _scan_candidates


def set_scan_candidates(candidates: list[dict]) -> None:
    global _scan_candidates
    _scan_candidates = candidates


def get_current_watchlist() -> list[dict]:
    return _current_watchlist


def set_current_watchlist(watchlist: list[dict]) -> None:
    global _current_watchlist
    _current_watchlist = watchlist


def get_latest_signals() -> list[dict]:
    return _latest_signals


def set_latest_signals(signals: list[dict]) -> None:
    global _latest_signals
    _latest_signals = signals


def get_ai_decisions() -> dict[str, list[dict]]:
    return _ai_decisions


def set_ai_decisions(decisions: dict[str, list[dict]]) -> None:
    global _ai_decisions
    _ai_decisions = decisions


def get_generated_reports() -> list[dict]:
    return _generated_reports


def add_report(report: dict) -> None:
    _generated_reports.append(report)


def get_provider_health() -> dict[str, dict]:
    return _provider_health


def update_provider_health(name: str, data: dict) -> None:
    _provider_health[name] = {**_provider_health.get(name, {}), **data}


def get_sync_tasks() -> list[dict]:
    return _sync_tasks


def add_sync_task(task: dict) -> None:
    _sync_tasks.append(task)


def get_replay_sessions() -> list[dict]:
    return _replay_sessions


def add_replay_session(session: dict) -> None:
    _replay_sessions.append(session)
