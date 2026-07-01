"""SQL fallback ego network when Neo4j has not been synced."""

from __future__ import annotations

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.graph.application.dtos.graph_dtos import EgoNetwork, GraphNeighbor
from acip.modules.graph.infrastructure.persistence.sql_influencers_fallback import DEMO_COMMUNITY_BY_E164
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel


async def build_sql_ego_network(
    session: AsyncSession,
    tenant_id: int,
    phone_id: int,
    limit: int = 20,
) -> EgoNetwork | None:
    """Build a minimal ego network from Phones + Cdr/Sms when graph is empty."""
    phone = await session.scalar(
        select(PhoneModel).where(
            PhoneModel.tenant_id == tenant_id,
            PhoneModel.phone_id == phone_id,
        )
    )
    if phone is None:
        return None

    # TOP does not accept bound parameters on SQL Server; limit is validated by the API (1–100).
    rows = (
        await session.execute(
            text(
                f"""
                SELECT TOP ({int(limit)})
                    counterparty_id,
                    counterparty_number,
                    SUM(call_count) AS call_count,
                    SUM(sms_count) AS sms_count
                FROM (
                    SELECT
                        CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverPhoneId ELSE c.CallerPhoneId END AS counterparty_id,
                        CASE WHEN c.CallerPhoneId = :phone_id THEN c.ReceiverNumber ELSE c.CallerNumber END AS counterparty_number,
                        1 AS call_count,
                        0 AS sms_count
                    FROM Cdr c
                    WHERE c.TenantId = :tenant_id
                      AND (c.CallerPhoneId = :phone_id OR c.ReceiverPhoneId = :phone_id)

                    UNION ALL

                    SELECT
                        CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientPhoneId ELSE s.SenderPhoneId END,
                        CASE WHEN s.SenderPhoneId = :phone_id THEN s.RecipientNumber ELSE s.SenderNumber END,
                        0,
                        1
                    FROM Sms s
                    WHERE s.TenantId = :tenant_id
                      AND (s.SenderPhoneId = :phone_id OR s.RecipientPhoneId = :phone_id)
                ) activity
                GROUP BY counterparty_id, counterparty_number
                ORDER BY (SUM(call_count) + SUM(sms_count)) DESC
                """
            ),
            {"tenant_id": tenant_id, "phone_id": phone_id},
        )
    ).mappings().all()

    peer_ids = [int(row["counterparty_id"]) for row in rows]
    label_by_id: dict[int, str | None] = {}
    if peer_ids:
        peer_rows = (
            await session.scalars(
                select(PhoneModel).where(
                    PhoneModel.tenant_id == tenant_id,
                    PhoneModel.phone_id.in_(peer_ids),
                )
            )
        ).all()
        label_by_id = {int(peer.phone_id): peer.label for peer in peer_rows}

    neighbors: list[GraphNeighbor] = []
    for row in rows:
        peer_id = int(row["counterparty_id"])
        total = int(row["call_count"] or 0) + int(row["sms_count"] or 0)
        neighbors.append(
            GraphNeighbor(
                phone_id=peer_id,
                international_format=str(row["counterparty_number"] or ""),
                label=label_by_id.get(peer_id),
                relationship_rank=float(total),
                total_weight=float(total),
            )
        )

    e164_key = phone.international_format.lstrip("+")
    center_community = DEMO_COMMUNITY_BY_E164.get(e164_key)

    return EgoNetwork(
        tenant_id=tenant_id,
        phone_id=phone_id,
        international_format=phone.international_format,
        label=phone.label,
        degree=len(neighbors),
        pagerank=None,
        influence_score=None,
        community_id=center_community,
        neighbors=neighbors,
    )
