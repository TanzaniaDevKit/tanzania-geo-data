import json
import shutil
import sys

import pytest
from tzgeo import paths

sys.path.insert(0, str(paths.ROOT / "scripts"))
from check_release import release_problems  # noqa: E402


@pytest.fixture
def ready(repo_copy):
    shutil.copy(paths.ROOT / "CHANGELOG.md", repo_copy / "CHANGELOG.md")
    path = repo_copy / paths.RELEASE
    release = json.loads(path.read_text(encoding="utf-8"))
    release["release_status"] = "released"
    release["license"]["data"].update(spdx="CC-BY-4.0", status="resolved")
    path.write_text(json.dumps(release), encoding="utf-8")
    return repo_copy


def test_current_draft_cannot_be_released(root):
    problems = release_problems(root, "v0.1.0")
    assert any("license" in p for p in problems)
    assert any("release_status" in p for p in problems)


def test_ready_release_passes(ready):
    assert release_problems(ready, "v0.1.0") == []


def test_tag_must_match_version(ready):
    assert any("does not match" in p for p in release_problems(ready, "v0.2.0"))


def test_changelog_must_cover_the_version(ready):
    (ready / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    assert any("CHANGELOG" in p for p in release_problems(ready, "v0.1.0"))
