"""Schema v2 sync — PascalCase columns aligned with ACIP_DATABASE_DESIGN v2.0.

Replaces migration 0001 for fresh installs. Run: alembic upgrade head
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

revision: str = "0002_v2_schema_sync"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Recreate schema with v2 PascalCase column names."""
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
    Base.metadata.create_all(bind)


def downgrade() -> None:
    """Drop all tables."""
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
