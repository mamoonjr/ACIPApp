"""Reindex all SMS embeddings in Qdrant (768-dim BERT Arabic).

Usage (API container or local with DATABASE_URL + QDRANT_URL):
    python scripts/reindex_qdrant_embeddings.py
    python scripts/reindex_qdrant_embeddings.py --tenant-id 1 --limit 500
"""

from __future__ import annotations

import argparse

from sqlalchemy import text

from acip.config.settings import get_settings
from acip.modules.intelligence.domain.services.embedding import embed_text, embedding_dimension
from acip.modules.intelligence.infrastructure.clients.qdrant_embedding_store import QdrantEmbeddingStore
from acip.shared_kernel.infrastructure.database.session import create_db_engine, create_session_factory, session_scope
from acip.shared_kernel.infrastructure.logging import get_logger
from acip.shared_kernel.infrastructure.qdrant_client import create_qdrant_client

logger = get_logger(__name__)


def reindex(tenant_id: int, limit: int, recreate: bool) -> dict[str, int]:
    settings = get_settings()
    dimension = settings.intelligence_embedding_dimension
    client = create_qdrant_client(settings)
    store = QdrantEmbeddingStore(client, settings.qdrant_collection)

    if recreate:
        store.recreate_collection(dimension)
    else:
        store.ensure_collection(dimension)

    engine = create_db_engine(settings)
    session_factory = create_session_factory(engine)
    indexed = 0
    skipped = 0

    with session_scope(session_factory) as session:
        rows = session.execute(
            text(
                """
                SELECT TOP (:limit) s.SmsId, s.MessageBody
                FROM Sms s
                WHERE s.TenantId = :tenant_id
                  AND s.MessageBody IS NOT NULL
                  AND LEN(s.MessageBody) > 0
                ORDER BY s.SentDateTime DESC
                """
            ),
            {"tenant_id": tenant_id, "limit": limit},
        ).all()

        for sms_id, body in rows:
            message = (body or "").strip()
            if not message:
                skipped += 1
                continue
            vector = embed_text(message, dimension)
            if len(vector) != embedding_dimension():
                logger.warning(
                    "embedding_dimension_mismatch",
                    sms_id=sms_id,
                    got=len(vector),
                    expected=embedding_dimension(),
                )
            store.upsert_sms_embedding(
                tenant_id,
                int(sms_id),
                vector,
                {"snippet": message[:180], "body_hash": hash(message)},
            )
            indexed += 1

    logger.info(
        "qdrant_reindex_complete",
        tenant_id=tenant_id,
        indexed=indexed,
        skipped=skipped,
        dimension=embedding_dimension(),
    )
    return {"indexed": indexed, "skipped": skipped, "dimension": embedding_dimension()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Reindex SMS embeddings in Qdrant")
    parser.add_argument("--tenant-id", type=int, default=1)
    parser.add_argument("--limit", type=int, default=1000)
    parser.add_argument(
        "--recreate",
        action="store_true",
        default=True,
        help="Drop and recreate collection (default: true)",
    )
    parser.add_argument(
        "--no-recreate",
        action="store_false",
        dest="recreate",
        help="Keep existing collection if dimensions match",
    )
    args = parser.parse_args()
    result = reindex(args.tenant_id, args.limit, args.recreate)
    print(result)


if __name__ == "__main__":
    main()
