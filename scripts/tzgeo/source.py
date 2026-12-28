"""Reading the source CSV exactly as supplied."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

from .errors import SourceError

EXPECTED_HEADER = ["region", "district", "ward"]


@dataclass(frozen=True)
class SourceRow:
    """One data row of the source file. Values are verbatim, never trimmed."""

    line: int
    region: str
    district: str
    ward: str

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.region, self.district, self.ward)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path: Path) -> list[SourceRow]:
    """Return every data row with its 1-based line number in the file."""
    if not path.is_file():
        raise SourceError(f"source file not found: {path}")
    rows: list[SourceRow] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            raise SourceError(f"source file is empty: {path}") from None
        if header != EXPECTED_HEADER:
            raise SourceError(f"unexpected header {header!r}; expected {EXPECTED_HEADER!r}")
        for record in reader:
            if len(record) != 3:
                raise SourceError(
                    f"line {reader.line_num}: expected 3 fields, found {len(record)}: {record!r}"
                )
            rows.append(SourceRow(reader.line_num, *record))
    return rows
