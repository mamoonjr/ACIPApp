"""Enrich semantic hits with full SMS rows from SQL."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.intelligence.application.dtos.intelligence_dtos import SemanticSearchHit
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


async def enrich_semantic_hits(
    session: AsyncSession,
    tenant_id: int,
    hits: list[SemanticSearchHit],
) -> list[SemanticSearchHit]:
    if not hits:
        return []

    sms_ids = [h.sms_id for h in hits]
    stmt = select(SmsModel).where(
        SmsModel.tenant_id == tenant_id,
        SmsModel.sms_id.in_(sms_ids),
    )
    rows = {int(row.sms_id): row for row in (await session.scalars(stmt)).all()}

    enriched: list[SemanticSearchHit] = []
    for hit in hits:
        row = rows.get(hit.sms_id)
        if row is None:
            enriched.append(hit)
            continue
        body = row.message_body or hit.snippet
        enriched.append(
            SemanticSearchHit(
                sms_id=hit.sms_id,
                score=hit.score,
                snippet=body[:180] if body else hit.snippet,
                confidence_score=hit.confidence_score,
                explanation=hit.explanation,
                inference_disclaimer=hit.inference_disclaimer,
                sender_number=row.sender_number,
                recipient_number=row.recipient_number,
                sent_at=row.sent_date_time,
                message_body=body,
            )
        )
    return enriched
