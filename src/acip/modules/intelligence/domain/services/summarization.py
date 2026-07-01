"""Extractive bilingual summarization for SMS and conversations."""

from __future__ import annotations

from decimal import Decimal

from acip.modules.intelligence.domain.services.inference_metadata import InferenceResult
from acip.modules.intelligence.domain.services.nlp_heuristics import extract_keywords


def summarize_sms(text: str, language: str) -> InferenceResult:
    """Generate a short extractive summary in the source language."""
    if not text or not text.strip():
        return InferenceResult(
            value="",
            confidence_score=Decimal("0.0"),
            explanation="Cannot summarize empty message",
        )

    keywords = extract_keywords(text, language, limit=5)
    key_phrase = ", ".join(kw for kw, _, _ in keywords) if keywords else text[:80].strip()
    sentences = [s.strip() for s in text.replace("\n", " ").split(".") if s.strip()]
    lead = sentences[0][:120] if sentences else text[:120]

    if language == "ar":
        summary = f"الملخص: {lead}. الكلمات الرئيسية: {key_phrase}"
        explanation = "ملخص استخراجي بالعربية من النص الأصلي — ليس حقيقة مؤكدة"
    else:
        summary = f"Summary: {lead}. Key terms: {key_phrase}"
        explanation = "Extractive English summary from source text — not a confirmed fact"

    confidence = Decimal("0.72") if keywords else Decimal("0.60")
    return InferenceResult(
        value=summary,
        confidence_score=confidence,
        explanation=explanation,
        supporting_evidence=text[:300],
    )


def summarize_conversation(messages: list[tuple[str, str]], language: str) -> InferenceResult:
    """Summarize a multi-message conversation thread."""
    if not messages:
        return InferenceResult(
            value="",
            confidence_score=Decimal("0.0"),
            explanation="No messages in conversation",
        )

    combined = " ".join(body for body, _ in messages if body)
    participant_count = len({direction for _, direction in messages})
    msg_count = len(messages)

    keywords = extract_keywords(combined, language, limit=6)
    key_phrase = ", ".join(kw for kw, _, _ in keywords) if keywords else ""

    if language == "ar":
        summary = (
            f"محادثة من {msg_count} رسالة بين {participant_count} طرف/أطراف. "
            f"الموضوعات: {key_phrase or 'غير محدد'}."
        )
        explanation = "ملخص تحليلي للمحادثة — استنتاج وليس حقيقة مؤكدة"
    else:
        summary = (
            f"Conversation of {msg_count} messages across {participant_count} participant(s). "
            f"Themes: {key_phrase or 'undetermined'}."
        )
        explanation = "Analytical conversation summary — inference, not confirmed fact"

    confidence = Decimal("0.68") if msg_count >= 3 else Decimal("0.55")
    return InferenceResult(
        value=summary,
        confidence_score=confidence,
        explanation=explanation,
        supporting_evidence=combined[:500],
    )


def translate_summary(summary: InferenceResult, target_language: str) -> InferenceResult:
    """Produce Arabic or English summary variant (template-based for offline mode)."""
    if target_language == "ar":
        if any("\u0600" <= c <= "\u06FF" for c in summary.value):
            return summary
        return InferenceResult(
            value=f"[ترجمة تحليلية] {summary.value}",
            confidence_score=(summary.confidence_score * Decimal("0.85")).quantize(Decimal("0.0001")),
            explanation="ترجمة تحليلية للملخص — قد لا تعكس المعنى بدقة",
            supporting_evidence=summary.supporting_evidence,
        )

    if target_language == "en":
        if summary.value and not any("\u0600" <= c <= "\u06FF" for c in summary.value):
            return summary
        return InferenceResult(
            value=f"[Analytical translation] {summary.value}",
            confidence_score=(summary.confidence_score * Decimal("0.85")).quantize(Decimal("0.0001")),
            explanation="Analytical summary translation — may not fully reflect meaning",
            supporting_evidence=summary.supporting_evidence,
        )

    return summary
