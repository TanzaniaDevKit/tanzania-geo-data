import pytest
from tzgeo.errors import RegistryError
from tzgeo.registry import Registry, candidate_id, make_key


def test_candidate_ids():
    assert candidate_id("region", make_key("region", "DAR ES SALAAM")) == "TZ-REG-DAR-ES-SALAAM"
    assert candidate_id("district", make_key("district", "MANYARA", "HANANG'")) == \
        "TZ-DIS-MANYARA-HANANG"
    assert candidate_id("ward", make_key("ward", "TANGA", "LUSHOTO", 'DULE "B"')) == \
        "TZ-WRD-TANGA-LUSHOTO-DULE-B"


def test_candidate_id_is_deterministic():
    key = make_key("ward", "ARUSHA", "ARUMERU", "AKHERI")
    assert candidate_id("ward", key) == candidate_id("ward", key)


def test_candidate_id_rejects_names_without_letters_or_digits():
    with pytest.raises(RegistryError):
        candidate_id("ward", make_key("ward", "ARUSHA", "ARUMERU", "'"))


def test_mint_is_idempotent():
    registry = Registry()
    key = make_key("region", "ARUSHA")
    assert registry.mint("region", key, "0.1.0") == registry.mint("region", key, "0.2.0")
    assert len(registry) == 1
    assert registry.entries[0]["since"] == "0.1.0"


def test_adding_unrelated_records_leaves_existing_ids_alone():
    registry = Registry()
    first = registry.mint("ward", make_key("ward", "MBEYA", "RUNGWE", "KIWIRA"), "0.1.0")
    registry.mint("ward", make_key("ward", "ARUSHA", "ARUMERU", "AKHERI"), "0.2.0")
    registry.mint("ward", make_key("ward", "MBEYA", "RUNGWE", "AAA"), "0.2.0")
    assert registry.lookup("ward", make_key("ward", "MBEYA", "RUNGWE", "KIWIRA")) == first


def test_rename_keeps_the_identifier(tmp_path):
    registry = Registry()
    identifier = registry.mint("ward", make_key("ward", "MBEYA", "RUNGWE", "KIWIRA"), "0.1.0")
    path = tmp_path / "ids.csv"
    registry.save(path)
    # A maintainer renames the ward by editing its source_* columns.
    path.write_text(path.read_text().replace(",KIWIRA,", ",KIWIRA MPYA,"))
    renamed = Registry.load(path)
    assert renamed.lookup("ward", make_key("ward", "MBEYA", "RUNGWE", "KIWIRA MPYA")) == identifier
    assert renamed.lookup("ward", make_key("ward", "MBEYA", "RUNGWE", "KIWIRA")) is None


def test_slug_collision_is_never_resolved_silently():
    registry = Registry()
    registry.mint("ward", make_key("ward", "TANGA", "PANGANI", "KIMANG'A"), "0.1.0")
    with pytest.raises(RegistryError, match="already used"):
        registry.mint("ward", make_key("ward", "TANGA", "PANGANI", "KIMANGA"), "0.1.0")


def test_retired_identifier_is_never_reused():
    registry = Registry([{
        "id": "TZ-REG-OLD", "level": "region", "source_region": "OLD", "source_district": "",
        "source_ward": "", "status": "retired", "since": "0.1.0", "replaced_by": "",
    }])
    assert registry.lookup("region", make_key("region", "OLD")) is None
    with pytest.raises(RegistryError, match="already used"):
        registry.mint("region", make_key("region", "OLD"), "0.2.0")


@pytest.mark.parametrize(
    "bad",
    [
        {"id": "tz-reg-arusha"},
        {"id": "TZ-DIS-ARUSHA"},
        {"level": "village"},
        {"status": "deleted"},
    ],
)
def test_malformed_entries_are_rejected(bad):
    entry = {"id": "TZ-REG-ARUSHA", "level": "region", "source_region": "ARUSHA",
             "source_district": "", "source_ward": "", "status": "active", "since": "0.1.0",
             "replaced_by": "", **bad}
    with pytest.raises(RegistryError):
        Registry([entry])


def test_duplicate_ids_and_keys_are_rejected():
    entry = {"id": "TZ-REG-ARUSHA", "level": "region", "source_region": "ARUSHA",
             "source_district": "", "source_ward": "", "status": "active", "since": "0.1.0",
             "replaced_by": ""}
    with pytest.raises(RegistryError, match="twice"):
        Registry([entry, dict(entry)])
    with pytest.raises(RegistryError, match="twice"):
        Registry([entry, {**entry, "id": "TZ-REG-ARUSHA-2"}])


def test_save_and_load_round_trip(tmp_path):
    registry = Registry()
    registry.mint("ward", make_key("ward", "TANGA", "LUSHOTO", 'DULE "B"'), "0.1.0")
    registry.mint("region", make_key("region", "TANGA"), "0.1.0")
    path = tmp_path / "ids.csv"
    registry.save(path)
    loaded = Registry.load(path)
    assert loaded.active() == registry.active()
    assert [e["level"] for e in loaded.entries] == ["region", "ward"]
