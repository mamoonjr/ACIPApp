"""High-throughput CDR bulk loader."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from acip.modules.etl.application.ports.load_ports import ICdrBulkLoader
from acip.modules.etl.domain.value_objects.staging_records import RawCdrRecord
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel


class BulkCdrLoader(ICdrBulkLoader):
    """Insert CDR rows using SQLAlchemy bulk mappings."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def load(self, records: list[RawCdrRecord]) -> int:
        """Bulk insert CDR records; return inserted count."""
        if not records:
            return 0

        mappings = [
            {
                "tenant_id": r.tenant_id,
                "call_id": r.call_id,
                "external_id": r.external_id,
                "import_batch_id": r.import_batch_id,
                "source_system": r.source_system,
                "caller_number": r.caller_number,
                "receiver_number": r.receiver_number,
                "caller_phone_id": r.caller_phone_id,
                "receiver_phone_id": r.receiver_phone_id,
                "start_time": r.start_time,
                "end_time": r.end_time,
                "duration_seconds": r.duration_seconds,
                "call_direction": r.call_direction,
                "call_type": r.call_type,
                "call_result": r.call_result,
                "release_cause": r.release_cause,
                "termination_reason": r.termination_reason,
                "imsi": r.imsi,
                "imei": r.imei,
                "msisdn": r.msisdn,
                "cell_id": r.cell_id,
                "lac_tac": r.lac_tac,
                "mcc": r.mcc,
                "mnc": r.mnc,
                "operator": r.operator,
                "network_technology": r.network_technology,
                "roaming_flag": r.roaming_flag,
                "international_flag": r.international_flag,
                "origin_country": r.origin_country,
                "destination_country": r.destination_country,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "switch_id": r.switch_id,
                "gateway_id": r.gateway_id,
                "route_id": r.route_id,
                "trunk_id": r.trunk_id,
                "record_hash": r.record_hash,
                "extended_attributes": r.extended_attributes,
            }
            for r in records
        ]
        self._session.bulk_insert_mappings(CdrModel, mappings)
        self._session.flush()
        return len(mappings)

    def existing_hashes(self, tenant_id: int, hashes: set[bytes]) -> set[bytes]:
        """Return hashes already present for tenant."""
        if not hashes:
            return set()
        stmt = select(CdrModel.record_hash).where(
            CdrModel.tenant_id == tenant_id,
            CdrModel.record_hash.in_(hashes),
        )
        return set(self._session.scalars(stmt).all())
