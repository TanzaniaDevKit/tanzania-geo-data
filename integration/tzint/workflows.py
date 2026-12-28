"""CI/CD preparation: read every GitHub Actions workflow without running it.

Each file is parsed, its structure checked, and every repository path, npm or
Composer script and working directory it names is looked up on disk. Whatever
a workflow assumes about things that do not exist yet (repositories on GitHub,
packages on a registry, environments, trusted publishers) is listed.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import core
from .core import ROOT, Stage, load_json, repo

COMPOSER_BUILTIN = {"install", "update", "validate", "audit", "archive", "require", "config",
                    "create-project", "dump-autoload", "show", "outdated"}
NPM_BUILTIN = {"ci", "install", "test", "audit", "publish", "pack"}

# (pattern in a workflow, what it assumes)
ASSUMPTIONS = (
    (r"repository:\s*\$\{\{\s*github\.repository_owner\s*\}\}/([\w-]+)",
     "checks out the {0} repository of the same owner: it must exist on GitHub and be readable "
     "by this workflow (a private repository needs a token)"),
    (r"\bnpm publish\b", "publishes to npm: needs the package name to be free, npm trusted "
     "publishing configured for the repository, and \"private\": true removed"),
    (r"pypa/gh-action-pypi-publish", "publishes to PyPI: needs a trusted publisher configured "
     "for the repository and the Private :: Do Not Upload classifier removed"),
    (r"\bdart pub publish\b", "publishes to pub.dev: needs one manual first publication, "
     "automated publishing enabled for the package, and publish_to: none removed"),
    (r"^\s*environment:\s*(\S+)", "uses the GitHub environment \"{0}\": it must be created in "
     "the repository settings"),
    (r"id-token:\s*write", "requests an OIDC token: only meaningful once the registry trusts "
     "this repository"),
    (r"\bgh release create\b", "creates a draft GitHub release: needs the repository and "
     "contents: write"),
    (r"Packagist reads tags", "relies on Packagist reading tags from a registered public "
     "repository: tagging is the release"),
    (r"comes from Packagist", "installs the tanzania-geo PHP package from Packagist: it must "
     "have been released there first"),
    (r"subosito/flutter-action|dart-lang/setup-dart|shivammathur/setup-php|actions/setup-",
     None),
)


def _parse(path: Path) -> dict | None:
    """YAML to a dict. Python has no YAML parser built in; Ruby, which ships with
    macOS and with GitHub's runners, does."""
    result = core.run(["ruby", "-ryaml", "-rjson", "-e",
                       "puts JSON.generate(YAML.load_file(ARGV[0]))", str(path)])
    if not result.ok:
        return None
    document = json.loads(result.output)
    if isinstance(document, dict) and "true" in document:      # YAML 1.1 reads `on` as true
        document["on"] = document.pop("true")
    return document


def _scripts(source: Path) -> tuple[set[str], set[str]]:
    npm = set(load_json(source / "package.json").get("scripts", {})) \
        if (source / "package.json").exists() else set()
    composer = set(load_json(source / "composer.json").get("scripts", {})) \
        if (source / "composer.json").exists() else set()
    return npm, composer


def _missing(command: str, base: Path, npm: set[str], composer: set[str]) -> list[str]:
    """Things a `run:` block names that are not in the repository."""
    problems = []
    for path in re.findall(r"(?<![\w./$\"-])((?:scripts|tool|tests?|example|docs|data|reports|"
                           r"schemas|fixtures|integration)/[\w./-]+)", command):
        target = path.rstrip("/.")
        if not (base / target).exists() and "$" not in target:
            problems.append(f"path {target}")
    for script in re.findall(r"\bnpm run ([\w:-]+)", command):
        if script not in npm:
            problems.append(f"npm script {script}")
    for script in re.findall(r"\bcomposer ([a-z][\w:-]*)", command):
        if script not in composer and script not in COMPOSER_BUILTIN:
            problems.append(f"composer script {script}")
    return problems


def workflows() -> Stage:
    stage = Stage("CI/CD preparation")
    if shutil.which("ruby") is None:
        stage.skip("parse the workflows", "ruby is not installed (used to read YAML)")
        return stage
    stage.data["workflows"] = {}
    repositories = {"data": ROOT, **{sdk: repo(sdk) for sdk in core.REPOS}}
    for name, source in repositories.items():
        folder = source / ".github" / "workflows"
        files = sorted(folder.glob("*.yml")) + sorted(folder.glob("*.yaml"))
        stage.check("has a CI workflow", any(f.stem == "ci" for f in files),
                    ", ".join(f.name for f in files), name)
        npm, composer = _scripts(source)
        for file in files:
            label = f".github/workflows/{file.name}"
            document = _parse(file)
            if not stage.check(f"{label} is valid YAML", isinstance(document, dict), sdk=name):
                continue
            text = file.read_text(encoding="utf-8")
            jobs = document.get("jobs") or {}
            triggers = document.get("on")
            triggers = [triggers] if isinstance(triggers, str) else list(triggers or [])
            problems = []
            if not triggers:
                problems.append("no trigger")
            if "permissions" not in document:
                problems.append("no top-level permissions")
            default_dir = ((document.get("defaults") or {}).get("run") or {}) \
                .get("working-directory")
            # A workflow that checks the repository out under its own name runs from there.
            base = source.parent if default_dir == source.name else source
            commands = []
            for job_id, job in jobs.items():
                if "runs-on" not in job and "uses" not in job:
                    problems.append(f"job {job_id} has no runs-on")
                needs = job.get("needs", [])
                for needed in [needs] if isinstance(needs, str) else needs:
                    if needed not in jobs:
                        problems.append(f"job {job_id} needs unknown job {needed}")
                for step in job.get("steps", []):
                    if "uses" not in step and "run" not in step:
                        problems.append(f"job {job_id} has a step with neither uses nor run")
                    directory = step.get("working-directory") or default_dir or "."
                    where = (base / directory) if directory != source.name else source
                    if not where.exists():
                        problems.append(f"working-directory {directory}")
                    if "run" in step:
                        commands.append(step["run"])
                        # Scripts are looked up where the step runs, which in the
                        # integration workflow is another repository.
                        scripts = (npm, composer) if where == source else _scripts(where)
                        problems += _missing(step["run"], where, *scripts)
            stage.check(f"{label}: structure, paths, scripts and working directories exist",
                        not problems, f"{len(jobs)} job(s), {len(commands)} run step(s)"
                        + (f"; {'; '.join(sorted(set(problems)))}" if problems else ""), name)

            assumes = []
            for pattern, sentence in ASSUMPTIONS:
                if sentence is None:
                    continue
                for match in re.finditer(pattern, text, re.MULTILINE):
                    assumes.append(sentence.format(*match.groups()))
            assumes = sorted(set(assumes))
            actions = sorted(set(re.findall(r"uses:\s*([\w./-]+@[\w.-]+)", text)))
            unpinned = [a for a in actions if "@" not in a]
            stage.data["workflows"][f"{source.name}/{label}"] = {
                "triggers": triggers, "jobs": list(jobs), "run_steps": len(commands),
                "actions": actions, "assumes": assumes,
                "publishes": bool(re.search(r"npm publish|pypi-publish|dart pub publish", text)),
            }
            stage.check(f"{label}: every action is given a version", not unpinned,
                        ", ".join(actions), name)
            for sentence in assumes:
                stage.note(f"{label} assumes", sentence, name)
            if re.search(r"npm publish|pypi-publish|dart pub publish", text):
                manual = any(t in ("release", "workflow_dispatch") for t in triggers) or (
                    isinstance(document.get("on"), dict)
                    and "tags" in (document["on"].get("push") or {}))
                stage.check(f"{label}: publishing starts only from a release or a version tag "
                            "made by a person", manual, ", ".join(triggers), name)
        dependabot = source / ".github" / "dependabot.yml"
        if dependabot.exists():
            parsed = _parse(dependabot)
            directories = [u.get("directory", "/") for u in (parsed or {}).get("updates", [])]
            stage.check(".github/dependabot.yml is valid and its directories exist",
                        parsed is not None
                        and all((source / d.lstrip("/")).exists() for d in directories),
                        f"{len(directories)} update entries", name)

    # No SDK's CI may depend on a package that is not published.
    for sdk in core.REPOS:
        text = "".join(f.read_text(encoding="utf-8")
                       for f in (repo(sdk) / ".github/workflows").glob("ci.yml"))
        registry = re.findall(r"(?:npm install|pip install|composer require|dart pub add) "
                              r"(tanzania[-_]geo\S*|tanzaniadevkit/\S+)", text)
        stage.check("its CI installs no TanzaniaGeo package from a registry", not registry,
                    ", ".join(registry), sdk)
    return stage
