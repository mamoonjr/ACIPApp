"""Add analytics.refresh permission to RBAC."""

from alembic import op

revision = "0004_analytics_refresh_perm"
down_revision = "0003_identity_seed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Seed analytics.refresh permission for existing deployments."""
    from acip.modules.identity.infrastructure.seed.bootstrap import seed_identity_data
    from sqlalchemy.orm import Session

    bind = op.get_bind()
    session = Session(bind=bind)
    try:
        seed_identity_data(session)
        session.commit()
    finally:
        session.close()


def downgrade() -> None:
    """Permissions are not removed on downgrade."""
    pass
