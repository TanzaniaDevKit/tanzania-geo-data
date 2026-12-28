"""Deterministic file writers. No timestamps, stable ordering, LF endings."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path


def records_to_json(records: list[dict]) -> str:
    """A JSON array with one record per line, so that diffs stay readable."""
    if not records:
        return "[]\n"
    lines = [json.dumps(record, ensure_ascii=False) for record in records]
    return "[\n" + ",\n".join(lines) + "\n]\n"


def document_to_json(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def rows_to_csv(header: list[str], rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
