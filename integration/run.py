#!/usr/bin/env python3
"""Cross-SDK integration and consistency verification.

    python integration/run.py                       # every stage
    python integration/run.py datasets contract     # only these stages
    python integration/run.py --sample 20           # differential on every 20th request

Stages: datasets, contract, differential, packages, docs, workflows, checks.

Needs the five SDK repositories beside this one (or in $TANZANIA_GEO_SDK_DIR),
each with its dependencies installed, and Node.js, Python, PHP with Composer,
and Dart. Nothing is published, pushed or changed in any repository; work
files go to a temporary folder. Results are written to reports/integration-report.json
and reports/integration-report.md unless --no-report is given.
"""

from __future__ import annotations

import argparse
import datetime
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tzint import checks, core, docs, packages, report, stages, workflows  # noqa: E402

STAGES = ("datasets", "contract", "differential", "packages", "docs", "workflows", "checks")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stages", nargs="*", choices=[*STAGES, []], default=[],
                        help="stages to run (default: all)")
    parser.add_argument("--sample", type=int, default=1, metavar="N",
                        help="differential: use every Nth request (default 1: all of them)")
    parser.add_argument("--keep", action="store_true", help="keep the work folder")
    parser.add_argument("--no-report", action="store_true", help="do not write reports/")
    args = parser.parse_args()
    chosen = [name for name in STAGES if not args.stages or name in args.stages]

    missing = [f"{core.REPOS[sdk]} not found in {core.SDK_DIR}" for sdk in core.REPOS
               if not core.repo(sdk).is_dir()]
    if missing:
        print("\n".join(missing), file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="tanzania-geo-integration-"))
    run = {
        "datasets": lambda: stages.datasets(work),
        "contract": lambda: stages.contract(work),
        "differential": lambda: stages.differential(work, args.sample),
        "packages": lambda: packages.packages(work),
        "docs": docs.docs,
        "workflows": workflows.workflows,
        "checks": checks.checks,
    }
    done = {}
    try:
        for name in chosen:
            print(f"\n== {name}", flush=True)
            done[name] = run[name]()
    finally:
        if args.keep:
            print(f"\nwork folder kept: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)

    print("\n== summary")
    failed = 0
    for stage in done.values():
        summary = stage.summary()
        failed += summary["failed"]
        print(f"  {stage.title}: {summary['passed']} passed, {summary['failed']} failed, "
              f"{summary['skipped']} skipped, {summary['notes']} notes")
    if not args.no_report:
        paths = report.write(done, report.environment(datetime.date.today().isoformat()),
                             core.ROOT / "reports")
        print("  written: " + ", ".join(str(p.relative_to(core.ROOT)) for p in paths))
    print("integration: " + ("FAILED" if failed else "all checks passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
