"""Graph module ports."""

from abc import ABC, abstractmethod

from acip.modules.graph.application.dtos.graph_dtos import (
    EgoNetwork,
    InfluencerItem,
    RankedRelationship,
    ShortestPathResult,
)


class IGraphStore(ABC):
    """Neo4j read/write operations."""

    @abstractmethod
    def ensure_schema(self) -> None:
        ...

    @abstractmethod
    def upsert_phones(self, tenant_id: int, rows: list[dict]) -> int:
        ...

    @abstractmethod
    def upsert_conversations(self, tenant_id: int, rows: list[dict]) -> int:
        ...

    @abstractmethod
    def upsert_connected(self, tenant_id: int, rows: list[dict]) -> int:
        ...

    @abstractmethod
    def upsert_intelligence(self, tenant_id: int, topic_rows: list[dict], mention_rows: list[dict]) -> int:
        ...

    @abstractmethod
    def run_degree(self, tenant_id: int) -> None:
        ...

    @abstractmethod
    def run_community_detection(self, tenant_id: int) -> int:
        ...

    @abstractmethod
    def run_pagerank(self, tenant_id: int) -> None:
        ...

    @abstractmethod
    def run_betweenness(self, tenant_id: int) -> None:
        ...

    @abstractmethod
    def run_influencers(self, tenant_id: int) -> None:
        ...

    @abstractmethod
    def run_relationship_ranking(self, tenant_id: int, phone_id: int | None = None) -> None:
        ...

    @abstractmethod
    def get_ego_network(self, tenant_id: int, phone_id: int, limit: int = 20) -> EgoNetwork | None:
        ...

    @abstractmethod
    def get_shortest_path(
        self, tenant_id: int, source_phone_id: int, target_phone_id: int, max_hops: int = 6
    ) -> ShortestPathResult | None:
        ...

    @abstractmethod
    def get_top_influencers(self, tenant_id: int, limit: int = 25) -> list[InfluencerItem]:
        ...

    @abstractmethod
    def get_ranked_relationships(
        self, tenant_id: int, phone_id: int | None, limit: int
    ) -> list[RankedRelationship]:
        ...

    def close(self) -> None:
        ...


class IGraphExtractRepository(ABC):
    """SQL extracts for graph sync."""

    @abstractmethod
    def fetch_phones(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        ...

    @abstractmethod
    def fetch_conversations(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        ...

    @abstractmethod
    def fetch_relationships(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        ...

    @abstractmethod
    def fetch_topic_links(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        ...

    @abstractmethod
    def fetch_entity_mentions(self, tenant_id: int, limit: int, offset: int) -> list[dict]:
        ...
