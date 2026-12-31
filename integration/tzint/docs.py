"""Documentation consistency: what the documents say against what is true.

Every figure a README quotes is recomputed here from the canonical dataset or
read from the package's own manifest. Nothing is taken from another document.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from . import core
from .core import CANONICAL, ROOT, Stage, load_json, repo, sha256

OPERATIONS = (
    "get_regions", "get_region_by_id", "get_region_by_name", "search_regions",
    "get_districts", "get_district_by_id", "get_district_by_name", "get_districts_by_region",
    "search_districts", "get_wards", "get_ward_by_id", "get_ward_by_name",
    "get_wards_by_district", "get_wards_by_region", "search_wards", "search_locations",
    "get_location_by_id", "get_location_hierarchy", "get_children", "get_parent",
    "get_all_locations", "get_dataset_info", "search_key",
)


def _camel(name: str) -> str:
    return re.sub(r"_([a-z])", lambda m: m.group(1).upper(), name)


def _laravel(name: str) -> str:
    camel = _camel(name)
    return camel[3].lower() + camel[4:] if camel.startswith("get") else camel


# Per SDK: where it is published, how its methods are spelled, what it says it runs on.
SDK_DOCS = {
    "javascript": {
        "registry": "npm", "names": {_camel(op) for op in OPERATIONS},
        "runtime": ("Node.js 18 and later", r"\|\s*Node\.js\s*\|\s*18 and later"),
    },
    "python": {
        "registry": "PyPI", "names": set(OPERATIONS),
        "runtime": ("Python 3.10 and later", r"Python 3\.10 and later"),
    },
    "php": {
        "registry": "Packagist", "names": {_camel(op) for op in OPERATIONS},
        "runtime": ("PHP 8.2 and later", r"PHP 8\.2 and later"),
    },
    "laravel": {
        "registry": "Packagist",
        "names": {_laravel(op) for op in OPERATIONS} | {_camel(op) for op in OPERATIONS},
        "runtime": ("Laravel 12 and 13", r"Laravel 12 and 13"),
    },
    "dart": {
        "registry": "pub.dev", "names": {_camel(op) for op in OPERATIONS},
        "runtime": ("Dart 3.0 minimum", r"The minimum is Dart 3\.0"),
    },
}

# Words that would claim more than is true while nothing has been released, the
# dataset has no license and the data is not an official publication. The
# software is MIT licensed; saying that of the data would be an overclaim.
OVERCLAIMS = (
    r"production[- ]ready", r"\bstable release\b", r"\bgovernment[- ](?:approved|verified|data)\b",
    r"\bofficially (?:endorsed|approved|supported)\b",
    r"\b(?:data|dataset|records)\b[^.\n]{0,60}\b(?:is|are)\s+(?:MIT|open)[- ]licensed\b",
    r"\b(?:data|dataset)\b[^.\n]{0,40}\b(?:released|licensed|available) under (?:the )?MIT\b",
    r"\bMIT[- ]licensed (?:data|dataset)\b",
    r"img\.shields\.io", r"\bnow available on\b",
)

# The standard text, as the LICENSE file of each repository must begin.
MIT_HEAD = ("MIT License\n\nCopyright (c) 2026 Fikiri SM\n\n"
            "Permission is hereby granted, free of charge")
# What every copy of the dataset notice says.
NOTICE_EXCLUSION = "It does not cover the dataset."
NOTICE_NO_LICENSE = "No license has been assigned to the dataset."
# The SDKs that embed the dataset. The Laravel package embeds none.
WITH_DATA = ("javascript", "python", "php", "dart")


def _facts() -> dict:
    """Figures recomputed from the canonical dataset with the reference implementation."""
    from tzgeo.naming import search_key

    from . import voices
    reference = voices._load_reference()
    wards = load_json(ROOT / CANONICAL["wards.json"])

    def repeated(key) -> tuple[int, int]:
        districts, count = defaultdict(set), defaultdict(int)
        for ward in wards:
            districts[key(ward["name"])].add(ward["district_id"])
            count[key(ward["name"])] += 1
        names = [name for name, where in districts.items() if len(where) > 1]
        return len(names), sum(count[name] for name in names)

    try:
        reference.get_ward_by_name("Majengo")
        majengo = 1
    except Exception as error:                              # AmbiguousName carries the matches
        majengo = len(error.matches)
    return {
        "regions": len(reference.get_regions()), "districts": len(reference.get_districts()),
        "wards": len(reference.get_wards()),
        "shared_names": repeated(lambda name: name)[0],
        "ambiguous_lookups": repeated(search_key)[0],
        "majengo": majengo,
        "arumeru_wards": len(reference.get_wards_by_district("TZ-DIS-ARUSHA-ARUMERU")),
        "arusha_districts": ", ".join(
            d["name"] for d in reference.get_districts_by_region("TZ-REG-ARUSHA")),
        "ma_matches": len(reference.search_locations("ma")),
        "morogoro": [r["level"] for r in reference.search_locations("Morogoro")],
    }


def _known_hashes() -> set[str]:
    known = {sha256(ROOT / path) for path in CANONICAL.values()}
    dataset = load_json(ROOT / CANONICAL["dataset.json"])
    known |= {entry["sha256"] for entry in dataset["files"].values()}
    known.add(dataset["source"]["sha256"])
    known |= {sha256(repo(sdk) / "data" / "lock.json") for sdk in core.REPOS}
    return known


def _manifest_runtime(sdk: str) -> str:
    source = repo(sdk)
    if sdk == "javascript":
        return load_json(source / "package.json")["engines"]["node"]
    if sdk == "python":
        return re.search(r'requires-python = "([^"]+)"',
                         (source / "pyproject.toml").read_text())[1]
    if sdk == "php":
        return load_json(source / "composer.json")["require"]["php"]
    if sdk == "laravel":
        return load_json(source / "composer.json")["require"]["illuminate/support"]
    return re.search(r"sdk: (\S+)", (source / "pubspec.yaml").read_text())[1]


# The approved statement of where the data comes from. Every README carries it
# word for word; line breaks may fall anywhere.
PROVENANCE = (
    "The TanzaniaGeo geographical dataset was compiled by consulting geographical information "
    "published in National Bureau of Statistics (NBS) books and publications. The project "
    "structures this information into developer-friendly formats to make Tanzanian geographical "
    "data easier to access and integrate into software applications.")
CREATOR = "Created by Fikiri SM."


def _flat(text: str) -> str:
    """Text with every run of whitespace collapsed, so that wrapping does not matter."""
    return " ".join(text.split())


MANIFEST_RUNTIME = {"javascript": ">=18", "python": ">=3.10", "php": ">=8.2",
                    "laravel": "^12.0 || ^13.0", "dart": "^3.0.0"}


def docs() -> Stage:
    stage = Stage("Documentation consistency")
    facts = _facts()
    dataset = load_json(ROOT / CANONICAL["dataset.json"])
    contract = load_json(ROOT / CANONICAL["contract.json"])
    version, contract_version = dataset["dataset_version"], contract["contract_version"]
    known_hashes = _known_hashes()
    stage.data["facts"] = facts
    counts = f"{facts['regions']} regions, {facts['districts']} districts, {facts['wards']:,} wards"

    # -- the data repository --------------------------------------------------------
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    model = (ROOT / "docs/data-model.md").read_text(encoding="utf-8")
    api = (ROOT / "docs/api-contract.md").read_text(encoding="utf-8")
    stage.check("README states the draft status and that no release has been tagged",
                f"Status: draft {version}." in readme
                and "No dataset release has been tagged" in readme, sdk="data")
    stage.check("README gives the approved provenance statement and names the creator",
                PROVENANCE in _flat(readme) and CREATOR in readme, sdk="data")
    stage.check("README says the data is not official and that NBS does not endorse the project",
                "not an official dataset" in _flat(readme)
                and "NBS does not endorse, own, maintain or sponsor it" in _flat(readme),
                sdk="data")
    stage.check("the record counts in the README are the dataset's",
                all(f"| {name} | {facts[name.lower()]:,} |" in readme
                    for name in ("Regions", "Districts", "Wards")), counts, "data")
    for name, text in (("README.md", readme), ("docs/data-model.md", model),
                       ("docs/api-contract.md", api)):
        stage.check(
            f"{name} gives the duplicate ward-name figures recomputed from the dataset",
            re.search(rf"\b{facts['shared_names']} (?:ward )?names\b", text) is not None
            and re.search(rf"\b{facts['ambiguous_lookups']}\b", text) is not None
            and "232 ward names occur" not in text,
            f"{facts['shared_names']} shared names, {facts['ambiguous_lookups']} ambiguous "
            "lookups", "data")
    stage.check("docs/data-model.md explains why the three counts (232, 244, 246) differ",
                all(text in model for text in ("232", "mixed case", "Kimang'a", "Ng'apa")),
                sdk="data")
    license_file = _read(ROOT / "LICENSE")
    stage.check("LICENSE applies the MIT License to the software and says it does not cover "
                "the dataset",
                "MIT License\n\nCopyright (c) 2026 Fikiri SM" in license_file
                and "does\n   NOT cover the dataset" in license_file
                and not license_file.startswith("MIT License"), sdk="data")
    notice = _flat(_read(ROOT / "DATA-NOTICE.md"))
    stage.check("DATA-NOTICE.md gives the provenance and says the dataset has no license",
                PROVENANCE in notice and NOTICE_EXCLUSION in notice
                and NOTICE_NO_LICENSE in notice
                and "NBS does not endorse, own, maintain or sponsor it" in notice, sdk="data")
    licensing = _flat(_read(ROOT / "LICENSING.md"))
    release = load_json(ROOT / "data" / "metadata" / "release.json")["license"]
    stage.check("LICENSING.md and release.json: software MIT, data license unresolved",
                "| Geographical dataset | **No license assigned.**" in licensing
                and "| Is the dataset covered by the MIT License? | **No** |" in licensing
                and release["tooling"]["spdx"] == "MIT" and release["data"]["spdx"] is None
                and release["data"]["status"] == "unresolved",
                f"tooling {release['tooling']['spdx']}, data {release['data']['status']}", "data")

    # -- each SDK ---------------------------------------------------------------------
    for sdk, spec in SDK_DOCS.items():
        source = repo(sdk)
        readme = (source / "README.md").read_text(encoding="utf-8")
        changelog = (source / "CHANGELOG.md").read_text(encoding="utf-8")
        registry = spec["registry"]

        stage.check(f"README status notice: {version} draft, not published to {registry}",
                    f"Status: {version} draft — not published to {registry}." in readme, sdk=sdk)
        stage.check("README says the package cannot be installed from the registry yet",
                    f"is not on {registry} yet" in _flat(readme), sdk=sdk)
        stage.check("README gives the approved provenance statement and names the creator",
                    PROVENANCE in _flat(readme) and CREATOR in readme, sdk=sdk)
        stage.check("README says NBS does not endorse the project",
                    "NBS does not endorse, own, maintain or sponsor it" in _flat(readme),
                    sdk=sdk)
        stage.check("README says the data is not official and what it is not",
                    "official register" in readme and "not government verification" in readme,
                    sdk=sdk)
        stage.check("README: the software is MIT licensed and the dataset is not covered",
                    re.search(r"## License\s+The software in this repository is released under "
                              r"the \[MIT License\]\(", readme) is not None
                    and "the mit license does not cover the geographical dataset"
                    in _flat(readme).replace("*", "").lower()
                    and "No license has been assigned to the dataset" in _flat(readme)
                    and "`LICENSING.md`" in readme, sdk=sdk)
        if sdk in WITH_DATA:
            notice = _flat(_read(source / "DATA-NOTICE.md"))
            stage.check("DATA-NOTICE.md gives the provenance and says the dataset has no license",
                        PROVENANCE in notice and NOTICE_EXCLUSION in notice
                        and NOTICE_NO_LICENSE in notice
                        and "NBS does not endorse, own, maintain or sponsor it" in notice,
                        sdk=sdk)
        stage.check("the record counts in the README are the dataset's", counts in readme,
                    counts, sdk)
        row = rf"\|\s*0\.1\.0\s*\|(?:\s*\^0\.1\.0\s*\|)?\s*{re.escape(version)}\s*\|\s*" \
              rf"{re.escape(contract_version)}\s*\|"
        stage.check("the version table names the canonical dataset and contract versions",
                    re.search(row, readme) is not None,
                    f"dataset {version}, contract {contract_version}", sdk)
        stage.check(
            "duplicate ward-name figures are the recomputed ones",
            f"{facts['shared_names']} ward names occur in more than" in readme
            and f"{facts['ambiguous_lookups']} ambiguous" in readme
            and f"`Majengo` occurs in {facts['majengo']}" in readme and "232" not in readme,
            f"{facts['shared_names']} shared, {facts['ambiguous_lookups']} ambiguous, Majengo in "
            f"{facts['majengo']}", sdk)
        stage.check(
            "the quick-start results are what the dataset gives",
            f"{facts['arumeru_wards']} wards, in name order" in readme
            and facts["arusha_districts"] in readme
            and facts["morogoro"] == ["region", "district"]
            and "the region Morogoro, then the district Morogoro" in readme,
            f"{facts['arumeru_wards']} wards in Arumeru; {facts['arusha_districts']}", sdk)
        if "`ma` alone matches" in readme:
            stage.check("the number of places matching `ma` is right",
                        f"`ma` alone matches {facts['ma_matches']} places" in readme,
                        str(facts["ma_matches"]), sdk)

        # Method names used anywhere in the README must exist in this SDK.
        if sdk == "python":
            used = set(re.findall(r"\b((?:get|search)_[a-z_]+)\b", readme))
        else:
            used = set(re.findall(r"\b((?:get|search)[A-Z][A-Za-z]+)\b", readme))
        if sdk == "laravel":
            used |= set(re.findall(r"Geo::([a-zA-Z]+)\(", readme))
        unknown = sorted(used - spec["names"] - {"getFacadeAccessor", "getMessage"})
        stage.check("every method the README mentions exists in the API",
                    not unknown, f"{len(used)} names checked"
                    + (f"; unknown: {', '.join(unknown)}" if unknown else ""), sdk)

        runtime = _manifest_runtime(sdk)
        stage.check(
            f"supported versions: the README ({spec['runtime'][0]}) agrees with the manifest",
            runtime == MANIFEST_RUNTIME[sdk] and re.search(spec["runtime"][1], readme) is not None,
            f"manifest says {runtime}", sdk)

        hashes = set(re.findall(r"\b[0-9a-f]{64}\b", readme + changelog))
        stage.check("every checksum quoted in the README and changelog is a canonical one",
                    hashes <= known_hashes, f"{len(hashes)} quoted", sdk)
        found = [pattern for pattern in OVERCLAIMS if re.search(pattern, readme, re.IGNORECASE)]
        stage.check("the README makes no claim of release, endorsement or a licensed dataset",
                    not found, "; ".join(found), sdk)
        stage.check("the changelog marks 0.1.0 as an unreleased draft",
                    re.search(r"## \[?0\.1\.0\]? - unreleased draft", changelog) is not None,
                    sdk=sdk)

    # -- platform statements that must stay explicit ------------------------------------
    dart = (repo("dart") / "README.md").read_text(encoding="utf-8")
    stage.check("the Dart README keeps Android, Windows and physical phones marked as not tested",
                re.search(r"\*\*Not tested:\*\* Android", dart) is not None
                and "Windows" in dart and re.search(r"physical\s+phones", dart) is not None,
                sdk="dart")
    stage.check("the Dart README does not list Android among the tested Flutter targets",
                not re.search(r"\| Flutter targets \|[^\n]*Android", dart), sdk="dart")
    laravel = (repo("laravel") / "README.md").read_text(encoding="utf-8")
    stage.check("the Laravel README says Laravel 11 is not supported",
                "**Laravel 11 is not supported.**" in laravel, sdk="laravel")
    stage.check("the Laravel README describes the facade's handling of a non-integer limit (KD-1)",
                "the facade is more lenient" in laravel and "limit: 1.5" in laravel,
                sdk="laravel")
    javascript = (repo("javascript") / "README.md").read_text(encoding="utf-8")
    stage.check("the JavaScript README says it was not tested in real browsers",
                "not in real browsers" in javascript, sdk="javascript")

    # -- licences and release guards ------------------------------------------------------
    license_fields = {
        "javascript": load_json(repo("javascript") / "package.json").get("license"),
        "php": load_json(repo("php") / "composer.json").get("license"),
        "laravel": load_json(repo("laravel") / "composer.json").get("license"),
        "python": (re.search(r'^license = "([^"]+)"$',
                             (repo("python") / "pyproject.toml").read_text(), re.MULTILINE)
                   or [None, "none declared"])[1],
        "dart": "MIT" if _read(repo("dart") / "LICENSE").startswith(MIT_HEAD) else "not MIT",
    }
    stage.data["license_fields"] = license_fields
    stage.check("every SDK declares the MIT License for its software",
                set(license_fields.values()) == {"MIT"},
                ", ".join(f"{sdk}: {value}" for sdk, value in license_fields.items()))
    stage.check("every SDK's LICENSE is the MIT text, with the creator's copyright line",
                all(_read(repo(sdk) / "LICENSE").startswith(MIT_HEAD) for sdk in core.REPOS))
    statuses = {sdk: load_json(repo(sdk) / "data" / "dataset.json")["license"]["data"]["status"]
                for sdk in WITH_DATA}
    stage.check("the dataset metadata each SDK vendors still records the data license as "
                "unresolved", set(statuses.values()) == {"unresolved"},
                ", ".join(f"{sdk}: {value}" for sdk, value in statuses.items()))

    guards = {
        "data": ([core.python_of(ROOT), "scripts/check_release.py", "v0.1.0"], ROOT),
        "php": (["composer", "release:check", "v0.1.0"], repo("php")),
        "laravel": (["composer", "release:check", "v0.1.0"], repo("laravel")),
        "dart": (["dart", "run", "tool/check_release.dart", "v0.1.0"], repo("dart")),
    }
    for name, (command, cwd) in guards.items():
        result = core.run(command, cwd=cwd)
        reasons = len(re.findall(r"^\s*(?:-|\d+\.|BLOCKED:)\s", result.output, re.MULTILINE))
        stage.check("its release check still refuses a release", not result.ok,
                    f"exit {result.code}, {reasons} reason(s) listed", name)
    stage.check("npm publish is blocked by \"private\": true",
                load_json(repo("javascript") / "package.json").get("private") is True,
                sdk="javascript")
    stage.check("PyPI upload is blocked by the Private :: Do Not Upload classifier",
                "Private :: Do Not Upload" in (repo("python") / "pyproject.toml").read_text(),
                sdk="python")
    stage.check("pub.dev publishing is blocked by publish_to: none",
                "publish_to: none" in (repo("dart") / "pubspec.yaml").read_text(), sdk="dart")
    return stage


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""
