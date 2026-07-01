"""Aggregate import of all ORM models for Alembic autogenerate."""

from acip.shared_kernel.infrastructure.database.models.ai import (  # noqa: F401
    AIModelExecutionModel,
    ConfidenceScoreModel,
    EmbeddingModel,
    EntityModel,
    EntityTypeModel,
    InferenceLogModel,
    KeywordModel,
    PromptHistoryModel,
    RelationshipPredictionModel,
    RiskIndicatorModel,
    SentimentModel,
    SmsEntityModel,
    SmsTopicModel,
    SummaryModel,
    TopicModel,
)
from acip.shared_kernel.infrastructure.database.models.audit import AuditLogModel  # noqa: F401
from acip.shared_kernel.infrastructure.database.models.cdr import CdrModel  # noqa: F401
from acip.shared_kernel.infrastructure.database.models.import_job import (  # noqa: F401
    ImportErrorModel,
    ImportJobModel,
)
from acip.shared_kernel.infrastructure.database.models.phone import PhoneModel  # noqa: F401
from acip.shared_kernel.infrastructure.database.models.relationship import (  # noqa: F401
    CommunicationStatisticsModel,
    CommunityStatisticsModel,
    PhoneDailyStatisticsModel,
    PhoneMonthlyStatisticsModel,
    RelationshipModel,
    RelationshipStatisticsModel,
    RiskStatisticsModel,
)
from acip.shared_kernel.infrastructure.database.models.security import (  # noqa: F401
    PermissionModel,
    RefreshTokenModel,
    RoleModel,
    RolePermissionModel,
    UserModel,
    UserRoleModel,
)
from acip.shared_kernel.infrastructure.database.models.sms import SmsModel  # noqa: F401
from acip.shared_kernel.infrastructure.database.models.tenant import TenantModel  # noqa: F401

__all__ = [
    "AIModelExecutionModel",
    "AuditLogModel",
    "CdrModel",
    "CommunicationStatisticsModel",
    "CommunityStatisticsModel",
    "ConfidenceScoreModel",
    "EmbeddingModel",
    "EntityModel",
    "EntityTypeModel",
    "ImportErrorModel",
    "ImportJobModel",
    "InferenceLogModel",
    "KeywordModel",
    "PermissionModel",
    "PhoneDailyStatisticsModel",
    "PhoneModel",
    "PhoneMonthlyStatisticsModel",
    "PromptHistoryModel",
    "RefreshTokenModel",
    "RelationshipModel",
    "RelationshipPredictionModel",
    "RelationshipStatisticsModel",
    "RiskIndicatorModel",
    "RiskStatisticsModel",
    "RoleModel",
    "RolePermissionModel",
    "SentimentModel",
    "SmsEntityModel",
    "SmsModel",
    "SmsTopicModel",
    "SummaryModel",
    "TenantModel",
    "TopicModel",
    "UserModel",
    "UserRoleModel",
]
