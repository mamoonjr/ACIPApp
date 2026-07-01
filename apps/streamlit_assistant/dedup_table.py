"""Arabic-labeled deduplicated Qdrant results table."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

_ID_NUMERIC = re.compile(r"(\d+)")


def _collate_ids(point_ids: list[str]) -> list[int | str]:
    collated: list[int | str] = []
    seen: set[str] = set()
    for raw in point_ids:
        token = str(raw).strip()
        if not token or token in seen:
            continue
        seen.add(token)
        match = _ID_NUMERIC.search(token)
        collated.append(int(match.group(1)) if match else token)
    return collated


def groups_to_arabic_dataframe(groups: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert deduplicated Qdrant groups into a single Arabic-labeled dataframe row per unique text."""
    rows: list[dict[str, Any]] = []
    for group in groups:
        vector_scores = group.get("vector_scores") or []
        best_vector = max(vector_scores) if vector_scores else float(group.get("combined_score", 0.0))
        rows.append(
            {
                "المعلم الرقمي / المعرفات المدمجة": _collate_ids(group.get("point_ids", [])),
                "نص الرسالة الموحد": group.get("canonical_text", ""),
                "تكرار السلوك": int(group.get("occurrence_count", 1)),
                "قوة المطابقة الدلالية": round(float(best_vector), 4),
            }
        )

    if not rows:
        return pd.DataFrame(
            columns=[
                "المعلم الرقمي / المعرفات المدمجة",
                "نص الرسالة الموحد",
                "تكرار السلوك",
                "قوة المطابقة الدلالية",
            ]
        )

    df = pd.DataFrame(rows)
    return df.sort_values("قوة المطابقة الدلالية", ascending=False).reset_index(drop=True)
