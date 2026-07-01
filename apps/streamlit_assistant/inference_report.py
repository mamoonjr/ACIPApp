"""Dynamic intelligence inference report for the Streamlit dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from message_context import classify_message_context
from styles import render_badge, render_methodology_guardrail


def _parse_dates(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", utc=True)


def _compute_network_dominance(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {"phone": None, "share_pct": 0.0, "role_hint": ""}
    total = float(df["total_interactions"].sum())
    if total <= 0:
        return {"phone": None, "share_pct": 0.0, "role_hint": ""}
    top = df.iloc[0]
    share = float(top["total_interactions"]) / total * 100.0
    return {
        "phone": str(top["phone_number"]),
        "display_name": str(top.get("display_name", top["phone_number"])),
        "share_pct": round(share, 1),
        "strength": float(top["relationship_strength"]),
        "role_hint": str(top.get("role_hint") or "Central Operations Node"),
    }


def _compute_temporal_cluster(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty or "last_contact_at" not in df.columns:
        return {"active": False, "window_start": None, "window_end": None, "density": 0}

    dates = _parse_dates(df["last_contact_at"]).dropna()
    if dates.empty:
        return {"active": False, "window_start": None, "window_end": None, "density": 0}

    window_start = pd.Timestamp("2026-06-22", tz="UTC")
    window_end = pd.Timestamp("2026-06-30 23:59:59", tz="UTC")
    in_window = dates[(dates >= window_start) & (dates <= window_end)]
    density = len(in_window) / max(len(dates), 1)
    return {
        "active": density >= 0.6,
        "window_start": "2026-06-22",
        "window_end": "2026-06-30",
        "density": round(density * 100, 1),
        "contacts_in_window": int(len(in_window)),
    }


def _compute_semantic_pipeline_signal(
    message_texts: list[str],
    *,
    dedup_frequency_total: int = 0,
) -> dict[str, Any]:
    if not message_texts:
        return {
            "variant_count": 0,
            "structured_follow_up": False,
            "replication_ratio": 0.0,
            "summary_ar": "لا توجد رسائل كافية لاستنتاج خط متابعة.",
        }

    normalized_map: dict[str, list[str]] = {}
    for text in message_texts:
        key = " ".join(text.split())
        normalized_map.setdefault(key, []).append(text)

    unique_variants = len(normalized_map)
    finance_or_admin = sum(
        1 for text in message_texts if classify_message_context(text) in {"finance", "business"}
    )
    finance_ratio = finance_or_admin / max(len(message_texts), 1)
    replication_ratio = dedup_frequency_total / max(len(message_texts), 1)
    structured = (unique_variants >= 2 and finance_ratio >= 0.7) or replication_ratio >= 1.5

    return {
        "variant_count": unique_variants,
        "structured_follow_up": structured,
        "finance_admin_ratio": round(finance_ratio * 100, 1),
        "replication_ratio": round(replication_ratio, 2),
        "summary_ar": (
            "تكرار نصي عالٍ عبر معرفات متعددة يشير إلى خط متابعة مبرمج أو نظام تتبع آلي "
            "(Automated Tracking Pipeline) وليس محادثات شخصية عشوائية."
            if structured
            else "الأنماط الدلالية لا تزال متفرقة ولا تشير بوضوح إلى خط متابعة مبرمج."
        ),
    }


def render_inference_report(
    df_sql: pd.DataFrame,
    *,
    message_texts: list[str] | None = None,
    dedup_frequency_total: int = 0,
) -> None:
    """Render structured inference cards with mandatory methodological guardrail."""
    st.markdown("## تقرير الاستنتاج الذكي")
    render_methodology_guardrail()

    if df_sql.empty:
        st.warning("لا توجد بيانات علاقات في SQLite لعرض تقرير الاستنتاج.")
        return

    texts = message_texts or []
    dominance = _compute_network_dominance(df_sql)
    temporal = _compute_temporal_cluster(df_sql)
    semantic_signal = _compute_semantic_pipeline_signal(
        texts,
        dedup_frequency_total=dedup_frequency_total,
    )

    inference_cards: list[tuple[str, str, str]] = []

    if temporal["active"]:
        inference_cards.append(
            (
                "استنتاج زمني — Q2 Close",
                "استنتاج تحليلي",
                (
                    f"تجمّع اتصالات بين {temporal['window_start']} و{temporal['window_end']} "
                    f"({temporal['contacts_in_window']} جهة، كثافة {temporal['density']}%) "
                    "يرتبط هيكلياً بعمليات إقفال ربع سنوي عاجلة (Q2 Closing Operations)."
                ),
            )
        )
    else:
        inference_cards.append(
            (
                "استنتاج زمني",
                "استنتاج تحليلي",
                "لا يوجد تجمّع زمني حاسم ضمن نافذة إقفال الربع الثاني في البيانات الحالية.",
            )
        )

    if dominance["phone"]:
        inference_cards.append(
            (
                "هيمنة الشبكة",
                "استنتاج تحليلي",
                (
                    f"الرقم {dominance['phone']} يشكّل {dominance['share_pct']}% من حجم التواصل "
                    f"بقوة {dominance.get('strength', 0):.2f} — "
                    f"يُصنَّف كـ <b>عقدة عمليات مركزية (Central Operations Node)</b> "
                    f"({dominance.get('role_hint', 'Central Operations Node')})."
                ),
            )
        )

    inference_cards.append(
        (
            "استنتاج دلالي مستهدف",
            "استنتاج تحليلي" if semantic_signal["structured_follow_up"] else "ملاحظة تحليلية",
            semantic_signal["summary_ar"],
        )
    )

    for title, badge_label, body in inference_cards:
        st.markdown(
            f"""
<div dir="rtl" class="report-card inference-card">
  <div class="report-card-header">
    <strong>{title}</strong>
    {render_badge(badge_label, "business" if badge_label == "استنتاج تحليلي" else "casual")}
  </div>
  <p>{body}</p>
</div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("جدول العلاقات الخام (SQL)"):
        st.dataframe(df_sql, use_container_width=True, hide_index=True)
