"""Shared streaming Excel reader for ETL plugins."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from acip.modules.etl.domain.plugins.interfaces import ImportSource
from acip.shared_kernel.domain.exceptions import ValidationError


def _normalize_cell(value: object | None) -> str | None:
    """Convert Excel cell values to strings expected by validators."""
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
    text = str(value).strip()
    return text or None


def iter_excel_batches(
    source: ImportSource,
    batch_size: int,
) -> Iterator[list[dict[str, Any]]]:
    """Stream Excel rows as dict batches using read-only mode."""
    path = Path(source.location)
    if not path.is_file():
        raise ValidationError(f"Excel file not found: {source.location}")

    sheet_name = source.options.get("sheet_name")
    header_row = int(source.options.get("header_row", "1"))

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name:
            if sheet_name not in workbook.sheetnames:
                raise ValidationError(f"Excel sheet not found: {sheet_name}")
            worksheet = workbook[sheet_name]
        else:
            worksheet = workbook.active
            if worksheet is None:
                raise ValidationError(f"Excel workbook has no active sheet: {source.location}")

        headers: list[str] | None = None
        batch: list[dict[str, Any]] = []

        for row_index, row in enumerate(worksheet.iter_rows(values_only=True), start=1):
            if row_index < header_row:
                continue

            if row_index == header_row:
                headers = [
                    str(cell).strip() if cell is not None else f"column_{column_index}"
                    for column_index, cell in enumerate(row)
                ]
                continue

            if headers is None:
                raise ValidationError("Excel header row missing or invalid")

            if all(cell is None or str(cell).strip() == "" for cell in row):
                continue

            record: dict[str, Any] = {}
            for column_index, key in enumerate(headers):
                cell = row[column_index] if column_index < len(row) else None
                record[key] = _normalize_cell(cell)

            batch.append(record)
            if len(batch) >= batch_size:
                yield batch
                batch = []

        if batch:
            yield batch
    finally:
        workbook.close()
