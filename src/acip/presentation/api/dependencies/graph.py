"""FastAPI dependencies for graph module."""

from neo4j import Driver

from acip.config.settings import Settings
from acip.modules.graph.application.services.graph_query_service import GraphQueryService
from acip.modules.graph.infrastructure.clients.neo4j_graph_store import Neo4jGraphStore
from acip.presentation.dependencies import get_settings_dependency
from acip.shared_kernel.infrastructure.neo4j_client import create_neo4j_driver
from fastapi import Depends

_driver: Driver | None = None


def _get_driver(settings: Settings) -> Driver:
    global _driver
    if _driver is None:
        _driver = create_neo4j_driver(settings)
    return _driver


def get_graph_query_service(
    settings: Settings = Depends(get_settings_dependency),
) -> GraphQueryService:
    """Graph query service backed by a process-scoped Neo4j driver."""
    return GraphQueryService(Neo4jGraphStore(_get_driver(settings)))
