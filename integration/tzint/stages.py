"""The dataset, contract and differential stages."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import core, voices
from .core import CANONICAL, ROOT, Stage, load_json, repo, sha256
from .requests import build_requests

# What each SDK runs to prove that its vendored and generated data are intact.
DATA_CHECKS = {
    "javascript": [["node", "scripts/sync-data.mjs", "--verify"],
                   ["node", "scripts/generate-data.mjs", "--check"]],
    "python": [["{python}", "scripts/sync_data.py", "--verify"],
               ["{python}", "scripts/generate_data.py", "--check"]],
    "php": [["php", "scripts/sync-data.php", "--verify"],
            ["php", "scripts/generate-data.php", "--check"]],
    "laravel": [["php", "scripts/sync-fixtures.php", "--verify"]],
    "dart": [["dart", "run", "tool/sync_data.dart", "--verify"],
             ["dart", "run", "tool/generate_data.dart", "--check"]],
}

# Each SDK's own test of the shared fixtures, and how to read its result.
NATIVE_CONTRACT = {
    "javascript": (["npx", "vitest", "run", "test/contract.test.ts"],
                   r"Tests\s+(\d+) passed(?! \|)|Tests\s+(\d+) passed"),
    "python": (["{python}", "-m", "pytest", "tests/test_contract.py"], r"(\d+) passed"),
    "php": (["vendor/bin/phpunit", "tests/ContractTest.php"], r"OK \((\d+) tests?"),
    "laravel": (["vendor/bin/phpunit", "tests/ContractTest.php"], r"OK \((\d+) tests?"),
    "dart": (["dart", "test", "test/contract_test.dart"], r"\+(\d+): All tests passed"),
}

# A difference that is understood, documented and reported every time, never hidden.
KNOWN_DEVIATIONS = {
    "KD-1": {
        "voice": "laravel-facade",
        "summary": "Through the Laravel Geo facade a non-integer limit is converted, not rejected",
        "detail": (
            "The API contract asks for an invalid-argument error when `limit` is not an "
            "integer. PHP enforces the `?int` parameter with a TypeError only when the call is "
            "made from a file that declares strict_types. Laravel's facade forwards every call "
            "from its own file, which does not, so `Geo::searchWards('ma', limit: 1.5)` is "
            "truncated to `limit: 1` with a deprecation notice, whatever the caller declares. "
            "The injected GeoService and the PHP SDK reject the value when the caller is strict. "
            "Documented in the Laravel README under Limitations; changing it would change the "
            "package's behaviour and is left to the maintainer."
        ),
    },
}


def _known_deviation(voice: str, request: tuple[str, dict]) -> str | None:
    limit = request[1].get("limit")
    if voice == "laravel-facade" and isinstance(limit, float) and not limit.is_integer():
        return "KD-1"
    return None


def _fill(command: list[str], sdk: str) -> list[str]:
    return [part.replace("{python}", core.python_of(repo(sdk))) for part in command]


# -- 1. dataset consistency ---------------------------------------------------------

def datasets(work: Path) -> Stage:
    stage = Stage("Dataset consistency")
    dataset = load_json(ROOT / CANONICAL["dataset.json"])
    contract = load_json(ROOT / CANONICAL["contract.json"])
    records = {level: load_json(ROOT / CANONICAL[f"{level}s.json"])
               for level in ("region", "district", "ward")}
    canonical = {name: sha256(ROOT / path) for name, path in CANONICAL.items()}
    versions = {"dataset": dataset["dataset_version"], "schema": dataset["schema_version"],
                "contract": contract["contract_version"]}
    counts = {f"{level}s": len(found) for level, found in records.items()}
    stage.data.update(versions=versions, record_counts=counts, canonical_sha256=canonical,
                      contract_cases=len(contract["cases"]), sdks={})

    # The canonical repository agrees with itself.
    listed = dataset["files"]
    stage.check("canonical data files match the checksums in dataset.json",
                all(sha256(ROOT / path) == entry["sha256"] for path, entry in listed.items()),
                f"{len(listed)} files")
    stage.check("record counts in dataset.json match the records",
                all(dataset["record_counts"][name] == count for name, count in counts.items()),
                ", ".join(f"{count} {name}" for name, count in counts.items()))
    stage.check("the fixture file holds the number of cases it declares",
                contract["case_count"] == len(contract["cases"]) == 433,
                f"{len(contract['cases'])} cases, contract {versions['contract']}")
    stage.check("the fixtures were generated for this dataset version",
                contract["dataset_version"] == versions["dataset"])
    with (ROOT / "data/registry/ids.csv").open(encoding="utf-8", newline="") as handle:
        registered = {row["id"] for row in csv.DictReader(handle)}
    everything = [r for found in records.values() for r in found]
    ids = [r["id"] for r in everything]
    stage.check("identifiers are unique and every one is in the frozen registry",
                len(set(ids)) == len(ids) and set(ids) <= registered,
                f"{len(ids)} identifiers, {len(registered)} registered")
    by_id = {r["id"]: r for r in everything}
    broken = [r["id"] for r in records["district"]
              if by_id.get(r["parent_id"], {}).get("level") != "region"
              or r["region_id"] != r["parent_id"]]
    broken += [r["id"] for r in records["ward"]
               if by_id.get(r["parent_id"], {}).get("level") != "district"
               or r["district_id"] != r["parent_id"]
               or r["region_id"] != by_id[r["parent_id"]]["region_id"]]
    broken += [r["id"] for r in records["region"] if r["parent_id"] is not None]
    stage.check("every district has a region and every ward a district in the same region",
                not broken, f"{len(records['district']) + len(records['ward'])} relationships")

    # Each SDK's vendored copy.
    locks = {}
    for sdk in core.REPOS:
        folder = repo(sdk) / "data"
        vendored = {}
        for name in CANONICAL:
            if (folder / name).exists():
                vendored[name] = sha256(folder / name)
        expected = set(CANONICAL) if sdk != "laravel" else {"contract.json"}
        same = [name for name, digest in vendored.items() if digest == canonical[name]]
        stage.check("vendored files are byte-identical to the canonical ones",
                    set(vendored) == expected and len(same) == len(vendored),
                    f"{len(same)} of {len(expected)} files", sdk)
        lock = load_json(folder / "lock.json")
        locks[sdk] = sha256(folder / "lock.json")
        stage.check(
            "lock.json names the canonical versions and checksums",
            lock["datasetVersion"] == versions["dataset"]
            and lock["contractVersion"] == versions["contract"]
            and lock.get("schemaVersion", versions["schema"]) == versions["schema"]
            and all(canonical[name] == digest for name, digest in lock["files"].items())
            and set(lock["files"]) == expected,
            f"dataset {lock['datasetVersion']}, contract {lock['contractVersion']}", sdk)
        for command in DATA_CHECKS[sdk]:
            result = core.run(_fill(command, sdk), cwd=repo(sdk))
            stage.check(f"its own check passes: {' '.join(command[1:])}", result.ok,
                        "" if result.ok else result.tail(6), sdk)
        stage.data["sdks"][sdk] = {"vendored_sha256": vendored, "lock_sha256": locks[sdk]}
    full = {locks[sdk] for sdk in core.REPOS if sdk != "laravel"}
    stage.check("lock.json is byte-identical in the four SDKs that embed the dataset",
                len(full) == 1, next(iter(full)) if len(full) == 1 else str(full))

    # The records each SDK actually returns, field by field.
    requests = [("get_all_locations", {}), ("get_dataset_info", {})]
    voices.write_requests(work / "dataset-requests.jsonl", requests)
    wanted = {r["id"]: voices.normalise(r) for r in everything}
    for voice, (sdk, _) in voices.VOICES.items():
        if voice in ("laravel-facade", "laravel-cached"):
            continue
        problem = voices.missing(voice)
        if problem:
            stage.check("returns the canonical records", False, problem, sdk)
            continue
        answers = work / f"dataset-{voice}.jsonl"
        result = voices.ask(voice, work / "dataset-requests.jsonl", answers)
        if not result.ok:
            stage.check("returns the canonical records", False, result.tail(6), sdk)
            continue
        lines = answers.read_text(encoding="utf-8").splitlines()
        got = {r[0]: r for r in json.loads(lines[0])["records"]}
        stage.check(
            "returns every canonical record with the same identifier, name, level and parents",
            got == wanted and len(json.loads(lines[0])["records"]) == len(wanted),
            f"{len(got)} records, 7 fields each", sdk)
        info = json.loads(lines[1])["info"]
        stage.check(
            "reports the canonical dataset, schema and contract versions and record counts",
            (info["dataset_version"], info["schema_version"], info["contract_version"])
            == (versions["dataset"], versions["schema"], versions["contract"])
            and info["record_counts"] == counts and info["country_code"] == "TZ",
            f"dataset {info['dataset_version']}, schema {info['schema_version']}, "
            f"contract {info['contract_version']}", sdk)
    return stage


# -- 2. the shared contract -----------------------------------------------------------

def _project(answer: dict, expect: dict) -> dict:
    """An answer in the form the fixtures use (identifiers, not whole records)."""
    if "error" in answer:
        out = {"error": answer["error"]}
        if "records" in answer:
            out["ids"] = [r[0] for r in answer["records"]]
        return out
    if "none" in answer:
        return {"id": None}
    if "record" in answer:
        return {"id": answer["record"][0]}
    if "records" in answer:
        return {"ids": [r[0] for r in answer["records"]]}
    if "info" in answer:
        wanted = expect.get("value", {})
        return {"value": {key: answer["info"].get(key) for key in wanted}}
    return {"value": answer["value"]}


def contract(work: Path) -> Stage:
    stage = Stage("Shared API contract")
    fixtures = load_json(ROOT / CANONICAL["contract.json"])
    cases = fixtures["cases"]
    requests = [(case["op"], case["args"]) for case in cases]
    voices.write_requests(work / "contract-requests.jsonl", requests)
    voices.reference_answers(requests, work / "contract-reference.jsonl")
    stage.data.update(cases=len(cases), operations=dict(Counter(c["op"] for c in cases)),
                      voices={}, native={})

    for voice, (sdk, description) in voices.VOICES.items():
        problem = voices.missing(voice)
        if problem:
            stage.check(f"{voice}: the fixtures", False, problem, sdk)
            continue
        answers = work / f"contract-{voice}.jsonl"
        result = voices.ask(voice, work / "contract-requests.jsonl", answers)
        if not result.ok:
            stage.check(f"{voice}: the fixtures", False, result.tail(6), sdk)
            continue
        got = [json.loads(text) for text in answers.read_text(encoding="utf-8").splitlines()]
        wrong, deviations = [], []
        for index, case in enumerate(cases):
            expect = case["expect"]
            answer = _project(got[index], expect) if index < len(got) else None
            # A path that does not exist is null: {"ids": null} in the fixtures.
            if answer != expect and not (answer == {"id": None} and expect == {"ids": None}):
                known = _known_deviation(voice, (case["op"], case["args"]))
                (deviations if known else wrong).append(index)
        _, different = voices.compare(work / "contract-reference.jsonl", answers)
        unexplained = [i for i in different if not _known_deviation(voice, requests[i])]
        passed = len(cases) - len(wrong) - len(deviations)
        stage.data["voices"][voice] = {
            "sdk": sdk, "asked_of": description, "cases": len(cases), "passed": passed,
            "known_deviations": len(deviations), "failed": len(wrong),
            "whole_records_identical_to_reference": len(cases) - len(different),
        }
        stage.check(
            f"{voice}: {passed} of {len(cases)} fixture cases give the expected result",
            not wrong and not unexplained,
            (f"{len(deviations)} known deviation (KD-1); " if deviations else "")
            + f"whole records equal the reference in {len(cases) - len(different)} cases", sdk)
        for index in wrong[:5]:
            stage.note(f"{voice}: case {index} {cases[index]['op']} "
                       f"{json.dumps(cases[index]['args'], ensure_ascii=False)}",
                       f"expected {json.dumps(cases[index]['expect'])[:160]}, "
                       f"got {json.dumps(got[index])[:160]}", sdk)

    for sdk, (command, pattern) in NATIVE_CONTRACT.items():
        result = core.run(_fill(command, sdk), cwd=repo(sdk), env={"NO_COLOR": "1", "CI": "1"})
        match = re.search(pattern, re.sub(r"\x1b\[[0-9;]*m", "", result.output))
        count = next((int(group) for group in match.groups() if group), 0) if match else 0
        stage.data["native"][sdk] = {"command": " ".join(command).replace("{python}", "python"),
                                     "tests_passed": count,
                                     "exit_code": result.code}
        stage.check(f"its own contract test passes ({' '.join(command[-2:])})",
                    result.ok and count >= 1, f"{count} tests" if result.ok else result.tail(8),
                    sdk)
    return stage


# -- 3. differential testing ------------------------------------------------------------

def differential(work: Path, sample: int = 1) -> Stage:
    stage = Stage("Cross-language differential testing")
    from tzgeo.naming import search_key
    records = [load_json(ROOT / CANONICAL[f"{level}s.json"])
               for level in ("region", "district", "ward")]
    categorised = build_requests(*records, search_key)[::sample]
    requests = [(op, args) for _, op, args in categorised]
    categories = Counter(category for category, _, _ in categorised)
    voices.write_requests(work / "requests.jsonl", requests)
    print(f"  {len(requests)} requests; answering with the reference implementation",
          flush=True)
    voices.reference_answers(requests, work / "reference.jsonl")

    # The cache keeps every answer in memory, so the cached voice answers a slice.
    cached_step = 5
    cached = requests[::cached_step]
    voices.write_requests(work / "requests-cached.jsonl", cached)
    with (work / "reference.jsonl").open(encoding="utf-8") as full, \
            (work / "reference-cached.jsonl").open("w", encoding="utf-8") as part:
        for index, text in enumerate(full):
            if index % cached_step == 0:
                part.write(text)

    def run(voice: str):
        if voices.missing(voice):
            return voice, None
        suffix = "-cached" if voice == "laravel-cached" else ""
        return voice, voices.ask(voice, work / f"requests{suffix}.jsonl",
                                 work / f"answers-{voice}.jsonl")

    with ThreadPoolExecutor(max_workers=4) as pool:
        finished = dict(pool.map(run, voices.VOICES))

    total = identical = 0
    per_voice, discrepancies = {}, []
    by_category = {category: {"requests": count, "comparisons": 0, "different": 0}
                   for category, count in categories.items()}
    for voice, (sdk, description) in voices.VOICES.items():
        result = finished[voice]
        if result is None or not result.ok:
            stage.check(f"{voice}: answers every request", False,
                        voices.missing(voice) or result.tail(8), sdk)
            continue
        asked = cached if voice == "laravel-cached" else requests
        labels = categorised[::cached_step] if voice == "laravel-cached" else categorised
        suffix = "-cached" if voice == "laravel-cached" else ""
        answers = work / f"answers-{voice}.jsonl"
        count, different = voices.compare(work / f"reference{suffix}.jsonl", answers)
        known = [i for i in different if _known_deviation(voice, asked[i])]
        unexplained = [i for i in different if i not in set(known)]
        for index in range(len(asked)):
            by_category[labels[index][0]]["comparisons"] += 1
        for index in different:
            by_category[labels[index][0]]["different"] += 1
        total += len(asked)
        identical += len(asked) - len(different)
        per_voice[voice] = {
            "sdk": sdk, "asked_of": description, "requests": len(asked), "answers": count,
            "identical": len(asked) - len(different), "known_deviations": len(known),
            "unexplained": len(unexplained), "seconds": round(result.seconds, 1),
            "answer_bytes": answers.stat().st_size, "answers_sha256": sha256(answers),
        }
        for index in (known[:3] + unexplained[:20]):
            discrepancies.append({
                "voice": voice, "op": asked[index][0], "args": asked[index][1],
                "known_deviation": _known_deviation(voice, asked[index]),
                "reference": voices.line(work / f"reference{suffix}.jsonl", index)[:400],
                "answer": voices.line(answers, index)[:400],
            })
        stage.check(
            f"{voice}: {len(asked) - len(different)} of {len(asked)} answers identical to the "
            "reference", count == len(asked) and not unexplained,
            f"{len(known)} known deviation(s), KD-1" if known else "", sdk)

    # Laravel forwards to the PHP SDK: its answers must be the PHP SDK's, byte for byte.
    php, laravel = work / "answers-php.jsonl", work / "answers-laravel.jsonl"
    if php.exists() and laravel.exists():
        same = sha256(php) == sha256(laravel)
        stage.check("Laravel's forwarded answers are byte-identical to the PHP SDK's",
                    same, f"{len(requests)} answers, SHA-256 {sha256(php)[:16]}", "laravel")
        stage.data["laravel_equals_php"] = same
        facade = work / "answers-laravel-facade.jsonl"
        if facade.exists():
            _, differing = voices.compare(php, facade)
            explained = all(_known_deviation("laravel-facade", requests[i]) for i in differing)
            stage.check("the Laravel facade's answers equal the PHP SDK's except for KD-1",
                        explained, f"{len(requests) - len(differing)} identical, "
                        f"{len(differing)} known deviation(s)", "laravel")

    stage.data.update(
        requests=len(requests), sample=sample, categories=by_category, voices=per_voice,
        total_comparisons=total, identical_comparisons=identical,
        different_comparisons=total - identical,
        known_deviation_comparisons=sum(v["known_deviations"] for v in per_voice.values()),
        unexplained_comparisons=sum(v["unexplained"] for v in per_voice.values()),
        discrepancies=discrepancies, known_deviations=KNOWN_DEVIATIONS,
        reference_sha256=sha256(work / "reference.jsonl"),
    )
    return stage
