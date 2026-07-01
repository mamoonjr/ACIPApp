"""Audit application service."""

import json
from uuid import UUID

from acip.modules.audit.domain.repositories.interfaces import AuditEntry, IAuditRepository


class AuditService:
    """Records security and operational audit events."""

    def __init__(self, audit_repository: IAuditRepository) -> None:
        self._audit_repository = audit_repository

    def log_login(
        self,
        tenant_id: int,
        user_id: int,
        ip_address: str | None,
        user_agent: str | None,
        success: bool,
    ) -> None:
        """Record login attempt."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                action="LOGIN_SUCCESS" if success else "LOGIN_FAILED",
                entity_type="User",
                entity_id=str(user_id),
                ip_address=ip_address,
                user_agent=user_agent,
                severity="INFO" if success else "WARNING",
            )
        )

    def log_logout(
        self,
        tenant_id: int,
        user_id: int,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        """Record logout."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                action="LOGOUT",
                entity_type="User",
                entity_id=str(user_id),
                ip_address=ip_address,
                user_agent=user_agent,
            )
        )

    def log_token_refresh(self, tenant_id: int, user_id: int) -> None:
        """Record token refresh."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                action="TOKEN_REFRESH",
                entity_type="User",
                entity_id=str(user_id),
            )
        )

    def log_import_start(
        self,
        tenant_id: int,
        user_id: int | None,
        import_job_id: int,
        job_name: str,
    ) -> None:
        """Record import job creation."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                action="IMPORT_START",
                entity_type="ImportJob",
                entity_id=str(import_job_id),
                new_values_json=json.dumps({"job_name": job_name}),
            )
        )

    def log_import_complete(
        self,
        tenant_id: int,
        import_job_id: int,
        success_count: int,
        failed_count: int,
        skipped_count: int,
    ) -> None:
        """Record successful import completion."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=None,
                action="IMPORT_COMPLETE",
                entity_type="ImportJob",
                entity_id=str(import_job_id),
                new_values_json=json.dumps(
                    {
                        "success_count": success_count,
                        "failed_count": failed_count,
                        "skipped_count": skipped_count,
                    }
                ),
            )
        )

    def log_import_failed(self, tenant_id: int, import_job_id: int, error: str) -> None:
        """Record import job failure."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=None,
                action="IMPORT_FAILED",
                entity_type="ImportJob",
                entity_id=str(import_job_id),
                severity="ERROR",
                new_values_json=json.dumps({"error": error[:500]}),
            )
        )

    def log_api_call(
        self,
        tenant_id: int,
        user_id: int | None,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        correlation_id: UUID | None = None,
    ) -> None:
        """Record API-level action."""
        self._audit_repository.append(
            AuditEntry(
                tenant_id=tenant_id,
                user_id=user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                correlation_id=correlation_id,
            )
        )
