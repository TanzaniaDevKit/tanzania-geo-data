"""The reference implementation of the API contract, on a small hand-checked dataset."""

import json
import sys

import pytest
from tzgeo import paths
from tzgeo.naming import FOLD_MAP, search_key
from tzgeo.reference import AmbiguousName, InvalidArgument, Reference, edit_distance, max_distance

sys.path.insert(0, str(paths.ROOT / "scripts"))
import build_fixtures  # noqa: E402


def record(id, name, level, parent=None, **extra):
    return {"id": id, "name": name, "level": level, "country_code": "TZ", "parent_id": parent,
            **extra}


@pytest.fixture
def ref():
    regions = [record("R-B", "Beta", "region"), record("R-A", "Alpha", "region")]
    districts = [
        record("D-A1", "Alpha", "district", "R-A", region_id="R-A"),
        record("D-A2", "Mto wa Mbu", "district", "R-A", region_id="R-A"),
        record("D-B1", "Ng'ombe", "district", "R-B", region_id="R-B"),
    ]
    wards = [
        record("W-1", "Majengo", "ward", "D-A1", district_id="D-A1", region_id="R-A"),
        record("W-2", "Majengo", "ward", "D-A2", district_id="D-A2", region_id="R-A"),
        record("W-3", "Majengo", "ward", "D-B1", district_id="D-B1", region_id="R-B"),
        record("W-4", "Alphaville", "ward", "D-B1", district_id="D-B1", region_id="R-B"),
        record("W-5", "Kwa Alpha", "ward", "D-B1", district_id="D-B1", region_id="R-B"),
        record("W-6", "Stalpha", "ward", "D-B1", district_id="D-B1", region_id="R-B"),
    ]
    return Reference(regions, districts, wards,
                     {"dataset_version": "9.9.9", "schema_version": "1.0.0", "country_code": "TZ"})


def ids(records):
    return [r["id"] for r in records]


def test_lists_are_in_name_order_with_id_as_tie_break(ref):
    assert ids(ref.get_regions()) == ["R-A", "R-B"]
    assert ids(ref.get_wards()) == ["W-4", "W-5", "W-1", "W-2", "W-3", "W-6"]
    assert ids(ref.get_all_locations())[:5] == ["R-A", "R-B", "D-A1", "D-A2", "D-B1"]


def test_lookups_by_id_respect_the_level(ref):
    assert ref.get_region_by_id("R-A")["name"] == "Alpha"
    assert ref.get_region_by_id("D-A1") is None
    assert ref.get_ward_by_id("nope") is None
    assert ref.get_location_by_id("D-A1")["level"] == "district"


def test_parents_children_and_hierarchy(ref):
    assert ref.get_parent("W-1")["id"] == "D-A1"
    assert ref.get_parent("R-A") is None and ref.get_parent("nope") is None
    assert ids(ref.get_children("R-A")) == ["D-A1", "D-A2"]
    assert ref.get_children("W-1") == [] and ref.get_children("nope") == []
    assert ids(ref.get_location_hierarchy("W-3")) == ["R-B", "D-B1", "W-3"]
    assert ids(ref.get_location_hierarchy("R-B")) == ["R-B"]
    assert ref.get_location_hierarchy("nope") is None
    assert ids(ref.get_wards_by_region("R-A")) == ["W-1", "W-2"]
    assert ref.get_wards_by_district("R-A") == []


def test_by_name_is_insensitive_to_case_accents_and_apostrophes(ref):
    for name in ("Ng'ombe", "NGOMBE", "ng\u2019ombe", " ng'\u00f3mbe "):
        assert ref.get_district_by_name(name)["id"] == "D-B1"
    assert ref.get_district_by_name("mto-wa-mbu")["id"] == "D-A2"
    assert ref.get_region_by_name("") is None
    assert ref.get_region_by_name("Gamma") is None


def test_ambiguous_names_raise_and_scope_resolves_them(ref):
    with pytest.raises(AmbiguousName) as error:
        ref.get_ward_by_name("majengo")
    assert ids(error.value.matches) == ["W-1", "W-2", "W-3"]
    with pytest.raises(AmbiguousName):
        ref.get_ward_by_name("majengo", within="R-A")
    assert ref.get_ward_by_name("majengo", within="R-B")["id"] == "W-3"
    assert ref.get_ward_by_name("majengo", within="D-A2")["id"] == "W-2"
    assert ref.get_ward_by_name("majengo", within="nope") is None
    # The same name at different levels is not ambiguous for a level-specific lookup.
    assert ref.get_region_by_name("alpha")["id"] == "R-A"
    assert ref.get_district_by_name("alpha")["id"] == "D-A1"


def test_search_ranking(ref):
    # exact (region, then district), prefix, later-word prefix, substring
    assert ids(ref.search_locations("alpha")) == ["R-A", "D-A1", "W-4", "W-5", "W-6"]
    assert ids(ref.search_wards("mbu")) == []
    assert ids(ref.search_districts("mbu")) == ["D-A2"]
    assert ref.search_locations("") == [] and ref.search_locations(" ' ") == []


def test_search_options(ref):
    assert ids(ref.search_locations("alpha", limit=2)) == ["R-A", "D-A1"]
    assert ids(ref.search_locations("alpha", within="R-B")) == ["W-4", "W-5", "W-6"]
    assert ids(ref.search_locations("alpha", within="R-A")) == ["D-A1"]
    assert ref.search_locations("alpha", within="nope") == []
    assert ref.search_regions("alpha", within="R-A") == []
    for bad in (0, -1, 1.5, True, "3"):
        with pytest.raises(InvalidArgument):
            ref.search_locations("alpha", limit=bad)
    with pytest.raises(InvalidArgument):
        ref.search_locations("", limit=0)


def test_fuzzy_search(ref):
    assert ref.search_wards("majngo") == []
    assert ids(ref.search_wards("majngo", fuzzy=True)) == ["W-1", "W-2", "W-3"]
    assert ref.search_regions("bta", fuzzy=True) == []          # under 4 characters
    assert ids(ref.search_regions("betta", fuzzy=True)) == ["R-B"]
    assert ref.search_regions("bettaa", fuzzy=True) == []       # distance 2, tolerance 1
    # Ordinary matches always come before fuzzy ones.
    assert ids(ref.search_locations("alpha", fuzzy=True))[:2] == ["R-A", "D-A1"]


def test_edit_distance_and_tolerance():
    assert edit_distance("", "abc") == 3
    assert edit_distance("kitten", "sitting") == 3
    assert edit_distance("morogro", "morogoro") == 1
    assert edit_distance("abc", "abc") == 0
    assert [max_distance("x" * n) for n in (1, 3, 4, 7, 8, 20)] == [0, 0, 1, 1, 2, 2]


def test_fold_map_is_stable():
    assert len(FOLD_MAP) == 176
    assert FOLD_MAP["\u00e9"] == "e" and FOLD_MAP["\u00df"] == "ss" and FOLD_MAP["\u0141"] == "L"
    assert all(value.isascii() and value.isalpha() for value in FOLD_MAP.values())
    assert search_key("\u00c0\u00e9\u00ee\u00f5\u00fc \u00d8\u00e6") == "aeiou oae"


def test_committed_fixtures_match_the_reference(root):
    for relative, text in build_fixtures.build(root).items():
        assert (root / relative).read_text(encoding="utf-8") == text, relative


def test_fixtures_cover_every_operation_and_outcome(root):
    contract = json.loads((root / "fixtures/contract.json").read_text(encoding="utf-8"))
    cases = contract["cases"]
    assert contract["case_count"] == len(cases) == 433
    operations = {name for name in dir(Reference) if not name.startswith("_")}
    assert {case["op"] for case in cases} == operations
    outcomes = {case["expect"].get("error") or next(iter(case["expect"])) for case in cases}
    assert outcomes == {"id", "ids", "value", "ambiguous_name", "invalid_argument"}
    assert any(case["expect"] == {"id": None} for case in cases)
    assert any(case["expect"] == {"ids": None} for case in cases)
    assert any(case["expect"] == {"ids": []} for case in cases)
