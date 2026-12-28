"""Source audit: describes the supplied file and lists every anomaly in it.

The audit never changes anything. It is deterministic (no timestamps) so the
report can be committed and compared in CI.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import re
from collections import Counter, defaultdict
from pathlib import Path

from .naming import search_key

SEVERITY = {
    "MALFORMED_ROW": "error",
    "EMPTY_FIELD": "error",
    "EXACT_DUPLICATE_ROW": "error",
    "SURROUNDING_WHITESPACE": "warning",
    "SIBLING_NAMES_DIFFER_ONLY_BY_PUNCTUATION": "warning",
    "NON_STANDARD_DISTRICT_LABEL": "warning",
    "UNUSUAL_NAME_TOKEN": "warning",
    "SIBLING_NAMES_EDIT_DISTANCE_1": "info",
    "TYPOGRAPHIC_APOSTROPHE": "info",
    "MIXED_CASE": "info",
    "UNUSUAL_CHARACTERS": "info",
    "ROW_OUT_OF_ORDER": "info",
    "DISTRICT_NAME_EQUALS_REGION_NAME": "info",
    "WARD_NAME_REPEATED_ACROSS_DISTRICTS": "info",
}

DESCRIPTION = {
    "MALFORMED_ROW": "Row does not have exactly three fields.",
    "EMPTY_FIELD": "A region, district or ward value is empty.",
    "EXACT_DUPLICATE_ROW": "The same region, district and ward appear on more than one line.",
    "SURROUNDING_WHITESPACE": "Value has leading, trailing or repeated whitespace.",
    "SIBLING_NAMES_DIFFER_ONLY_BY_PUNCTUATION": (
        "Two wards of one district differ only by spacing or punctuation; "
        "they may be one ward recorded twice."
    ),
    "NON_STANDARD_DISTRICT_LABEL": (
        "District name ends in 'CBD', which is not an official administrative term."
    ),
    "UNUSUAL_NAME_TOKEN": "Ward name contains a token that is unusual for a place name.",
    "SIBLING_NAMES_EDIT_DISTANCE_1": (
        "Two wards of one district differ by a single character. Most such pairs "
        "are genuinely different wards; some may be spelling variants."
    ),
    "TYPOGRAPHIC_APOSTROPHE": (
        "Name uses a typographic quote (U+2018/U+2019) where the rest of the file uses "
        "the ASCII apostrophe."
    ),
    "MIXED_CASE": "Name is not fully upper-case, unlike the rest of the file.",
    "UNUSUAL_CHARACTERS": (
        "Name contains digits, quotes, brackets, slashes, dots or hyphens."
    ),
    "ROW_OUT_OF_ORDER": "Row sorts before the previous row (the file is otherwise sorted).",
    "DISTRICT_NAME_EQUALS_REGION_NAME": (
        "District shares its region's name. Normal in Tanzania; listed because the two "
        "must never be matched by name alone."
    ),
    "WARD_NAME_REPEATED_ACROSS_DISTRICTS": (
        "Ward name occurs in more than one district. Normal; ward names are only "
        "unique within a district."
    ),
}

UNUSUAL_TOKENS = ("LTD", "JR")
_PLAIN_NAME = re.compile(r"[A-Za-z]+(?:['\u2018\u2019][A-Za-z]+)*['\u2018\u2019]?")


def _squash(value: str) -> str:
    return search_key(value).replace(" ", "")


def _edit_distance(a: str, b: str) -> int:
    if abs(len(a) - len(b)) > 1:
        return 2
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b))
            )
        previous = current
    return previous[-1]


def _has_unusual_characters(value: str) -> bool:
    return any(not _PLAIN_NAME.fullmatch(word) for word in value.split(" ") if word)


def _file_facts(raw: bytes, display_path: str) -> tuple[dict, str | None]:
    facts: dict = {
        "path": display_path,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "byte_order_mark": raw.startswith(b"\xef\xbb\xbf"),
    }
    try:
        text = raw.decode("utf-8")
        facts["encoding"] = "utf-8"
        facts["non_ascii_bytes"] = sum(1 for byte in raw if byte > 127)
    except UnicodeDecodeError as error:
        facts["encoding"] = "undetermined"
        facts["decode_error"] = str(error)
        return facts, None
    crlf = raw.count(b"\r\n")
    facts["line_endings"] = {"lf": raw.count(b"\n") - crlf, "crlf": crlf}
    facts["ends_with_newline"] = raw.endswith(b"\n")
    first_line = text.split("\n", 1)[0]
    counts = {name: first_line.count(char) for name, char in
              (("comma", ","), ("semicolon", ";"), ("tab", "\t"), ("pipe", "|"))}
    facts["delimiter"] = max(counts, key=lambda name: counts[name])
    facts["header"] = first_line.rstrip("\r").split(",")
    return facts, text.removeprefix("\ufeff")


def audit_source(path: Path, display_path: str) -> dict:
    facts, text = _file_facts(path.read_bytes(), display_path)
    report: dict = {"report": "source-audit", "source": facts}
    if text is None:
        report["anomalies"] = []
        return report

    anomalies: list[dict] = []

    def flag(code: str, lines: list[int], **detail) -> None:
        anomalies.append(
            {"code": code, "severity": SEVERITY[code], "lines": lines, **detail}
        )

    reader = csv.reader(io.StringIO(text, newline=""))
    next(reader, None)
    rows: list[tuple[int, str, str, str]] = []
    for record in reader:
        if len(record) != 3:
            flag("MALFORMED_ROW", [reader.line_num], fields=record)
            continue
        rows.append((reader.line_num, *record))
    facts["data_rows"] = len(rows)

    # --- per-value checks -------------------------------------------------
    for line, region, district, ward in rows:
        record = {"region": region, "district": district, "ward": ward}
        for field, value in record.items():
            if value == "":
                flag("EMPTY_FIELD", [line], field=field, record=record)
                continue
            if value != value.strip() or "  " in value:
                flag("SURROUNDING_WHITESPACE", [line], field=field, record=record)
            if "\u2018" in value or "\u2019" in value:
                flag("TYPOGRAPHIC_APOSTROPHE", [line], field=field, record=record)
        if ward and ward != ward.upper():
            flag("MIXED_CASE", [line], field="ward", record=record)
        if ward and _has_unusual_characters(ward):
            flag("UNUSUAL_CHARACTERS", [line], field="ward", record=record)
        tokens = [t for t in UNUSUAL_TOKENS if t in ward.upper().split()]
        if tokens:
            flag("UNUSUAL_NAME_TOKEN", [line], tokens=tokens, record=record)

    # --- duplicates and ordering -------------------------------------------
    lines_by_key: dict[tuple[str, str, str], list[int]] = defaultdict(list)
    for line, *key in rows:
        lines_by_key[tuple(key)].append(line)
    for key, lines in lines_by_key.items():
        if len(lines) > 1:
            flag("EXACT_DUPLICATE_ROW", lines,
                 record=dict(zip(("region", "district", "ward"), key, strict=True)))
    for (_, *previous), (line, *current) in itertools.pairwise(rows):
        if current < previous:
            flag("ROW_OUT_OF_ORDER", [line], previous=previous, current=current)

    # --- structure ----------------------------------------------------------
    districts: dict[tuple[str, str], list[tuple[int, str]]] = defaultdict(list)
    for line, region, district, ward in rows:
        districts[(region, district)].append((line, ward))
    regions = sorted({region for region, _ in districts})
    names_by_region: dict[str, set[str]] = defaultdict(set)
    for region, district in districts:
        names_by_region[region].add(district)

    for (region, district), wards in districts.items():
        first_line = wards[0][0]
        if district.upper().endswith(" CBD"):
            base = district[: -len(" CBD")]
            flag("NON_STANDARD_DISTRICT_LABEL", [first_line], region=region,
                 district=district, ward_rows=len(wards),
                 plain_counterpart_exists=base in names_by_region[region])
        if district == region:
            flag("DISTRICT_NAME_EQUALS_REGION_NAME", [first_line], region=region,
                 district=district)
        named = [(line, ward) for line, ward in wards if ward]
        for (line_a, a), (line_b, b) in itertools.combinations(named, 2):
            if a == b:
                continue
            squashed_a, squashed_b = _squash(a), _squash(b)
            pair = {"region": region, "district": district, "wards": [a, b]}
            if squashed_a == squashed_b:
                flag("SIBLING_NAMES_DIFFER_ONLY_BY_PUNCTUATION", [line_a, line_b], **pair)
            elif min(len(squashed_a), len(squashed_b)) >= 5 and \
                    _edit_distance(squashed_a, squashed_b) == 1:
                flag("SIBLING_NAMES_EDIT_DISTANCE_1", [line_a, line_b], **pair)

    places: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for _, region, district, ward in rows:
        if ward:
            places[ward].add((region, district))
    repeated = {ward: len(where) for ward, where in places.items() if len(where) > 1}
    if repeated:
        anomalies.append({
            "code": "WARD_NAME_REPEATED_ACROSS_DISTRICTS",
            "severity": SEVERITY["WARD_NAME_REPEATED_ACROSS_DISTRICTS"],
            "lines": [],
            "distinct_names": len(repeated),
            "district_occurrences": sum(repeated.values()),
            "names": dict(sorted(repeated.items(), key=lambda item: (-item[1], item[0]))),
        })

    order = list(SEVERITY)
    anomalies.sort(key=lambda a: (order.index(a["code"]), a["lines"]))

    ward_rows = Counter(region for _, region, _, _ in rows)
    report["statistics"] = {
        "data_rows": len(rows),
        "regions": len(regions),
        "district_values": len(districts),
        "distinct_district_names": len({district for _, district in districts}),
        "distinct_ward_records": len({key for key in lines_by_key if key[2]}),
        "distinct_ward_names": len(places),
        "district_names_under_more_than_one_region": sorted(
            name for name, count in Counter(d for _, d in districts).items() if count > 1
        ),
        "per_region": {
            region: {"district_values": len(names_by_region[region]),
                     "ward_rows": ward_rows[region]}
            for region in regions
        },
        "ward_rows_per_district": {
            f"{region} / {district}": len(wards)
            for (region, district), wards in sorted(districts.items())
        },
    }
    counts = Counter(a["code"] for a in anomalies)
    report["anomaly_summary"] = {
        code: {"count": counts[code], "severity": SEVERITY[code],
               "description": DESCRIPTION[code]}
        for code in order if counts[code]
    }
    report["anomalies"] = anomalies
    return report
