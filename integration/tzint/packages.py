"""Package integration: build each package, install it into a clean project
from local files, and ask the installed copy the shared contract cases with
network access denied.

Nothing is published and no registry receives anything. Two steps download
third-party software when it is not already cached, and say so: building the
Python wheel fetches the build backend, and creating a Laravel application
fetches Laravel.
"""

from __future__ import annotations

import fnmatch
import json
import shutil
import zipfile
from pathlib import Path

from . import core, voices
from .core import DRIVERS, Stage, load_json, repo

# What each repository runs to check its own package.
OWN_CHECKS = {
    "javascript": ["npm", "run", "test:package"],
    "python": ["{python}", "scripts/check_package.py"],
    "php": ["composer", "test:package"],
    "laravel": ["composer", "test:package"],
    "dart": ["dart", "run", "tool/check_package.dart"],
}


def _expect_contract(stage: Stage, sdk: str, work: Path, result: core.Result, answers: Path,
                     what: str) -> None:
    """The installed copy must answer the contract cases exactly as the reference does."""
    if not result.ok:
        stage.check(f"{what} answers the contract cases with network access denied", False,
                    result.tail(8), sdk)
        return
    count, different = voices.compare(work / "contract-reference.jsonl", answers)
    stage.check(f"{what} answers the contract cases with network access denied",
                count == 433 and not different,
                f"{count - len(different)} of {count} identical to the reference", sdk)


def _composer_dist(source: Path, target: Path) -> list[str]:
    """The files Packagist would serve: `composer archive` minus what .gitignore names."""
    scratch = target.parent / f"{target.name}-archive"
    scratch.mkdir()
    result = core.run(["composer", "archive", "--format=zip", f"--dir={scratch}",
                       "--file=package", "--no-interaction"], cwd=source)
    if not result.ok:
        raise RuntimeError(result.tail(8))
    ignored = [line.strip() for line in (source / ".gitignore").read_text().splitlines()
               if line.strip() and not line.startswith("#")]

    def is_ignored(name: str) -> bool:
        for pattern in ignored:
            anchored = pattern.lstrip("/").rstrip("/")
            if pattern.startswith("/"):
                if name == anchored or name.startswith(anchored + "/") \
                        or fnmatch.fnmatch(name, anchored):
                    return True
            elif anchored in name.split("/") or fnmatch.fnmatch(Path(name).name, anchored):
                return True
        return False

    with zipfile.ZipFile(scratch / "package.zip") as archive:
        names = sorted(name for name in archive.namelist()
                       if not name.endswith("/") and not is_ignored(name))
        archive.extractall(target, names)
    shutil.rmtree(scratch)
    return names


def _javascript(stage: Stage, work: Path) -> None:
    sdk, source, project = "javascript", repo("javascript"), work / "js-project"
    manifest = load_json(source / "package.json")
    stage.check("package.json: name, version, no runtime dependencies, marked private",
                manifest["name"] == "tanzania-geo" and manifest["version"] == "0.1.0"
                and not manifest.get("dependencies") and not manifest.get("peerDependencies")
                and manifest.get("private") is True and manifest.get("license") == "MIT",
                f"{manifest['name']} {manifest['version']}, license {manifest.get('license')}",
                sdk)
    build = core.run(["npm", "run", "build"], cwd=source)
    if not stage.check("builds", build.ok, "" if build.ok else build.tail(8), sdk):
        return
    packed = core.run(["npm", "pack", "--json", "--pack-destination", str(work)], cwd=source)
    if not stage.check("npm pack makes a tarball", packed.ok, "" if packed.ok else packed.tail(8),
                       sdk):
        return
    listing = json.loads(packed.output[packed.output.index("["):])[0]
    files = sorted(entry["path"] for entry in listing["files"])
    outside = [name for name in files
               if not name.startswith("dist/")
               and name not in ("package.json", "README.md", "CHANGELOG.md", "LICENSE",
                                "DATA-NOTICE.md")]
    stage.check("the tarball holds only dist/, package.json, the README, the changelog, "
                "LICENSE and DATA-NOTICE.md",
                not outside and "dist/index.js" in files and "dist/index.cjs" in files
                and "dist/index.d.ts" in files and "LICENSE" in files
                and "DATA-NOTICE.md" in files,
                f"{len(files)} files, {listing['size'] / 1000:.1f} kB packed, "
                f"{listing['unpackedSize'] / 1000:.1f} kB unpacked", sdk)
    stage.data[sdk] = {"files": files, "packed_bytes": listing["size"],
                       "unpacked_bytes": listing["unpackedSize"]}

    project.mkdir()
    (project / "package.json").write_text(json.dumps(
        {"name": "consumer", "version": "1.0.0", "private": True, "type": "module"}))
    install = core.run(["npm", "install", "--offline", "--no-audit", "--no-fund",
                        str(work / listing["filename"])], cwd=project, offline=True)
    installed = sorted(p.name for p in (project / "node_modules").iterdir()
                       if not p.name.startswith(".")) if install.ok else []
    stage.check("npm installs the tarball into an empty project with network access denied",
                install.ok and installed == ["tanzania-geo"],
                "node_modules holds tanzania-geo and nothing else" if install.ok
                else install.tail(8), sdk)
    if not install.ok:
        return
    shutil.copy(DRIVERS / "driver.mjs", project / "driver.mjs")
    answers = work / "installed-javascript.jsonl"
    result = core.run(["node", "driver.mjs", str(work / "contract-requests.jsonl"), str(answers),
                       "tanzania-geo"], cwd=project, offline=True)
    _expect_contract(stage, sdk, work, result, answers, "the installed package (ES module)")
    common = core.run(["node", "-e", "const geo = require('tanzania-geo'); "
                       "process.stdout.write(JSON.stringify([geo.getRegions().length, "
                       "geo.getWards().length, geo.getDatasetInfo().datasetVersion]))"],
                      cwd=project, offline=True)
    stage.check("the installed package also loads with require() (CommonJS)",
                common.ok and common.output.strip() == '[31,4080,"0.1.0"]',
                common.output.strip()[:120], sdk)


def _python(stage: Stage, work: Path) -> None:
    sdk, source = "python", repo("python")
    python = core.python_of(source)
    dist = work / "py-dist"
    build = core.run([python, "-m", "build", "--wheel", "--outdir", str(dist), str(source)])
    if not stage.check("builds a wheel", build.ok, "" if build.ok else build.tail(8), sdk):
        return
    wheel = next(dist.glob("*.whl"))
    with zipfile.ZipFile(wheel) as archive:
        names = sorted(archive.namelist())
        metadata = archive.read(next(n for n in names if n.endswith("METADATA"))).decode()
    code = [name for name in names if ".dist-info/" not in name]
    stage.check("the wheel holds only the tanzania_geo package",
                all(name.startswith("tanzania_geo/") for name in code)
                and "tanzania_geo/py.typed" in code,
                f"{wheel.name}, {len(code)} files, {wheel.stat().st_size / 1000:.1f} kB", sdk)
    stage.check("wheel metadata: name, version, no runtime dependencies, upload blocked",
                "Name: tanzania-geo" in metadata and "Version: 0.1.0" in metadata
                and "Requires-Dist" not in metadata and "Requires-Python: >=3.10" in metadata
                and "Private :: Do Not Upload" in metadata,
                "Requires-Python >=3.10, classifier Private :: Do Not Upload", sdk)
    carried = sorted(name.rsplit("/", 1)[1] for name in names if ".dist-info/licenses/" in name)
    stage.check("the wheel declares MIT and carries LICENSE and DATA-NOTICE.md",
                "License-Expression: MIT" in metadata and carried == ["DATA-NOTICE.md", "LICENSE"],
                ", ".join(carried), sdk)
    stage.data[sdk] = {"wheel": wheel.name, "files": code, "bytes": wheel.stat().st_size}

    environment = work / "py-venv"
    made = core.run([python, "-m", "venv", str(environment)])
    venv_python = str(environment / "bin" / "python")
    install = core.run([venv_python, "-m", "pip", "install", "--quiet", "--no-index",
                        str(wheel)], offline=True) if made.ok else made
    listed = core.run([venv_python, "-m", "pip", "list", "--format=json"]) if install.ok else made
    names = sorted(entry["name"] for entry in json.loads(listed.output)) \
        if install.ok and listed.ok else []
    stage.check("pip installs the wheel into a new virtual environment with no index and "
                "network access denied", install.ok and names == ["pip", "tanzania-geo"],
                "the environment holds pip and tanzania-geo and nothing else" if install.ok
                else install.tail(8), sdk)
    if not install.ok:
        return
    answers = work / "installed-python.jsonl"
    # -I: ignore PYTHONPATH and the current directory, so that only the installed copy is found.
    result = core.run([venv_python, "-I", str(DRIVERS / "driver.py"),
                       str(work / "contract-requests.jsonl"), str(answers)],
                      cwd=work, offline=True)
    _expect_contract(stage, sdk, work, result, answers, "the installed wheel")


def _php(stage: Stage, work: Path) -> Path | None:
    sdk, source = "php", repo("php")
    manifest = load_json(source / "composer.json")
    stage.check("composer.json: name, requires only php, MIT license for the software",
                manifest["name"] == "tanzaniadevkit/tanzania-geo"
                and list(manifest["require"]) == ["php"] and manifest["license"] == "MIT",
                f"{manifest['name']}, php {manifest['require']['php']}, "
                f"license {manifest['license']}", sdk)
    package = work / "php-package"
    try:
        files = _composer_dist(source, package)
    except RuntimeError as error:
        stage.check("composer archive makes the distribution", False, str(error), sdk)
        return None
    stage.check("the distribution holds src/, composer.json, the README, the changelog, "
                "LICENSE and DATA-NOTICE.md only",
                all(name.startswith("src/") or name in ("composer.json", "README.md",
                                                         "CHANGELOG.md", "LICENSE",
                                                         "DATA-NOTICE.md") for name in files)
                and "LICENSE" in files and "DATA-NOTICE.md" in files,
                f"{len(files)} files", sdk)
    stage.data[sdk] = {"files": files}

    project = work / "php-project"
    project.mkdir()
    (project / "composer.json").write_text(json.dumps({
        "name": "tanzania-geo/integration-consumer",
        "description": "A throwaway project that installs the package.",
        "repositories": [
            {"type": "path", "url": "../php-package",
             "options": {"symlink": False,
                         "versions": {"tanzaniadevkit/tanzania-geo": "0.1.0"}}},
            {"packagist.org": False},
        ],
        "require": {"tanzaniadevkit/tanzania-geo": "0.1.0"},
    }, indent=2))
    install = core.run(["composer", "install", "--no-dev", "--no-interaction", "--no-progress",
                        "--no-plugins", "--no-scripts"], cwd=project, offline=True)
    names = [p["name"] for p in load_json(project / "vendor/composer/installed.json")["packages"]] \
        if install.ok else []
    stage.check("Composer installs it into an empty project with Packagist disabled and "
                "network access denied", install.ok and names == ["tanzaniadevkit/tanzania-geo"],
                "vendor holds the package and nothing else" if install.ok else install.tail(8),
                sdk)
    if not install.ok:
        return package
    answers = work / "installed-php.jsonl"
    result = core.run(["php", str(DRIVERS / "driver.php"), str(work / "contract-requests.jsonl"),
                       str(answers), str(project / "vendor/autoload.php"), "sdk"],
                      cwd=project, offline=True)
    _expect_contract(stage, sdk, work, result, answers, "the installed package")
    return package


def _laravel(stage: Stage, work: Path, php_package: Path | None) -> None:
    sdk, source = "laravel", repo("laravel")
    manifest = load_json(source / "composer.json")
    paths = [r for r in manifest.get("repositories", []) if r.get("type") == "path"]
    stage.check("composer.json: requires php, illuminate/contracts, illuminate/support and the "
                "PHP package; the PHP package comes from a path repository",
                sorted(manifest["require"]) == ["illuminate/contracts", "illuminate/support",
                                                "php", "tanzaniadevkit/tanzania-geo"]
                and len(paths) == 1 and paths[0]["url"] == "../tanzania-geo-php",
                f"illuminate {manifest['require']['illuminate/support']}, "
                f"tanzania-geo {manifest['require']['tanzaniadevkit/tanzania-geo']}", sdk)
    if php_package is None:
        stage.skip("install into a new Laravel application", "the PHP package was not built", sdk)
        return
    package = work / "laravel-package"
    try:
        files = _composer_dist(source, package)
    except RuntimeError as error:
        stage.check("composer archive makes the distribution", False, str(error), sdk)
        return
    stage.check("the distribution holds no dataset: src/, config/, lang/ and documents only",
                all(name.split("/")[0] in ("src", "config", "lang", "composer.json", "README.md",
                                           "CHANGELOG.md", "LICENSE") for name in files)
                and "LICENSE" in files,
                f"{len(files)} files", sdk)
    stage.data[sdk] = {"files": files}

    created = core.run(["composer", "create-project", "laravel/laravel", "laravel-app",
                        "--no-interaction", "--no-progress", "--prefer-dist"], cwd=work,
                       timeout=1800)
    app = work / "laravel-app"
    if not created.ok:
        stage.skip("install into a new Laravel application",
                   "could not create one (needs network or a warm Composer cache): "
                   + created.tail(3), sdk)
        return

    def path_repository(url: Path, name: str) -> str:
        return json.dumps({"type": "path", "url": str(url),
                           "options": {"symlink": False, "versions": {name: "0.1.0"}}})

    core.run(["composer", "config", "repositories.tanzania-geo",
              path_repository(php_package, "tanzaniadevkit/tanzania-geo")], cwd=app)
    core.run(["composer", "config", "repositories.laravel-geo",
              path_repository(package, "tanzaniadevkit/laravel-geo")], cwd=app)
    require = core.run(["composer", "require", "tanzaniadevkit/laravel-geo:^0.1.0",
                        "--no-interaction", "--no-progress"], cwd=app, timeout=1800)
    versions = {p["name"]: p["version"]
                for p in load_json(app / "vendor/composer/installed.json")["packages"]} \
        if require.ok else {}
    framework = versions.get("laravel/framework", "?")
    stage.check("Composer installs both packages into a new Laravel application from local "
                "path repositories",
                require.ok and versions.get("tanzaniadevkit/laravel-geo") == "0.1.0"
                and versions.get("tanzaniadevkit/tanzania-geo") == "0.1.0",
                f"Laravel {framework}, laravel-geo and tanzania-geo 0.1.0" if require.ok
                else require.tail(8), sdk)
    if not require.ok:
        return
    stage.data[sdk]["laravel_framework"] = framework
    about = core.run(["php", "artisan", "about", "--only=tanzania_geo", "--json"], cwd=app,
                     offline=True)
    stage.check("the application discovers the package (php artisan about)",
                about.ok and "0.1.0" in about.output, about.output.strip()[:200], sdk)
    answers = work / "installed-laravel.jsonl"
    result = core.run(["php", str(DRIVERS / "driver.php"), str(work / "contract-requests.jsonl"),
                       str(answers), str(app / "vendor/autoload.php"), "app",
                       str(app / "bootstrap/app.php")], cwd=app, offline=True)
    if result.ok:
        count, different = voices.compare(work / "contract-reference.jsonl", answers)
        requests = [json.loads(text) for text in
                    (work / "contract-requests.jsonl").read_text(encoding="utf-8").splitlines()]
        from .stages import _known_deviation
        unexplained = [i for i in different if not _known_deviation(
            "laravel-facade", (requests[i]["op"], requests[i]["args"]))]
        stage.check("the Geo facade in the installed application answers the contract cases "
                    "with network access denied", count == 433 and not unexplained,
                    f"{count - len(different)} of {count} identical to the reference"
                    + (f"; {len(different)} known deviation (KD-1)" if different else ""), sdk)
    else:
        stage.check("the Geo facade in the installed application answers the contract cases "
                    "with network access denied", False, result.tail(8), sdk)


def _dart(stage: Stage, work: Path) -> None:
    sdk, source = "dart", repo("dart")
    pubspec = (source / "pubspec.yaml").read_text(encoding="utf-8")
    stage.check("pubspec.yaml: name, version, no runtime dependencies, publishing blocked",
                "name: tanzania_geo\n" in pubspec and "version: 0.1.0\n" in pubspec
                and "\ndependencies:" not in pubspec and "publish_to: none" in pubspec,
                "tanzania_geo 0.1.0, publish_to: none", sdk)
    project = work / "dart-project"
    (project / "bin").mkdir(parents=True)
    (project / "pubspec.yaml").write_text(
        "name: consumer\npublish_to: none\nenvironment:\n  sdk: ^3.0.0\n"
        f"dependencies:\n  tanzania_geo:\n    path: {source}\n")
    shutil.copy(DRIVERS / "driver.dart", project / "bin" / "driver.dart")
    get = core.run(["dart", "pub", "get", "--offline"], cwd=project, offline=True)
    packages = sorted(p["name"] for p in load_json(
        project / ".dart_tool/package_config.json")["packages"]) if get.ok else []
    stage.check("dart pub get resolves a path dependency offline with network access denied",
                get.ok and packages == ["consumer", "tanzania_geo"],
                "the project resolves to tanzania_geo and nothing else" if get.ok
                else get.tail(8), sdk)
    if not get.ok:
        return
    answers = work / "installed-dart.jsonl"
    result = core.run(["dart", "run", "bin/driver.dart", str(work / "contract-requests.jsonl"),
                       str(answers)], cwd=project, offline=True)
    _expect_contract(stage, sdk, work, result, answers, "the consuming project (Dart VM)")
    exe = project / "driver.exe"
    compiled = core.run(["dart", "compile", "exe", "bin/driver.dart", "-o", str(exe)],
                        cwd=project)
    if compiled.ok:
        native = work / "installed-dart-native.jsonl"
        result = core.run([str(exe), str(work / "contract-requests.jsonl"), str(native)],
                          cwd=project, offline=True)
        _expect_contract(stage, sdk, work, result, native,
                         "the consuming project compiled to a native executable")
    else:
        stage.check("the consuming project compiles to a native executable", False,
                    compiled.tail(6), sdk)


def packages(work: Path, own_checks: bool = True) -> Stage:
    stage = Stage("Package integration")
    if not core.can_deny_network():
        stage.skip("offline runs", "this platform has no sandbox-exec; run on macOS")
        return stage
    probe = core.run(["curl", "-sS", "-m", "5", "-o", "/dev/null", "https://example.com"],
                     offline=True)
    stage.check("the sandbox used for offline runs does deny network access", not probe.ok,
                "a request to example.com fails inside it")
    if not (work / "contract-reference.jsonl").exists():
        cases = load_json(core.ROOT / core.CANONICAL["contract.json"])["cases"]
        requests = [(case["op"], case["args"]) for case in cases]
        voices.write_requests(work / "contract-requests.jsonl", requests)
        voices.reference_answers(requests, work / "contract-reference.jsonl")

    _javascript(stage, work)
    _python(stage, work)
    php_package = _php(stage, work)
    _laravel(stage, work, php_package)
    _dart(stage, work)

    if own_checks:
        for sdk, command in OWN_CHECKS.items():
            filled = [part.replace("{python}", core.python_of(repo(sdk))) for part in command]
            result = core.run(filled, cwd=repo(sdk), timeout=1800)
            stage.check(f"its own package check passes ({' '.join(command[-2:])})", result.ok,
                        "" if result.ok else result.tail(10), sdk)
    return stage
