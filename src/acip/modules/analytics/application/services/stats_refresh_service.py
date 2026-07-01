"""Materialized statistics refresh orchestration."""

from __future__ import annotations

import time
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from acip.modules.analytics.application.dtos.stats_refresh_dtos import (
    RefreshMode,
    StatsRefreshCommand,
    StatsRefreshResult,
)
from acip.modules.analytics.infrastructure.persistence.stats_refresh_repository import StatsRefreshRepository
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class StatsRefreshService:
    """Orchestrate rebuild of materialized analytics tables."""

    def __init__(self, session: Session) -> None:
        self._repository = StatsRefreshRepository(session)

    def run(self, command: StatsRefreshCommand) -> StatsRefreshResult:
        """Execute stats refresh pipeline for a tenant."""
        from_date, to_date = self._resolve_date_range(command)
        started = time.perf_counter()

        if command.mode == RefreshMode.FULL:
            logger.info("stats_refresh_full_purge", tenant_id=command.tenant_id)
            self._repository.purge_tenant_stats(command.tenant_id)

        relationships = self._repository.refresh_relationships(command.tenant_id, from_date, to_date)
        phone_daily = self._repository.refresh_phone_daily(command.tenant_id, from_date, to_date)
        phone_monthly = self._repository.refresh_phone_monthly(command.tenant_id, from_date, to_date)
        relationship_stats = self._repository.refresh_relationship_statistics(command.tenant_id)
        communication_stats = self._repository.refresh_communication_statistics(
            command.tenant_id, from_date, to_date
        )
        risk_stats = self._repository.refresh_risk_statistics(command.tenant_id, from_date, to_date)

        duration = time.perf_counter() - started
        result = StatsRefreshResult(
            tenant_id=command.tenant_id,
            mode=command.mode.value,
            from_date=from_date,
            to_date=to_date,
            relationships_upserted=relationships,
            phone_daily_rows=phone_daily,
            phone_monthly_rows=phone_monthly,
            relationship_stat_rows=relationship_stats,
            communication_stat_rows=communication_stats,
            risk_stat_rows=risk_stats,
            duration_seconds=round(duration, 3),
            completed_at=datetime.now(UTC),
            steps={
                "relationships": relationships,
                "phone_daily": phone_daily,
                "phone_monthly": phone_monthly,
                "relationship_statistics": relationship_stats,
                "communication_statistics": communication_stats,
                "risk_statistics": risk_stats,
            },
        )
        logger.info("stats_refresh_completed", **result.steps, tenant_id=command.tenant_id, duration=duration)
        return result

    def _resolve_date_range(self, command: StatsRefreshCommand) -> tuple[date, date]:
        if command.from_date and command.to_date:
            return command.from_date, command.to_date
        to_date = date.today()
        if command.mode == RefreshMode.FULL:
            from_date = to_date - timedelta(days=365)
        else:
            from_date = to_date - timedelta(days=max(command.lookback_days, 1))
        return from_date, to_date
