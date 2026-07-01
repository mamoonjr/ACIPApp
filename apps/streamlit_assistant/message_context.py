"""Rule-based Arabic message context classification."""

from __future__ import annotations

import re
from typing import Literal

ContextType = Literal["business", "finance", "casual"]

BUSINESS_KEYWORDS = re.compile(
    r"اجتماع|مشروع|عقد|ورشة|عرض|تقرير|موعد|مكتب|شركة|فريق|عمل|إداري|إدارية|متابعة|تنسيق",
    re.IGNORECASE,
)
FINANCE_KEYWORDS = re.compile(
    r"حوالة|تحويل|دفعة|ميزانية|دينار|حساب|بنك|راتب|فاتورة|مبلغ|دفع|سداد|مالي|إقفال|ربع",
    re.IGNORECASE,
)


def classify_message_context(text: str | None) -> ContextType:
    if not text or not text.strip():
        return "casual"
    finance_hits = len(FINANCE_KEYWORDS.findall(text))
    business_hits = len(BUSINESS_KEYWORDS.findall(text))
    if finance_hits > 0 and finance_hits >= business_hits:
        return "finance"
    if business_hits > 0:
        return "business"
    return "casual"


def dominant_context(texts: list[str]) -> ContextType:
    if not texts:
        return "casual"
    counts = {"business": 0, "finance": 0, "casual": 0}
    for text in texts:
        counts[classify_message_context(text)] += 1
    return max(counts, key=counts.get)  # type: ignore[arg-type]
