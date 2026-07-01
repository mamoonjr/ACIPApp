"""Excel SMS format plugin."""

from collections.abc import Iterator
from typing import Any

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.domain.plugins.interfaces import IFormatPlugin, ImportSource
from acip.modules.etl.infrastructure.plugins.excel.reader import iter_excel_batches


class SmsExcelPlugin(IFormatPlugin):
    """Extract SMS records from Excel workbooks in streaming batches."""

    @property
    def plugin_id(self) -> str:
        return "excel.sms"

    @property
    def record_type(self) -> RecordType:
        return RecordType.SMS

    @property
    def source_type(self) -> SourceType:
        return SourceType.EXCEL

    def extract_batches(
        self,
        source: ImportSource,
        batch_size: int,
    ) -> Iterator[list[dict[str, Any]]]:
        """Stream Excel rows in batches."""
        yield from iter_excel_batches(source, batch_size)
