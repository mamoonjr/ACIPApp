"""Cluster semantic search hits by shared message text."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from acip.modules.intelligence.application.dtos.intelligence_dtos import (
    SemanticSearchCluster,
    SemanticSearchHit,
)
from acip.modules.intelligence.domain.services.message_context import MessageContext, classify_message_context


def cluster_semantic_hits(hits: list[SemanticSearchHit]) -> list[SemanticSearchCluster]:
    """Group hits with identical message bodies; rank clusters by mean confidence."""
    if not hits:
        return []

    buckets: dict[str, list[SemanticSearchHit]] = defaultdict(list)
    for hit in hits:
        label = (hit.message_body or hit.snippet or "").strip()
        if not label:
            label = f"sms-{hit.sms_id}"
        buckets[label].append(hit)

    clusters: list[SemanticSearchCluster] = []
    for label, members in buckets.items():
        members_sorted = sorted(members, key=lambda h: float(h.confidence_score), reverse=True)
        avg = sum(float(m.confidence_score) for m in members_sorted) / len(members_sorted)
        final_confidence = Decimal(str(min(max(avg, 0.0), 1.0))).quantize(Decimal("0.0001"))
        context = classify_message_context(label)
        clusters.append(
            SemanticSearchCluster(
                cluster_label=label,
                final_confidence=final_confidence,
                hits=members_sorted,
                context_type=context.value,
            )
        )

    clusters.sort(key=lambda c: float(c.final_confidence), reverse=True)
    return clusters
