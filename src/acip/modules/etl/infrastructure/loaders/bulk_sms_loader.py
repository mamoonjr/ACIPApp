"""High-throughput SMS bulk loader."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from acip.modules.etl.application.ports.load_ports import ISmsBulkLoader
from acip.modules.etl.domain.value_objects.staging_records import RawSmsRecord
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel


class BulkSmsLoader(ISmsBulkLoader):
    """Insert SMS rows using SQLAlchemy bulk mappings."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def load(self, records: list[RawSmsRecord]) -> int:
        """Bulk insert SMS records; return inserted count."""
        if not records:
            return 0

        mappings = [
            {
                "tenant_id": r.tenant_id,
                "external_id": r.external_id,
                "conversation_id": r.conversation_id,
                "import_batch_id": r.import_batch_id,
                "source_system": r.source_system,
                "sender_number": r.sender_number,
                "recipient_number": r.recipient_number,
                "sender_phone_id": r.sender_phone_id,
                "recipient_phone_id": r.recipient_phone_id,
                "message_direction": r.message_direction,
                "sent_date_time": r.sent_date_time,
                "delivery_status": r.delivery_status,
                "message_body": r.message_body,
                "body_hash": r.body_hash,
                "is_body_encrypted": r.is_body_encrypted,
                "character_count": r.character_count,
                "segment_count": r.segment_count,
                "record_hash": r.record_hash,
                "extended_attributes": r.extended_attributes,
            }
            for r in records
        ]
        self._session.bulk_insert_mappings(SmsModel, mappings)
        self._session.flush()
        return len(mappings)

    def existing_hashes(self, tenant_id: int, hashes: set[bytes]) -> set[bytes]:
        """Return hashes already present for tenant."""
        if not hashes:
            return set()
        stmt = select(SmsModel.record_hash).where(
            SmsModel.tenant_id == tenant_id,
            SmsModel.record_hash.in_(hashes),
        )
        return set(self._session.scalars(stmt).all())
