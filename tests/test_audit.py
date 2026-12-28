from pathlib import Path

from tzgeo.audit import audit_source


def audit(tmp_path: Path, body: str, raw: bytes | None = None) -> dict:
    path = tmp_path / "sample.csv"
    path.write_bytes(raw if raw is not None else ("region,district,ward\n" + body).encode())
    return audit_source(path, "sample.csv")


def codes(report: dict) -> dict[str, list[list[int]]]:
    found: dict[str, list[list[int]]] = {}
    for anomaly in report["anomalies"]:
        found.setdefault(anomaly["code"], []).append(anomaly["lines"])
    return found


def test_clean_file_has_no_anomalies(tmp_path):
    report = audit(tmp_path, "MBEYA,KYELA,IPINDA\nMBEYA,RUNGWE,KIWIRA\n")
    assert report["anomalies"] == []
    assert report["source"]["encoding"] == "utf-8"
    assert report["source"]["delimiter"] == "comma"
    assert report["source"]["byte_order_mark"] is False
    assert report["statistics"]["regions"] == 1
    assert report["statistics"]["district_values"] == 2


def test_empty_duplicate_and_malformed_rows(tmp_path):
    report = audit(tmp_path, "A,B,C\nA,B,C\nA,D,\nA,B\n")
    found = codes(report)
    assert found["EXACT_DUPLICATE_ROW"] == [[2, 3]]
    assert found["EMPTY_FIELD"] == [[4]]
    assert found["MALFORMED_ROW"] == [[5]]
    assert all(a["severity"] == "error" for a in report["anomalies"])


def test_spelling_and_character_checks(tmp_path):
    body = (
        "A,B,SANU BARAY\n"
        "A,B,SANUBARAY\n"
        "A,B,KALBEZO\n"
        "A,B,KALEBEZO\n"
        "A,B,NG\u2019ANZO\n"
        "A,B,Isange\n"
        "A,B,OLJORO NO.5\n"
        "A,B, PADDED\n"
        "A,B,UNGA LTD\n"
    )
    found = codes(audit(tmp_path, body))
    assert found["SIBLING_NAMES_DIFFER_ONLY_BY_PUNCTUATION"] == [[2, 3]]
    assert found["SIBLING_NAMES_EDIT_DISTANCE_1"] == [[4, 5]]
    assert found["TYPOGRAPHIC_APOSTROPHE"] == [[6]]
    assert found["MIXED_CASE"] == [[7]]
    assert found["UNUSUAL_CHARACTERS"] == [[8]]
    assert found["SURROUNDING_WHITESPACE"] == [[9]]
    assert found["UNUSUAL_NAME_TOKEN"] == [[10]]


def test_ordinary_apostrophes_are_not_unusual(tmp_path):
    found = codes(audit(tmp_path, "A,HANANG',NG'APA\nA,HANANG',WANGING'OMBE\n"))
    assert "UNUSUAL_CHARACTERS" not in found


def test_structure_checks(tmp_path):
    body = "X,X,ONE\nX,Y CBD,TWO\nX,Z,ONE\nX,A,LATE\n"
    report = audit(tmp_path, body)
    found = codes(report)
    assert found["DISTRICT_NAME_EQUALS_REGION_NAME"] == [[2]]
    assert found["NON_STANDARD_DISTRICT_LABEL"] == [[3]]
    assert found["ROW_OUT_OF_ORDER"] == [[5]]
    repeated = next(a for a in report["anomalies"]
                    if a["code"] == "WARD_NAME_REPEATED_ACROSS_DISTRICTS")
    assert repeated["names"] == {"ONE": 2}


def test_encoding_problems_are_reported_not_raised(tmp_path):
    report = audit(tmp_path, "", raw=b"region,district,ward\nA,B,\xff\xfe\n")
    assert report["source"]["encoding"] == "undetermined"
    bom = audit(tmp_path, "", raw=b"\xef\xbb\xbfregion,district,ward\r\nA,B,C\r\n")
    assert bom["source"]["byte_order_mark"] is True
    assert bom["source"]["line_endings"] == {"lf": 0, "crlf": 2}
    assert bom["source"]["header"] == ["\ufeffregion", "district", "ward"] or \
        bom["statistics"]["data_rows"] == 1


def test_audit_is_deterministic(root):
    path = root / "data/source/tanzania_locations.csv"
    assert audit_source(path, "x") == audit_source(path, "x")
