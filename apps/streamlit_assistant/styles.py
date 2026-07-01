"""RTL HTML/CSS helpers for Streamlit cards and badges."""

from __future__ import annotations

from config import CONTEXT_STYLES


METHODOLOGICAL_DISCLAIMER_AR = (
    "⚠️ تنبيه منهجي: الأنماط السلوكية المستنتجة هي تحليلات استدلالية مشتقة برمجياً "
    "من كثافة الاتصال وتوقيته وسياق النص (Vector Search) — وليست حقائق قطعية أو أدلة "
    "جنائية مثبتة حول الهوية القانونية أو النوايا الشخصية للأفراد."
)


def inject_global_styles() -> str:
    return """
<style>
  .stApp, [data-testid="stSidebar"], .main .block-container {
    direction: rtl;
    text-align: right;
  }
  .report-card {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
    color: #f8fafc;
    border-radius: 14px;
    padding: 1rem 1.25rem;
    margin-bottom: 0.85rem;
    border: 1px solid #334155;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.25);
  }
  .report-card h3, .report-card strong { color: #e2e8f0; margin: 0; }
  .report-card p { margin: 0.45rem 0 0; color: #cbd5e1; line-height: 1.6; }
  .report-card small { color: #94a3b8; }
  .report-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.35rem;
  }
  .kpi-value { font-size: 1.75rem; font-weight: 700; color: #38bdf8; }
  .context-badge {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
  }
  .badge-business { background: #065f46; color: #d1fae5; border: 1px solid #10b981; }
  .badge-finance { background: #7f1d1d; color: #fee2e2; border: 1px solid #ef4444; }
  .badge-casual { background: #78350f; color: #fef3c7; border: 1px solid #f59e0b; }
  .group-row {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-right: 4px solid #1e3a5f;
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.75rem;
  }
  .semantic-focus-bar { margin-top: 0.35rem; color: #0f172a; }
  .inference-card { background: linear-gradient(135deg, #172554 0%, #1e293b 100%); }
  .community-card {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-right: 5px solid #1e3a8a;
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin-bottom: 0.75rem;
    color: #0f172a;
  }
  .community-card--active {
    border-color: #2563eb;
    box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15);
    background: #f8fbff;
  }
  .community-card p { color: #334155; margin: 0.25rem 0; }
  .community-stat-pill {
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
    color: #f8fafc;
    border-radius: 12px;
    padding: 0.75rem 1rem;
    text-align: center;
  }
  .community-stat-value {
    display: block;
    font-size: 2rem;
    font-weight: 800;
    color: #38bdf8;
    line-height: 1.1;
  }
  .community-stat-label { font-size: 0.95rem; opacity: 0.9; }
  .community-link-row {
    background: #f1f5f9;
    border-radius: 10px;
    padding: 0.75rem 1rem;
    margin-bottom: 0.5rem;
    border-right: 4px solid #64748b;
  }
  .compact-metric {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-top: 4px solid #1e3a8a;
    border-radius: 12px;
    padding: 0.75rem 0.9rem;
    min-height: 96px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.06);
  }
  .compact-metric-title {
    font-size: 0.82rem;
    color: #64748b;
    font-weight: 600;
    margin-bottom: 0.25rem;
  }
  .compact-metric-value {
    font-size: 1.55rem;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.2;
  }
  .compact-metric-sub {
    font-size: 0.78rem;
    color: #94a3b8;
    margin-top: 0.2rem;
  }
  .semantic-focus-wrap {
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 12px;
    padding: 0.85rem 1rem;
    margin: 0.5rem 0 1rem;
  }
  .semantic-focus-track {
    background: #e2e8f0;
    border-radius: 999px;
    height: 18px;
    overflow: hidden;
    margin: 0.5rem 0;
  }
  .semantic-focus-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #1e3a8a 0%, #2563eb 55%, #38bdf8 100%);
  }
  .semantic-focus-label {
    font-weight: 700;
    color: #0f172a;
    font-size: 0.95rem;
  }
  .semantic-focus-legend {
    color: #475569;
    font-size: 0.82rem;
  }
  .methodology-guardrail {
    background: #fff7ed;
    border: 2px solid #f59e0b;
    border-right: 6px solid #d97706;
    border-radius: 12px;
    padding: 0.9rem 1rem;
    margin: 0 0 1rem;
    color: #7c2d12;
    font-weight: 600;
    line-height: 1.7;
  }
</style>
    """


def render_badge(label: str, kind: str = "casual") -> str:
    style = CONTEXT_STYLES.get(kind, CONTEXT_STYLES["casual"])
    return f'<span class="context-badge {style.badge_class}">{label}</span>'


def render_compact_metric(title: str, value: str, subtitle: str = "") -> None:
    import streamlit as st

    st.markdown(
        f"""
<div dir="rtl" class="compact-metric">
  <div class="compact-metric-title">{title}</div>
  <div class="compact-metric-value">{value}</div>
  <div class="compact-metric-sub">{subtitle}</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_methodology_guardrail() -> None:
    import streamlit as st

    st.markdown(
        f'<div dir="rtl" class="methodology-guardrail">{METHODOLOGICAL_DISCLAIMER_AR}</div>',
        unsafe_allow_html=True,
    )


def render_semantic_focus_bar(
    *,
    focus_pct: float,
    business_pct: float,
    finance_pct: float,
    casual_pct: float,
) -> None:
    import streamlit as st

    width = min(max(focus_pct, 0.0), 100.0)
    st.markdown(
        f"""
<div dir="rtl" class="semantic-focus-wrap">
  <div class="semantic-focus-label">{width:.0f}% تركيز إداري/مالي</div>
  <div class="semantic-focus-track">
    <div class="semantic-focus-fill" style="width:{width:.1f}%;"></div>
  </div>
  <div class="semantic-focus-legend">
    أعمال: {business_pct:.1f}% | مالي: {finance_pct:.1f}% | عام: {casual_pct:.1f}%
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_report_card(title: str, value: str, subtitle: str = "") -> None:
    import streamlit as st

    st.markdown(
        f"""
<div dir="rtl" class="report-card">
  <h3>{title}</h3>
  <div class="kpi-value">{value}</div>
  <small>{subtitle}</small>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_group_card(group: dict, badge_kind: str) -> str:
    style = CONTEXT_STYLES.get(badge_kind, CONTEXT_STYLES["casual"])
    phones = ", ".join(group.get("phone_numbers", [])[:6])
    ids = ", ".join(group.get("point_ids", [])[:6])
    times = ", ".join(group.get("timestamps", [])[:4])
    return f"""
<div dir="rtl" class="group-row">
  <div class="report-card-header">
    <strong>{group.get("canonical_text", "")}</strong>
    <span class="context-badge {style.badge_class}">{style.label_ar}</span>
  </div>
  <small>تكرارات مجمّعة: {group.get("occurrence_count", 0)} | ثقة: {group.get("combined_score", 0):.4f}</small>
  <p style="margin:0.35rem 0 0;"><b>معرّفات:</b> {ids}</p>
  <p style="margin:0.2rem 0;"><b>أرقام:</b> {phones}</p>
  <p style="margin:0.2rem 0;"><b>طوابع زمنية:</b> {times}</p>
</div>
    """
