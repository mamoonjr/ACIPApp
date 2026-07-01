"""Celery dispatcher for SMS intelligence jobs."""

from acip.modules.intelligence.infrastructure.workers.tasks import process_sms_intelligence


class CeleryIntelligenceDispatcher:
    """Enqueue SMS intelligence processing."""

    def enqueue(
        self,
        tenant_id: int,
        *,
        sms_ids: list[int] | None = None,
        import_batch_id: int | None = None,
        limit: int = 500,
    ) -> str:
        result = process_sms_intelligence.delay(
            tenant_id,
            sms_ids=sms_ids,
            import_batch_id=import_batch_id,
            limit=limit,
        )
        return result.id
