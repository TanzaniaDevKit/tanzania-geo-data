"""Every repository's own complete check, run as its contributors would run it.

This is the slow stage. It proves that each repository is still green on its
own after any change made during integration.
"""

from __future__ import annotations

import re

from . import core
from .core import ROOT, Stage, repo

# name -> (folder, [commands]); {python} is the repository's own interpreter.
OWN = {
    "data": (lambda: ROOT, [
        ["{python}", "-m", "ruff", "check", "."],
        ["{python}", "scripts/build_dataset.py", "--check"],
        ["{python}", "scripts/validate_data.py"],
        ["{python}", "scripts/build_fixtures.py", "--check"],
        ["{python}", "-m", "pytest"],
    ]),
    "javascript": (lambda: repo("javascript"), [["npm", "run", "check"]]),
    "python": (lambda: repo("python"), [
        ["{python}", "scripts/sync_data.py", "--verify"],
        ["{python}", "scripts/generate_data.py", "--check"],
        ["{python}", "-m", "ruff", "check", "."],
        ["{python}", "-m", "ruff", "format", "--check", "."],
        ["{python}", "-m", "mypy"],
        ["{python}", "-m", "pytest"],
        ["{python}", "scripts/check_package.py"],
    ]),
    "php": (lambda: repo("php"), [["composer", "check"]]),
    "laravel": (lambda: repo("laravel"), [["composer", "check"]]),
    "dart": (lambda: repo("dart"), [["dart", "run", "tool/check.dart", "--web"]]),
}

TESTS = (r"Tests\s+(\d+) passed", r"(\d+) passed", r"OK \((\d+) tests?", r"\+(\d+): All tests")


def checks() -> Stage:
    stage = Stage("Each repository's own checks")
    stage.data["tests"] = {}
    for name, (folder, commands) in OWN.items():
        source = folder()
        python = core.python_of(source)
        for command in commands:
            filled = [part.replace("{python}", python) for part in command]
            result = core.run(filled, cwd=source, env={"NO_COLOR": "1", "CI": "1"}, timeout=3600)
            plain = re.sub(r"\x1b\[[0-9;]*m", "", result.output)
            counts = [int(n) for pattern in TESTS for n in re.findall(pattern, plain)]
            detail = f"{round(result.seconds)} s"
            if counts and result.ok:
                detail += f"; test counts reported: {', '.join(map(str, counts))}"
                stage.data["tests"].setdefault(name, []).append(
                    {"command": " ".join(command), "counts": counts})
            stage.check(" ".join(command).replace("{python}", "python"), result.ok,
                        detail if result.ok else result.tail(12), name)
    return stage
