"""SMS ORM model."""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    SmallInteger,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.naming import fk, tenant_fk
from acip.shared_kernel.infrastructure.database.types import Nvarchar


class SmsModel(Base):
    """SMS message record — partitioned by SentDateTime at database level."""

    __tablename__ = "Sms"

    sms_id: Mapped[int] = mapped_column("SmsId", BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[int] = tenant_fk()
    external_id: Mapped[str | None] = mapped_column("ExternalId", Nvarchar(200), nullable=True)
    conversation_id: Mapped[str | None] = mapped_column(
        "ConversationId", Nvarchar(200), nullable=True, index=True
    )
    import_batch_id: Mapped[int | None] = mapped_column(
        "ImportBatchId",
        BigInteger,
        ForeignKey(fk("ImportJobs", "ImportJobId")),
        nullable=True,
        index=True,
    )
    source_system: Mapped[str] = mapped_column("SourceSystem", Nvarchar(100), nullable=False)
    sender_number: Mapped[str] = mapped_column("SenderNumber", Nvarchar(50), nullable=False, index=True)
    recipient_number: Mapped[str] = mapped_column(
        "RecipientNumber", Nvarchar(50), nullable=False, index=True
    )
    sender_phone_id: Mapped[int] = mapped_column(
        "SenderPhoneId", BigInteger, ForeignKey(fk("Phones", "PhoneId")), nullable=False, index=True
    )
    recipient_phone_id: Mapped[int] = mapped_column(
        "RecipientPhoneId", BigInteger, ForeignKey(fk("Phones", "PhoneId")), nullable=False, index=True
    )
    message_direction: Mapped[str] = mapped_column("MessageDirection", Nvarchar(10), nullable=False)
    sent_date_time: Mapped[datetime] = mapped_column(
        "SentDateTime", DateTime(timezone=True), nullable=False, index=True
    )
    delivered_date_time: Mapped[datetime | None] = mapped_column(
        "DeliveredDateTime", DateTime(timezone=True), nullable=True
    )
    delivery_status: Mapped[str | None] = mapped_column("DeliveryStatus", Nvarchar(30), nullable=True)
    message_body: Mapped[str | None] = mapped_column("MessageBody", Nvarchar(None), nullable=True)
    body_hash: Mapped[bytes] = mapped_column("BodyHash", LargeBinary(32), nullable=False, index=True)
    is_body_encrypted: Mapped[bool] = mapped_column("IsBodyEncrypted", Boolean, nullable=False, default=False)
    character_count: Mapped[int] = mapped_column("CharacterCount", Integer, nullable=False, default=0)
    segment_count: Mapped[int] = mapped_column("SegmentCount", SmallInteger, nullable=False, default=1)
    language_code: Mapped[str | None] = mapped_column("LanguageCode", Nvarchar(10), nullable=True)
    record_hash: Mapped[bytes] = mapped_column("RecordHash", LargeBinary(32), nullable=False, index=True)
    extended_attributes: Mapped[str | None] = mapped_column("ExtendedAttributes", Nvarchar(None), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        "CreatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
    updated_at: Mapped[datetime] = mapped_column(
        "UpdatedAtUtc", DateTime(timezone=True), nullable=False, server_default=func.sysutcdatetime()
    )
