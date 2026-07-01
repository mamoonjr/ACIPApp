"""Tests for Arabic deduplicated dataframe."""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "streamlit_assistant"
sys.path.insert(0, str(APP_DIR))

from dedup_table import groups_to_arabic_dataframe  # noqa: E402


def test_groups_to_arabic_dataframe_columns_and_dedup() -> None:
    groups = [
        {
            "point_ids": ["sms-95", "122", "110"],
            "canonical_text": "تأكيد إقفال الربع الثاني",
            "occurrence_count": 3,
            "vector_scores": [0.91, 0.88, 0.86],
        }
    ]
    df = groups_to_arabic_dataframe(groups)
    assert list(df.columns) == [
        "المعلم الرقمي / المعرفات المدمجة",
        "نص الرسالة الموحد",
        "تكرار السلوك",
        "قوة المطابقة الدلالية",
    ]
    assert df.iloc[0]["تكرار السلوك"] == 3
    assert df.iloc[0]["قوة المطابقة الدلالية"] == 0.91
    assert df.iloc[0]["المعلم الرقمي / المعرفات المدمجة"] == [95, 122, 110]
