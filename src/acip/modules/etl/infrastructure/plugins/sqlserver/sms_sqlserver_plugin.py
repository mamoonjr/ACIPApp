"""SQL Server SMS source plugin."""

from collections.abc import Iterator
from typing import Any

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.domain.plugins.interfaces import IFormatPlugin, ImportSource
from acip.modules.etl.infrastructure.plugins.sqlserver.reader import iter_sqlserver_batches


class SmsSqlServerPlugin(IFormatPlugin):
    """Extract SMS records from a SQL Server table or SELECT query."""

    @property
    def plugin_id(self) -> str:
        return "sqlserver.sms"

    @property
    def record_type(self) -> RecordType:
        return RecordType.SMS

    @property
    def source_type(self) -> SourceType:
        return SourceType.SQLSERVER

    def extract_batches(
        self,
        source: ImportSource,
        batch_size: int,
    ) -> Iterator[list[dict[str, Any]]]:
        """Stream SQL Server rows in batches."""
        yield from iter_sqlserver_batches(source, batch_size)
