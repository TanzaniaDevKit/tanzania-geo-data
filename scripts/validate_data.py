#!/usr/bin/env python3
"""Validate the generated dataset. Exits non-zero if any check fails."""

from __future__ import annotations

import sys

from tzgeo import paths
from tzgeo.validate import validate


def main() -> int:
    checks = validate(paths.ROOT)
    for check in checks:
        print(f"{'PASS' if check.passed else 'FAIL'}  {check.name}")
        for detail in check.details:
            print(f"        {detail}")
    failed = sum(1 for check in checks if not check.passed)
    print(f"\n{len(checks) - failed} of {len(checks)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
