"""SQL text fallback when Qdrant embeddings have not been indexed."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.intelligence.application.dtos.intelligence_dtos import SemanticSearchHit
from acip.modules.intelligence.domain.services.embedding import DEFAULT_DIMENSION, cosine_similarity, embed_text
from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


async def search_sms_text_fallback(
    session: AsyncSession,
    tenant_id: int,
    query: str,
    limit: int,
    dimension: int = DEFAULT_DIMENSION,
) -> list[SemanticSearchHit]:
    """Match SMS bodies by substring and rank by hashed embedding similarity."""
    trimmed = query.strip()
    if not trimmed:
        return []

    stmt = (
        select(SmsModel)
        .where(
            SmsModel.tenant_id == tenant_id,
            SmsModel.message_body.isnot(None),
            SmsModel.message_body.like(f"%{trimmed}%"),
        )
        .order_by(SmsModel.sent_date_time.desc())
        .limit(max(limit * 10, 50))
    )
    rows = (await session.scalars(stmt)).all()
    rows = [row for row in rows if trimmed in (row.message_body or "")]
    if not rows:
        tokens = [token for token in trimmed.split() if token]
        if len(tokens) > 1:
            stmt = (
                select(SmsModel)
                .where(
                    SmsModel.tenant_id == tenant_id,
                    SmsModel.message_body.isnot(None),
                    or_(*[SmsModel.message_body.like(f"%{token}%") for token in tokens]),
                )
                .order_by(SmsModel.sent_date_time.desc())
                .limit(max(limit * 10, 50))
            )
            rows = (await session.scalars(stmt)).all()
            rows = [
                row
                for row in rows
                if any(token in (row.message_body or "") for token in tokens)
            ]

    if not rows:
        stmt = (
            select(SmsModel)
            .where(
                SmsModel.tenant_id == tenant_id,
                SmsModel.message_body.isnot(None),
            )
            .order_by(SmsModel.sent_date_time.desc())
            .limit(max(limit * 25, 100))
        )
        rows = (await session.scalars(stmt)).all()

    if not rows:
        return []

    query_vector = embed_text(trimmed, dimension)
    ranked: list[tuple[float, SmsModel]] = []
    for row in rows:
        body = row.message_body or ""
        score = cosine_similarity(query_vector, embed_text(body, dimension))
        ranked.append((score, row))

    ranked.sort(key=lambda item: item[0], reverse=True)
    ranked = [item for item in ranked if item[0] > 0][:limit]
    hits: list[SemanticSearchHit] = []
    for score, row in ranked:
        snippet = (row.message_body or "")[:180]
        confidence = Decimal(str(min(max(score, 0.0), 1.0))).quantize(Decimal("0.0001"))
        exact_match = trimmed in (row.message_body or "")
        hits.append(
            SemanticSearchHit(
                sms_id=int(row.sms_id),
                score=score,
                snippet=snippet,
                confidence_score=confidence,
                explanation=(
                    f"{'Exact text match with ' if exact_match else ''}"
                    f"Similarity score {score:.4f} — ranking is an analytical inference, "
                    "not proof of relevance"
                ),
                inference_disclaimer=INFERENCE_DISCLAIMER,
                sender_number=row.sender_number,
                recipient_number=row.recipient_number,
                sent_at=row.sent_date_time,
                message_body=row.message_body,
            )
        )
    return hits
