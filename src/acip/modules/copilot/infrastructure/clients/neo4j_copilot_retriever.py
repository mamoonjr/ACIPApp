"""Neo4j graph knowledge retrieval for copilot RAG."""

from __future__ import annotations

from acip.modules.copilot.application.dtos.copilot_dtos import (
    ClassifiedQuestion,
    CopilotAskRequest,
    CopilotIntent,
    EvidenceRecord,
    EvidenceSourceType,
)
from acip.modules.copilot.application.ports.copilot_ports import INeo4jKnowledgeRetriever
from acip.modules.graph.application.services.graph_query_service import GraphQueryService


class Neo4jCopilotRetriever(INeo4jKnowledgeRetriever):
    """Retrieve cited graph records from Neo4j."""

    def __init__(self, graph_service: GraphQueryService, max_rows: int = 20) -> None:
        self._graph = graph_service
        self._max_rows = max_rows

    def retrieve(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        handlers = {
            CopilotIntent.TOP_CONTACTS: self._top_contacts,
            CopilotIntent.MONTHLY_SUMMARY: self._skip,
            CopilotIntent.FIND_FINANCE_SMS: self._skip,
            CopilotIntent.COMMUNICATION_SPIKES: self._ranked_for_phone,
            CopilotIntent.COMPARE_PHONES: self._compare,
            CopilotIntent.GENERAL: self._general,
        }
        return handlers[classified.intent](request, classified)

    def _skip(
        self, _request: CopilotAskRequest, _classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        return []

    def _top_contacts(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is None:
            return []

        evidence: list[EvidenceRecord] = []
        ego = self._graph.get_ego_network(
            request.tenant_id, classified.phone_id, limit=self._max_rows
        )
        if ego:
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.NEO4J,
                    source_name="Phone",
                    record_id=str(ego.phone_id),
                    excerpt=(
                        f"Graph node phone {ego.international_format}: degree {ego.degree}, "
                        f"PageRank {ego.pagerank}, influence {ego.influence_score}, "
                        f"community {ego.community_id}"
                    ),
                    metadata={"degree": ego.degree, "pagerank": ego.pagerank},
                )
            )
            for neighbor in ego.neighbors[: self._max_rows]:
                evidence.append(
                    EvidenceRecord(
                        source_type=EvidenceSourceType.NEO4J,
                        source_name="CONNECTED_TO",
                        record_id=f"{ego.phone_id}-{neighbor.phone_id}",
                        excerpt=(
                            f"Neighbor {neighbor.international_format} (phone {neighbor.phone_id}): "
                            f"rank {neighbor.relationship_rank}, weight {neighbor.total_weight}"
                        ),
                        metadata={
                            "neighbor_phone_id": neighbor.phone_id,
                            "relationship_rank": neighbor.relationship_rank,
                        },
                    )
                )

        ranked = self._graph.get_ranked_relationships(
            request.tenant_id, classified.phone_id, limit=self._max_rows
        )
        for rel in ranked:
            other_id = rel.phone_b_id if rel.phone_a_id == classified.phone_id else rel.phone_a_id
            other_num = rel.number_b if rel.phone_a_id == classified.phone_id else rel.number_a
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.NEO4J,
                    source_name="RankedRelationship",
                    record_id=f"{rel.phone_a_id}-{rel.phone_b_id}",
                    excerpt=(
                        f"Ranked edge to {other_num} (phone {other_id}): "
                        f"rank {rel.relationship_rank}, calls {rel.call_count}, sms {rel.sms_count}"
                    ),
                    metadata={"relationship_rank": rel.relationship_rank},
                )
            )
        return evidence

    def _ranked_for_phone(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        return self._top_contacts(request, classified)

    def _compare(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is None or classified.phone_id_b is None:
            return []

        path = self._graph.get_shortest_path(
            request.tenant_id,
            classified.phone_id,
            classified.phone_id_b,
        )
        if path is None:
            return [
                EvidenceRecord(
                    source_type=EvidenceSourceType.NEO4J,
                    source_name="ShortestPath",
                    record_id=f"{classified.phone_id}-{classified.phone_id_b}",
                    excerpt=(
                        f"No graph path between phone {classified.phone_id} and "
                        f"{classified.phone_id_b} within hop limit"
                    ),
                    metadata={"hop_count": 0},
                )
            ]

        node_chain = " → ".join(f"{n.international_format}({n.phone_id})" for n in path.nodes)
        return [
            EvidenceRecord(
                source_type=EvidenceSourceType.NEO4J,
                source_name="ShortestPath",
                record_id=f"{classified.phone_id}-{classified.phone_id_b}",
                excerpt=(
                    f"Shortest path ({path.hop_count} hops, weight {path.path_weight}): {node_chain}"
                ),
                metadata={"hop_count": path.hop_count, "path_weight": path.path_weight},
            )
        ]

    def _general(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        if classified.phone_id is not None:
            return self._top_contacts(request, classified)
        influencers = self._graph.get_influencers(request.tenant_id, limit=self._max_rows)
        return [
            EvidenceRecord(
                source_type=EvidenceSourceType.NEO4J,
                source_name="Phone",
                record_id=str(item.phone_id),
                excerpt=(
                    f"Influencer {item.international_format}: score {item.influence_score}, "
                    f"degree {item.degree}, PageRank {item.pagerank}"
                ),
                metadata={"influence_score": item.influence_score},
            )
            for item in influencers
        ]
