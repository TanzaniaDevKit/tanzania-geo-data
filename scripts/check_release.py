#!/usr/bin/env python3
"""Refuse a release that is not ready.

    python scripts/check_release.py v1.2.3

Checks that the tag matches the dataset version, the release is marked as
released, the data license is resolved, and the changelog covers the version.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tzgeo import paths


def release_problems(root: Path, tag: str) -> list[str]:
    release = json.loads((root / paths.RELEASE).read_text(encoding="utf-8"))
    version = release["dataset_version"]
    problems: list[str] = []
    if tag != f"v{version}":
        problems.append(f"tag {tag!r} does not match dataset_version {version!r}")
    if release["release_status"] != "released":
        problems.append(f"release_status is {release['release_status']!r}, not 'released'")
    data_license = release["license"]["data"]
    if data_license["status"] != "resolved" or not data_license["spdx"]:
        problems.append("the data license is not resolved (see LICENSING.md)")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    if f"## [{version}]" not in changelog:
        problems.append(f"CHANGELOG.md has no section for {version}")
    return problems


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    problems = release_problems(paths.ROOT, sys.argv[1])
    for problem in problems:
        print(f"BLOCKED: {problem}")
    if not problems:
        print(f"OK: {sys.argv[1]} is ready to release.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
