"""Excel file parser — owned by Alpha agent.

S3 invariant: Never modify source files. Open with read_only=True only.
S5 invariant: Pass all cell values through sanitize_for_prompt() before sending to LLM.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import openpyxl

from shared.helpers import sanitize_for_prompt


class ExcelParseError(Exception):
    pass


class ExcelParser:
    """Read Excel (.xlsx/.xls/.csv) files and return row/column data."""

    SUPPORTED = {".xlsx", ".xls", ".csv"}

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"File not found: {self.path}")
        if self.path.suffix.lower() not in self.SUPPORTED:
            raise ExcelParseError(f"Unsupported format: {self.path.suffix}")

    def parse(self) -> dict[str, list[dict[str, str]]]:
        """Return dict of sheet_name -> list of row dicts (column: value)."""
        ext = self.path.suffix.lower()
        if ext == ".csv":
            return {"Sheet1": self._parse_csv()}
        return self._parse_xlsx()

    def _parse_xlsx(self) -> dict[str, list[dict[str, str]]]:
        wb = openpyxl.load_workbook(self.path, read_only=True, data_only=True)
        result: dict[str, list[dict[str, str]]] = {}
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                result[sheet_name] = []
                continue
            headers = [self._clean(c) for c in rows[0]]
            data: list[dict[str, str]] = []
            for row in rows[1:]:
                record = {
                    headers[i]: self._clean(cell)
                    for i, cell in enumerate(row)
                    if i < len(headers)
                }
                data.append(record)
            result[sheet_name] = data
        wb.close()
        return result

    def _parse_csv(self) -> list[dict[str, str]]:
        with self.path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            return [{k: self._clean(v) for k, v in row.items()} for row in reader]

    @staticmethod
    def _clean(value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip()

    def to_prompt_safe(self) -> dict[str, list[dict[str, str]]]:
        """Return prompt-safe data with sanitize_for_prompt() applied to all cell values (S5)."""
        raw = self.parse()
        return {
            sheet: [
                {k: sanitize_for_prompt(v) for k, v in row.items()}
                for row in rows
            ]
            for sheet, rows in raw.items()
        }
