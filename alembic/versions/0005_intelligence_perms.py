"""Add intelligence permissions and seed entity types."""

from alembic import op
from sqlalchemy import text

revision = "0005_intelligence_perms"
down_revision = "0004_analytics_refresh_perm"
branch_labels = None
depends_on = None

ENTITY_TYPES = [
    (1, "PHONE", "Phone Number"),
    (2, "EMAIL", "Email Address"),
    (3, "MONEY", "Monetary Amount"),
    (4, "DATE", "Date"),
    (5, "PERSON", "Person"),
    (6, "ORG", "Organization"),
    (7, "LOCATION", "Location"),
]


def upgrade() -> None:
    from acip.modules.identity.infrastructure.seed.bootstrap import seed_identity_data
    from sqlalchemy.orm import Session

    bind = op.get_bind()
    session = Session(bind=bind)
    try:
        seed_identity_data(session)
        for type_id, code, name in ENTITY_TYPES:
            session.execute(
                text(
                    """
                    IF NOT EXISTS (SELECT 1 FROM EntityTypes WHERE EntityTypeId = :id)
                    INSERT INTO EntityTypes (EntityTypeId, TypeCode, TypeName)
                    VALUES (:id, :code, :name)
                    """
                ),
                {"id": type_id, "code": code, "name": name},
            )
        session.commit()
    finally:
        session.close()


def downgrade() -> None:
    pass
