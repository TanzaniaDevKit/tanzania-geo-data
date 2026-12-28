"""Record-level corrections.

Every decision that removes or merges a source row is declared in
data/corrections/corrections.json with a reason and its evidence. The build
refuses to handle such a row any other way.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .errors import CorrectionError

ACTIONS = ("collapse_duplicate", "quarantine")
REQUIRED = ("id", "action", "source_lines", "match", "reason", "evidence", "review_status")


@dataclass(frozen=True)
class Correction:
    id: str
    action: str
    source_lines: tuple[int, ...]
    match: tuple[str, str, str]
    reason: str
    evidence: str
    review_status: str

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "action": self.action,
            "source_lines": list(self.source_lines),
            "match": dict(zip(("region", "district", "ward"), self.match, strict=True)),
            "reason": self.reason,
            "evidence": self.evidence,
            "review_status": self.review_status,
        }


def parse_corrections(document: dict) -> list[Correction]:
    corrections: list[Correction] = []
    seen_ids: set[str] = set()
    seen_lines: dict[int, str] = {}
    for raw in document.get("corrections", []):
        missing = [field for field in REQUIRED if field not in raw]
        if missing:
            raise CorrectionError(f"correction {raw.get('id', '?')}: missing {missing}")
        if raw["action"] not in ACTIONS:
            raise CorrectionError(f"{raw['id']}: unknown action {raw['action']!r}")
        if raw["id"] in seen_ids:
            raise CorrectionError(f"correction id used twice: {raw['id']}")
        if not raw["reason"].strip() or not raw["evidence"].strip():
            raise CorrectionError(f"{raw['id']}: reason and evidence are mandatory")
        lines = tuple(raw["source_lines"])
        if not lines or lines != tuple(sorted(set(lines))):
            raise CorrectionError(f"{raw['id']}: source_lines must be sorted and unique")
        if raw["action"] == "collapse_duplicate" and len(lines) < 2:
            raise CorrectionError(f"{raw['id']}: a duplicate needs at least two source lines")
        for line in lines:
            if line in seen_lines:
                raise CorrectionError(
                    f"line {line} is claimed by both {seen_lines[line]} and {raw['id']}"
                )
            seen_lines[line] = raw["id"]
        seen_ids.add(raw["id"])
        match = raw["match"]
        corrections.append(
            Correction(
                id=raw["id"],
                action=raw["action"],
                source_lines=lines,
                match=(match["region"], match["district"], match["ward"]),
                reason=raw["reason"],
                evidence=raw["evidence"],
                review_status=raw["review_status"],
            )
        )
    return corrections


def load_corrections(path: Path) -> list[Correction]:
    if not path.is_file():
        return []
    return parse_corrections(json.loads(path.read_text(encoding="utf-8")))


@dataclass(frozen=True)
class NameOverride:
    """Publishes a different ``name`` for one record. Its identifier is unaffected."""

    id: str
    record_id: str
    name: str
    reason: str
    evidence: str
    review_status: str


OVERRIDE_REQUIRED = ("id", "record_id", "name", "reason", "evidence", "review_status")


def parse_name_overrides(document: dict) -> list[NameOverride]:
    overrides: list[NameOverride] = []
    seen_ids: set[str] = set()
    seen_records: set[str] = set()
    for raw in document.get("name_overrides", []):
        missing = [field for field in OVERRIDE_REQUIRED if field not in raw]
        if missing:
            raise CorrectionError(f"name override {raw.get('id', '?')}: missing {missing}")
        if raw["id"] in seen_ids:
            raise CorrectionError(f"name override id used twice: {raw['id']}")
        if raw["record_id"] in seen_records:
            raise CorrectionError(f"{raw['id']}: {raw['record_id']} already has an override")
        if not raw["reason"].strip() or not raw["evidence"].strip():
            raise CorrectionError(f"{raw['id']}: reason and evidence are mandatory")
        if not raw["name"] or raw["name"] != " ".join(raw["name"].split()):
            raise CorrectionError(f"{raw['id']}: name is empty or has stray whitespace")
        seen_ids.add(raw["id"])
        seen_records.add(raw["record_id"])
        overrides.append(NameOverride(**{field: raw[field] for field in OVERRIDE_REQUIRED}))
    return overrides


def load_name_overrides(path: Path) -> list[NameOverride]:
    if not path.is_file():
        return []
    return parse_name_overrides(json.loads(path.read_text(encoding="utf-8")))
