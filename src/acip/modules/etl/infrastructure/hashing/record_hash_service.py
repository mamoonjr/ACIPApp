"""Deterministic SHA-256 record hashing for deduplication."""

import hashlib

from acip.modules.etl.domain.services.interfaces import IRecordHashService


class RecordHashService(IRecordHashService):
    """Compute stable record hashes for idempotent ingestion."""

    def hash_cdr(self, tenant_id: int, source_system: str, call_id: str, start_time: str) -> bytes:
        """Compute CDR deduplication hash."""
        payload = f"{tenant_id}|{source_system}|{call_id}|{start_time}"
        return hashlib.sha256(payload.encode()).digest()

    def hash_sms(
        self,
        tenant_id: int,
        source_system: str,
        sender: str,
        recipient: str,
        sent_date_time: str,
        body_hash: bytes,
    ) -> bytes:
        """Compute SMS deduplication hash."""
        payload = (
            f"{tenant_id}|{source_system}|{sender}|{recipient}|{sent_date_time}|"
            f"{body_hash.hex()}"
        )
        return hashlib.sha256(payload.encode()).digest()

    def hash_text(self, text: str) -> bytes:
        """Compute SHA-256 hash of text."""
        return hashlib.sha256(text.encode("utf-8")).digest()
