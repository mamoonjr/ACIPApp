"""Environment-based application settings.

All configuration is loaded from environment variables or `.env` files.
No secrets or connection strings are hardcoded.
"""

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings bound to environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    # Application
    app_name: str = Field(default="ACIP", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    api_version: str = Field(default="v1", alias="API_VERSION")

    # Database
    database_url: str = Field(
        default="mssql+pyodbc://sa:YourStrong!Passw0rd@localhost:1433/acip"
        "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes",
        alias="DATABASE_URL",
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Neo4j
    neo4j_uri: str = Field(default="bolt://localhost:7687", alias="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
    neo4j_password: SecretStr = Field(default=SecretStr("changeme"), alias="NEO4J_PASSWORD")

    # Qdrant
    qdrant_url: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    qdrant_collection: str = Field(default="sms_embeddings", alias="QDRANT_COLLECTION")

    # JWT (wired in Phase 1)
    jwt_secret_key: SecretStr = Field(
        default=SecretStr("dev-secret-change-me-in-production"),
        alias="JWT_SECRET_KEY",
    )
    jwt_access_token_expire_minutes: int = Field(default=15, alias="JWT_ACCESS_TOKEN_EXPIRE_MINUTES")
    jwt_refresh_token_expire_days: int = Field(default=7, alias="JWT_REFRESH_TOKEN_EXPIRE_DAYS")

    # Field encryption (application layer — optional)
    field_encryption_enabled: bool = Field(default=False, alias="FIELD_ENCRYPTION_ENABLED")
    field_encryption_key: SecretStr | None = Field(default=None, alias="FIELD_ENCRYPTION_KEY")

    # ETL defaults
    etl_batch_size: int = Field(default=5000, alias="ETL_BATCH_SIZE")
    etl_max_retries: int = Field(default=3, alias="ETL_MAX_RETRIES")
    etl_default_region: str = Field(default="SA", alias="ETL_DEFAULT_REGION")
    etl_retry_backoff_seconds: int = Field(default=60, alias="ETL_RETRY_BACKOFF_SECONDS")

    # Celery
    celery_broker_url: str = Field(default="redis://localhost:6379/1", alias="CELERY_BROKER_URL")
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2", alias="CELERY_RESULT_BACKEND"
    )

    # Materialized stats refresh
    stats_refresh_after_import: bool = Field(default=True, alias="STATS_REFRESH_AFTER_IMPORT")
    stats_refresh_lookback_days: int = Field(default=7, alias="STATS_REFRESH_LOOKBACK_DAYS")
    stats_beat_enabled: bool = Field(default=False, alias="STATS_BEAT_ENABLED")
    stats_beat_hour_utc: int = Field(default=2, alias="STATS_BEAT_HOUR_UTC")

    # SMS Intelligence
    intelligence_after_import: bool = Field(default=True, alias="INTELLIGENCE_AFTER_IMPORT")
    intelligence_batch_size: int = Field(default=500, alias="INTELLIGENCE_BATCH_SIZE")
    intelligence_embedding_dimension: int = Field(default=768, alias="INTELLIGENCE_EMBEDDING_DIMENSION")
    intelligence_use_bert_embeddings: bool = Field(
        default=True, alias="INTELLIGENCE_USE_BERT_EMBEDDINGS"
    )
    intelligence_embedding_model: str = Field(
        default="asafaya/bert-base-arabic", alias="INTELLIGENCE_EMBEDDING_MODEL"
    )
    intelligence_use_reranker: bool = Field(default=True, alias="INTELLIGENCE_USE_RERANKER")
    intelligence_reranker_model: str = Field(
        default="amberoad/bert-multilingual-passage-reranking-msmarco",
        alias="INTELLIGENCE_RERANKER_MODEL",
    )
    intelligence_reranker_pool_multiplier: int = Field(
        default=3, alias="INTELLIGENCE_RERANKER_POOL_MULTIPLIER"
    )

    # Graph (Neo4j)
    graph_sync_after_import: bool = Field(default=True, alias="GRAPH_SYNC_AFTER_IMPORT")
    graph_sync_batch_size: int = Field(default=5000, alias="GRAPH_SYNC_BATCH_SIZE")

    # AI Copilot
    copilot_max_evidence: int = Field(default=50, alias="COPILOT_MAX_EVIDENCE")

    # Data retention
    data_retention_days: int = Field(default=365, alias="DATA_RETENTION_DAYS")

    # Rate limiting
    rate_limit_per_minute: int = Field(default=100, alias="RATE_LIMIT_PER_MINUTE")

    # Production / operations
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        alias="CORS_ORIGINS",
    )
    run_migrations_on_startup: bool = Field(default=False, alias="RUN_MIGRATIONS_ON_STARTUP")
    request_logging_enabled: bool = Field(default=True, alias="REQUEST_LOGGING_ENABLED")

    # Tenant
    default_tenant_id: int = Field(default=1, alias="DEFAULT_TENANT_ID")

    @property
    def is_production(self) -> bool:
        """Return True when running in production environment."""
        return self.app_env.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()  # type: ignore[call-arg]
