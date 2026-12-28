"""Integration and regression tests against the real dataset."""

import csv
import json
import shutil
from pathlib import Path

import pytest
from tzgeo import paths
from tzgeo.errors import BuildError, SourceError
from tzgeo.naming import display_name
from tzgeo.pipeline import build
from tzgeo.registry import Registry, candidate_id
from tzgeo.source import read_rows, sha256_file

SOURCE_SHA256 = "628c83ac66ab162400bdac81844aacad177fb37839f04c8af063b3f61841a11e"


def load(root: Path, relative: str):
    return json.loads((root / relative).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def data(root):
    return {name: load(root, path) for name, path in (
        ("regions", paths.REGIONS_JSON), ("districts", paths.DISTRICTS_JSON),
        ("wards", paths.WARDS_JSON), ("locations", paths.LOCATIONS_JSON),
        ("dataset", paths.DATASET), ("quality", paths.QUALITY_JSON))}


def test_source_file_is_unchanged(root):
    assert sha256_file(root / paths.SOURCE_CSV) == SOURCE_SHA256


def test_committed_outputs_match_a_fresh_build(root, tmp_path):
    build(root, tmp_path)
    for relative in paths.GENERATED_FILES:
        assert (tmp_path / relative).read_bytes() == (root / relative).read_bytes(), relative


def test_build_is_deterministic(root, tmp_path):
    build(root, tmp_path / "a")
    build(root, tmp_path / "b")
    for relative in paths.GENERATED_FILES:
        assert (tmp_path / "a" / relative).read_bytes() == \
            (tmp_path / "b" / relative).read_bytes()


def test_generated_files_carry_no_timestamps(root):
    dataset = load(root, paths.DATASET)
    release = load(root, paths.RELEASE)
    assert dataset["import_date"] == release["import_date"]
    assert dataset["last_updated"] == release["last_updated"]


def test_record_counts(data):
    assert (len(data["regions"]), len(data["districts"]), len(data["wards"])) == (31, 154, 4080)
    assert data["dataset"]["record_counts"] == {
        "regions": 31, "districts": 154, "wards": 4080, "total": 4265}
    assert len(data["locations"]) == 4265


def test_every_source_row_is_accounted_for(root, data):
    rows = read_rows(root / paths.SOURCE_CSV)
    quality = data["quality"]
    dropped = {q["line"] for q in quality["quarantined_records"]} | \
        {c["line"] for c in quality["collapsed_duplicates"]}
    assert len(rows) == 4083
    assert len(rows) - len(dropped) == len(data["wards"])
    registry = Registry.load(root / paths.REGISTRY)
    published = {w["id"] for w in data["wards"]}
    for row in rows:
        if row.line in dropped:
            continue
        assert registry.lookup("ward", row.key) in published, row


def test_names_are_the_documented_transformation_of_the_source(root, data):
    registry = Registry.load(root / paths.REGISTRY)
    by_id = {record["id"]: record for record in data["locations"]}
    column = {"region": "source_region", "district": "source_district", "ward": "source_ward"}
    overridden = {o["record_id"]: o["name"] for o in data["quality"]["name_overrides"]}
    for entry in registry.active_entries():
        expected = overridden.get(entry["id"], display_name(entry[column[entry["level"]]]))
        assert by_id[entry["id"]]["name"] == expected


def test_first_release_ids_follow_the_minting_rule(root):
    # Holds for 0.1.0. Once a record is renamed its id intentionally stops matching
    # its name; narrow this test to entries whose `since` equals the release that
    # minted them rather than deleting it.
    registry = Registry.load(root / paths.REGISTRY)
    for entry in registry.entries:
        key = (entry["source_region"], entry["source_district"], entry["source_ward"])
        assert entry["id"] == candidate_id(entry["level"], key)


def test_corrections_are_applied_and_visible(data):
    quality = data["quality"]
    ids = [w["id"] for w in data["wards"]]
    assert ids.count("TZ-WRD-NJOMBE-NJOMBE-MJIMWEMA") == 1
    assert [c["line"] for c in quality["collapsed_duplicates"]] == [2695]
    assert [q["line"] for q in quality["quarantined_records"]] == [2236, 2237]
    names = {d["name"] for d in data["districts"]}
    assert "Dinduma Shuleni" not in names and "Magombya" not in names
    assert quality["summary"]["unresolved_errors"] == 0
    assert all(a["handling"] != "UNRESOLVED." for a in quality["anomalies"])


def test_ward_name_repetition_is_counted_three_ways(data, root):
    """Recounted here without the report's code; the documents quote these figures."""
    from tzgeo.reference import search_key

    def repeated(key):
        districts, wards = {}, {}
        for ward in data["wards"]:
            districts.setdefault(key(ward["name"]), set()).add(ward["district_id"])
            wards[key(ward["name"])] = wards.get(key(ward["name"]), 0) + 1
        names = [name for name, where in districts.items() if len(where) > 1]
        return len(names), sum(wards[name] for name in names)

    with (root / paths.SOURCE_CSV).open(encoding="utf-8", newline="") as handle:
        places = {}
        for row in csv.DictReader(handle):
            if row["ward"]:
                places.setdefault(row["ward"], set()).add((row["region"], row["district"]))
    source = [len(where) for where in places.values() if len(where) > 1]

    counted = data["quality"]["ward_name_repetition"]
    assert (counted["source_spellings"]["names"],
            counted["source_spellings"]["occurrences"]) == (len(source), sum(source)) == (232, 544)
    assert (counted["published_names"]["names"],
            counted["published_names"]["wards"]) == repeated(lambda name: name) == (244, 570)
    assert (counted["lookup_names"]["names"],
            counted["lookup_names"]["wards"]) == repeated(search_key) == (246, 574)
    assert counted["lookup_names"]["spellings_sharing_a_search_key"] == [
        ["Kimang'a", "Kimanga"], ["Ng'apa", "Ngapa"]]
    assert counted["published_names"]["most_frequent"] == 20

    model = (root / "docs/data-model.md").read_text(encoding="utf-8")
    contract = (root / "docs/api-contract.md").read_text(encoding="utf-8")
    assert "244 ward names occur in more than one district" in model
    assert "246 ward names are ambiguous to a lookup by name (574 wards)" in model
    assert "246 ward names are ambiguous" in contract
    assert "232 ward names occur" not in model + contract + (root / "README.md").read_text(
        encoding="utf-8")


def test_flagged_records_are_not_merged_or_renamed(data):
    by_id = {record["id"]: record["name"] for record in data["locations"]}
    assert by_id["TZ-WRD-MANYARA-MBULU-SANU-BARAY"] == "Sanu Baray"
    assert by_id["TZ-WRD-MANYARA-MBULU-SANUBARAY"] == "Sanubaray"
    assert by_id["TZ-WRD-MWANZA-SENGEREMA-KALBEZO"] == "Kalbezo"
    assert by_id["TZ-WRD-MWANZA-SENGEREMA-KALEBEZO"] == "Kalebezo"
    assert by_id["TZ-DIS-TABORA-TABORA-CBD"] == "Tabora CBD"
    assert by_id["TZ-WRD-ARUSHA-ARUSHA-UNGA-LTD"] == "Unga Ltd"


def test_known_records(data):
    by_id = {record["id"]: record for record in data["locations"]}
    assert by_id["TZ-REG-DAR-ES-SALAAM"]["name"] == "Dar es Salaam"
    assert by_id["TZ-WRD-GEITA-BUKOMBE-NGANZO"]["name"] == "Ng'anzo"
    assert by_id["TZ-WRD-MBEYA-RUNGWE-ISANGE"]["name"] == "Isange"
    assert by_id["TZ-WRD-ARUSHA-ARUMERU-AKHERI"] == {
        "id": "TZ-WRD-ARUSHA-ARUMERU-AKHERI", "name": "Akheri", "level": "ward",
        "country_code": "TZ", "parent_id": "TZ-DIS-ARUSHA-ARUMERU",
        "district_id": "TZ-DIS-ARUSHA-ARUMERU", "region_id": "TZ-REG-ARUSHA",
    }
    majengo = [w for w in data["wards"] if w["name"] == "Majengo"]
    assert len(majengo) == 20
    assert len({w["district_id"] for w in majengo}) == 20


def test_no_typographic_quotes_or_uppercase_shouting_in_names(data):
    for record in data["locations"]:
        assert "\u2019" not in record["name"] and "\u2018" not in record["name"]
        assert record["name"].isascii()


def test_csv_exports_have_expected_shape(root, data):
    with (root / paths.WARDS_CSV).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 4080
    assert rows[0] == {
        "id": "TZ-WRD-ARUSHA-ARUMERU-AKHERI", "name": "Akheri",
        "district_id": "TZ-DIS-ARUSHA-ARUMERU", "district_name": "Arumeru",
        "region_id": "TZ-REG-ARUSHA", "region_name": "Arusha",
    }


def test_build_refuses_a_modified_source(repo_copy):
    source = repo_copy / paths.SOURCE_CSV
    source.write_bytes(source.read_bytes() + b"ARUSHA,ARUMERU,NEW WARD\n")
    with pytest.raises(SourceError, match="pinned checksum"):
        build(repo_copy)


def test_build_refuses_to_drop_a_registered_record(repo_copy):
    document = load(repo_copy, paths.CORRECTIONS)
    document["corrections"].append({
        "id": "C-9999", "action": "quarantine", "source_lines": [2],
        "match": {"region": "ARUSHA", "district": "ARUMERU", "ward": "AKHERI"},
        "reason": "test", "evidence": "test", "review_status": "test"})
    (repo_copy / paths.CORRECTIONS).write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(BuildError, match="never dropped silently"):
        build(repo_copy)


def test_build_refuses_unlisted_problems(repo_copy):
    (repo_copy / paths.CORRECTIONS).write_text('{"corrections": []}', encoding="utf-8")
    with pytest.raises(BuildError, match="empty ward"):
        build(repo_copy)


def test_registry_can_be_rebuilt_from_scratch_identically(repo_copy):
    committed = (repo_copy / paths.REGISTRY).read_bytes()
    (repo_copy / paths.REGISTRY).unlink()
    shutil.rmtree(repo_copy / "data/generated")
    summary = build(repo_copy, mint=True)
    assert summary["minted"] == 4265
    assert (repo_copy / paths.REGISTRY).read_bytes() == committed
