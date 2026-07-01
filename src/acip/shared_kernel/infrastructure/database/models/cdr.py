"""CDR ORM model with full telecom metadata."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk


class CdrModel(Base):
    """Call Detail Record — partitioned by StartTime at database level."""

    __tablename__ = "Cdr"

    cdr_id: Mapped[int] = mapped_column("CdrId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = tenant_fk()
    call_id: Mapped[str] = mapped_column("CallId", String(200), nullable=False, index=True)
    external_id: Mapped[str | None] = mapped_column("ExternalId", String(200), nullable=True)
    import_batch_id: Mapped[int | None] = mapped_column(
        "ImportBatchId",
        BigInteger,
        ForeignKey(fk("ImportJobs", "ImportJobId")),
        nullable=True,
        index=True,
    )
    source_system: Mapped[str] = mapped_column("SourceSystem", String(100), nullable=False)
    caller_number: Mapped[str] = mapped_column("CallerNumber", String(50), nullable=False, index=True)
    receiver_number: Mapped[str] = mapped_column(
        "ReceiverNumber", String(50), nullable=False, index=True
    )
    caller_phone_id: Mapped[int] = mapped_column(
        "CallerPhoneId", BigInteger, ForeignKey(fk("Phones", "PhoneId")), nullable=False, index=True
    )
    receiver_phone_id: Mapped[int] = mapped_column(
        "ReceiverPhoneId", BigInteger, ForeignKey(fk("Phones", "PhoneId")), nullable=False, index=True
    )
    start_time: Mapped[datetime] = mapped_column(
        "StartTime", DateTime(timezone=True), nullable=False, index=True
    )
    end_time: Mapped[datetime | None] = mapped_column(
        "EndTime", DateTime(timezone=True), nullable=True, index=True
    )
    duration_seconds: Mapped[int] = mapped_column("DurationSeconds", Integer, nullable=False, default=0)
    call_direction: Mapped[str] = mapped_column("CallDirection", String(10), nullable=False)
    call_type: Mapped[str | None] = mapped_column("CallType", String(30), nullable=True)
    call_result: Mapped[str | None] = mapped_column("CallResult", String(50), nullable=True)
    release_cause: Mapped[str | None] = mapped_column("ReleaseCause", String(50), nullable=True)
    termination_reason: Mapped[str | None] = mapped_column(
        "TerminationReason", String(100), nullable=True
    )
    imsi: Mapped[str | None] = mapped_column("IMSI", String(20), nullable=True)
    imei: Mapped[str | None] = mapped_column("IMEI", String(20), nullable=True)
    msisdn: Mapped[str | None] = mapped_column("MSISDN", String(20), nullable=True, index=True)
    cell_id: Mapped[str | None] = mapped_column("CellId", String(50), nullable=True)
    lac_tac: Mapped[str | None] = mapped_column("LacTac", String(50), nullable=True)
    mcc: Mapped[str | None] = mapped_column("MCC", String(3), nullable=True)
    mnc: Mapped[str | None] = mapped_column("MNC", String(3), nullable=True)
    operator: Mapped[str | None] = mapped_column("Operator", String(100), nullable=True)
    network_technology: Mapped[str | None] = mapped_column("NetworkTechnology", String(10), nullable=True)
    roaming_flag: Mapped[bool] = mapped_column("RoamingFlag", Boolean, nullable=False, default=False)
    international_flag: Mapped[bool] = mapped_column(
        "InternationalFlag", Boolean, nullable=False, default=False
    )
    origin_country: Mapped[str | None] = mapped_column("OriginCountry", String(3), nullable=True)
    destination_country: Mapped[str | None] = mapped_column(
        "DestinationCountry", String(3), nullable=True
    )
    latitude: Mapped[Decimal | None] = mapped_column("Latitude", Numeric(10, 7), nullable=True)
    longitude: Mapped[Decimal | None] = mapped_column("Longitude", Numeric(10, 7), nullable=True)
    switch_id: Mapped[str | None] = mapped_column("SwitchId", String(50), nullable=True)
    gateway_id: Mapped[str | None] = mapped_column("GatewayId", String(50), nullable=True)
    route_id: Mapped[str | None] = mapped_column("RouteId", String(50), nullable=True)
    trunk_id: Mapped[str | None] = mapped_column("TrunkId", String(50), nullable=True)
    cost_amount: Mapped[Decimal | None] = mapped_column("CostAmount", Numeric(18, 4), nullable=True)
    currency_code: Mapped[str | None] = mapped_column("CurrencyCode", String(3), nullable=True)
    record_hash: Mapped[bytes] = mapped_column("RecordHash", LargeBinary(32), nullable=False, index=True)
    extended_attributes: Mapped[str | None] = mapped_column("ExtendedAttributes", Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
