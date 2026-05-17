"""Provider health monitoring service.

Tracks: status, consecutive failures, degradation, recovery probes.
"""

from datetime import datetime
from app.models.provider import ProviderHealth


class ProviderHealthService:
    """Manages provider health state transitions.

    State machine: unknown → checking → healthy / degraded / failed / disabled

    Rules:
    - 3 consecutive failures → degraded
    - Degraded + 30min → probe recovery → healthy or remain degraded
    - Manual disable → disabled
    - All transitions logged to provider_health table
    """

    CONSECUTIVE_FAILURE_THRESHOLD = 3
    PROBE_INTERVAL_MINUTES = 30

    def __init__(self, db_session_factory):
        self._session_factory = db_session_factory

    async def record_check(
        self, provider_name: str, success: bool, error_msg: str | None = None,
        error_type: str | None = None
    ) -> ProviderHealth:
        """Record a health check result and update provider state."""
        raise NotImplementedError("ProviderHealthService needs DB session integration")

    async def get_status(self, provider_name: str) -> dict:
        """Get current health status for a provider."""
        raise NotImplementedError("ProviderHealthService needs DB session integration")

    async def get_all_statuses(self) -> list[dict]:
        """Get health status for all providers."""
        raise NotImplementedError("ProviderHealthService needs DB session integration")
