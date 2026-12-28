import pytest
from conftest import make_rows
from tzgeo.corrections import parse_corrections, parse_name_overrides
from tzgeo.errors import BuildError, CorrectionError
from tzgeo.pipeline import assemble
from tzgeo.registry import Registry

ROWS = [("MBEYA", "RUNGWE", "KIWIRA"), ("MBEYA", "RUNGWE", "Isange"), ("MBEYA", "KYELA", "IPINDA")]


def correction(action, lines, match, identifier="C-0001"):
    return {"corrections": [{
        "id": identifier, "action": action, "source_lines": lines,
        "match": dict(zip(("region", "district", "ward"), match, strict=True)),
        "reason": "test", "evidence": "test", "review_status": "test",
    }]}


def build(rows, corrections=None, registry=None, mint=True, overrides=None):
    return assemble(make_rows(*rows), parse_corrections(corrections or {}),
                    registry if registry is not None else Registry(), mint=mint, since="0.1.0",
                    name_overrides=parse_name_overrides({"name_overrides": overrides or []}))


def override(record_id, name, identifier="N-0001"):
    return {"id": identifier, "record_id": record_id, "name": name, "reason": "test",
            "evidence": "test", "review_status": "test"}


def test_records_and_relationships():
    result = build(ROWS)
    assert [r["id"] for r in result.regions] == ["TZ-REG-MBEYA"]
    assert [d["id"] for d in result.districts] == ["TZ-DIS-MBEYA-KYELA", "TZ-DIS-MBEYA-RUNGWE"]
    ward = next(w for w in result.wards if w["name"] == "Kiwira")
    assert ward == {
        "id": "TZ-WRD-MBEYA-RUNGWE-KIWIRA", "name": "Kiwira", "level": "ward",
        "country_code": "TZ", "parent_id": "TZ-DIS-MBEYA-RUNGWE",
        "district_id": "TZ-DIS-MBEYA-RUNGWE", "region_id": "TZ-REG-MBEYA",
    }
    assert result.regions[0]["parent_id"] is None
    assert result.source_names["TZ-WRD-MBEYA-RUNGWE-ISANGE"] == "Isange"


def test_output_does_not_depend_on_row_order():
    assert build(ROWS).locations == build(list(reversed(ROWS))).locations


def test_adding_rows_does_not_change_existing_ids():
    before = {w["name"]: w["id"] for w in build(ROWS).wards}
    after = {w["name"]: w["id"]
             for w in build([("ARUSHA", "ARUMERU", "AKHERI"), *ROWS,
                             ("MBEYA", "RUNGWE", "AAA")]).wards}
    assert all(after[name] == identifier for name, identifier in before.items())


def test_unregistered_record_fails_without_mint():
    with pytest.raises(BuildError, match="no registered identifier"):
        build(ROWS, mint=False)


def test_removed_record_fails_until_retired():
    registry = Registry()
    build(ROWS, registry=registry)
    with pytest.raises(BuildError, match="never dropped silently"):
        build(ROWS[:-1], registry=registry, mint=False)


def test_renamed_record_fails_instead_of_getting_a_new_id():
    registry = Registry()
    build(ROWS, registry=registry)
    renamed = [("MBEYA", "RUNGWE", "KIWIRA MPYA"), *ROWS[1:]]
    with pytest.raises(BuildError):
        build(renamed, registry=registry, mint=False)


def test_duplicate_row_needs_a_correction():
    rows = [*ROWS, ROWS[0]]
    with pytest.raises(BuildError, match="duplicate of line 2"):
        build(rows)
    result = build(rows, correction("collapse_duplicate", [2, 5], ROWS[0]))
    assert len(result.wards) == 3
    assert result.collapsed == [{
        "line": 5, "kept_line": 2,
        "record": {"region": "MBEYA", "district": "RUNGWE", "ward": "KIWIRA"},
        "correction": "C-0001",
    }]


def test_duplicate_correction_must_list_every_occurrence():
    rows = [*ROWS, ROWS[0], ROWS[0]]
    with pytest.raises(CorrectionError, match="every occurrence"):
        build(rows, correction("collapse_duplicate", [2, 5], ROWS[0]))


@pytest.mark.parametrize("bad", [("MBEYA", "X", ""), ("MBEYA", "", "Y"), ("", "X", "Y"),
                                 ("MBEYA", "X", "  ")])
def test_empty_value_needs_a_correction(bad):
    with pytest.raises(BuildError, match="empty"):
        build([*ROWS, bad])


def test_quarantined_row_is_left_out_and_reported():
    bad = ("MBEYA", "LOST WARD", "")
    result = build([*ROWS, bad], correction("quarantine", [5], bad))
    assert all(d["name"] != "Lost Ward" for d in result.districts)
    assert result.quarantined == [{
        "line": 5, "record": {"region": "MBEYA", "district": "LOST WARD", "ward": ""},
        "correction": "C-0001",
    }]


def test_stale_correction_is_an_error():
    with pytest.raises(CorrectionError, match="stale"):
        build(ROWS, correction("quarantine", [2], ("MBEYA", "RUNGWE", "SOMETHING ELSE")))
    with pytest.raises(CorrectionError, match="stale"):
        build(ROWS, correction("quarantine", [99], ROWS[0]))


@pytest.mark.parametrize(
    "broken",
    [
        {"action": "delete"},
        {"reason": " "},
        {"evidence": ""},
        {"source_lines": []},
        {"source_lines": [3, 2]},
    ],
)
def test_malformed_corrections_are_rejected(broken):
    document = correction("quarantine", [2], ROWS[0])
    document["corrections"][0].update(broken)
    with pytest.raises(CorrectionError):
        parse_corrections(document)


def test_a_line_cannot_be_claimed_by_two_corrections():
    document = correction("quarantine", [2], ROWS[0])
    document["corrections"].append({**document["corrections"][0], "id": "C-0002"})
    with pytest.raises(CorrectionError, match="claimed by both"):
        parse_corrections(document)


def test_name_override_changes_the_name_and_nothing_else():
    plain = build(ROWS)
    renamed = build(ROWS, overrides=[override("TZ-WRD-MBEYA-RUNGWE-KIWIRA", "Kiwira Mpya")])
    assert [r["id"] for r in renamed.locations] == [r["id"] for r in plain.locations]
    changed = [(a["name"], b["name"]) for a, b in
               zip(plain.locations, renamed.locations, strict=True) if a != b]
    assert changed == [("Kiwira", "Kiwira Mpya")]
    assert renamed.name_overrides[0]["source_name"] == "KIWIRA"
    assert renamed.name_overrides[0]["name_by_rules"] == "Kiwira"


def test_name_override_for_an_unknown_record_is_stale():
    with pytest.raises(CorrectionError, match="stale"):
        build(ROWS, overrides=[override("TZ-WRD-MBEYA-RUNGWE-NOPE", "X")])


@pytest.mark.parametrize("extra", [{"name": ""}, {"name": " Padded"}, {"name": "A  B"},
                                   {"evidence": " "}])
def test_malformed_name_overrides_are_rejected(extra):
    entry = {**override("TZ-REG-MBEYA", "Mbeya"), **extra}
    with pytest.raises(CorrectionError):
        parse_name_overrides({"name_overrides": [entry]})


def test_a_record_cannot_have_two_name_overrides():
    with pytest.raises(CorrectionError, match="already has an override"):
        parse_name_overrides({"name_overrides": [
            override("TZ-REG-MBEYA", "A"), override("TZ-REG-MBEYA", "B", identifier="N-0002")]})
