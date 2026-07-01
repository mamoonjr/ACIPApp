"""Bootstrap default tenant, roles, permissions, and admin user."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from acip.modules.identity.domain.entities.user import User
from acip.modules.identity.infrastructure.persistence.role_repository import SqlAlchemyRoleRepository
from acip.modules.identity.infrastructure.persistence.user_repository import SqlAlchemyUserRepository
from acip.modules.identity.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher
from acip.shared_kernel.infrastructure.database.models.security import PermissionModel, RoleModel
from acip.shared_kernel.infrastructure.database.models.tenant import TenantModel

DEFAULT_TENANT_ID = 1
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_EMAIL = "admin@acip.local"
DEFAULT_ADMIN_PASSWORD = "ChangeMe123!"

ROLES = [
    ("Administrator", "Full system access"),
    ("Analyst", "Import and analyze data"),
    ("Investigator", "Investigation tools access"),
    ("Viewer", "Read-only dashboard access"),
]

PERMISSIONS = [
    ("users.manage", "users", "manage", "Manage users"),
    ("users.read", "users", "read", "View users"),
    ("imports.create", "imports", "create", "Create imports"),
    ("imports.read", "imports", "read", "View imports"),
    ("cdr.read", "cdr", "read", "View CDR"),
    ("sms.read", "sms", "read", "View SMS metadata"),
    ("sms.read_body", "sms", "read_body", "View SMS body"),
    ("phones.read", "phones", "read", "View phones"),
    ("phones.read_masked", "phones", "read_masked", "View masked phones"),
    ("graph.read", "graph", "read", "View graph"),
    ("graph.refresh", "graph", "refresh", "Sync and refresh Neo4j graph"),
    ("search.semantic", "search", "semantic", "Semantic search"),
    ("analytics.read", "analytics", "read", "View analytics"),
    ("analytics.refresh", "analytics", "refresh", "Refresh materialized statistics"),
    ("intelligence.read", "intelligence", "read", "View SMS AI intelligence results"),
    ("intelligence.run", "intelligence", "run", "Run SMS intelligence pipeline"),
    ("copilot.ask", "copilot", "ask", "Ask AI copilot with evidence citations"),
    ("risk.read", "risk", "read", "View risk"),
    ("reports.read", "reports", "read", "View reports"),
    ("reports.export", "reports", "export", "Export reports"),
    ("audit.read", "audit", "read", "View audit logs"),
    ("settings.manage", "settings", "manage", "Manage settings"),
]

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "Administrator": [p[0] for p in PERMISSIONS],
    "Analyst": [
        "imports.create", "imports.read", "cdr.read", "sms.read", "sms.read_body",
        "phones.read", "graph.read", "graph.refresh", "search.semantic", "analytics.read", "analytics.refresh",
        "intelligence.read", "intelligence.run", "copilot.ask",
        "risk.read", "reports.read", "reports.export",
    ],
    "Investigator": [
        "imports.read", "cdr.read", "sms.read", "sms.read_body", "phones.read",
        "graph.read", "search.semantic", "analytics.read", "intelligence.read", "copilot.ask",
        "risk.read", "reports.read",
    ],
    "Viewer": ["cdr.read", "sms.read", "phones.read_masked", "analytics.read", "reports.read"],
}


def seed_identity_data(session: Session, admin_password: str = DEFAULT_ADMIN_PASSWORD) -> None:
    """Seed tenant, RBAC, and default admin if not present."""
    if session.get(TenantModel, DEFAULT_TENANT_ID) is None:
        session.add(
            TenantModel(
                tenant_id=DEFAULT_TENANT_ID,
                tenant_code="DEFAULT",
                tenant_name="Default Enterprise Tenant",
                data_retention_days=365,
            )
        )
        session.flush()

    for code, resource, action, desc in PERMISSIONS:
        exists = session.scalar(
            select(PermissionModel.permission_id).where(PermissionModel.permission_code == code)
        )
        if exists is None:
            session.add(
                PermissionModel(
                    permission_code=code,
                    resource_name=resource,
                    action_name=action,
                    description=desc,
                )
            )
    session.flush()

    role_repo = SqlAlchemyRoleRepository(session)
    role_ids: dict[str, int] = {}
    for role_name, desc in ROLES:
        rid = role_repo.get_role_id_by_name(DEFAULT_TENANT_ID, role_name)
        if rid is None:
            model = RoleModel(tenant_id=DEFAULT_TENANT_ID, role_name=role_name, description=desc, is_system_role=True)
            session.add(model)
            session.flush()
            rid = model.role_id
        role_ids[role_name] = rid

    for role_name, perm_codes in ROLE_PERMISSIONS.items():
        rid = role_ids[role_name]
        for code in perm_codes:
            pid = session.scalar(
                select(PermissionModel.permission_id).where(PermissionModel.permission_code == code)
            )
            if pid is not None:
                from acip.shared_kernel.infrastructure.database.models.security import RolePermissionModel

                exists = session.scalar(
                    select(RolePermissionModel.role_id).where(
                        RolePermissionModel.role_id == rid,
                        RolePermissionModel.permission_id == pid,
                    )
                )
                if exists is None:
                    session.add(RolePermissionModel(role_id=rid, permission_id=pid))
    session.flush()

    user_repo = SqlAlchemyUserRepository(session)
    admin = user_repo.get_by_username(DEFAULT_TENANT_ID, DEFAULT_ADMIN_USERNAME)
    if admin is None:
        hasher = Argon2PasswordHasher()
        user = User(
            tenant_id=DEFAULT_TENANT_ID,
            username=DEFAULT_ADMIN_USERNAME,
            email=DEFAULT_ADMIN_EMAIL,
            password_hash=hasher.hash(admin_password),
            full_name="System Administrator",
        )
        user = user_repo.add(user)
        admin_role_id = role_ids["Administrator"]
        role_repo.assign_role(user.user_id or 0, admin_role_id, None)
