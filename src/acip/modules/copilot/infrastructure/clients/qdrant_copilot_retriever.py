"""Qdrant vector knowledge retrieval for copilot RAG."""

from __future__ import annotations

from acip.modules.copilot.application.dtos.copilot_dtos import (
    ClassifiedQuestion,
    CopilotAskRequest,
    CopilotIntent,
    EvidenceRecord,
    EvidenceSourceType,
)
from acip.modules.copilot.application.ports.copilot_ports import IQdrantKnowledgeRetriever
from acip.modules.intelligence.application.services.semantic_search_service import SemanticSearchService


class QdrantCopilotRetriever(IQdrantKnowledgeRetriever):
    """Retrieve semantically similar SMS from Qdrant with citations."""

    def __init__(self, search_service: SemanticSearchService, max_rows: int = 15) -> None:
        self._search = search_service
        self._max_rows = max_rows

    def retrieve(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        handlers = {
            CopilotIntent.TOP_CONTACTS: self._skip,
            CopilotIntent.MONTHLY_SUMMARY: self._skip,
            CopilotIntent.FIND_FINANCE_SMS: self._finance_search,
            CopilotIntent.COMMUNICATION_SPIKES: self._skip,
            CopilotIntent.COMPARE_PHONES: self._skip,
            CopilotIntent.GENERAL: self._general_search,
        }
        return handlers[classified.intent](request, classified)

    def _skip(
        self, _request: CopilotAskRequest, _classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        return []

    def _finance_search(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        query = classified.search_terms or "finance payment bank transfer money"
        return self._run_search(request.tenant_id, query)

    def _general_search(
        self, request: CopilotAskRequest, classified: ClassifiedQuestion
    ) -> list[EvidenceRecord]:
        return self._run_search(request.tenant_id, request.question)

    def _run_search(self, tenant_id: int, query: str) -> list[EvidenceRecord]:
        result = self._search.search(tenant_id, query, limit=self._max_rows)
        evidence: list[EvidenceRecord] = []
        for hit in result.hits:
            snippet = hit.snippet or "(no snippet in payload)"
            evidence.append(
                EvidenceRecord(
                    source_type=EvidenceSourceType.QDRANT,
                    source_name="sms_embeddings",
                    record_id=str(hit.sms_id),
                    excerpt=(
                        f"Semantic match SMS {hit.sms_id} (score {hit.score:.4f}): {snippet[:180]}"
                    ),
                    metadata={
                        "sms_id": hit.sms_id,
                        "similarity_score": float(hit.score),
                        "confidence_score": str(hit.confidence_score),
                    },
                )
            )
        return evidence
