"""Unit tests for deduplication grouping."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "streamlit_assistant"
sys.path.insert(0, str(APP_DIR))

from qdrant_data import VectorHit, group_hits_by_text, normalize_text  # noqa: E402


def test_normalize_text_collapses_whitespace() -> None:
    assert normalize_text("  مرحبا   بالعالم  ") == "مرحبا بالعالم"


def test_group_hits_by_text_merges_duplicates() -> None:
    hits = [
        VectorHit("1", "تأكيد إقفال الربع", "+962791111111", "+962799876543", "2026-06-30T08:00:00", 0.9),
        VectorHit("2", "تأكيد إقفال الربع", "+962799876543", "+962791111111", "2026-06-30T08:05:00", 0.85),
        VectorHit("3", "حوالة ميزانية", "+962772345678", "+962791111111", "2026-06-28T15:30:00", 0.7),
    ]
    groups = group_hits_by_text(hits)
    assert len(groups) == 2
    assert groups[0].occurrence_count == 2
    assert len(groups[0].point_ids) == 2
    assert len(groups[0].phone_numbers) >= 2
