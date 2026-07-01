"""Relationship and materialized statistics ORM models."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base


class RelationshipModel(Base):
    """Canonical undirected phone pair relationship (PhoneAId < PhoneBId)."""

    __tablename__ = "Relationships"

    relationship_id: Mapped[int] = mapped_column("RelationshipId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        "TenantId", Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    phone_a_id: Mapped[int] = mapped_column(
        "PhoneAId", BigInteger, ForeignKey("Phones.PhoneId"), nullable=False, index=True
    )
    phone_b_id: Mapped[int] = mapped_column(
        "PhoneBId", BigInteger, ForeignKey("Phones.PhoneId"), nullable=False, index=True
    )
    total_calls: Mapped[int] = mapped_column("TotalCalls", Integer, nullable=False, default=0)
    incoming_calls_to_a: Mapped[int] = mapped_column("IncomingCallsToA", Integer, nullable=False, default=0)
    outgoing_calls_from_a: Mapped[int] = mapped_column("OutgoingCallsFromA", Integer, nullable=False, default=0)
    total_sms: Mapped[int] = mapped_column("TotalSms", Integer, nullable=False, default=0)
    total_call_duration_seconds: Mapped[int] = mapped_column(
        "TotalCallDurationSeconds", BigInteger, nullable=False, default=0
    )
    mutual_communication_ratio: Mapped[Decimal] = mapped_column(
        "MutualCommunicationRatio", Numeric(9, 6), nullable=False, default=0
    )
    relationship_strength_score: Mapped[Decimal] = mapped_column(
        "RelationshipStrengthScore", Numeric(9, 6), nullable=False, default=0, index=True
    )
    first_contact_at: Mapped[datetime | None] = mapped_column(
        "FirstContactAtUtc", DateTime(timezone=True), nullable=True
    )
    last_contact_at: Mapped[datetime | None] = mapped_column(
        "LastContactAtUtc", DateTime(timezone=True), nullable=True
    )
    last_calculated_at: Mapped[datetime] = mapped_column(
        "LastCalculatedAtUtc",
        DateTime(timezone=True),
        nullable=False,
        server_default=func.sysutcdatetime(),
    )


class PhoneDailyStatisticsModel(Base):
    """Materialized daily phone metrics for dashboard performance."""

    __tablename__ = "PhoneDailyStatistics"

    statistic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    phone_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("Phones.PhoneId"), nullable=False, index=True
    )
    statistic_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    total_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    incoming_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outgoing_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_sms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_call_duration_seconds: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    avg_call_duration_seconds: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    avg_sms_length: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    unique_contacts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class PhoneMonthlyStatisticsModel(Base):
    """Materialized monthly phone metrics for dashboard performance."""

    __tablename__ = "PhoneMonthlyStatistics"

    statistic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    phone_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("Phones.PhoneId"), nullable=False, index=True
    )
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    total_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    incoming_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outgoing_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_sms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_call_duration_seconds: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    active_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    communication_trend_ratio: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RelationshipStatisticsModel(Base):
    """Materialized relationship metrics refreshed by background jobs."""

    __tablename__ = "RelationshipStatistics"

    statistic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    relationship_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("Relationships.RelationshipId"), nullable=False, index=True
    )
    total_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_sms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mutual_communication_ratio: Mapped[Decimal] = mapped_column(Numeric(9, 6), nullable=False, default=0)
    relationship_strength_score: Mapped[Decimal] = mapped_column(
        Numeric(9, 6), nullable=False, default=0, index=True
    )
    first_contact_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_contact_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class CommunicationStatisticsModel(Base):
    """Tenant-level communication aggregates for executive dashboards."""

    __tablename__ = "CommunicationStatistics"

    statistic_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    period_type: Mapped[str] = mapped_column(String(20), nullable=False)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    total_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_sms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_phones: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unique_relationships: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    avg_call_duration_seconds: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class CommunityStatisticsModel(Base):
    """Graph community detection aggregates."""

    __tablename__ = "CommunityStatistics"

    statistic_id: Mapped[int] = mapped_column("StatisticId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        "TenantId", Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    community_id: Mapped[str] = mapped_column("CommunityId", String(100), nullable=False, index=True)
    member_count: Mapped[int] = mapped_column("MemberCount", Integer, nullable=False, default=0)
    internal_edge_count: Mapped[int] = mapped_column("InternalEdgeCount", Integer, nullable=False, default=0)
    density: Mapped[Decimal | None] = mapped_column("Density", Numeric(10, 6), nullable=True)
    algorithm: Mapped[str | None] = mapped_column("Algorithm", String(50), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        "CalculatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )


class RiskStatisticsModel(Base):
    """Aggregated risk metrics for the Risk Center dashboard."""

    __tablename__ = "RiskStatistics"

    statistic_id: Mapped[int] = mapped_column("StatisticId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = mapped_column(
        "TenantId", Integer, ForeignKey("Tenants.TenantId"), nullable=False, index=True
    )
    phone_id: Mapped[int | None] = mapped_column(
        "PhoneId", BigInteger, ForeignKey("Phones.PhoneId"), nullable=True, index=True
    )
    relationship_id: Mapped[int | None] = mapped_column(
        "RelationshipId", BigInteger, ForeignKey("Relationships.RelationshipId"), nullable=True, index=True
    )
    risk_score: Mapped[Decimal] = mapped_column("RiskScore", Numeric(9, 6), nullable=False, default=0, index=True)
    anomaly_count: Mapped[int] = mapped_column("AnomalyCount", Integer, nullable=False, default=0)
    high_risk_indicator_count: Mapped[int] = mapped_column(
        "HighRiskIndicatorCount", Integer, nullable=False, default=0
    )
    period_start: Mapped[date | None] = mapped_column("PeriodStart", Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column("PeriodEnd", Date, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        "CalculatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
