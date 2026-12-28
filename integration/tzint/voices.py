"""Running the same requests through every SDK, and through the reference.

A "voice" is one way of asking: an SDK, or the Laravel package used in one of
its three ways. Every voice reads the same request file and writes one
normalised answer per line (see integration/README.md for the format).
"""

from __future__ import annotations

import json
import multiprocessing
from pathlib import Path

from . import core
from .core import DRIVERS, Result, repo

# Order of the fields in a normalised record.
RECORD_FIELDS = ("id", "name", "level", "country_code", "parent_id", "district_id", "region_id")

# voice -> (SDK it belongs to, description)
VOICES = {
    "javascript": ("javascript", "the built package (dist/index.js, ES module)"),
    "python": ("python", "the source package (src/tanzania_geo)"),
    "php": ("php", "the static TanzaniaGeo class"),
    "laravel": ("laravel", "GeoService resolved from a Laravel application"),
    "laravel-facade": ("laravel", "the Geo facade"),
    "laravel-cached": ("laravel", "GeoService with the result cache on, second (cached) answer"),
    "dart": ("dart", "the package run on the Dart VM"),
}


def command(voice: str, requests: Path, answers: Path) -> tuple[list[str], dict[str, str]]:
    """The command that answers ``requests`` with this voice, and its environment."""
    if voice == "javascript":
        entry = repo("javascript") / "dist" / "index.js"
        return ["node", str(DRIVERS / "driver.mjs"), str(requests), str(answers),
                entry.as_uri()], {}
    if voice == "python":
        source = repo("python")
        return [core.python_of(source), str(DRIVERS / "driver.py"), str(requests),
                str(answers)], {"PYTHONPATH": str(source / "src")}
    if voice == "php":
        return ["php", str(DRIVERS / "driver.php"), str(requests), str(answers),
                str(repo("php") / "vendor" / "autoload.php"), "sdk"], {}
    if voice.startswith("laravel"):
        mode = {"laravel": "service", "laravel-facade": "facade", "laravel-cached": "cached"}[voice]
        return ["php", "-d", "memory_limit=2G", str(DRIVERS / "driver.php"), str(requests),
                str(answers), str(repo("laravel") / "vendor" / "autoload.php"), mode], {}
    if voice == "dart":
        packages = repo("dart") / ".dart_tool" / "package_config.json"
        return ["dart", f"--packages={packages}", str(DRIVERS / "driver.dart"), str(requests),
                str(answers)], {}
    raise ValueError(voice)


def missing(voice: str) -> str | None:
    """Why this voice cannot run here, or None if it can."""
    needs = {
        "javascript": (repo("javascript") / "dist" / "index.js", "run `npm ci && npm run build`"),
        "python": (repo("python") / "src" / "tanzania_geo", "check out the Python SDK"),
        "php": (repo("php") / "vendor" / "autoload.php", "run `composer install`"),
        "dart": (repo("dart") / ".dart_tool" / "package_config.json", "run `dart pub get`"),
    }
    path, fix = needs.get(voice, (repo("laravel") / "vendor" / "autoload.php",
                                  "run `composer install`"))
    return None if path.exists() else f"{path} not found ({fix})"


def ask(voice: str, requests: Path, answers: Path, offline: bool = False) -> Result:
    arguments, environment = command(voice, requests, answers)
    return core.run(arguments, env=environment, offline=offline)


def write_requests(path: Path, requests: list[tuple[str, dict]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for op, args in requests:
            handle.write(json.dumps({"op": op, "args": args}, ensure_ascii=False,
                                    separators=(",", ":")) + "\n")


# -- the reference ---------------------------------------------------------------

_reference = None
_contract_version = None


def _load_reference():
    global _reference, _contract_version
    if _reference is None:
        from tzgeo import paths
        from tzgeo.reference import Reference
        _reference = Reference(*(core.load_json(core.ROOT / p) for p in (
            paths.REGIONS_JSON, paths.DISTRICTS_JSON, paths.WARDS_JSON, paths.DATASET)))
        _contract_version = core.load_json(core.ROOT / "fixtures/contract.json")["contract_version"]
    return _reference


def normalise(record: dict) -> list:
    return [record.get(field) for field in RECORD_FIELDS]


def reference_answer(request: tuple[str, dict]) -> dict:
    """What the API contract's reference implementation answers, normalised."""
    from tzgeo.reference import AmbiguousName, InvalidArgument
    reference = _load_reference()
    op, args = request
    try:
        result = getattr(reference, op)(**args)
    except AmbiguousName as error:
        return {"error": "ambiguous_name", "records": [normalise(m) for m in error.matches]}
    except InvalidArgument:
        return {"error": "invalid_argument"}
    if op == "get_dataset_info":
        # The reference describes the dataset; the contract version comes from
        # the fixtures that are generated with it.
        return {"info": {"dataset_version": result["dataset_version"],
                         "schema_version": result["schema_version"],
                         "contract_version": _contract_version,
                         "country_code": result["country_code"],
                         "record_counts": result["record_counts"]}}
    if result is None:
        return {"none": True}
    if isinstance(result, str):
        return {"value": result}
    if isinstance(result, list):
        return {"records": [normalise(r) for r in result]}
    return {"record": normalise(result)}


def reference_answers(requests: list[tuple[str, dict]], path: Path) -> None:
    """Answer every request with the reference, using every processor."""
    with multiprocessing.get_context("spawn").Pool() as pool, \
            path.open("w", encoding="utf-8", newline="\n") as handle:
        for answer in pool.imap(reference_answer, requests, chunksize=500):
            handle.write(json.dumps(answer, ensure_ascii=False, separators=(",", ":")) + "\n")


def compare(expected: Path, actual: Path) -> tuple[int, list[int]]:
    """Number of answers in ``actual`` and the indexes where it differs from ``expected``.

    Lines are compared as text first, which is nearly always enough; a pair
    that differs as text is compared as JSON values, so that two spellings of
    the same value (an escaped character, say) are not reported as different.
    """
    different: list[int] = []
    count = 0
    with expected.open(encoding="utf-8") as left, actual.open(encoding="utf-8") as right:
        for index, want in enumerate(left):
            got = right.readline()
            if got == "":
                different.append(index)
                continue
            count += 1
            if want != got and json.loads(want) != json.loads(got):
                different.append(index)
        count += sum(1 for _ in right)
    return count, different


def line(path: Path, index: int) -> str:
    with path.open(encoding="utf-8") as handle:
        for number, text in enumerate(handle):
            if number == index:
                return text.rstrip("\n")
    return "(no answer)"
