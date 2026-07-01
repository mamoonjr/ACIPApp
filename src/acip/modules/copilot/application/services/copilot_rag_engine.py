"""Copilot RAG orchestration — multi-source retrieval with evidence-only answers."""

from __future__ import annotations

import asyncio

from acip.modules.copilot.application.dtos.copilot_dtos import (
    BehavioralPatternItem,
    CopilotAnswer,
    CopilotAskRequest,
    CopilotIntent,
    EvidenceRecord,
)
from acip.modules.copilot.application.ports.copilot_ports import (
    INeo4jKnowledgeRetriever,
    IQdrantKnowledgeRetriever,
    ISqlKnowledgeRetriever,
)
from acip.modules.copilot.application.services.behavioral_insights_service import (
    BehavioralInsightsService,
)
from acip.modules.copilot.domain.services.evidence_answer_builder import EvidenceAnswerBuilder
from acip.modules.copilot.domain.services.intent_classifier import classify_question


class CopilotRagEngine:
    """Route questions to SQL, Neo4j, and Qdrant; synthesize evidence-grounded answers."""

    def __init__(
        self,
        sql_retriever: ISqlKnowledgeRetriever,
        neo4j_retriever: INeo4jKnowledgeRetriever,
        qdrant_retriever: IQdrantKnowledgeRetriever,
        answer_builder: EvidenceAnswerBuilder | None = None,
        behavioral_service: BehavioralInsightsService | None = None,
        max_evidence: int = 50,
    ) -> None:
        self._sql = sql_retriever
        self._neo4j = neo4j_retriever
        self._qdrant = qdrant_retriever
        self._builder = answer_builder or EvidenceAnswerBuilder()
        self._behavioral = behavioral_service
        self._max_evidence = max_evidence

    async def ask(self, request: CopilotAskRequest) -> CopilotAnswer:
        classified = classify_question(
            request.question,
            phone_id=request.phone_id,
            phone_id_b=request.phone_id_b,
        )

        sql_task = self._safe_sql_retrieve(request, classified)
        neo4j_task = asyncio.to_thread(self._safe_neo4j_retrieve, request, classified)
        qdrant_task = asyncio.to_thread(self._safe_qdrant_retrieve, request, classified)

        sql_evidence, neo4j_evidence, qdrant_evidence = await asyncio.gather(
            sql_task, neo4j_task, qdrant_task
        )

        merged = self._merge_evidence(
            classified.intent,
            sql_evidence,
            neo4j_evidence,
            qdrant_evidence,
        )

        patterns: list[BehavioralPatternItem] = []
        if self._behavioral is not None:
            raw_patterns = await self._behavioral.build_patterns(request, merged)
            patterns = [
                BehavioralPatternItem(
                    pattern_type=p.pattern_type,
                    title_ar=p.title_ar,
                    description_ar=p.description_ar,
                    confidence_score=p.confidence_score,
                    source_layer=p.source_layer,
                    is_inference=p.is_inference,
                    context_type=p.context_type,
                )
                for p in raw_patterns
            ]

        return self._builder.build(request.question, classified, merged, patterns)

    async def _safe_sql_retrieve(
        self, request: CopilotAskRequest, classified
    ) -> list[EvidenceRecord]:
        try:
            return await self._sql.retrieve(request, classified)
        except Exception:
            return []

    def _safe_neo4j_retrieve(
        self, request: CopilotAskRequest, classified
    ) -> list[EvidenceRecord]:
        try:
            return self._neo4j.retrieve(request, classified)
        except Exception:
            return []

    def _safe_qdrant_retrieve(
        self, request: CopilotAskRequest, classified
    ) -> list[EvidenceRecord]:
        try:
            return self._qdrant.retrieve(request, classified)
        except Exception:
            return []

    def _merge_evidence(
        self,
        intent: CopilotIntent,
        sql_evidence: list[EvidenceRecord],
        neo4j_evidence: list[EvidenceRecord],
        qdrant_evidence: list[EvidenceRecord],
    ) -> list[EvidenceRecord]:
        """Deduplicate and prioritize sources by intent."""
        priority_map: dict[CopilotIntent, list[list[EvidenceRecord]]] = {
            CopilotIntent.TOP_CONTACTS: [sql_evidence, neo4j_evidence],
            CopilotIntent.MONTHLY_SUMMARY: [sql_evidence],
            CopilotIntent.FIND_FINANCE_SMS: [sql_evidence, qdrant_evidence],
            CopilotIntent.COMMUNICATION_SPIKES: [sql_evidence, neo4j_evidence],
            CopilotIntent.COMPARE_PHONES: [sql_evidence, neo4j_evidence],
            CopilotIntent.GENERAL: [sql_evidence, neo4j_evidence, qdrant_evidence],
        }

        seen: set[str] = set()
        merged: list[EvidenceRecord] = []
        for batch in priority_map.get(intent, [sql_evidence, neo4j_evidence, qdrant_evidence]):
            for record in batch:
                key = f"{record.source_type}:{record.source_name}:{record.record_id}"
                if key in seen:
                    continue
                seen.add(key)
                merged.append(record)
                if len(merged) >= self._max_evidence:
                    return merged
        return merged
