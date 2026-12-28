"""The identifier registry: the single place where IDs are assigned and frozen.

An identifier is derived from the source names only once, when a record is
first seen. From then on the build looks it up here. Renaming a location
means editing the ``source_*`` columns of its row; the ``id`` never changes.
See docs/identifiers.md.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from .errors import RegistryError
from .naming import slug

LEVELS = ("region", "district", "ward")
PREFIX = {"region": "REG", "district": "DIS", "ward": "WRD"}
ID_PATTERN = re.compile(r"^TZ-(REG|DIS|WRD)-[A-Z0-9]+(?:-[A-Z0-9]+)*$")
FIELDS = [
    "id",
    "level",
    "source_region",
    "source_district",
    "source_ward",
    "status",
    "since",
    "replaced_by",
]
STATUSES = ("active", "retired")

Key = tuple[str, str, str]


def make_key(level: str, region: str, district: str = "", ward: str = "") -> Key:
    if level == "region":
        return (region, "", "")
    if level == "district":
        return (region, district, "")
    return (region, district, ward)


def candidate_id(level: str, key: Key) -> str:
    """The identifier a brand-new record would be given."""
    parts = key[: LEVELS.index(level) + 1]
    slugs = [slug(part) for part in parts]
    if not all(slugs):
        raise RegistryError(f"cannot derive an identifier for {level} {key!r}: empty name part")
    return f"TZ-{PREFIX[level]}-" + "-".join(slugs)


class Registry:
    def __init__(self, entries: list[dict[str, str]] | None = None) -> None:
        self.entries: list[dict[str, str]] = []
        self._by_id: dict[str, dict[str, str]] = {}
        self._active: dict[tuple[str, Key], dict[str, str]] = {}
        for entry in entries or []:
            self._add(entry)

    def _add(self, entry: dict[str, str]) -> None:
        identifier, level, status = entry["id"], entry["level"], entry["status"]
        if level not in LEVELS:
            raise RegistryError(f"{identifier}: unknown level {level!r}")
        if status not in STATUSES:
            raise RegistryError(f"{identifier}: unknown status {status!r}")
        if not ID_PATTERN.match(identifier):
            raise RegistryError(f"malformed identifier {identifier!r}")
        if identifier.split("-")[1] != PREFIX[level]:
            raise RegistryError(f"{identifier}: prefix does not match level {level!r}")
        if identifier in self._by_id:
            raise RegistryError(f"identifier registered twice: {identifier}")
        key = (entry["source_region"], entry["source_district"], entry["source_ward"])
        if status == "active":
            if (level, key) in self._active:
                other = self._active[(level, key)]["id"]
                raise RegistryError(
                    f"{level} {key!r} is registered twice: {other} and {identifier}"
                )
            self._active[(level, key)] = entry
        self._by_id[identifier] = entry
        self.entries.append(entry)

    @classmethod
    def load(cls, path: Path) -> Registry:
        if not path.is_file():
            return cls()
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != FIELDS:
                raise RegistryError(f"{path}: unexpected columns {reader.fieldnames!r}")
            return cls(list(reader))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        ordered = sorted(self.entries, key=lambda e: (LEVELS.index(e["level"]), e["id"]))
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(ordered)

    def lookup(self, level: str, key: Key) -> str | None:
        entry = self._active.get((level, key))
        return entry["id"] if entry else None

    def mint(self, level: str, key: Key, since: str) -> str:
        """Assign an identifier to a record seen for the first time."""
        existing = self.lookup(level, key)
        if existing:
            return existing
        identifier = candidate_id(level, key)
        if identifier in self._by_id:
            raise RegistryError(
                f"cannot mint {identifier} for {level} {key!r}: already used by "
                f"{self._by_id[identifier]['source_region']!r}/"
                f"{self._by_id[identifier]['source_district']!r}/"
                f"{self._by_id[identifier]['source_ward']!r}. "
                "Add a row to the registry by hand with a distinct identifier."
            )
        self._add(
            {
                "id": identifier,
                "level": level,
                "source_region": key[0],
                "source_district": key[1],
                "source_ward": key[2],
                "status": "active",
                "since": since,
                "replaced_by": "",
            }
        )
        return identifier

    def active(self, level: str | None = None) -> dict[Key, str]:
        return {
            key: entry["id"]
            for (entry_level, key), entry in self._active.items()
            if level is None or entry_level == level
        }

    def active_entries(self) -> list[dict[str, str]]:
        return [e for e in self.entries if e["status"] == "active"]

    def __len__(self) -> int:
        return len(self.entries)
