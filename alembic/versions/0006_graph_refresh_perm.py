"""Add graph.refresh permission."""

from alembic import op


revision = "0006_graph_refresh_perm"
down_revision = "0005_intelligence_perms"
branch_labels = None
depends_on = None


def upgrade() -> None:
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
    pass
