"""AI Copilot API — evidence-grounded RAG over SQL, Neo4j, and Qdrant."""

from typing import Annotated

from fastapi import APIRouter, Depends

from acip.modules.copilot.application.services.copilot_rag_engine import CopilotRagEngine
from acip.modules.copilot.application.dtos.copilot_dtos import CopilotAskRequest
from acip.modules.copilot.presentation.schemas.copilot_schemas import (
    BehavioralPatternSchema,
    CopilotAnswerSchema,
    CopilotAskRequestSchema,
    EvidenceRecordSchema,
)
from acip.modules.identity.domain.services.interfaces import AccessTokenClaims
from acip.modules.identity.presentation.permissions import require_permission
from acip.presentation.api.dependencies.copilot import get_copilot_rag_engine
from acip.presentation.responses import ApiResponse

router = APIRouter(prefix="/copilot", tags=["AI Copilot"])

RequireCopilotAsk = Annotated[AccessTokenClaims, Depends(require_permission("copilot.ask"))]


@router.post("/ask", response_model=ApiResponse[CopilotAnswerSchema])
async def ask_copilot(
    body: CopilotAskRequestSchema,
    claims: RequireCopilotAsk,
    engine: CopilotRagEngine = Depends(get_copilot_rag_engine),
) -> ApiResponse[CopilotAnswerSchema]:
    """
    Ask the communication intelligence copilot.

    Answers are synthesized **only** from retrieved SQL, Neo4j, and Qdrant records.
    Every fact includes a database citation; no hallucinated content.
    """
    request = CopilotAskRequest(
        tenant_id=claims.tenant_id,
        question=body.question,
        phone_id=body.phone_id,
        phone_id_b=body.phone_id_b,
        lookback_days=body.lookback_days,
    )
    answer = await engine.ask(request)
    return ApiResponse(
        data=CopilotAnswerSchema(
            question=answer.question,
            intent=answer.intent.value,
            answer_text=answer.answer_text,
            confidence_score=answer.confidence_score,
            evidence=[EvidenceRecordSchema.model_validate(e.__dict__) for e in answer.evidence],
            evidence_count=answer.evidence_count,
            generated_at=answer.generated_at,
            disclaimer=answer.disclaimer,
            no_data=answer.no_data,
            behavioral_patterns=[
                BehavioralPatternSchema.model_validate(p.__dict__) for p in answer.behavioral_patterns
            ],
        )
    )
