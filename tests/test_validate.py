"""The validator must pass on the real data and fail on each kind of damage."""

import json
from pathlib import Path

import pytest
from tzgeo import paths
from tzgeo.validate import validate


def failed(root: Path) -> set[str]:
    return {check.name for check in validate(root) if not check.passed}


def edit(root: Path, relative: str, change) -> None:
    path = root / relative
    records = json.loads(path.read_text(encoding="utf-8"))
    change(records)
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")


def test_real_dataset_passes_every_check(root):
    checks = validate(root)
    assert len(checks) == 12
    assert [c for c in checks if not c.passed] == []


def test_duplicate_identifier(repo_copy):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w[1].update(id=w[0]["id"]))
    assert "unique identifiers" in failed(repo_copy)


def test_malformed_identifier(repo_copy):
    edit(repo_copy, paths.REGIONS_JSON, lambda r: r[0].update(id="TZ-REG-arusha"))
    assert {"identifier format", "schema compliance"} <= failed(repo_copy)


def test_identifier_with_wrong_level_prefix(repo_copy):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w[0].update(id="TZ-DIS-ARUSHA-ARUMERU-AKHERI"))
    assert "identifier format" in failed(repo_copy)


@pytest.mark.parametrize("name", ["", " Akheri", "Akheri ", "A  B"])
def test_bad_names(repo_copy, name):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w[0].update(name=name))
    assert "required fields, no empty strings" in failed(repo_copy)


def test_missing_and_unknown_fields(repo_copy):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w[0].pop("region_id"))
    edit(repo_copy, paths.REGIONS_JSON, lambda r: r[0].update(population=1))
    assert "schema compliance" in failed(repo_copy)


def test_orphan_district(repo_copy):
    edit(repo_copy, paths.DISTRICTS_JSON,
         lambda d: d[0].update(region_id="TZ-REG-NOWHERE", parent_id="TZ-REG-NOWHERE"))
    assert "no orphan districts" in failed(repo_copy)


def test_orphan_ward(repo_copy):
    edit(repo_copy, paths.WARDS_JSON,
         lambda w: w[0].update(district_id="TZ-DIS-NOWHERE-X", parent_id="TZ-DIS-NOWHERE-X"))
    assert "no orphan wards" in failed(repo_copy)


def test_ward_region_must_agree_with_its_district(repo_copy):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w[0].update(region_id="TZ-REG-TANGA"))
    assert "no orphan wards" in failed(repo_copy)


def test_childless_district(repo_copy):
    def add(districts):
        districts.append({**districts[0], "id": "TZ-DIS-ARUSHA-EMPTY", "name": "Empty"})
    edit(repo_copy, paths.DISTRICTS_JSON, add)
    assert "no childless regions or districts" in failed(repo_copy)


def test_duplicate_sibling_name_ignoring_case_and_apostrophes(repo_copy):
    def clash(wards):
        wards[1]["name"] = wards[0]["name"].upper()
    edit(repo_copy, paths.WARDS_JSON, clash)
    assert "no duplicate records" in failed(repo_copy)


def test_removed_record(repo_copy):
    edit(repo_copy, paths.WARDS_JSON, lambda w: w.pop(100))
    assert {"identifier registry matches the dataset", "metadata counts and checksums",
            "sorted and mutually consistent files"} <= failed(repo_copy)


def test_silently_modified_record(repo_copy):
    path = repo_copy / paths.WARDS_JSON
    path.write_text(path.read_text(encoding="utf-8").replace('"Akheri"', '"Akeri"'),
                    encoding="utf-8")
    assert {"metadata counts and checksums",
            "sorted and mutually consistent files"} <= failed(repo_copy)


def test_unsorted_file(repo_copy):
    edit(repo_copy, paths.REGIONS_JSON, lambda r: r.reverse())
    assert "sorted and mutually consistent files" in failed(repo_copy)


def test_modified_source_file(repo_copy):
    source = repo_copy / paths.SOURCE_CSV
    source.write_bytes(source.read_bytes().replace(b"AKHERI", b"AKHERY"))
    assert "source provenance" in failed(repo_copy)


def test_missing_provenance_field(repo_copy):
    edit(repo_copy, paths.SOURCES, lambda s: s["sources"][0].update(origin=""))
    assert "source provenance" in failed(repo_copy)


def test_unregistered_record(repo_copy):
    path = repo_copy / paths.REGISTRY
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(line for line in lines
                            if not line.startswith("TZ-WRD-ARUSHA-ARUMERU-AKHERI,")),
                    encoding="utf-8")
    assert "identifier registry matches the dataset" in failed(repo_copy)
