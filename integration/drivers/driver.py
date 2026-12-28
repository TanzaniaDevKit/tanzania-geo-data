"""Integration driver for the Python SDK. See integration/README.md.

    python driver.py <requests.jsonl> <answers.jsonl>

The SDK is whichever ``tanzania_geo`` the interpreter finds (PYTHONPATH or an
installed wheel). Reads one request per line, writes one normalised answer per line.
"""

import json
import sys

import tanzania_geo as geo


def record(r):
    return [r.id, r.name, r.level, r.country_code, r.parent_id,
            getattr(r, "district_id", None), getattr(r, "region_id", None)]


def answer(op, args):
    try:
        result = getattr(geo, op)(**args)
    except geo.AmbiguousNameError as error:
        return {"error": "ambiguous_name", "records": [record(m) for m in error.matches]}
    except (TypeError, ValueError):
        return {"error": "invalid_argument"}
    if op == "get_dataset_info":
        return {"info": {
            "dataset_version": result.dataset_version,
            "schema_version": result.schema_version,
            "contract_version": result.contract_version,
            "country_code": result.country_code,
            "record_counts": {"regions": result.record_counts.regions,
                              "districts": result.record_counts.districts,
                              "wards": result.record_counts.wards},
        }}
    if result is None:
        return {"none": True}
    if isinstance(result, str):
        return {"value": result}
    if isinstance(result, list):
        return {"records": [record(r) for r in result]}
    return {"record": record(result)}


def main():
    with open(sys.argv[1], encoding="utf-8") as requests, \
            open(sys.argv[2], "w", encoding="utf-8", newline="\n") as answers:
        for line in requests:
            call = json.loads(line)
            answers.write(json.dumps(answer(call["op"], call["args"]), ensure_ascii=False,
                                     separators=(",", ":")) + "\n")


main()
