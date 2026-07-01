"""Streaming CSV generators for ETL integration tests and benchmarks."""

import csv
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path


class CdrCsvGenerator:
    """Write CDR CSV files row-by-row without loading all records in memory."""

    HEADER = ("call_id", "caller_number", "receiver_number", "start_time", "call_direction")

    def __init__(
        self,
        *,
        base_caller: str = "0501111111",
        base_receiver: str = "0502222222",
        start: datetime | None = None,
    ) -> None:
        self._base_caller = base_caller
        self._base_receiver = base_receiver
        self._start = start or datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)

    def iter_rows(self, count: int, *, invalid_every: int | None = None) -> Iterator[dict[str, str]]:
        """Yield CDR rows; optionally inject invalid rows for error-path tests."""
        for index in range(count):
            if invalid_every and index > 0 and index % invalid_every == 0:
                yield {"call_id": f"bad-{index}", "caller_number": "", "receiver_number": ""}
                continue
            call_time = self._start + timedelta(seconds=index)
            yield {
                "call_id": f"call-{index:010d}",
                "caller_number": self._shift_number(self._base_caller, index % 1000),
                "receiver_number": self._shift_number(self._base_receiver, index % 1000),
                "start_time": call_time.strftime("%Y-%m-%d %H:%M:%S"),
                "call_direction": "OUTBOUND" if index % 2 == 0 else "INBOUND",
            }

    def write_file(self, path: Path, count: int, *, invalid_every: int | None = None) -> int:
        """Stream-write a CDR CSV file; return rows written."""
        path.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=self.HEADER)
            writer.writeheader()
            for row in self.iter_rows(count, invalid_every=invalid_every):
                writer.writerow(row)
                written += 1
        return written

    @staticmethod
    def _shift_number(base: str, offset: int) -> str:
        prefix = base[:2]
        suffix = str((int(base[2:]) + offset) % 10_000_000).zfill(8)
        return f"{prefix}{suffix}"


class SmsCsvGenerator:
    """Write SMS CSV files row-by-row without loading all records in memory."""

    HEADER = (
        "sender_number",
        "recipient_number",
        "sent_date_time",
        "message_body",
        "message_direction",
    )

    def __init__(
        self,
        *,
        base_sender: str = "0503333333",
        base_recipient: str = "0504444444",
        start: datetime | None = None,
    ) -> None:
        self._base_sender = base_sender
        self._base_recipient = base_recipient
        self._start = start or datetime(2024, 6, 1, 0, 0, 0, tzinfo=UTC)

    def iter_rows(self, count: int) -> Iterator[dict[str, str]]:
        """Yield SMS rows."""
        for index in range(count):
            sent_time = self._start + timedelta(seconds=index)
            yield {
                "sender_number": CdrCsvGenerator._shift_number(self._base_sender, index % 500),
                "recipient_number": CdrCsvGenerator._shift_number(self._base_recipient, index % 500),
                "sent_date_time": sent_time.isoformat(),
                "message_body": f"benchmark message {index}",
                "message_direction": "OUTBOUND",
            }

    def write_file(self, path: Path, count: int) -> int:
        """Stream-write an SMS CSV file; return rows written."""
        path.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=self.HEADER)
            writer.writeheader()
            for row in self.iter_rows(count):
                writer.writerow(row)
                written += 1
        return written
