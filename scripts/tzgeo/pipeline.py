"""Source rows -> canonical records.

``assemble`` is pure (no file access) so it can be tested on small inputs.
``build`` wires it to the repository files.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .audit import audit_source
from .corrections import Correction, NameOverride, load_corrections, load_name_overrides
from .errors import BuildError, CorrectionError, SourceError
from .jsonio import document_to_json, records_to_json, rows_to_csv, write_text
from .naming import display_name, normalize_apostrophes
from .registry import Registry, make_key
from .report import quality_report, render_markdown
from .source import SourceRow, read_rows, sha256_file

COUNTRY_CODE = "TZ"


@dataclass
class Assembly:
    regions: list[dict]
    districts: list[dict]
    wards: list[dict]
    quarantined: list[dict] = field(default_factory=list)
    collapsed: list[dict] = field(default_factory=list)
    source_names: dict[str, str] = field(default_factory=dict)
    name_overrides: list[dict] = field(default_factory=list)

    @property
    def locations(self) -> list[dict]:
        return [*self.regions, *self.districts, *self.wards]


def _apply_corrections(
    rows: list[SourceRow], corrections: list[Correction]
) -> tuple[list[SourceRow], list[dict], list[dict]]:
    by_line = {row.line: row for row in rows}
    lines_by_key: dict[tuple[str, str, str], list[int]] = {}
    for row in rows:
        lines_by_key.setdefault(row.key, []).append(row.line)

    quarantine: dict[int, Correction] = {}
    collapse: dict[tuple[str, str, str], Correction] = {}
    for correction in corrections:
        for line in correction.source_lines:
            row = by_line.get(line)
            if row is None or row.key != correction.match:
                found = row.key if row else None
                raise CorrectionError(
                    f"{correction.id}: line {line} holds {found!r}, not {correction.match!r}. "
                    "The correction is stale."
                )
        if correction.action == "quarantine":
            for line in correction.source_lines:
                quarantine[line] = correction
        else:
            if list(correction.source_lines) != lines_by_key[correction.match]:
                raise CorrectionError(
                    f"{correction.id}: must list every occurrence "
                    f"{lines_by_key[correction.match]}, lists {list(correction.source_lines)}"
                )
            collapse[correction.match] = correction

    kept: list[SourceRow] = []
    quarantined: list[dict] = []
    collapsed: list[dict] = []
    first_seen: dict[tuple[str, str, str], int] = {}
    for row in rows:
        record = {"region": row.region, "district": row.district, "ward": row.ward}
        if row.line in quarantine:
            quarantined.append(
                {"line": row.line, "record": record, "correction": quarantine[row.line].id}
            )
            continue
        empty = [name for name, value in record.items() if value.strip() == ""]
        if empty:
            raise BuildError(
                f"line {row.line}: empty {', '.join(empty)} in {row.key!r}. "
                f"Add a documented correction to {paths.CORRECTIONS}."
            )
        if row.key in first_seen:
            correction = collapse.get(row.key)
            if correction is None:
                raise BuildError(
                    f"line {row.line}: duplicate of line {first_seen[row.key]} {row.key!r}. "
                    f"Add a documented correction to {paths.CORRECTIONS}."
                )
            collapsed.append(
                {"line": row.line, "kept_line": first_seen[row.key], "record": record,
                 "correction": correction.id}
            )
            continue
        first_seen[row.key] = row.line
        kept.append(row)
    return kept, quarantined, collapsed


def assemble(
    rows: list[SourceRow],
    corrections: list[Correction],
    registry: Registry,
    *,
    name_overrides: list[NameOverride] | None = None,
    mint: bool = False,
    since: str = "0.0.0",
) -> Assembly:
    kept, quarantined, collapsed = _apply_corrections(rows, corrections)

    present: dict[str, set] = {"region": set(), "district": set(), "ward": set()}
    for row in kept:
        present["region"].add(make_key("region", row.region))
        present["district"].add(make_key("district", row.region, row.district))
        present["ward"].add(make_key("ward", row.region, row.district, row.ward))

    def resolve(level: str, key: tuple[str, str, str]) -> str:
        identifier = registry.lookup(level, key)
        if identifier:
            return identifier
        if mint:
            return registry.mint(level, key, since)
        raise BuildError(
            f"{level} {key!r} has no registered identifier. If it is new, run "
            "`build_dataset.py --mint-ids`. If it was renamed, edit its row in "
            f"{paths.REGISTRY} instead, so that it keeps its identifier."
        )

    ids = {
        level: {key: resolve(level, key) for key in sorted(keys)}
        for level, keys in present.items()
    }

    # A registered record that vanished from the source must be retired on purpose.
    for level, keys in present.items():
        for key, identifier in registry.active(level).items():
            if key not in keys:
                raise BuildError(
                    f"{identifier} ({level} {key!r}) is registered but absent from the "
                    f"source. Records are never dropped silently: mark it 'retired' in "
                    f"{paths.REGISTRY}, or fix its source_* columns if it was renamed."
                )

    source_names: dict[str, str] = {}
    regions, districts, wards = [], [], []
    for key, identifier in ids["region"].items():
        source_names[identifier] = key[0]
        regions.append({
            "id": identifier, "name": display_name(key[0]), "level": "region",
            "country_code": COUNTRY_CODE, "parent_id": None,
        })
    for key, identifier in ids["district"].items():
        region_id = ids["region"][make_key("region", key[0])]
        source_names[identifier] = key[1]
        districts.append({
            "id": identifier, "name": display_name(key[1]), "level": "district",
            "country_code": COUNTRY_CODE, "parent_id": region_id, "region_id": region_id,
        })
    for key, identifier in ids["ward"].items():
        region_id = ids["region"][make_key("region", key[0])]
        district_id = ids["district"][make_key("district", key[0], key[1])]
        source_names[identifier] = key[2]
        wards.append({
            "id": identifier, "name": display_name(key[2]), "level": "ward",
            "country_code": COUNTRY_CODE, "parent_id": district_id,
            "district_id": district_id, "region_id": region_id,
        })
    for records in (regions, districts, wards):
        records.sort(key=lambda record: record["id"])

    by_id = {record["id"]: record for record in (*regions, *districts, *wards)}
    applied: list[dict] = []
    for override in name_overrides or []:
        record = by_id.get(override.record_id)
        if record is None:
            raise CorrectionError(
                f"{override.id}: {override.record_id} is not a published record. "
                "The name override is stale."
            )
        applied.append({
            "id": override.id, "record_id": override.record_id,
            "source_name": source_names[override.record_id],
            "name_by_rules": record["name"], "name": override.name,
            "reason": override.reason, "evidence": override.evidence,
            "review_status": override.review_status,
        })
        record["name"] = override.name
    return Assembly(regions, districts, wards, quarantined, collapsed, source_names, applied)


def _csv_exports(assembly: Assembly) -> dict[str, str]:
    name = {record["id"]: record["name"] for record in assembly.locations}
    return {
        paths.REGIONS_CSV: rows_to_csv(
            ["id", "name"], [[r["id"], r["name"]] for r in assembly.regions]),
        paths.DISTRICTS_CSV: rows_to_csv(
            ["id", "name", "region_id", "region_name"],
            [[d["id"], d["name"], d["region_id"], name[d["region_id"]]]
             for d in assembly.districts]),
        paths.WARDS_CSV: rows_to_csv(
            ["id", "name", "district_id", "district_name", "region_id", "region_name"],
            [[w["id"], w["name"], w["district_id"], name[w["district_id"]],
              w["region_id"], name[w["region_id"]]] for w in assembly.wards]),
    }


def _transformations(assembly: Assembly) -> list[dict]:
    apostrophe, cased, connectives = [], 0, []
    overridden = {entry["record_id"] for entry in assembly.name_overrides}
    for record in assembly.locations:
        if record["id"] in overridden:
            continue
        source = assembly.source_names[record["id"]]
        if normalize_apostrophes(source) != source:
            apostrophe.append({"id": record["id"], "source_name": source,
                               "name": record["name"]})
        if record["name"] != normalize_apostrophes(source):
            cased += 1
        words = record["name"].split(" ")
        if any(word.islower() and word.isalpha() for word in words[1:-1]):
            connectives.append({"id": record["id"], "source_name": source,
                                "name": record["name"]})
    return [
        {"id": "T-APOSTROPHE",
         "description": "Typographic quotes (U+2018, U+2019) replaced by the ASCII "
                        "apostrophe (U+0027).",
         "affected_count": len(apostrophe), "affected": apostrophe},
        {"id": "T-WHITESPACE",
         "description": "Leading and trailing whitespace removed; internal runs collapsed.",
         "affected_count": sum(
             1 for r in assembly.locations
             if " ".join(assembly.source_names[r["id"]].split())
             != assembly.source_names[r["id"]]),
         "affected": []},
        {"id": "T-CASE",
         "description": "Display casing applied to every name. The verbatim source "
                        f"value of each record is kept in {paths.REGISTRY}.",
         "affected_count": cased,
         "names_with_lowercase_connectives": connectives},
    ]


def build(root: Path, out_root: Path | None = None, *, mint: bool = False) -> dict:
    """Generate every output file. Returns a short summary.

    Inputs are always read from ``root``. Outputs go to ``out_root`` (defaults
    to ``root``), which lets ``--check`` build into a scratch directory.
    """
    out_root = out_root or root
    release = json.loads((root / paths.RELEASE).read_text(encoding="utf-8"))
    sources = json.loads((root / paths.SOURCES).read_text(encoding="utf-8"))
    source_path = root / paths.SOURCE_CSV
    pinned = next(s for s in sources["sources"] if s["path"] == paths.SOURCE_CSV)
    actual_sha = sha256_file(source_path)
    if actual_sha != pinned["sha256"]:
        raise SourceError(
            f"{paths.SOURCE_CSV} does not match its pinned checksum.\n"
            f"  pinned: {pinned['sha256']}\n  actual: {actual_sha}\n"
            "The source file is immutable. Record changes as corrections, or register "
            "a new source file."
        )

    rows = read_rows(source_path)
    corrections = load_corrections(root / paths.CORRECTIONS)
    registry = Registry.load(root / paths.REGISTRY)
    registered_before = len(registry)
    assembly = assemble(rows, corrections, registry, mint=mint,
                        name_overrides=load_name_overrides(root / paths.CORRECTIONS),
                        since=release["dataset_version"])
    if mint and len(registry) != registered_before:
        registry.save(root / paths.REGISTRY)

    outputs: dict[str, str] = {
        paths.REGIONS_JSON: records_to_json(assembly.regions),
        paths.DISTRICTS_JSON: records_to_json(assembly.districts),
        paths.WARDS_JSON: records_to_json(assembly.wards),
        paths.LOCATIONS_JSON: records_to_json(assembly.locations),
        **_csv_exports(assembly),
    }

    audit = audit_source(source_path, paths.SOURCE_CSV)
    quality = quality_report(
        release=release, audit=audit, assembly=assembly, corrections=corrections,
        transformations=_transformations(assembly),
    )
    outputs[paths.SOURCE_AUDIT] = document_to_json(audit)
    outputs[paths.QUALITY_JSON] = document_to_json(quality)
    outputs[paths.QUALITY_MD] = render_markdown(quality)

    counts = {"regions": len(assembly.regions), "districts": len(assembly.districts),
              "wards": len(assembly.wards)}
    counts["total"] = sum(counts.values())
    dataset = {
        "name": release["name"],
        "dataset_version": release["dataset_version"],
        "schema_version": release["schema_version"],
        "release_status": release["release_status"],
        "country_code": release["country_code"],
        "levels": ["region", "district", "ward"],
        "import_date": release["import_date"],
        "last_updated": release["last_updated"],
        "source": {
            "id": pinned["id"],
            "filename": pinned["filename"],
            "path": pinned["path"],
            "sha256": pinned["sha256"],
            "description": pinned["description"],
            "origin": pinned["origin"],
            "official": pinned["official"],
        },
        "license": release["license"],
        "attribution": release["attribution"],
        "record_counts": counts,
        "data_quality": quality["summary"],
        "files": {
            path: {"sha256": hashlib.sha256(outputs[path].encode("utf-8")).hexdigest(),
                   "bytes": len(outputs[path].encode("utf-8"))}
            for path in paths.DATA_FILES
        },
    }
    outputs[paths.DATASET] = document_to_json(dataset)

    for relative, text in outputs.items():
        write_text(out_root / relative, text)
    return {"record_counts": counts, "registry_entries": len(registry),
            "minted": len(registry) - registered_before, "files": sorted(outputs)}
