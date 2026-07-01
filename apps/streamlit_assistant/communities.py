"""Organizational community models and filtering."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import pandas as pd

ContextType = Literal["business", "finance", "casual"]


@dataclass(frozen=True, slots=True)
class Community:
    community_id: str
    name_ar: str
    detection_reason_ar: str
    relationship_basis_ar: str
    context_type: ContextType
    member_count: int
    cohesion_score: float
    hub_phone: str
    hub_display_name: str


@dataclass(slots=True)
class CommunityMember:
    community_id: str
    phone_number: str
    display_name: str
    role_in_community: str
    link_strength: float
    link_to_hub: str


@dataclass(slots=True)
class CommunityLink:
    source_community_id: str
    target_community_id: str
    link_type_ar: str
    description_ar: str
    bridge_phone: str | None = None


@dataclass(slots=True)
class CommunitySnapshot:
    communities: list[Community] = field(default_factory=list)
    members: list[CommunityMember] = field(default_factory=list)
    links: list[CommunityLink] = field(default_factory=list)

    @property
    def total_members(self) -> int:
        return len(self.members)

    @property
    def community_count(self) -> int:
        return len(self.communities)

    def phones_for(self, community_ids: list[str] | None) -> set[str]:
        if not community_ids:
            return {m.phone_number for m in self.members}
        allowed = set(community_ids)
        return {m.phone_number for m in self.members if m.community_id in allowed}

    def members_df(self, community_ids: list[str] | None = None) -> pd.DataFrame:
        rows = [
            {
                "community_id": m.community_id,
                "phone_number": m.phone_number,
                "display_name": m.display_name,
                "role_in_community": m.role_in_community,
                "link_strength": m.link_strength,
                "link_to_hub": m.link_to_hub,
            }
            for m in self.members
            if community_ids is None or m.community_id in community_ids
        ]
        return pd.DataFrame(rows)

    def community_lookup(self) -> dict[str, Community]:
        return {c.community_id: c for c in self.communities}


def filter_dataframe_by_phones(df: pd.DataFrame, phones: set[str], phone_columns: list[str]) -> pd.DataFrame:
    if df.empty or not phones:
        return df.iloc[0:0]
    mask = pd.Series(False, index=df.index)
    for column in phone_columns:
        if column in df.columns:
            mask |= df[column].astype(str).isin(phones)
    return df.loc[mask].copy()


def build_snapshot_from_rows(
    community_rows: list[dict[str, Any]],
    member_rows: list[dict[str, Any]],
    link_rows: list[dict[str, Any]],
) -> CommunitySnapshot:
    communities = [
        Community(
            community_id=str(row["community_id"]),
            name_ar=str(row["name_ar"]),
            detection_reason_ar=str(row["detection_reason_ar"]),
            relationship_basis_ar=str(row["relationship_basis_ar"]),
            context_type=row["context_type"],  # type: ignore[arg-type]
            member_count=int(row["member_count"]),
            cohesion_score=float(row["cohesion_score"]),
            hub_phone=str(row["hub_phone"]),
            hub_display_name=str(row["hub_display_name"]),
        )
        for row in community_rows
    ]
    members = [
        CommunityMember(
            community_id=str(row["community_id"]),
            phone_number=str(row["phone_number"]),
            display_name=str(row["display_name"]),
            role_in_community=str(row["role_in_community"]),
            link_strength=float(row["link_strength"]),
            link_to_hub=str(row["link_to_hub"]),
        )
        for row in member_rows
    ]
    links = [
        CommunityLink(
            source_community_id=str(row["source_community_id"]),
            target_community_id=str(row["target_community_id"]),
            link_type_ar=str(row["link_type_ar"]),
            description_ar=str(row["description_ar"]),
            bridge_phone=str(row["bridge_phone"]) if row.get("bridge_phone") else None,
        )
        for row in link_rows
    ]
    return CommunitySnapshot(communities=communities, members=members, links=links)
