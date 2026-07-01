"""Initial ACIP schema — all Phase 0 tables.

SQL Server table partitioning (monthly from 2015-01-01) is applied via
``docs/database/schema/009_partitions_dynamic.sql`` after this migration.
"""

from typing import Sequence, Union

from alembic import op

from acip.shared_kernel.infrastructure.database.base import Base
from acip.shared_kernel.infrastructure.database.models import (  # noqa: F401
    AIModelExecutionModel,
    AuditLogModel,
    CdrModel,
    CommunicationStatisticsModel,
    CommunityStatisticsModel,
    ConfidenceScoreModel,
    EmbeddingModel,
    EntityModel,
    EntityTypeModel,
    ImportErrorModel,
    ImportJobModel,
    InferenceLogModel,
    KeywordModel,
    PermissionModel,
    PhoneDailyStatisticsModel,
    PhoneModel,
    PhoneMonthlyStatisticsModel,
    PromptHistoryModel,
    RefreshTokenModel,
    RelationshipModel,
    RelationshipPredictionModel,
    RelationshipStatisticsModel,
    RiskIndicatorModel,
    RiskStatisticsModel,
    RoleModel,
    RolePermissionModel,
    SentimentModel,
    SmsEntityModel,
    SmsModel,
    SmsTopicModel,
    SummaryModel,
    TenantModel,
    TopicModel,
    UserModel,
    UserRoleModel,
)

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create all tables from SQLAlchemy metadata."""
    bind = op.get_bind()
    Base.metadata.create_all(bind)


def downgrade() -> None:
    """Drop all tables."""
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
