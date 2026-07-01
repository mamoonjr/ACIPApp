"""FastAPI dependencies for AI Copilot."""

from fastapi import Depends

from acip.config.settings import Settings
from acip.modules.copilot.application.services.behavioral_insights_service import BehavioralInsightsService
from acip.modules.copilot.application.services.copilot_rag_engine import CopilotRagEngine
from acip.modules.copilot.domain.services.evidence_answer_builder import EvidenceAnswerBuilder
from acip.modules.copilot.infrastructure.clients.neo4j_copilot_retriever import Neo4jCopilotRetriever
from acip.modules.copilot.infrastructure.clients.qdrant_copilot_retriever import QdrantCopilotRetriever
from acip.modules.copilot.infrastructure.persistence.sql_copilot_retriever import SqlCopilotRetriever
from acip.presentation.api.dependencies.async_db import AsyncDbSession
from acip.presentation.api.dependencies.graph import get_graph_query_service
from acip.presentation.api.dependencies.intelligence import get_semantic_search_service
from acip.presentation.dependencies import get_settings_dependency
from acip.modules.graph.application.services.graph_query_service import GraphQueryService
from acip.modules.intelligence.application.services.semantic_search_service import SemanticSearchService


async def get_copilot_rag_engine(
    session: AsyncDbSession,
    settings: Settings = Depends(get_settings_dependency),
    graph_service: GraphQueryService = Depends(get_graph_query_service),
    search_service: SemanticSearchService = Depends(get_semantic_search_service),
) -> CopilotRagEngine:
    max_evidence = settings.copilot_max_evidence
    return CopilotRagEngine(
        sql_retriever=SqlCopilotRetriever(session, max_rows=25),
        neo4j_retriever=Neo4jCopilotRetriever(graph_service, max_rows=20),
        qdrant_retriever=QdrantCopilotRetriever(search_service, max_rows=15),
        answer_builder=EvidenceAnswerBuilder(),
        behavioral_service=BehavioralInsightsService(session, lookback_days=30),
        max_evidence=max_evidence,
    )
