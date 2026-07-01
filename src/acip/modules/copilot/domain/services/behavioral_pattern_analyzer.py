"""Translate SQL communication metrics into human-readable behavioral patterns."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from acip.modules.copilot.application.dtos.copilot_dtos import EvidenceRecord, EvidenceSourceType
from acip.modules.intelligence.domain.services.message_context import (
    MessageContext,
    classify_message_context,
    context_label_ar,
)
from acip.shared_kernel.infrastructure.database.models.ai import INFERENCE_DISCLAIMER

BEHAVIORAL_DISCLAIMER = (
    "Behavioral patterns are analytical inferences derived from communication frequency, "
    "timing, and message context — not confirmed facts about intent or identity."
)


@dataclass(frozen=True)
class BehavioralPattern:
    """Single inferred behavioral signal with grounding metadata."""

    pattern_type: str
    title_ar: str
    description_ar: str
    confidence_score: Decimal
    source_layer: str
    is_inference: bool = True
    supporting_record_ids: list[str] | None = None
    context_type: str | None = None


class BehavioralPatternAnalyzer:
    """Build behavioral narratives from SQL/vector evidence records."""

    def analyze(
        self,
        phone_id: int | None,
        evidence: list[EvidenceRecord],
        sms_bodies: list[str] | None = None,
    ) -> list[BehavioralPattern]:
        patterns: list[BehavioralPattern] = []
        patterns.extend(self._relationship_dominance(phone_id, evidence))
        patterns.extend(self._communication_volume(phone_id, evidence))
        patterns.extend(self._context_distribution(sms_bodies or self._extract_sms_bodies(evidence)))
        patterns.extend(self._temporal_activity(evidence))
        patterns.sort(key=lambda p: float(p.confidence_score), reverse=True)
        return patterns

    def _relationship_dominance(
        self, phone_id: int | None, evidence: list[EvidenceRecord]
    ) -> list[BehavioralPattern]:
        rel_rows = [
            e
            for e in evidence
            if e.source_type == EvidenceSourceType.SQL and e.source_name == "Relationships"
        ]
        if not rel_rows:
            return []

        top = rel_rows[0]
        total_calls = int(top.metadata.get("total_calls") or 0)
        total_sms = int(top.metadata.get("total_sms") or 0)
        volume = total_calls + total_sms
        confidence = Decimal("0.85") if volume >= 10 else Decimal("0.65")
        scope = f"الهاتف {phone_id}" if phone_id else "الشبكة"
        return [
            BehavioralPattern(
                pattern_type="dominant_contact",
                title_ar="جهة اتصال مهيمنة",
                description_ar=(
                    f"لـ{scope}: أعلى تفاعل مع {top.excerpt.split('Counterparty ')[-1][:80]} "
                    f"({total_calls} مكالمة، {total_sms} رسالة)."
                ),
                confidence_score=confidence,
                source_layer="sql",
                supporting_record_ids=[top.record_id],
            )
        ]

    def _communication_volume(
        self, phone_id: int | None, evidence: list[EvidenceRecord]
    ) -> list[BehavioralPattern]:
        sql_rows = [e for e in evidence if e.source_type == EvidenceSourceType.SQL]
        if len(sql_rows) < 2:
            return []

        total_interactions = 0
        for row in sql_rows:
            total_interactions += int(row.metadata.get("total_calls") or 0)
            total_interactions += int(row.metadata.get("total_sms") or 0)

        if total_interactions < 5:
            return []

        level = "مرتفع" if total_interactions >= 30 else "متوسط"
        return [
            BehavioralPattern(
                pattern_type="communication_volume",
                title_ar="حجم تواصل",
                description_ar=(
                    f"حجم تواصل {level}: {total_interactions} تفاعل مسجّل عبر "
                    f"{len(sql_rows)} علاقة/سجل في الفترة المحددة."
                ),
                confidence_score=Decimal("0.90"),
                source_layer="sql",
                is_inference=False,
            )
        ]

    def _context_distribution(self, bodies: list[str]) -> list[BehavioralPattern]:
        if not bodies:
            return []

        buckets: Counter[str] = Counter()
        for body in bodies:
            buckets[classify_message_context(body).value] += 1

        dominant = buckets.most_common(1)[0]
        context = MessageContext(dominant[0])
        share = dominant[1] / max(len(bodies), 1)
        confidence = Decimal(str(min(0.5 + share * 0.45, 0.92))).quantize(Decimal("0.0001"))
        return [
            BehavioralPattern(
                pattern_type="message_context",
                title_ar=f"سياق رسائل: {context_label_ar(context)}",
                description_ar=(
                    f"{dominant[1]} من {len(bodies)} رسالة ضمن سياق "
                    f"«{context_label_ar(context)}» — نمط دلالي مستنتج من النص."
                ),
                confidence_score=confidence,
                source_layer="vector",
                context_type=context.value,
            )
        ]

    def _temporal_activity(self, evidence: list[EvidenceRecord]) -> list[BehavioralPattern]:
        hours: list[int] = []
        for row in evidence:
            raw = row.metadata.get("hour_utc") or row.metadata.get("sent_hour")
            if raw is not None:
                hours.append(int(raw))
                continue
            for token in row.excerpt.split():
                if token.endswith(":00:00") or "T" in token:
                    try:
                        dt = datetime.fromisoformat(token.replace("Z", "+00:00"))
                        hours.append(dt.hour)
                    except ValueError:
                        continue

        if len(hours) < 3:
            return []

        peak_hour = Counter(hours).most_common(1)[0][0]
        window = "مساءً" if 17 <= peak_hour <= 23 else "صباحاً" if 6 <= peak_hour <= 11 else "خلال النهار"
        return [
            BehavioralPattern(
                pattern_type="activity_window",
                title_ar="نافذة نشاط",
                description_ar=f"تمركز النشاط حوالي الساعة {peak_hour:02d}:00 ({window}) — استنتاج من أوقات السجلات.",
                confidence_score=Decimal("0.72"),
                source_layer="sql",
            )
        ]

    @staticmethod
    def _extract_sms_bodies(evidence: list[EvidenceRecord]) -> list[str]:
        bodies: list[str] = []
        for row in evidence:
            if row.source_type == EvidenceSourceType.QDRANT:
                excerpt = row.excerpt
                if excerpt:
                    bodies.append(excerpt)
        return bodies


def format_patterns_for_answer(patterns: list[BehavioralPattern]) -> str:
    """Render behavioral patterns as Arabic markdown for copilot answers."""
    if not patterns:
        return ""

    lines = ["### أنماط سلوكية مستنتجة (Analytical Inferences)", ""]
    for pattern in patterns:
        badge = "🔵 استنتاج" if pattern.is_inference else "✅ حقيقة مؤكدة"
        layer = pattern.source_layer.upper()
        lines.append(f"**{pattern.title_ar}** [{badge} | {layer}]")
        lines.append(f"- {pattern.description_ar}")
        lines.append(f"- ثقة: {pattern.confidence_score} | {BEHAVIORAL_DISCLAIMER}")
        lines.append("")
    return "\n".join(lines)
