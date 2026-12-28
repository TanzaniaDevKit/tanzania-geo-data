"""Where things are, how to run a command, and how results are recorded."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]            # the data repository
INTEGRATION = ROOT / "integration"
DRIVERS = INTEGRATION / "drivers"
sys.path.insert(0, str(ROOT / "scripts"))

# The SDK repositories are expected side by side with this one.
SDK_DIR = Path(os.environ.get("TANZANIA_GEO_SDK_DIR") or ROOT.parent).resolve()
REPOS = {
    "javascript": "tanzania-geo-js",
    "python": "tanzania-geo-python",
    "php": "tanzania-geo-php",
    "laravel": "tanzania-geo-laravel",
    "dart": "tanzania-geo-dart",
}
TITLES = {"javascript": "JavaScript/TypeScript", "python": "Python", "php": "PHP",
          "laravel": "Laravel", "dart": "Dart/Flutter"}

# Canonical files and the names the SDKs vendor them under.
CANONICAL = {
    "regions.json": "data/generated/regions.json",
    "districts.json": "data/generated/districts.json",
    "wards.json": "data/generated/wards.json",
    "dataset.json": "data/metadata/dataset.json",
    "contract.json": "fixtures/contract.json",
    "search-fold.json": "fixtures/search-fold.json",
}


def repo(sdk: str) -> Path:
    return SDK_DIR / REPOS[sdk]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def python_of(sdk_repo: Path) -> str:
    """The repository's own virtual environment if it has one, else this interpreter."""
    candidate = sdk_repo / ".venv" / "bin" / "python"
    return str(candidate) if candidate.exists() else sys.executable


@dataclass
class Result:
    code: int
    output: str
    seconds: float

    @property
    def ok(self) -> bool:
        return self.code == 0

    def tail(self, lines: int = 12) -> str:
        return "\n".join(self.output.strip().splitlines()[-lines:])


def run(command: list[str], cwd: Path | None = None, env: dict[str, str] | None = None,
        timeout: int = 3600, offline: bool = False) -> Result:
    """Run a command and capture everything it prints. Never raises on failure.

    ``offline`` runs it under the macOS sandbox with every network operation
    denied, which proves that the command needs no network at all.
    """
    if offline:
        command = [*offline_prefix(), *command]
    started = time.monotonic()
    try:
        done = subprocess.run(command, cwd=cwd, env={**os.environ, **(env or {})},
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=timeout, text=True, encoding="utf-8", errors="replace")
        code, output = done.returncode, done.stdout
    except FileNotFoundError:
        code, output = 127, f"{command[0]}: not installed"
    except subprocess.TimeoutExpired as expired:
        code, output = 124, f"timed out after {timeout}s\n{expired.stdout or ''}"
    return Result(code, output, time.monotonic() - started)


def offline_prefix() -> list[str]:
    if not can_deny_network():
        raise RuntimeError("no way to deny network access on this platform")
    return ["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]


def can_deny_network() -> bool:
    return sys.platform == "darwin" and shutil.which("sandbox-exec") is not None


def version_of(command: list[str]) -> str:
    result = run(command, timeout=60)
    return result.output.strip().splitlines()[0] if result.ok and result.output.strip() else "?"


@dataclass
class Stage:
    """One part of the integration run: a list of named checks and some figures."""

    title: str
    checks: list[dict] = field(default_factory=list)
    data: dict = field(default_factory=dict)

    def check(self, name: str, passed: bool, detail: str = "", sdk: str | None = None) -> bool:
        self.checks.append({"name": name, "status": "pass" if passed else "FAIL",
                            "detail": detail, "sdk": sdk})
        print(f"  {'ok  ' if passed else 'FAIL'}  {name}" + (f": {detail}" if detail else ""),
              flush=True)
        return passed

    def skip(self, name: str, reason: str, sdk: str | None = None) -> None:
        self.checks.append({"name": name, "status": "skipped", "detail": reason, "sdk": sdk})
        print(f"  --    {name}: skipped, {reason}", flush=True)

    def note(self, name: str, detail: str, sdk: str | None = None) -> None:
        """A finding that is not a failure but that a reader must see."""
        self.checks.append({"name": name, "status": "note", "detail": detail, "sdk": sdk})
        print(f"  note  {name}: {detail}", flush=True)

    @property
    def failed(self) -> list[dict]:
        return [check for check in self.checks if check["status"] == "FAIL"]

    def summary(self) -> dict:
        count = {status: sum(1 for c in self.checks if c["status"] == status)
                 for status in ("pass", "FAIL", "skipped", "note")}
        return {"title": self.title, "passed": count["pass"], "failed": count["FAIL"],
                "skipped": count["skipped"], "notes": count["note"]}
