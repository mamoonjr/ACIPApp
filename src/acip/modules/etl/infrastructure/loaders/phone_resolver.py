"""Resolve or create phone records during ETL."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from acip.modules.etl.application.ports.load_ports import IPhoneResolver
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel


class PhoneResolver(IPhoneResolver):
    """Lookup phones by E.164; create on first sight with in-batch cache."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._cache: dict[tuple[int, str], int] = {}

    def resolve(self, tenant_id: int, original: str, normalized: str, e164: str) -> int:
        """Return PhoneId for the international format number."""
        key = (tenant_id, e164)
        cached = self._cache.get(key)
        if cached is not None:
            return cached

        stmt = select(PhoneModel.phone_id).where(
            PhoneModel.tenant_id == tenant_id,
            PhoneModel.international_format == e164,
        )
        phone_id = self._session.scalar(stmt)
        if phone_id is None:
            self._session.execute(
                text(
                    """
                    INSERT INTO Phones (
                        TenantId, E164, OriginalNumber, NormalizedNumber, InternationalFormat, IsActive
                    )
                    VALUES (:tenant_id, :e164, :original, :normalized, :e164, 1)
                    """
                ),
                {
                    "tenant_id": tenant_id,
                    "e164": e164,
                    "original": original,
                    "normalized": normalized,
                },
            )
            self._session.flush()
            phone_id = self._session.scalar(
                select(PhoneModel.phone_id).where(
                    PhoneModel.tenant_id == tenant_id,
                    PhoneModel.international_format == e164,
                )
            )
            if phone_id is None:
                raise RuntimeError(f"Failed to insert phone record for {e164}")

        self._cache[key] = int(phone_id)
        return int(phone_id)
