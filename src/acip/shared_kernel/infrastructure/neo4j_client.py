"""Neo4j driver factory."""

from neo4j import Driver, GraphDatabase

from acip.config.settings import Settings


def create_neo4j_driver(settings: Settings) -> Driver:
    """Create a Neo4j bolt driver from application settings."""
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password.get_secret_value()),
    )
