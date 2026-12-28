"""The integration report: one JSON file with everything, one Markdown summary."""

from __future__ import annotations

import json
from pathlib import Path

from . import core
from .core import TITLES, Stage


def _table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header),
            *("| " + " | ".join(str(cell) for cell in row) + " |" for row in rows), ""]


def write(stages: dict[str, Stage], environment: dict, folder: Path) -> tuple[Path, Path]:
    document = {
        "report": "cross-sdk-integration",
        "environment": environment,
        "summary": {name: stage.summary() for name, stage in stages.items()},
        "stages": {name: {"title": stage.title, "checks": stage.checks, "data": stage.data}
                   for name, stage in stages.items()},
    }
    json_path = folder / "integration-report.json"
    json_path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    markdown_path = folder / "integration-report.md"
    markdown_path.write_text(render(stages, environment), encoding="utf-8")
    return json_path, markdown_path


def render(stages: dict[str, Stage], environment: dict) -> str:
    out = [
        "# Cross-SDK integration report",
        "",
        "Written by `python integration/run.py`. Do not edit by hand; the complete record, "
        "with every check and every discrepancy, is `reports/integration-report.json`.",
        "",
        f"- Run on {environment['date']}, {environment['platform']}",
        "- Runtimes: " + "; ".join(f"{name} {value}" for name, value
                                   in environment["runtimes"].items()),
        f"- Stages run: {', '.join(stage.title for stage in stages.values())}",
        "",
        "## Summary",
        "",
        *_table(["Stage", "Passed", "Failed", "Skipped", "Notes"],
                [[s.title, s.summary()["passed"], s.summary()["failed"], s.summary()["skipped"],
                  s.summary()["notes"]] for s in stages.values()]),
    ]

    if "datasets" in stages:
        data = stages["datasets"].data
        out += ["## Dataset", "",
                f"Dataset {data['versions']['dataset']}, schema {data['versions']['schema']}, "
                f"API contract {data['versions']['contract']} ({data['contract_cases']} cases): "
                + ", ".join(f"{count:,} {name}" for name, count in data["record_counts"].items())
                + ".", "",
                *_table(["Canonical file", "SHA-256", *(TITLES[s] for s in data["sdks"])],
                        [[f"`{name}`", f"`{digest}`",
                          *("identical" if data["sdks"][s]["vendored_sha256"].get(name) == digest
                            else ("not vendored" if name not in data["sdks"][s]["vendored_sha256"]
                                  else "**DIFFERENT**") for s in data["sdks"])]
                         for name, digest in data["canonical_sha256"].items()]),
                "The Laravel package vendors only the contract fixtures: it holds no dataset "
                "and takes its records from the PHP package.", ""]

    if "contract" in stages:
        data = stages["contract"].data
        out += ["## Shared API contract", "",
                *_table(["Asked of", "Cases", "Expected result", "Known deviation", "Failed",
                         "Whole records equal the reference"],
                        [[f"{voice}: {v['asked_of']}", v["cases"], v["passed"],
                          v["known_deviations"], v["failed"],
                          v["whole_records_identical_to_reference"]]
                         for voice, v in data["voices"].items()]),
                *_table(["SDK", "Its own contract test", "Tests passed"],
                        [[TITLES[sdk], f"`{n['command']}`", n["tests_passed"]]
                         for sdk, n in data["native"].items()])]

    if "differential" in stages:
        data = stages["differential"].data
        out += ["## Differential testing", "",
                f"{data['requests']:,} requests were generated from the dataset and answered by "
                "the reference implementation and by every SDK. "
                f"**{data['total_comparisons']:,} comparisons: "
                f"{data['identical_comparisons']:,} identical, "
                f"{data['known_deviation_comparisons']:,} known deviation, "
                f"{data['unexplained_comparisons']:,} unexplained.**", "",
                *_table(["Asked of", "Requests", "Identical", "Known deviation", "Unexplained",
                         "Seconds"],
                        [[f"{voice}: {v['asked_of']}", f"{v['requests']:,}",
                          f"{v['identical']:,}", v["known_deviations"], v["unexplained"],
                          v["seconds"]] for voice, v in data["voices"].items()]),
                *_table(["Category", "Requests", "Comparisons", "Different"],
                        [[name, f"{c['requests']:,}", f"{c['comparisons']:,}", c["different"]]
                         for name, c in data["categories"].items()])]
        for code, deviation in data["known_deviations"].items():
            out += [f"**{code}: {deviation['summary']}.** {deviation['detail']}", ""]

    for name, stage in stages.items():
        failed = stage.failed
        notes = [c for c in stage.checks if c["status"] in ("note", "skipped")]
        if name in ("packages", "docs", "workflows", "checks") or failed:
            out += [f"## {stage.title}: every check", "",
                    *_table(["", "Repository", "Check", "Detail"],
                            [[c["status"], c["sdk"] or "", c["name"],
                              (c["detail"] or "").replace("\n", " ").replace("|", "\\|")[:300]]
                             for c in stage.checks if c["status"] != "note"])]
        if notes and name == "workflows":
            out += ["### What the workflows assume", "",
                    *_table(["Repository", "Workflow", "Assumption"],
                            [[c["sdk"], c["name"].replace(" assumes", ""), c["detail"]]
                             for c in notes if c["status"] == "note"])]
    return "\n".join(out)


def environment(date: str) -> dict:
    import platform
    runtimes = {
        "Node.js": core.version_of(["node", "--version"]),
        "npm": core.version_of(["npm", "--version"]),
        "Python": platform.python_version(),
        "PHP": core.version_of(["php", "-r", "echo PHP_VERSION;"]),
        "Composer": core.version_of(["composer", "--version", "--no-ansi"]).replace(
            "Composer version ", "").split(" ")[0],
        "Dart": core.version_of(["dart", "--version"]).replace("Dart SDK version: ", "")
        .split(" ")[0],
    }
    return {"date": date, "platform": f"{platform.system()} {platform.release()} "
            f"({platform.machine()})", "runtimes": runtimes}
