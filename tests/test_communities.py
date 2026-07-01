"""Tests for organizational community snapshot."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "streamlit_assistant"
sys.path.insert(0, str(APP_DIR))

from sqlite_data import DATA_DIR, init_database, load_community_snapshot  # noqa: E402


@pytest.fixture()
def fresh_db(tmp_path: Path):
    db_path = tmp_path / "test_intelligence.db"
    init_database(db_path, force_seed=True)
    return db_path


def test_community_snapshot_has_four_communities_and_41_members(fresh_db: Path) -> None:
    snapshot = load_community_snapshot(fresh_db)
    assert snapshot.community_count == 4
    assert snapshot.total_members == 41


def test_each_community_has_reason_and_relationship_basis(fresh_db: Path) -> None:
    snapshot = load_community_snapshot(fresh_db)
    for community in snapshot.communities:
        assert community.detection_reason_ar.strip()
        assert community.relationship_basis_ar.strip()
        assert community.member_count >= 1
