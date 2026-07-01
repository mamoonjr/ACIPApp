"""One-off script to fix ForeignKey references to PascalCase."""
from pathlib import Path

FK_MAP = {
    "Tenants.tenant_id": "Tenants.TenantId",
    "Users.user_id": "Users.UserId",
    "Phones.phone_id": "Phones.PhoneId",
    "ImportJobs.import_job_id": "ImportJobs.ImportJobId",
    "Relationships.relationship_id": "Relationships.RelationshipId",
    "Topics.topic_id": "Topics.TopicId",
    "Entities.entity_id": "Entities.EntityId",
    "EntityTypes.entity_type_id": "EntityTypes.EntityTypeId",
    "AIModelExecution.execution_id": "AIModelExecution.ExecutionId",
}

models_dir = Path(__file__).parent.parent / "src/acip/shared_kernel/infrastructure/database/models"
for path in models_dir.glob("*.py"):
    text = path.read_text(encoding="utf-8")
    orig = text
    for old, new in FK_MAP.items():
        text = text.replace(f'ForeignKey("{old}")', f'ForeignKey("{new}")')
    if text != orig:
        path.write_text(text, encoding="utf-8")
        print(f"Updated FKs: {path.name}")
