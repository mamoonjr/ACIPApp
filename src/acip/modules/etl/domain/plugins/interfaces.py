"""ETL format plugin interfaces."""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from acip.modules.etl.domain.enums.record_type import RecordType
from acip.modules.etl.domain.enums.source_type import SourceType


@dataclass(frozen=True)
class ImportSource:
    """Source location and format-specific options."""

    location: str
    options: dict[str, str] = field(default_factory=dict)


class IFormatPlugin(ABC):
    """Plugin contract for extracting records from a data source."""

    @property
    @abstractmethod
    def plugin_id(self) -> str:
        """Unique plugin identifier e.g. csv.cdr."""
        ...

    @property
    @abstractmethod
    def record_type(self) -> RecordType:
        """CDR or SMS."""
        ...

    @property
    @abstractmethod
    def source_type(self) -> SourceType:
        """CSV, EXCEL, or SQLSERVER."""
        ...

    @abstractmethod
    def extract_batches(
        self,
        source: ImportSource,
        batch_size: int,
    ) -> Iterator[list[dict[str, Any]]]:
        """Stream raw record batches without loading entire source into memory."""
        ...


class IPluginRegistry(ABC):
    """Resolve format plugins by ID."""

    @abstractmethod
    def register(self, plugin: IFormatPlugin) -> None:
        """Register a plugin implementation."""
        ...

    @abstractmethod
    def get(self, plugin_id: str) -> IFormatPlugin:
        """Return plugin or raise if not found."""
        ...
