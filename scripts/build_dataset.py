#!/usr/bin/env python3
"""Build the canonical dataset from the source CSV.

    python scripts/build_dataset.py              # rebuild every generated file
    python scripts/build_dataset.py --check      # fail if committed files are stale
    python scripts/build_dataset.py --mint-ids   # also register identifiers for new records
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from tzgeo import paths
from tzgeo.errors import TzGeoError
from tzgeo.pipeline import build


def check(root: Path) -> int:
    """Rebuild into a scratch directory and compare byte for byte."""
    with tempfile.TemporaryDirectory() as scratch:
        build(root, Path(scratch))
        stale = []
        for relative in paths.GENERATED_FILES:
            committed = root / relative
            fresh = (Path(scratch) / relative).read_bytes()
            if not committed.is_file() or committed.read_bytes() != fresh:
                stale.append(relative)
    if stale:
        print("Generated files are missing or out of date:")
        for relative in stale:
            print(f"  {relative}")
        print("Run `python scripts/build_dataset.py` and commit the result.")
        return 1
    print(f"OK: {len(paths.GENERATED_FILES)} generated files match a fresh build.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true",
                      help="verify committed outputs against a fresh build; write nothing")
    mode.add_argument("--mint-ids", action="store_true",
                      help="assign identifiers to records that are not yet registered")
    args = parser.parse_args()
    try:
        if args.check:
            return check(paths.ROOT)
        summary = build(paths.ROOT, mint=args.mint_ids)
    except TzGeoError as error:
        print(f"BUILD FAILED: {error}", file=sys.stderr)
        return 1
    counts = summary["record_counts"]
    print(f"Built {counts['regions']} regions, {counts['districts']} districts, "
          f"{counts['wards']} wards ({summary['minted']} identifiers minted).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
