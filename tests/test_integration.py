"""The integration harness's own logic (integration/tzint). The SDKs are not needed."""

import json
import sys
from collections import Counter

import pytest
from tzgeo import paths
from tzgeo.naming import search_key

sys.path.insert(0, str(paths.ROOT / "integration"))

from tzint import voices  # noqa: E402
from tzint.requests import build_requests  # noqa: E402
from tzint.stages import _known_deviation, _project  # noqa: E402


@pytest.fixture(scope="module")
def records(root):
    return [json.loads((root / path).read_text(encoding="utf-8"))
            for path in (paths.REGIONS_JSON, paths.DISTRICTS_JSON, paths.WARDS_JSON)]


@pytest.fixture(scope="module")
def requests(records):
    return build_requests(*records, search_key)


def test_requests_are_deterministic_and_use_only_contract_operations(records, requests, root):
    assert build_requests(*records, search_key) == requests
    contract = json.loads((root / "fixtures/contract.json").read_text(encoding="utf-8"))
    assert {op for _, op, _ in requests} == {case["op"] for case in contract["cases"]}
    arguments = {key for _, _, args in requests for key in args}
    assert arguments == {key for case in contract["cases"] for key in case["args"]}


def test_requests_cover_every_record_relationship_and_category(records, requests):
    everything = [record for level in records for record in level]
    for op in ("get_location_by_id", "get_parent", "get_children", "get_location_hierarchy"):
        asked = {args["id"] for _, name, args in requests if name == op}
        assert {record["id"] for record in everything} <= asked, op
    names = {args["name"] for _, op, args in requests if op == "get_ward_by_name"}
    assert {ward["name"] for ward in records[2]} <= names
    categories = Counter(category for category, _, _ in requests)
    assert set(categories) == {
        "listings and metadata", "every region", "every district", "every ward",
        "every parent-child relationship", "duplicate names", "invalid identifiers",
        "empty queries", "search limits", "search ranking", "fuzzy search",
        "parent restrictions", "search keys"}
    assert len(requests) > 150_000


def test_every_ambiguous_ward_name_is_asked_for(records, requests):
    keys = Counter(search_key(ward["name"]) for ward in records[2])
    ambiguous = {key for key, count in keys.items() if count > 1}
    asked = {search_key(args["name"]) for category, op, args in requests
             if category == "duplicate names" and op == "get_ward_by_name" and "within" not in args}
    assert len(ambiguous) == 246 and ambiguous <= asked


def test_reference_answers_are_normalised():
    record = voices.reference_answer(("get_ward_by_id", {"id": "TZ-WRD-ARUSHA-ARUMERU-AKHERI"}))
    assert record == {"record": ["TZ-WRD-ARUSHA-ARUMERU-AKHERI", "Akheri", "ward", "TZ",
                                 "TZ-DIS-ARUSHA-ARUMERU", "TZ-DIS-ARUSHA-ARUMERU",
                                 "TZ-REG-ARUSHA"]}
    region = voices.reference_answer(("get_region_by_id", {"id": "TZ-REG-ARUSHA"}))
    assert region["record"][4:] == [None, None, None]
    assert voices.reference_answer(("get_ward_by_id", {"id": "nothing"})) == {"none": True}
    assert voices.reference_answer(("search_key", {"value": "NG’APA"})) == {"value": "ngapa"}
    ambiguous = voices.reference_answer(("get_ward_by_name", {"name": "Majengo"}))
    assert ambiguous["error"] == "ambiguous_name" and len(ambiguous["records"]) == 20
    for limit in (0, -1, 1.5):
        assert voices.reference_answer(("search_wards", {"query": "", "limit": limit})) \
            == {"error": "invalid_argument"}
    info = voices.reference_answer(("get_dataset_info", {}))["info"]
    assert info["contract_version"] == "1.0.0" and info["record_counts"]["wards"] == 4080


def test_compare_finds_a_changed_a_missing_and_an_extra_answer(tmp_path):
    expected, actual = tmp_path / "expected.jsonl", tmp_path / "actual.jsonl"
    lines = ['{"none":true}', '{"value":"é"}', '{"record":["a","b"]}']
    expected.write_text("\n".join(lines) + "\n", encoding="utf-8")

    actual.write_text('{"none": true}\n{"value":"\\u00e9"}\n{"record":["a","b"]}\n',
                      encoding="utf-8")
    assert voices.compare(expected, actual) == (3, [])          # same values, other spelling

    actual.write_text('{"none":true}\n{"value":"e"}\n{"record":["a","b"]}\n', encoding="utf-8")
    assert voices.compare(expected, actual) == (3, [1])

    actual.write_text('{"none":true}\n{"value":"é"}\n', encoding="utf-8")
    assert voices.compare(expected, actual) == (2, [2])

    actual.write_text("\n".join([*lines, '{"none":true}']) + "\n", encoding="utf-8")
    assert voices.compare(expected, actual) == (4, [])          # the caller checks the count


def test_fixture_projection_matches_every_fixture_form(root):
    cases = json.loads((root / "fixtures/contract.json").read_text(encoding="utf-8"))["cases"]
    for case in cases:
        answer = _project(voices.reference_answer((case["op"], case["args"])), case["expect"])
        expect = case["expect"]
        assert answer == expect or (answer == {"id": None} and expect == {"ids": None}), case


def test_only_the_documented_deviation_is_excused():
    fractional = ("search_wards", {"query": "ma", "limit": 1.5})
    assert _known_deviation("laravel-facade", fractional) == "KD-1"
    for voice in ("laravel", "laravel-cached", "php", "javascript", "python", "dart"):
        assert _known_deviation(voice, fractional) is None
    for limit in (0, -1, 1, 5):
        assert _known_deviation("laravel-facade", ("search_wards", {"query": "ma",
                                                                    "limit": limit})) is None
    assert _known_deviation("laravel-facade", ("get_ward_by_id", {"id": "x"})) is None
