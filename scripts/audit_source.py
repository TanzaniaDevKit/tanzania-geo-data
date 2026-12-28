#!/usr/bin/env python3
"""Audit a source CSV without changing anything.

    python scripts/audit_source.py                  # audit the registered source
    python scripts/audit_source.py path/to/new.csv  # audit a candidate file

Prints a summary; with --json prints the full machine-readable report.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tzgeo import paths
from tzgeo.audit import audit_source


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", nargs="?", help="file to audit (default: the registered source)")
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args()
    path = Path(args.csv) if args.csv else paths.ROOT / paths.SOURCE_CSV
    if not path.is_file():
        print(f"not found: {path}", file=sys.stderr)
        return 1
    report = audit_source(path, args.csv or paths.SOURCE_CSV)
    if args.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
        print()
        return 0
    source, stats = report["source"], report.get("statistics", {})
    print(f"{source['path']}: {source['bytes']} bytes, {source['encoding']}, "
          f"sha256 {source['sha256'][:12]}...")
    if stats:
        print(f"{stats['data_rows']} rows, {stats['regions']} regions, "
              f"{stats['district_values']} district values, "
              f"{stats['distinct_ward_records']} distinct ward records")
    for code, entry in report.get("anomaly_summary", {}).items():
        print(f"  {entry['severity']:7} {entry['count']:5}  {code}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
