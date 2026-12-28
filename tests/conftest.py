from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from tzgeo import paths
from tzgeo.source import SourceRow


@pytest.fixture(scope="session")
def root() -> Path:
    return paths.ROOT


@pytest.fixture
def repo_copy(tmp_path: Path) -> Path:
    """A throw-away copy of the data, schemas and reports that tests may damage."""
    for folder in ("data", "schemas", "reports"):
        shutil.copytree(paths.ROOT / folder, tmp_path / folder)
    return tmp_path


def make_rows(*triples: tuple[str, str, str]) -> list[SourceRow]:
    """Source rows numbered from line 2, as they would be after a header."""
    return [SourceRow(line, *triple) for line, triple in enumerate(triples, start=2)]
