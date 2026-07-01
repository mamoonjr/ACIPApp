"""Charts and compact metric cards for the Smart Behavior Assistant."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from dashboard_metrics import DashboardMetrics
from message_context import classify_message_context
from styles import render_compact_metric, render_semantic_focus_bar


def render_compact_metric_row(metrics: DashboardMetrics) -> None:
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_compact_metric("إجمالي السجلات", str(metrics.total_records), "SQLite + Qdrant")
    with c2:
        render_compact_metric(
            "هيمنة الشبكة",
            f"{metrics.network_dominance_pct:.1f}%",
            metrics.dominant_phone or "—",
        )
    with c3:
        render_compact_metric(
            "أعلى قوة ارتباط",
            f"{metrics.highest_connection_strength:.2f}",
            metrics.dominant_display_name or "—",
        )
    with c4:
        render_compact_metric("حالة النشاط", metrics.activity_status_ar, "مشتقة من الطوابع الزمنية")


def render_communication_volume_chart(relationships_df: pd.DataFrame) -> None:
    st.markdown("### حجم التواصل مقابل قوة العلاقة")
    if relationships_df.empty:
        st.info("لا توجد بيانات علاقات لعرض المخطط.")
        return

    chart_df = relationships_df.copy()
    chart_df["الجهة"] = chart_df["phone_number"].astype(str)

    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots

        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(
            go.Bar(
                x=chart_df["الجهة"],
                y=chart_df["calls_count"],
                name="مكالمات",
                marker_color="#1d4ed8",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Bar(
                x=chart_df["الجهة"],
                y=chart_df["sms_count"],
                name="رسائل SMS",
                marker_color="#38bdf8",
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=chart_df["الجهة"],
                y=chart_df["relationship_strength"],
                name="قوة العلاقة",
                mode="lines+markers",
                line=dict(color="#f59e0b", width=3),
                marker=dict(size=8),
            ),
            secondary_y=True,
        )
        fig.update_layout(
            barmode="stack",
            height=380,
            margin=dict(l=20, r=20, t=40, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Segoe UI, Tahoma, Arial"),
        )
        fig.update_yaxes(title_text="عدد التفاعلات", secondary_y=False)
        fig.update_yaxes(title_text="قوة العلاقة", secondary_y=True, range=[0, 1.05])
        st.plotly_chart(fig, use_container_width=True)
    except ImportError:
        volume_df = chart_df.set_index("الجهة")[["calls_count", "sms_count", "relationship_strength"]]
        volume_df.columns = ["مكالمات", "رسائل", "قوة العلاقة"]
        st.bar_chart(volume_df, height=360)


def render_semantic_focus_distribution(message_texts: list[str]) -> None:
    st.markdown("### التركيز الدلالي للسياق")
    if not message_texts:
        counts = {"business": 0.0, "finance": 100.0, "casual": 0.0}
    else:
        tallies = {"business": 0, "finance": 0, "casual": 0}
        for text in message_texts:
            tallies[classify_message_context(text)] += 1
        total = float(sum(tallies.values()))
        counts = {key: round(value / total * 100.0, 1) for key, value in tallies.items()}

    admin_finance = counts.get("business", 0.0) + counts.get("finance", 0.0)
    render_semantic_focus_bar(
        focus_pct=admin_finance,
        business_pct=counts.get("business", 0.0),
        finance_pct=counts.get("finance", 0.0),
        casual_pct=counts.get("casual", 0.0),
    )
