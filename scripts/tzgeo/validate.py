"""Validation of the generated dataset.

Every check is independent and reports its own result, so one failure never
hides another. Requires the ``jsonschema`` package for the schema check.
"""

from __future__ import annotations

import csv
import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .naming import search_key
from .registry import ID_PATTERN, PREFIX, Registry

SCHEMA_FOR = {
    paths.REGIONS_JSON: "region.schema.json",
    paths.DISTRICTS_JSON: "district.schema.json",
    paths.WARDS_JSON: "ward.schema.json",
    paths.LOCATIONS_JSON: "location.schema.json",
}
REQUIRED_SOURCE_FIELDS = ("id", "filename", "path", "sha256", "received_date",
                          "description", "origin", "license", "official")


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    details: tuple[str, ...] = ()


def _load(root: Path, relative: str):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def _result(name: str, problems: list[str]) -> Check:
    return Check(name, not problems, tuple(problems[:20]) + (
        (f"... and {len(problems) - 20} more",) if len(problems) > 20 else ()))


def _schema_validators(root: Path):
    from jsonschema import Draft202012Validator
    from referencing import Registry as SchemaRegistry
    from referencing import Resource

    documents = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((root / paths.SCHEMA_DIR).glob("*.schema.json"))
    }
    registry = SchemaRegistry().with_resources(
        (name, Resource.from_contents(document)) for name, document in documents.items()
    )
    for document in documents.values():
        Draft202012Validator.check_schema(document)
    return {name: Draft202012Validator(document, registry=registry)
            for name, document in documents.items()}


def check_schemas(root: Path) -> Check:
    try:
        validators = _schema_validators(root)
    except ImportError:
        return Check("schema compliance", False,
                     ("the 'jsonschema' package is not installed "
                      "(pip install -r requirements-dev.txt)",))
    problems: list[str] = []
    for relative, schema in SCHEMA_FOR.items():
        for index, record in enumerate(_load(root, relative)):
            for error in validators[schema].iter_errors(record):
                problems.append(f"{relative}[{index}] {record.get('id', '?')}: {error.message}")
    for error in validators["dataset.schema.json"].iter_errors(_load(root, paths.DATASET)):
        problems.append(f"{paths.DATASET}: {'/'.join(map(str, error.path))}: {error.message}")
    return _result("schema compliance", problems)


def validate(root: Path) -> list[Check]:
    regions = _load(root, paths.REGIONS_JSON)
    districts = _load(root, paths.DISTRICTS_JSON)
    wards = _load(root, paths.WARDS_JSON)
    locations = _load(root, paths.LOCATIONS_JSON)
    dataset = _load(root, paths.DATASET)
    sources = _load(root, paths.SOURCES)
    everything = [*regions, *districts, *wards]
    by_id = {record["id"]: record for record in everything}
    checks: list[Check] = [check_schemas(root)]

    # -- identifiers ---------------------------------------------------------
    duplicates = [i for i, n in Counter(r["id"] for r in everything).items() if n > 1]
    checks.append(_result("unique identifiers", [f"duplicate id {i}" for i in duplicates]))

    problems = []
    for record in everything:
        identifier = record.get("id", "")
        if not ID_PATTERN.match(identifier):
            problems.append(f"malformed id {identifier!r}")
        elif identifier.split("-")[1] != PREFIX.get(record.get("level"), ""):
            problems.append(f"{identifier}: prefix does not match level {record.get('level')!r}")
    checks.append(_result("identifier format", problems))

    # -- required fields and clean strings -----------------------------------
    problems = []
    for record in everything:
        for field, value in record.items():
            if field == "parent_id" and record["level"] == "region":
                if value is not None:
                    problems.append(f"{record['id']}: region parent_id must be null")
                continue
            if not isinstance(value, str) or value == "":
                problems.append(f"{record['id']}: {field} is empty or not a string")
            elif value != value.strip() or "  " in value:
                problems.append(f"{record['id']}: {field} has stray whitespace")
            elif value != unicodedata.normalize("NFC", value):
                problems.append(f"{record['id']}: {field} is not NFC-normalised")
    checks.append(_result("required fields, no empty strings", problems))

    # -- hierarchy -----------------------------------------------------------
    region_ids = {r["id"] for r in regions}
    district_region = {d["id"]: d.get("region_id") for d in districts}
    problems = [f"{d['id']}: region {d.get('region_id')} does not exist"
                for d in districts if d.get("region_id") not in region_ids]
    problems += [f"{d['id']}: parent_id differs from region_id"
                 for d in districts if d.get("parent_id") != d.get("region_id")]
    checks.append(_result("no orphan districts", problems))

    problems = []
    for ward in wards:
        district_id = ward.get("district_id")
        if district_id not in district_region:
            problems.append(f"{ward['id']}: district {district_id} does not exist")
        elif ward.get("region_id") != district_region[district_id]:
            problems.append(f"{ward['id']}: region_id disagrees with its district's region")
        if ward.get("parent_id") != district_id:
            problems.append(f"{ward['id']}: parent_id differs from district_id")
    checks.append(_result("no orphan wards", problems))

    children = Counter(record["parent_id"] for record in everything if record["parent_id"])
    problems = [f"{record['id']} has no children"
                for record in [*regions, *districts] if not children[record["id"]]]
    checks.append(_result("no childless regions or districts", problems))

    # -- duplicates ----------------------------------------------------------
    siblings: dict[tuple, list[str]] = defaultdict(list)
    for record in everything:
        siblings[(record["level"], record["parent_id"], search_key(record["name"]))].append(
            record["id"])
    problems = [f"same name under one parent: {', '.join(ids)}"
                for ids in siblings.values() if len(ids) > 1]
    checks.append(_result("no duplicate records", problems))

    # -- ordering and file consistency ---------------------------------------
    problems = [f"{relative} is not sorted by id"
                for relative, records in ((paths.REGIONS_JSON, regions),
                                          (paths.DISTRICTS_JSON, districts),
                                          (paths.WARDS_JSON, wards))
                if [r["id"] for r in records] != sorted(r["id"] for r in records)]
    if locations != everything:
        problems.append(f"{paths.LOCATIONS_JSON} differs from regions + districts + wards")
    for relative, records in ((paths.REGIONS_CSV, regions), (paths.DISTRICTS_CSV, districts),
                              (paths.WARDS_CSV, wards)):
        with (root / relative).open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        if [(row["id"], row["name"]) for row in rows] != [(r["id"], r["name"]) for r in records]:
            problems.append(f"{relative} differs from its JSON counterpart")
        for row in rows:
            for column in ("region", "district"):
                if f"{column}_id" not in row:
                    continue
                parent = by_id.get(row[f"{column}_id"])
                if parent is None or row[f"{column}_name"] != parent["name"]:
                    problems.append(f"{relative}: wrong {column}_name for {row['id']}")
    checks.append(_result("sorted and mutually consistent files", problems))

    # -- metadata ------------------------------------------------------------
    counts = {"regions": len(regions), "districts": len(districts), "wards": len(wards)}
    counts["total"] = sum(counts.values())
    problems = [] if dataset["record_counts"] == counts else [
        f"dataset.json says {dataset['record_counts']}, files contain {counts}"]
    for relative, entry in dataset["files"].items():
        actual = hashlib.sha256((root / relative).read_bytes()).hexdigest()
        if actual != entry["sha256"]:
            problems.append(f"{relative}: checksum differs from dataset.json")
    if set(dataset["files"]) != set(paths.DATA_FILES):
        problems.append("dataset.json does not list exactly the generated data files")
    if dataset["data_quality"]["unresolved_errors"]:
        problems.append("the data-quality report lists unresolved errors")
    checks.append(_result("metadata counts and checksums", problems))

    # -- provenance ----------------------------------------------------------
    problems = []
    for source in sources["sources"]:
        missing = [f for f in REQUIRED_SOURCE_FIELDS if source.get(f) in (None, "")]
        if missing:
            problems.append(f"{source.get('id', '?')}: missing {missing}")
        path = root / source["path"]
        if not path.is_file():
            problems.append(f"{source['path']}: source file is missing")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            problems.append(f"{source['path']}: source file differs from its pinned checksum")
    pinned = {source["path"]: source["sha256"] for source in sources["sources"]}
    if pinned.get(dataset["source"]["path"]) != dataset["source"]["sha256"]:
        problems.append("dataset.json and sources.json disagree about the source checksum")
    if dataset["source"]["official"] is not False and not dataset["source"].get("origin"):
        problems.append("a source is marked official without a documented origin")
    checks.append(_result("source provenance", problems))

    # -- registry ------------------------------------------------------------
    registry = Registry.load(root / paths.REGISTRY)
    active = {entry["id"] for entry in registry.active_entries()}
    problems = [f"{i} is published but not registered" for i in sorted(set(by_id) - active)]
    problems += [f"{i} is registered as active but not published"
                 for i in sorted(active - set(by_id))]
    for entry in registry.entries:
        if entry["status"] == "retired" and entry["id"] in by_id:
            problems.append(f"{entry['id']} is retired but still published")
        if entry["replaced_by"] and entry["replaced_by"] not in {e["id"] for e in registry.entries}:
            problems.append(f"{entry['id']}: replaced_by points to an unknown identifier")
    checks.append(_result("identifier registry matches the dataset", problems))
    return checks
