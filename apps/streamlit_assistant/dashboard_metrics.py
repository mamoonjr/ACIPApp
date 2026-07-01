"""Top-level dashboard metrics derived from SQL and Qdrant layers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass(frozen=True, slots=True)
class DashboardMetrics:
    total_records: int
    network_dominance_pct: float
    highest_connection_strength: float
    activity_status_ar: str
    dominant_phone: str | None
    dominant_display_name: str | None


def _activity_status(density_pct: float) -> str:
    if density_pct >= 60.0:
        return "نشاط عالٍ — إقفال ربع سنوي"
    if density_pct >= 35.0:
        return "نشاط متوسط"
    return "نشاط منخفض"


def compute_dashboard_metrics(
    relationships_df: pd.DataFrame,
    *,
    qdrant_point_count: int = 0,
    message_count: int = 0,
) -> DashboardMetrics:
    total_records = int(qdrant_point_count or message_count or len(relationships_df))

    if relationships_df.empty:
        return DashboardMetrics(
            total_records=total_records,
            network_dominance_pct=0.0,
            highest_connection_strength=0.0,
            activity_status_ar="لا توجد بيانات",
            dominant_phone=None,
            dominant_display_name=None,
        )

    total_interactions = float(relationships_df["total_interactions"].sum())
    top = relationships_df.iloc[0]
    dominance = (
        float(top["total_interactions"]) / total_interactions * 100.0
        if total_interactions > 0
        else 0.0
    )
    max_strength = float(relationships_df["relationship_strength"].max())

    if "last_contact_at" in relationships_df.columns:
        dates = pd.to_datetime(relationships_df["last_contact_at"], errors="coerce", utc=True)
        window_start = pd.Timestamp("2026-06-22", tz="UTC")
        window_end = pd.Timestamp("2026-06-30 23:59:59", tz="UTC")
        in_window = dates[(dates >= window_start) & (dates <= window_end)]
        density = len(in_window.dropna()) / max(len(dates.dropna()), 1) * 100.0
    else:
        density = 0.0

    return DashboardMetrics(
        total_records=total_records,
        network_dominance_pct=round(dominance, 1),
        highest_connection_strength=round(max_strength, 2),
        activity_status_ar=_activity_status(density),
        dominant_phone=str(top["phone_number"]),
        dominant_display_name=str(top.get("display_name", top["phone_number"])),
    )
