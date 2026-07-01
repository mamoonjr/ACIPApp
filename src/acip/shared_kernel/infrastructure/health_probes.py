"""Shared infrastructure connectivity probes."""

from __future__ import annotations

from acip.config.settings import Settings
from acip.shared_kernel.infrastructure.neo4j_client import create_neo4j_driver
from acip.shared_kernel.infrastructure.qdrant_client import create_qdrant_client


def check_neo4j_connection(settings: Settings) -> bool:
    """Verify Neo4j bolt connectivity."""
    try:
        driver = create_neo4j_driver(settings)
        driver.verify_connectivity()
        driver.close()
        return True
    except Exception:
        return False


def check_qdrant_connection(settings: Settings) -> bool:
    """Verify Qdrant HTTP API connectivity."""
    try:
        client = create_qdrant_client(settings)
        client.get_collections()
        return True
    except Exception:
        return False
