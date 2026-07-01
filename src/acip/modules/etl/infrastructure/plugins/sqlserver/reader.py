"""Shared streaming SQL Server reader for ETL source plugins."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from acip.config.settings import Settings, get_settings
from acip.modules.etl.domain.plugins.interfaces import ImportSource
from acip.shared_kernel.domain.exceptions import ValidationError

_TABLE_REF_PATTERN = re.compile(r"^(?:\[(?P<schema1>\w+)\]|(?P<schema2>\w+))?\." r"(?:\[(?P<table1>\w+)\]|(?P<table2>\w+))$|^(?:\[(?P<table3>\w+)\]|(?P<table4>\w+))$")
_ORDER_BY_PATTERN = re.compile(r"^[\w]+$")


def parse_table_reference(table_ref: str) -> tuple[str | None, str]:
    """Parse schema.table or table into safe identifier parts."""
    cleaned = table_ref.strip()
    match = _TABLE_REF_PATTERN.match(cleaned)
    if match is None:
        raise ValidationError(f"Invalid SQL Server table reference: {table_ref}")

    schema = match.group("schema1") or match.group("schema2")
    table = match.group("table1") or match.group("table2") or match.group("table3") or match.group("table4")
    if table is None:
        raise ValidationError(f"Invalid SQL Server table reference: {table_ref}")
    return schema, table


def qualify_table_name(table_ref: str) -> str:
    """Return bracket-quoted table name for SELECT statements."""
    schema, table = parse_table_reference(table_ref)
    if schema:
        return f"[{schema}].[{table}]"
    return f"[{table}]"


def validate_select_query(query: str) -> str:
    """Ensure query is a single read-only SELECT statement."""
    normalized = query.strip()
    if not normalized:
        raise ValidationError("SQL query is required")
    if ";" in normalized.rstrip(";"):
        raise ValidationError("Multiple SQL statements are not allowed")
    normalized = normalized.rstrip(";")
    if not normalized.upper().startswith("SELECT"):
        raise ValidationError("Only SELECT queries are allowed for SQL Server source plugins")
    return normalized


def build_select_sql(source: ImportSource) -> str:
    """Build SELECT SQL from table reference or custom query options."""
    custom_query = source.options.get("query")
    if custom_query:
        return validate_select_query(custom_query)

    table_ref = source.options.get("table_name") or source.location
    if not table_ref.strip():
        raise ValidationError("table_name or location is required for SQL Server extraction")

    order_by = source.options.get("order_by")
    sql = f"SELECT * FROM {qualify_table_name(table_ref)}"
    if order_by:
        if not _ORDER_BY_PATTERN.match(order_by):
            raise ValidationError(f"Invalid order_by column: {order_by}")
        sql += f" ORDER BY [{order_by}]"
    return sql


def _normalize_sql_value(value: object | None) -> str | None:
    """Convert SQL cell values to strings expected by validators."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (int, Decimal)):
        return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    text_value = str(value).strip()
    return text_value or None


def create_source_engine(source: ImportSource, settings: Settings | None = None) -> Engine:
    """Create engine for source database (defaults to application DATABASE_URL)."""
    app_settings = settings or get_settings()
    database_url = source.options.get("database_url") or app_settings.database_url
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        echo=app_settings.app_debug,
    )


def iter_sqlserver_batches(
    source: ImportSource,
    batch_size: int,
    *,
    settings: Settings | None = None,
    engine: Engine | None = None,
) -> Iterator[list[dict[str, Any]]]:
    """Stream SQL Server rows as dict batches using server-side cursors."""
    if batch_size < 1:
        raise ValidationError("batch_size must be >= 1")

    sql = build_select_sql(source)
    owns_engine = engine is None
    source_engine = engine or create_source_engine(source, settings)

    try:
        with source_engine.connect() as connection:
            result = connection.execution_options(stream_results=True).execute(text(sql))
            batch: list[dict[str, Any]] = []
            for row in result.mappings():
                record = {str(key): _normalize_sql_value(value) for key, value in row.items()}
                batch.append(record)
                if len(batch) >= batch_size:
                    yield batch
                    batch = []
            if batch:
                yield batch
    finally:
        if owns_engine:
            source_engine.dispose()
