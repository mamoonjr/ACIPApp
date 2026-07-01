"""Streamlit UI for organizational community discovery and filtering."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from communities import Community, CommunitySnapshot
from styles import render_badge


def _context_badge_kind(context_type: str) -> str:
    return context_type if context_type in {"business", "finance", "casual"} else "casual"


def render_community_card(community: Community, selected: bool) -> str:
    badge = render_badge(
        {"business": "أعمال", "finance": "مالي", "casual": "عام"}.get(
            community.context_type, "عام"
        ),
        _context_badge_kind(community.context_type),
    )
    selected_cls = "community-card--active" if selected else ""
    return f"""
<div dir="rtl" class="community-card {selected_cls}">
  <div class="report-card-header">
    <strong>{community.name_ar}</strong>
    {badge}
  </div>
  <p><b>سبب الاكتشاف:</b> {community.detection_reason_ar}</p>
  <p><b>أساس العلاقة:</b> {community.relationship_basis_ar}</p>
  <small>
    عقدة محورية: {community.hub_display_name} ({community.hub_phone}) |
    {community.member_count} عضو | تماسك {community.cohesion_score:.0%}
  </small>
</div>
    """


def render_communities_header(snapshot: CommunitySnapshot) -> None:
    c1, c2 = st.columns([2, 1])
    with c1:
        st.subheader(f"المجتمعات ({snapshot.community_count} مكتشفة)")
        st.caption("مجتمعات تنظيمية للفلترة — السبب وأساس العلاقة موضّحان لكل مجتمع")
    with c2:
        st.markdown(
            f"""
<div dir="rtl" class="community-stat-pill">
  <span class="community-stat-value">{snapshot.total_members}</span>
  <span class="community-stat-label">عضو</span>
</div>
            """,
            unsafe_allow_html=True,
        )


def render_community_filter(snapshot: CommunitySnapshot) -> list[str]:
    """Sidebar / panel multiselect. Returns selected community IDs (empty = all)."""
    options = {c.community_id: c.name_ar for c in snapshot.communities}
    selected = st.multiselect(
        "فلترة حسب المجتمع التنظيمي",
        options=list(options.keys()),
        format_func=lambda cid: options[cid],
        placeholder="كل المجتمعات (41 عضو)",
        key="community_filter_ids",
    )
    return selected


def render_communities_panel(snapshot: CommunitySnapshot, selected_ids: list[str]) -> None:
    render_communities_header(snapshot)
    lookup = snapshot.community_lookup()

    for community in snapshot.communities:
        is_selected = (not selected_ids) or (community.community_id in selected_ids)
        st.markdown(
            render_community_card(community, selected=is_selected),
            unsafe_allow_html=True,
        )

    if snapshot.links:
        st.markdown("#### روابط بين المجتمعات")
        for link in snapshot.links:
            source = lookup.get(link.source_community_id)
            target = lookup.get(link.target_community_id)
            st.markdown(
                f"""
<div dir="rtl" class="community-link-row">
  <strong>{source.name_ar if source else link.source_community_id}</strong>
  <span>↔</span>
  <strong>{target.name_ar if target else link.target_community_id}</strong>
  <p style="margin:0.35rem 0 0;">
    <b>{link.link_type_ar}:</b> {link.description_ar}
    {f" | جسر: {link.bridge_phone}" if link.bridge_phone else ""}
  </p>
</div>
                """,
                unsafe_allow_html=True,
            )

    active_ids = selected_ids or [c.community_id for c in snapshot.communities]
    members_df = snapshot.members_df(active_ids)
    with st.expander(f"أعضاء المجتمع المفلتر ({len(members_df)} عضو)"):
        st.dataframe(
            members_df.rename(
                columns={
                    "community_id": "المجتمع",
                    "phone_number": "الرقم",
                    "display_name": "الاسم",
                    "role_in_community": "الدور",
                    "link_strength": "قوة الربط",
                    "link_to_hub": "مرتبط بالعقدة",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )


def apply_community_filter_to_relationships(
    relationships_df: pd.DataFrame,
    snapshot: CommunitySnapshot,
    selected_ids: list[str],
) -> pd.DataFrame:
    phones = snapshot.phones_for(selected_ids or None)
    if not selected_ids:
        return relationships_df
    return relationships_df[relationships_df["phone_number"].astype(str).isin(phones)].copy()


def apply_community_filter_to_messages(
    messages_df: pd.DataFrame,
    snapshot: CommunitySnapshot,
    selected_ids: list[str],
) -> pd.DataFrame:
    if not selected_ids:
        return messages_df
    phones = snapshot.phones_for(selected_ids)
    mask = messages_df["sender_phone"].astype(str).isin(phones) | messages_df[
        "recipient_phone"
    ].astype(str).isin(phones)
    return messages_df.loc[mask].copy()
