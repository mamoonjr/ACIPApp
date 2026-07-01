"""Seed identity RBAC and default admin after schema v2 sync."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_identity_seed"
down_revision: Union[str, None] = "0002_v2_schema_sync"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Seed tenant, roles, permissions, and admin user."""
    from acip.modules.identity.infrastructure.seed.bootstrap import seed_identity_data
    from acip.shared_kernel.infrastructure.database.session import create_session_factory

    bind = op.get_bind()
    session_factory = create_session_factory(bind.engine)
    session = session_factory()
    try:
        seed_identity_data(session)
        session.commit()
    finally:
        session.close()


def downgrade() -> None:
    """Remove seeded data (admin and default tenant only)."""
    op.execute(sa.text("DELETE FROM UserRoles"))
    op.execute(sa.text("DELETE FROM RolePermissions"))
    op.execute(sa.text("DELETE FROM RefreshTokens"))
    op.execute(sa.text("DELETE FROM Users WHERE Username = 'admin'"))
    op.execute(sa.text("DELETE FROM Roles"))
    op.execute(sa.text("DELETE FROM Permissions"))
    op.execute(sa.text("DELETE FROM Tenants WHERE TenantId = 1"))
