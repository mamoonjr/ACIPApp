"""SQL extracts for Neo4j graph sync."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from acip.modules.graph.application.ports.graph_ports import IGraphExtractRepository


class SqlGraphExtractRepository(IGraphExtractRepository):
    """Read graph projection data from SQL Server."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def fetch_phones(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        sql = text(
            """
            SELECT TenantId AS tenantId, PhoneId AS phoneId,
                   InternationalFormat AS internationalFormat, Label AS label,
                   CountryCode AS countryCode, IsActive AS isActive,
                   FirstSeenAtUtc AS firstSeenAt, LastSeenAtUtc AS lastSeenAt
            FROM Phones
            WHERE TenantId = :tenant_id
            ORDER BY PhoneId
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """
        )
        rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "limit": limit, "offset": offset}
        ).mappings()
        return [self._serialize(dict(r)) for r in rows]

    def fetch_conversations(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        sql = text(
            """
            SELECT s.TenantId AS tenantId, s.ConversationId AS conversationId,
                   COUNT(*) AS messageCount,
                   MIN(s.SentDateTime) AS firstMessageAt,
                   MAX(s.SentDateTime) AS lastMessageAt,
                   COUNT(DISTINCT s.SenderPhoneId) + COUNT(DISTINCT s.RecipientPhoneId) AS participantCount
            FROM Sms s
            WHERE s.TenantId = :tenant_id AND s.ConversationId IS NOT NULL
            GROUP BY s.TenantId, s.ConversationId
            ORDER BY s.ConversationId
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """
        )
        conv_rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "limit": limit, "offset": offset}
        ).mappings()
        results: list[dict] = []
        for conv in conv_rows:
            item = dict(conv)
            participants_sql = text(
                """
                SELECT DISTINCT pid AS phoneId FROM (
                    SELECT SenderPhoneId AS pid FROM Sms
                    WHERE TenantId = :tenant_id AND ConversationId = :conversation_id
                    UNION
                    SELECT RecipientPhoneId FROM Sms
                    WHERE TenantId = :tenant_id AND ConversationId = :conversation_id
                ) x
                """
            )
            pids = self._session.execute(
                participants_sql,
                {"tenant_id": tenant_id, "conversation_id": item["conversationId"]},
            ).scalars()
            item["participants"] = [{"phoneId": int(pid)} for pid in pids]
            results.append(self._serialize(item))
        return results

    def fetch_relationships(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        sql = text(
            """
            SELECT TenantId AS tenantId, PhoneAId AS phoneAId, PhoneBId AS phoneBId,
                   TotalCalls AS totalCalls, TotalSms AS totalSms,
                   TotalCallDurationSeconds AS totalCallDurationSeconds,
                   FirstContactAt AS firstContactAt, LastContactAt AS lastContactAt,
                   RelationshipStrengthScore AS relationshipStrengthScore
            FROM Relationships
            WHERE TenantId = :tenant_id
            ORDER BY RelationshipId
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """
        )
        rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "limit": limit, "offset": offset}
        ).mappings()
        return [self._serialize(dict(r)) for r in rows]

    def fetch_topic_links(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        sql = text(
            """
            SELECT st.TenantId AS tenantId, s.ConversationId AS conversationId,
                   t.TopicId AS topicId, t.TopicSlug AS slug, t.TopicName AS name,
                   st.ConfidenceScore AS confidenceScore, st.Explanation AS explanation
            FROM SmsTopics st
            INNER JOIN Topics t ON t.TopicId = st.TopicId
            INNER JOIN Sms s ON s.SmsId = st.SmsId AND s.TenantId = st.TenantId
            WHERE st.TenantId = :tenant_id AND s.ConversationId IS NOT NULL
            ORDER BY st.SmsTopicId
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """
        )
        rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "limit": limit, "offset": offset}
        ).mappings()
        return [self._serialize(dict(r)) for r in rows]

    def fetch_entity_mentions(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        sql = text(
            """
            SELECT se.TenantId AS tenantId, s.ConversationId AS conversationId,
                   e.EntityId AS entityId, et.TypeCode AS typeCode,
                   e.CanonicalValue AS canonicalValue, e.NormalizedValue AS normalizedValue,
                   se.MentionText AS mentionText, se.ConfidenceScore AS confidenceScore,
                   se.Explanation AS explanation
            FROM SmsEntities se
            INNER JOIN Entities e ON e.EntityId = se.EntityId
            INNER JOIN EntityTypes et ON et.EntityTypeId = e.EntityTypeId
            INNER JOIN Sms s ON s.SmsId = se.SmsId AND s.TenantId = se.TenantId
            WHERE se.TenantId = :tenant_id AND s.ConversationId IS NOT NULL
            ORDER BY se.SmsEntityId
            OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY
            """
        )
        rows = self._session.execute(
            sql, {"tenant_id": tenant_id, "limit": limit, "offset": offset}
        ).mappings()
        return [self._serialize(dict(r)) for r in rows]

    @staticmethod
    def _serialize(row: dict) -> dict:
        out: dict = {}
        for key, value in row.items():
            if hasattr(value, "isoformat"):
                out[key] = value.isoformat()
            elif value is not None and hasattr(value, "__float__") and type(value).__name__ == "Decimal":
                out[key] = float(value)
            else:
                out[key] = value
        return out
