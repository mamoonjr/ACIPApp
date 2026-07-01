"""Build answers strictly from retrieved evidence — never hallucinate."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from acip.modules.copilot.application.dtos.copilot_dtos import (
    BehavioralPatternItem,
    ClassifiedQuestion,
    CopilotAnswer,
    CopilotIntent,
    EvidenceRecord,
)

from acip.modules.copilot.domain.services.behavioral_pattern_analyzer import (
    BehavioralPattern,
    format_patterns_for_answer,
)

DISCLAIMER = (
    "This response is generated only from cited database records (SQL, Neo4j, Qdrant). "
    "If evidence is insufficient, no facts are inferred beyond what is shown."
)

NO_DATA_ANSWER = (
    "No matching records were found in SQL Server, Neo4j, or Qdrant for this question. "
    "Try adjusting the phone ID, date range, or ensure data has been imported and indexed."
)


class EvidenceAnswerBuilder:
    """Synthesize copilot answers from evidence records only."""

    def build(
        self,
        question: str,
        classified: ClassifiedQuestion,
        evidence: list[EvidenceRecord],
        behavioral_patterns: list[BehavioralPatternItem] | None = None,
    ) -> CopilotAnswer:
        patterns = behavioral_patterns or []
        if not evidence:
            return CopilotAnswer(
                question=question,
                intent=classified.intent,
                answer_text=NO_DATA_ANSWER,
                confidence_score=Decimal("0"),
                evidence=[],
                evidence_count=0,
                generated_at=datetime.now(timezone.utc),
                disclaimer=DISCLAIMER,
                no_data=True,
                behavioral_patterns=patterns,
            )

        builders = {
            CopilotIntent.TOP_CONTACTS: self._top_contacts,
            CopilotIntent.MONTHLY_SUMMARY: self._monthly_summary,
            CopilotIntent.FIND_FINANCE_SMS: self._finance_sms,
            CopilotIntent.COMMUNICATION_SPIKES: self._spikes,
            CopilotIntent.COMPARE_PHONES: self._compare,
            CopilotIntent.GENERAL: self._general,
        }
        answer_text = builders[classified.intent](classified, evidence)
        pattern_block = format_patterns_for_answer(
            [
                BehavioralPattern(
                    pattern_type=p.pattern_type,
                    title_ar=p.title_ar,
                    description_ar=p.description_ar,
                    confidence_score=p.confidence_score,
                    source_layer=p.source_layer,
                    is_inference=p.is_inference,
                    context_type=p.context_type,
                )
                for p in patterns
            ]
        )
        citations = "\n".join(f"- {e.citation}: {e.excerpt[:120]}" for e in evidence[:15])
        full_answer = f"{answer_text}"
        if pattern_block:
            full_answer += f"\n\n{pattern_block}"
        full_answer += f"\n\n**Evidence citations ({len(evidence)} records):**\n{citations}"
        if len(evidence) > 15:
            full_answer += f"\n- … and {len(evidence) - 15} more cited records"

        confidence = min(
            classified.confidence * Decimal("0.7") + Decimal(min(len(evidence), 10)) / Decimal("20"),
            Decimal("0.98"),
        ).quantize(Decimal("0.0001"))

        return CopilotAnswer(
            question=question,
            intent=classified.intent,
            answer_text=full_answer,
            confidence_score=confidence,
            evidence=evidence,
            evidence_count=len(evidence),
            generated_at=datetime.now(timezone.utc),
            disclaimer=DISCLAIMER,
            no_data=False,
            behavioral_patterns=patterns,
        )

    def _top_contacts(self, classified: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        lines = [f"Top contacts for phone ID {classified.phone_id} (ranked by communication volume):"]
        for i, e in enumerate(evidence[:10], 1):
            lines.append(f"{i}. {e.excerpt} {e.citation}")
        return "\n".join(lines)

    def _monthly_summary(self, _c: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        lines = ["Communication summary for the requested period:"]
        for e in evidence:
            lines.append(f"- {e.excerpt} {e.citation}")
        return "\n".join(lines)

    def _finance_sms(self, _c: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        lines = [f"Found {len(evidence)} finance-related SMS record(s):"]
        for e in evidence[:10]:
            lines.append(f"- {e.excerpt} {e.citation}")
        return "\n".join(lines)

    def _spikes(self, classified: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        scope = f"phone ID {classified.phone_id}" if classified.phone_id else "tenant"
        lines = [f"Communication spikes detected for {scope}:"]
        for e in evidence:
            lines.append(f"- {e.excerpt} {e.citation}")
        return "\n".join(lines)

    def _compare(self, classified: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        lines = [
            f"Comparison between phone {classified.phone_id} and phone {classified.phone_id_b}:",
        ]
        for e in evidence:
            lines.append(f"- {e.excerpt} {e.citation}")
        return "\n".join(lines)

    def _general(self, _c: ClassifiedQuestion, evidence: list[EvidenceRecord]) -> str:
        lines = [f"Retrieved {len(evidence)} relevant record(s) across knowledge sources:"]
        for e in evidence[:10]:
            lines.append(f"- [{e.source_type.value}] {e.excerpt} {e.citation}")
        return "\n".join(lines)
