#!/usr/bin/env python3
"""Generate the shared SDK contract fixtures from the reference implementation.

    python scripts/build_fixtures.py           # write fixtures/
    python scripts/build_fixtures.py --check   # fail if committed fixtures are stale

Every SDK runs fixtures/contract.json and must produce exactly these results.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tzgeo import paths
from tzgeo.naming import FOLD_MAP
from tzgeo.reference import AmbiguousName, InvalidArgument, Reference

CONTRACT_VERSION = "1.0.0"
CONTRACT_JSON = "fixtures/contract.json"
FOLD_JSON = "fixtures/search-fold.json"

# Operations whose result is a single record (or null).
RECORD_OPS = {"get_region_by_id", "get_district_by_id", "get_ward_by_id", "get_location_by_id",
              "get_region_by_name", "get_district_by_name", "get_ward_by_name", "get_parent"}
VALUE_OPS = {"search_key", "get_dataset_info"}

SEARCH_KEY_INPUTS = [
    "Morogoro", "  MOROGORO  ", "Ng'apa", "NG\u2019APA", "ngapa", "ng`ombe", "Dar es Salaam",
    "dar-es-salaam", "Dar  es\tSalaam", 'Dule "B"', "Ushiri/Ikuini", "Oljoro No.5",
    "Mbwemkuru (Machang'anja)", "S\u00e3o Tom\u00e9", "Sa\u0303o", "Stra\u00dfe",
    "\u0130stanbul", "\u0141\u00f3d\u017a", "\u65e5\u672c", "", "   ", "'", "A1b2",
    # Inputs on which platform case mapping or normalisation would give another answer.
    "a\u212ab", "a\u0444b", "Ma\u017fai", "\ufb01ne",
]


def load(root: Path) -> Reference:
    def read(relative: str):
        return json.loads((root / relative).read_text(encoding="utf-8"))
    return Reference(read(paths.REGIONS_JSON), read(paths.DISTRICTS_JSON),
                     read(paths.WARDS_JSON), read(paths.DATASET))


def plan(ref: Reference) -> list[tuple[str, dict]]:
    """The calls to record. Kept explicit so that a reader can see the coverage."""
    regions, districts = ref.get_regions(), ref.get_districts()
    arusha, tanga = "TZ-REG-ARUSHA", "TZ-REG-TANGA"
    arumeru, lushoto = "TZ-DIS-ARUSHA-ARUMERU", "TZ-DIS-TANGA-LUSHOTO"
    akheri = "TZ-WRD-ARUSHA-ARUMERU-AKHERI"
    calls: list[tuple[str, dict]] = [
        ("get_dataset_info", {}),
        ("get_regions", {}), ("get_districts", {}), ("get_wards", {}),
        ("get_all_locations", {}),
    ]
    calls += [("search_key", {"value": value}) for value in SEARCH_KEY_INPUTS]

    # Lookups by identifier: right level, wrong level, unknown, malformed.
    probes = [arusha, arumeru, akheri, "TZ-REG-NOWHERE", "", "tz-reg-arusha", " TZ-REG-ARUSHA",
              "ARUSHA", "Arusha"]
    for op in ("get_region_by_id", "get_district_by_id", "get_ward_by_id", "get_location_by_id",
               "get_parent", "get_children", "get_location_hierarchy"):
        calls += [(op, {"id": probe}) for probe in probes]
    longest = "TZ-WRD-MJINI-MAGHARIBI-MAGHARIBI-B-MWANAKWEREKWE"
    calls += [("get_location_hierarchy", {"id": longest}),
              ("get_children", {"id": "TZ-DIS-TABORA-TABORA-CBD"})]

    # Children of every region; wards of a spread of districts.
    calls += [("get_districts_by_region", {"region_id": r["id"]}) for r in regions]
    calls += [("get_districts_by_region", {"region_id": probe})
              for probe in ("TZ-REG-NOWHERE", "", arumeru, akheri)]
    calls += [("get_wards_by_district", {"district_id": d["id"]}) for d in districts[::12]]
    calls += [("get_wards_by_district", {"district_id": probe})
              for probe in (lushoto, "TZ-DIS-NOWHERE-X", "", arusha, akheri)]
    calls += [("get_wards_by_region", {"region_id": probe})
              for probe in (arusha, "TZ-REG-KUSINI-UNGUJA", "TZ-REG-DAR-ES-SALAAM",
                            "TZ-REG-NOWHERE", "", arumeru)]

    # Lookups by name.
    for name in ("Arusha", "arusha", " ARUSHA ", "Dar es Salaam", "dar-es-salaam", "DARESSALAAM",
                 "Kaskazini Pemba", "Nowhere", "", "   ", "Arumeru", "Akheri"):
        calls.append(("get_region_by_name", {"name": name}))
    for name in ("Arusha", "Arumeru", "hanang", "Hanang'", "HANANG\u2019", "Tabora CBD",
                 "tabora", "Kaskazini A", "Majengo", "Nowhere", ""):
        calls.append(("get_district_by_name", {"name": name}))
    calls += [("get_district_by_name", {"name": "Arusha", "within": arusha}),
              ("get_district_by_name", {"name": "Arusha", "within": tanga}),
              ("get_district_by_name", {"name": "Arusha", "within": "TZ-REG-NOWHERE"})]
    for name in ("Akheri", "akheri", "Majengo", "Ng'anzo", "nganzo", "Mto wa Mbu", "MTO WA MBU",
                 'Dule "B"', "dule b", "Sanu Baray", "Sanubaray", "Kia", "Arusha", "Nowhere", ""):
        calls.append(("get_ward_by_name", {"name": name}))
    calls += [("get_ward_by_name", {"name": "Majengo", "within": within})
              for within in (tanga, "TZ-DIS-TANGA-TANGA", arumeru, arusha, lushoto,
                             "TZ-REG-NOWHERE", akheri)]

    # Search.
    queries = ["Morogoro", "moro", " MORO ", "ng'a", "nga", "dar", "salaam", "es sal", "kati",
               "majengo", "mjini", "cbd", "no.5", "no 5", "dule b", "ushiri ikuini", "kwa",
               "zzzz", "", "   ", "'", "a", "S\u00e3o", "ar\u00fasha"]
    for op in ("search_regions", "search_districts", "search_wards", "search_locations"):
        calls += [(op, {"query": query}) for query in queries]
    for within in (arusha, arumeru, tanga, akheri, "TZ-REG-NOWHERE", ""):
        for op in ("search_regions", "search_districts", "search_wards", "search_locations"):
            calls += [(op, {"query": query, "within": within}) for query in ("ma", "arusha")]
    for limit in (1, 3, 10, 10000):
        for op in ("search_wards", "search_locations"):
            calls += [(op, {"query": query, "limit": limit}) for query in ("ma", "moro", "zzzz")]
    calls += [("search_locations", {"query": "ma", "within": tanga, "limit": 5}),
              ("search_wards", {"query": "majengo", "within": tanga, "limit": 2})]
    for limit in (0, -1, 1.5):
        calls.append(("search_locations", {"query": "ma", "limit": limit}))
    calls.append(("search_wards", {"query": "", "limit": 0}))
    fuzzy_queries = ["morogro", "dar es salam", "arusa", "dodma", "mwanzaa", "kinondni",
                     "aru", "arsh", "xxxxxxxx", "majngo", "zanzibar", "Morogoro", "moro"]
    for op in ("search_regions", "search_districts", "search_wards", "search_locations"):
        calls += [(op, {"query": query, "fuzzy": True}) for query in fuzzy_queries]
    calls += [("search_locations", {"query": "morogro", "fuzzy": False}),
              ("search_locations", {"query": "majngo", "fuzzy": True, "within": tanga}),
              ("search_locations", {"query": "majngo", "fuzzy": True, "limit": 3})]
    return calls


def run(ref: Reference, op: str, args: dict) -> dict:
    try:
        result = getattr(ref, op)(**args)
    except AmbiguousName as error:
        return {"error": "ambiguous_name", "ids": [r["id"] for r in error.matches]}
    except InvalidArgument:
        return {"error": "invalid_argument"}
    if op in VALUE_OPS:
        return {"value": result}
    if op in RECORD_OPS:
        return {"id": result["id"] if result else None}
    return {"ids": None if result is None else [r["id"] for r in result]}


def build(root: Path) -> dict[str, str]:
    ref = load(root)
    cases, seen = [], set()
    for op, args in plan(ref):
        signature = json.dumps([op, args], sort_keys=True, ensure_ascii=False)
        if signature in seen:
            raise SystemExit(f"duplicate fixture case: {signature}")
        seen.add(signature)
        cases.append({"op": op, "args": args, "expect": run(ref, op, args)})
    header = {
        "contract_version": CONTRACT_VERSION,
        "dataset_version": ref.dataset["dataset_version"],
        "description": "Generated by scripts/build_fixtures.py from the reference "
                       "implementation. See docs/api-contract.md. Do not edit by hand.",
        "case_count": len(cases),
    }
    lines = ",\n".join(json.dumps(case, ensure_ascii=False) for case in cases)
    contract = (json.dumps(header, ensure_ascii=False, indent=2)[:-2]
                + ',\n  "cases": [\n' + lines + "\n  ]\n}\n")
    fold = json.dumps({
        "contract_version": CONTRACT_VERSION,
        "description": "Accented Latin letters (U+00C0-U+017F) and their ASCII replacements, "
                       "used by step 2 of the search key. See docs/api-contract.md.",
        "map": FOLD_MAP,
    }, ensure_ascii=False, indent=2) + "\n"
    return {CONTRACT_JSON: contract, FOLD_JSON: fold}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="verify committed fixtures against a fresh build; write nothing")
    args = parser.parse_args()
    outputs = build(paths.ROOT)
    if args.check:
        stale = [relative for relative, text in outputs.items()
                 if not (paths.ROOT / relative).is_file()
                 or (paths.ROOT / relative).read_text(encoding="utf-8") != text]
        if stale:
            print("Fixtures are missing or out of date: " + ", ".join(stale))
            print("Run `python scripts/build_fixtures.py` and commit the result.")
            return 1
        print(f"OK: {len(outputs)} fixture files match a fresh build.")
        return 0
    for relative, text in outputs.items():
        path = paths.ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    print(f"Wrote {json.loads(outputs[CONTRACT_JSON])['case_count']} contract cases.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
