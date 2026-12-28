import pytest
from tzgeo.naming import display_name, search_key, slug


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("ARUSHA", "Arusha"),
        ("DAR ES SALAAM", "Dar es Salaam"),
        ("MAJI YA CHAI", "Maji ya Chai"),
        ("MTO WA MBU", "Mto wa Mbu"),
        ("SISI KWA SISI", "Sisi kwa Sisi"),
        ("NG'APA", "Ng'apa"),
        ("NG\u2019ANZO", "Ng'anzo"),
        ("HANANG'", "Hanang'"),
        ("WANGING'OMBE", "Wanging'ombe"),
        ("MPANDA CBD", "Mpanda CBD"),
        ("MCHOLI II", "Mcholi II"),
        ("MCHOLI I", "Mcholi I"),
        ("KASKAZINI A", "Kaskazini A"),
        ("LONGUO 'B'", "Longuo 'B'"),
        ('DULE "B"', 'Dule "B"'),
        ("MBWEMKURU (MACHANG'ANJA)", "Mbwemkuru (Machang'anja)"),
        ("OLJORO NO.5", "Oljoro No.5"),
        ("USHIRI/IKUINI", "Ushiri/Ikuini"),
        ("GAVAO - SAWENI", "Gavao - Saweni"),
        ("SEKE-BUGORO", "Seke-Bugoro"),
        ("KITAMA 1", "Kitama 1"),
        ("Isange", "Isange"),
        ("  KONA   NNE ", "Kona Nne"),
    ],
)
def test_display_name(source, expected):
    assert display_name(source) == expected


def test_connective_is_capitalised_at_either_end():
    assert display_name("WA") == "Wa"
    assert display_name("NA MBILI") == "Na Mbili"
    assert display_name("MBILI NA") == "Mbili Na"


def test_display_name_is_idempotent():
    for source in ("DAR ES SALAAM", "NG\u2019ANZO", "MPANDA CBD", 'MANG\'ULA "B"'):
        once = display_name(source)
        assert display_name(once) == once


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("ARUSHA", "ARUSHA"),
        ("DAR ES SALAAM", "DAR-ES-SALAAM"),
        ("NG'APA", "NGAPA"),
        ("KIMANG\u2019A", "KIMANGA"),
        ('DULE "B"', "DULE-B"),
        ("DULE 'M'", "DULE-M"),
        ("MBWEMKURU (MACHANG'ANJA)", "MBWEMKURU-MACHANGANJA"),
        ("OLJORO NO.5", "OLJORO-NO-5"),
        ("UTENGULE /USONGWE", "UTENGULE-USONGWE"),
        ("GAVAO - SAWENI", "GAVAO-SAWENI"),
        ("Isange", "ISANGE"),
        ("SANU BARAY", "SANU-BARAY"),
        ("SANUBARAY", "SANUBARAY"),
        ("São Tomé", "SAO-TOME"),
    ],
)
def test_slug(source, expected):
    assert slug(source) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Morogoro", "morogoro"),
        ("  MOROGORO  ", "morogoro"),
        ("Ng'apa", "ngapa"),
        ("NG\u2019APA", "ngapa"),
        ("ngapa", "ngapa"),
        ("Dar es Salaam", "dar es salaam"),
        ("dar-es-salaam", "dar es salaam"),
        ('Dule "B"', "dule b"),
        ("Ushiri/Ikuini", "ushiri ikuini"),
        ("Sã\u0303o", "sao"),
        ("", ""),
    ],
)
def test_search_key(value, expected):
    assert search_key(value) == expected


def test_search_key_never_merges_different_spacing():
    # These two source wards stay distinct; only a human can decide they are one.
    assert search_key("Sanu Baray") != search_key("Sanubaray")
