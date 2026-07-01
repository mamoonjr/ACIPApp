"""Neo4j graph store implementation."""

from __future__ import annotations

from datetime import datetime

from neo4j import Driver

from acip.modules.graph.application.dtos.graph_dtos import (
    EgoNetwork,
    GraphNeighbor,
    InfluencerItem,
    PathNode,
    RankedRelationship,
    ShortestPathResult,
)
from acip.modules.graph.application.ports.graph_ports import IGraphStore
from acip.modules.graph.infrastructure.cypher import queries as q
from acip.shared_kernel.infrastructure.logging import get_logger

logger = get_logger(__name__)


class Neo4jGraphStore(IGraphStore):
    """Production Neo4j adapter with GDS analytics."""

    def __init__(self, driver: Driver) -> None:
        self._driver = driver

    def close(self) -> None:
        self._driver.close()

    def ensure_schema(self) -> None:
        with self._driver.session() as session:
            for stmt in q.SCHEMA_STATEMENTS:
                session.run(stmt)

    def upsert_phones(self, tenant_id: int, rows: list[dict]) -> int:
        if not rows:
            return 0
        record = self._run_single(q.UPSERT_PHONES, tenantId=tenant_id, rows=rows)
        return int(record["cnt"]) if record else 0

    def upsert_conversations(self, tenant_id: int, rows: list[dict]) -> int:
        if not rows:
            return 0
        record = self._run_single(q.UPSERT_CONVERSATIONS, tenantId=tenant_id, rows=rows)
        return int(record["cnt"]) if record else 0

    def upsert_connected(self, tenant_id: int, rows: list[dict]) -> int:
        if not rows:
            return 0
        record = self._run_single(q.UPSERT_CONNECTED, tenantId=tenant_id, rows=rows)
        return int(record["cnt"]) if record else 0

    def upsert_intelligence(
        self, tenant_id: int, topic_rows: list[dict], mention_rows: list[dict]
    ) -> int:
        total = 0
        if topic_rows:
            record = self._run_single(q.UPSERT_TOPIC_LINKS, tenantId=tenant_id, topicLinkRows=topic_rows)
            total += int(record["cnt"]) if record else 0
        if mention_rows:
            record = self._run_single(
                """
                UNWIND $mentionRows AS row
                WITH row WHERE row.tenantId = $tenantId
                MERGE (c:Conversation {tenantId: row.tenantId, conversationId: row.conversationId})
                MERGE (e:Entity {tenantId: row.tenantId, entityId: row.entityId})
                SET e.typeCode = row.typeCode, e.canonicalValue = row.canonicalValue,
                    e.normalizedValue = row.normalizedValue
                MERGE (c)-[m:MENTIONS]->(e)
                SET m.mentionText = row.mentionText, m.confidenceScore = row.confidenceScore,
                    m.explanation = row.explanation,
                    m.inferenceDisclaimer = 'Analytical inference — not confirmed fact'
                RETURN count(m) AS cnt
                """,
                tenantId=tenant_id,
                mentionRows=mention_rows,
            )
            total += int(record["cnt"]) if record else 0
        return total

    def run_degree(self, tenant_id: int) -> None:
        self._run_write(q.DEGREE_CENTRALITY, tenantId=tenant_id)

    def run_community_detection(self, tenant_id: int) -> int:
        graph_name = f"acip-phone-network-t{tenant_id}"
        self._drop_graph_if_exists(graph_name)
        project = """
        CALL gds.graph.project.cypher(
          $graphName,
          'MATCH (p:Phone) WHERE p.tenantId = $tenantId RETURN id(p) AS id',
          'MATCH (a:Phone)-[r:CONNECTED_TO]-(b:Phone)
           WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
           RETURN id(a) AS source, id(b) AS target, r.totalWeight AS totalWeight',
          {parameters: {tenantId: $tenantId}}
        ) YIELD nodeCount
        RETURN nodeCount
        """
        record = self._run_single(project, graphName=graph_name, tenantId=tenant_id)
        if record is None or record.get("nodeCount", 0) == 0:
            self._drop_graph_if_exists(graph_name)
            return 0
        louvain = """
        CALL gds.louvain.write($graphName, {
          writeProperty: 'communityId',
          relationshipWeightProperty: 'totalWeight'
        }) YIELD communityCount
        RETURN communityCount
        """
        result = self._run_single(louvain, graphName=graph_name)
        self._drop_graph_if_exists(graph_name)
        return int(result["communityCount"]) if result else 0

    def run_pagerank(self, tenant_id: int) -> None:
        graph_name = f"acip-phone-directed-t{tenant_id}"
        self._drop_graph_if_exists(graph_name)
        project = """
        CALL gds.graph.project.cypher(
          $graphName,
          'MATCH (p:Phone) WHERE p.tenantId = $tenantId RETURN id(p) AS id',
          'MATCH (a:Phone)-[r:CALLS]->(b:Phone)
           WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
           RETURN id(a) AS source, id(b) AS target, coalesce(r.weight, 1.0) AS weight
           UNION ALL
           MATCH (a:Phone)-[r:SMS]->(b:Phone)
           WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
           RETURN id(a) AS source, id(b) AS target, coalesce(r.weight, 1.0) AS weight',
          {parameters: {tenantId: $tenantId}}
        ) YIELD nodeCount
        RETURN nodeCount
        """
        record = self._run_single(project, graphName=graph_name, tenantId=tenant_id)
        if record is None or record.get("nodeCount", 0) == 0:
            self._drop_graph_if_exists(graph_name)
            return
        self._run_write(
            """
            CALL gds.pageRank.write($graphName, {
              writeProperty: 'pagerank',
              relationshipWeightProperty: 'weight',
              dampingFactor: 0.85,
              maxIterations: 20
            }) YIELD ranIterations RETURN ranIterations
            """,
            graphName=graph_name,
        )
        self._run_write(
            "MATCH (p:Phone {tenantId: $tenantId}) WHERE p.pagerank IS NOT NULL SET p.pagerankComputedAt = datetime()",
            tenantId=tenant_id,
        )
        self._drop_graph_if_exists(graph_name)

    def run_betweenness(self, tenant_id: int) -> None:
        graph_name = f"acip-phone-betweenness-t{tenant_id}"
        self._drop_graph_if_exists(graph_name)
        project = """
        CALL gds.graph.project.cypher(
          $graphName,
          'MATCH (p:Phone) WHERE p.tenantId = $tenantId RETURN id(p) AS id',
          'MATCH (a:Phone)-[:CONNECTED_TO]-(b:Phone)
           WHERE a.tenantId = $tenantId AND b.tenantId = $tenantId
           RETURN id(a) AS source, id(b) AS target',
          {parameters: {tenantId: $tenantId}}
        ) YIELD nodeCount RETURN nodeCount
        """
        record = self._run_single(project, graphName=graph_name, tenantId=tenant_id)
        if record is None or record.get("nodeCount", 0) == 0:
            self._drop_graph_if_exists(graph_name)
            return
        self._run_write(
            "CALL gds.betweenness.write($graphName, {writeProperty: 'betweenness'}) YIELD computeMillis RETURN computeMillis",
            graphName=graph_name,
        )
        self._drop_graph_if_exists(graph_name)

    def run_influencers(self, tenant_id: int) -> None:
        self._run_write(q.INFLUENCERS, tenantId=tenant_id)

    def run_relationship_ranking(self, tenant_id: int, phone_id: int | None = None) -> None:
        self._run_write(q.RELATIONSHIP_RANKING, tenantId=tenant_id, phoneId=phone_id)

    def get_ego_network(self, tenant_id: int, phone_id: int, limit: int = 20) -> EgoNetwork | None:
        record = self._run_single(
            q.EGO_NETWORK, tenantId=tenant_id, phoneId=phone_id, limit=limit
        )
        if record is None:
            return None
        neighbors = [
            GraphNeighbor(
                phone_id=int(n["phoneId"]),
                international_format=str(n.get("internationalFormat") or ""),
                label=n.get("label"),
                relationship_rank=float(n["relationshipRank"]) if n.get("relationshipRank") is not None else None,
                total_weight=float(n["totalWeight"]) if n.get("totalWeight") is not None else None,
            )
            for n in (record.get("neighbors") or [])
            if n.get("phoneId") is not None
        ]
        return EgoNetwork(
            tenant_id=tenant_id,
            phone_id=int(record["phoneId"]),
            international_format=str(record.get("internationalFormat") or ""),
            label=record.get("label"),
            degree=int(record["degree"]) if record.get("degree") is not None else None,
            pagerank=float(record["pagerank"]) if record.get("pagerank") is not None else None,
            influence_score=float(record["influenceScore"])
            if record.get("influenceScore") is not None
            else None,
            community_id=int(record["communityId"]) if record.get("communityId") is not None else None,
            neighbors=neighbors,
        )

    def get_shortest_path(
        self, tenant_id: int, source_phone_id: int, target_phone_id: int, max_hops: int = 6
    ) -> ShortestPathResult | None:
        # max_hops fixed at 6 in cypher for Neo4j parameter limitation in var-length
        record = self._run_single(
            q.SHORTEST_PATH,
            tenantId=tenant_id,
            sourcePhoneId=source_phone_id,
            targetPhoneId=target_phone_id,
        )
        if record is None or not record.get("pathNodes"):
            return None
        nodes = [
            PathNode(
                phone_id=int(n["phoneId"]),
                international_format=str(n.get("internationalFormat") or ""),
                label=n.get("label"),
            )
            for n in record["pathNodes"]
        ]
        return ShortestPathResult(
            tenant_id=tenant_id,
            source_phone_id=source_phone_id,
            target_phone_id=target_phone_id,
            hop_count=int(record["hopCount"]),
            path_weight=float(record.get("pathWeight") or 0),
            nodes=nodes,
        )

    def get_top_influencers(self, tenant_id: int, limit: int = 25) -> list[InfluencerItem]:
        records = self._run_all(q.TOP_INFLUENCERS, tenantId=tenant_id, limit=limit)
        return [
            InfluencerItem(
                phone_id=int(r["phoneId"]),
                international_format=str(r.get("internationalFormat") or ""),
                influence_score=float(r["influenceScore"]),
                pagerank=float(r["pagerank"]) if r.get("pagerank") is not None else None,
                degree=int(r["degree"]) if r.get("degree") is not None else None,
                betweenness=float(r["betweenness"]) if r.get("betweenness") is not None else None,
                community_id=int(r["communityId"]) if r.get("communityId") is not None else None,
            )
            for r in records
        ]

    def get_ranked_relationships(
        self, tenant_id: int, phone_id: int | None, limit: int
    ) -> list[RankedRelationship]:
        records = self._run_all(
            q.RANKED_RELATIONSHIPS, tenantId=tenant_id, phoneId=phone_id, limit=limit
        )
        items: list[RankedRelationship] = []
        for r in records:
            last_at = r.get("lastContactAt")
            items.append(
                RankedRelationship(
                    phone_a_id=int(r["phoneA"]),
                    phone_b_id=int(r["phoneB"]),
                    number_a=str(r.get("numberA") or ""),
                    number_b=str(r.get("numberB") or ""),
                    call_count=int(r.get("callCount") or 0),
                    sms_count=int(r.get("smsCount") or 0),
                    relationship_rank=float(r.get("relationshipRank") or 0),
                    last_contact_at=last_at if isinstance(last_at, datetime) else None,
                )
            )
        return items

    def _drop_graph_if_exists(self, graph_name: str) -> None:
        with self._driver.session() as session:
            result = session.run("CALL gds.graph.list() YIELD graphName RETURN collect(graphName) AS names")
            record = result.single()
            if record and graph_name in record["names"]:
                session.run("CALL gds.graph.drop($graphName) YIELD graphName", graphName=graph_name)

    def _run_single(self, query: str, **params: object) -> dict | None:
        with self._driver.session() as session:
            record = session.run(query, **params).single()
            return dict(record) if record else None

    def _run_all(self, query: str, **params: object) -> list[dict]:
        with self._driver.session() as session:
            return [dict(r) for r in session.run(query, **params)]

    def _run_write(self, query: str, **params: object) -> None:
        with self._driver.session() as session:
            session.run(query, **params)
