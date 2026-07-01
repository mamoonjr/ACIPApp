"""CSV SMS format plugin."""

import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType
from acip.modules.etl.domain.plugins.interfaces import IFormatPlugin, ImportSource
from acip.shared_kernel.domain.exceptions import ValidationError


class SmsCsvPlugin(IFormatPlugin):
    """Extract SMS records from CSV files in streaming batches."""

    @property
    def plugin_id(self) -> str:
        return "csv.sms"

    @property
    def record_type(self) -> RecordType:
        return RecordType.SMS

    @property
    def source_type(self) -> SourceType:
        return SourceType.CSV

    def extract_batches(
        self,
        source: ImportSource,
        batch_size: int,
    ) -> Iterator[list[dict[str, Any]]]:
        """Stream CSV rows in batches."""
        path = Path(source.location)
        if not path.is_file():
            raise ValidationError(f"CSV file not found: {source.location}")

        delimiter = source.options.get("delimiter", ",")
        encoding = source.options.get("encoding", "utf-8-sig")

        with path.open(encoding=encoding, newline="") as handle:
            reader = csv.DictReader(handle, delimiter=delimiter)
            batch: list[dict[str, Any]] = []
            for row in reader:
                batch.append(dict(row))
                if len(batch) >= batch_size:
                    yield batch
                    batch = []
            if batch:
                yield batch
