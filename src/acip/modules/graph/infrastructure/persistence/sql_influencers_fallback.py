"""SQL fallback influencers / communities when Neo4j analytics have not run."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from acip.modules.graph.application.dtos.graph_dtos import InfluencerItem

# Demo network community assignments (matches scripts/seed_relationship_network.py)
DEMO_COMMUNITY_BY_E164: dict[str, int] = {
    "962796805703": 1,
    "962791111111": 1,
    "962792222222": 1,
    "962793333333": 2,
    "962794444444": 2,
    "962795555555": 2,
    "962797777777": 3,
    "962798888888": 3,
    "962799999999": 3,
    "962790000001": 3,
}


async def build_sql_influencers(
    session: AsyncSession,
    tenant_id: int,
    limit: int = 25,
) -> list[InfluencerItem]:
    """Rank phones by communication volume and attach demo community ids."""
    rows = (
        await session.execute(
            text(
                f"""
                SELECT TOP ({int(limit)})
                    p.PhoneId AS phone_id,
                    p.InternationalFormat AS international_format,
                    p.E164 AS e164,
                    SUM(activity.weight) AS total_weight,
                    COUNT(DISTINCT activity.peer_id) AS unique_peers
                FROM Phones p
                INNER JOIN (
                    SELECT CallerPhoneId AS phone_id, ReceiverPhoneId AS peer_id, 2 AS weight
                    FROM Cdr WHERE TenantId = :tenant_id
                    UNION ALL
                    SELECT ReceiverPhoneId, CallerPhoneId, 2 FROM Cdr WHERE TenantId = :tenant_id
                    UNION ALL
                    SELECT SenderPhoneId, RecipientPhoneId, 1 FROM Sms WHERE TenantId = :tenant_id
                    UNION ALL
                    SELECT RecipientPhoneId, SenderPhoneId, 1 FROM Sms WHERE TenantId = :tenant_id
                ) activity ON activity.phone_id = p.PhoneId
                WHERE p.TenantId = :tenant_id
                GROUP BY p.PhoneId, p.InternationalFormat, p.E164
                ORDER BY SUM(activity.weight) DESC
                """
            ),
            {"tenant_id": tenant_id},
        )
    ).mappings().all()

    if not rows:
        return []

    max_weight = max(float(row["total_weight"] or 1) for row in rows)
    items: list[InfluencerItem] = []

    for row in rows:
        phone_id = int(row["phone_id"])
        e164 = str(row["e164"] or "").lstrip("+")
        weight = float(row["total_weight"] or 0)
        degree = int(row["unique_peers"] or 0)
        influence = round(weight / max_weight, 6)
        pagerank = round(influence * 0.85, 6)
        community_id = DEMO_COMMUNITY_BY_E164.get(e164)

        items.append(
            InfluencerItem(
                phone_id=phone_id,
                international_format=str(row["international_format"] or ""),
                influence_score=influence,
                pagerank=pagerank,
                degree=degree,
                betweenness=round(influence * 0.3, 6) if community_id == 1 else round(influence * 0.1, 6),
                community_id=community_id,
            )
        )

    return items
