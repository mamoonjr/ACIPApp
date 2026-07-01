"""Classify SMS text into business / finance / casual context buckets."""

from __future__ import annotations

import re
from enum import StrEnum


class MessageContext(StrEnum):
    BUSINESS = "business"
    FINANCE = "finance"
    CASUAL = "casual"


_BUSINESS_KEYWORDS = re.compile(
    r"اجتماع|مشروع|عقد|ورشة|عرض|تقرير|موعد|مكتب|شركة|فريق|عمل|اجتماعات",
    re.IGNORECASE,
)
_FINANCE_KEYWORDS = re.compile(
    r"حوالة|تحويل|دفعة|ميزانية|دينار|حساب|بنك|راتب|فاتورة|مبلغ|دفع|سداد|مالي",
    re.IGNORECASE,
)


def classify_message_context(text: str | None) -> MessageContext:
    """Return dominant contextual bucket for an Arabic/English SMS body."""
    if not text or not text.strip():
        return MessageContext.CASUAL

    body = text.strip()
    finance_hits = len(_FINANCE_KEYWORDS.findall(body))
    business_hits = len(_BUSINESS_KEYWORDS.findall(body))

    if finance_hits > 0 and finance_hits >= business_hits:
        return MessageContext.FINANCE
    if business_hits > 0:
        return MessageContext.BUSINESS
    return MessageContext.CASUAL


def context_label_ar(context: MessageContext) -> str:
    labels = {
        MessageContext.BUSINESS: "مهني / أعمال",
        MessageContext.FINANCE: "مالي / معاملات",
        MessageContext.CASUAL: "عام / غير مصنّف",
    }
    return labels[context]
