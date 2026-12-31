# Cross-SDK integration report

Written by `python integration/run.py`. Do not edit by hand; the complete record, with every check and every discrepancy, is `reports/integration-report.json`.

- Run on 2026-12-31, Darwin 27.3.0 (arm64)
- Runtimes: Node.js v26.14.0; npm 11.21.3; Python 3.15.2; PHP 8.6.0; Composer 2.11.3; Dart 3.14.2
- Stages run: Dataset consistency, Shared API contract, Cross-language differential testing, Package integration, Documentation consistency, CI/CD preparation, Each repository's own checks

## Summary

| Stage | Passed | Failed | Skipped | Notes |
|---|---|---|---|---|
| Dataset consistency | 36 | 0 | 0 | 0 |
| Shared API contract | 12 | 0 | 0 | 0 |
| Cross-language differential testing | 9 | 0 | 0 | 0 |
| Package integration | 32 | 0 | 0 | 0 |
| Documentation consistency | 106 | 0 | 0 | 0 |
| CI/CD preparation | 59 | 0 | 0 | 21 |
| Each repository's own checks | 16 | 0 | 0 | 0 |

## Dataset

Dataset 0.1.0, schema 1.0.0, API contract 1.0.0 (433 cases): 31 regions, 154 districts, 4,080 wards.

| Canonical file | SHA-256 | JavaScript/TypeScript | Python | PHP | Laravel | Dart/Flutter |
|---|---|---|---|---|---|---|
| `regions.json` | `843add5c703e7b1cd05be73d1f144fd569d446a76d43fbf717a4f545e20c423f` | identical | identical | identical | not vendored | identical |
| `districts.json` | `e27db0b006ae22f7f967920b61fe606af2c641bca538a4b1df38a6fb593de187` | identical | identical | identical | not vendored | identical |
| `wards.json` | `b754fc7f8f15e4413109e0a5a2e6039e206ab8fe680a135da4eedf872abfb32b` | identical | identical | identical | not vendored | identical |
| `dataset.json` | `b3b656d3c0614fed06b84602c3a268b83abaddeec865979b63989ecaf7dce93e` | identical | identical | identical | not vendored | identical |
| `contract.json` | `0deae6032b0553e86b2153ae49e2301c787b52f4b477ff60a3bb203c04b65f1b` | identical | identical | identical | identical | identical |
| `search-fold.json` | `c1c2384cabb8abe19c3dacefee099597118a1bd8eff2efd85d4367bba756655b` | identical | identical | identical | not vendored | identical |

The Laravel package vendors only the contract fixtures: it holds no dataset and takes its records from the PHP package.

## Shared API contract

| Asked of | Cases | Expected result | Known deviation | Failed | Whole records equal the reference |
|---|---|---|---|---|---|
| javascript: the built package (dist/index.js, ES module) | 433 | 433 | 0 | 0 | 433 |
| python: the source package (src/tanzania_geo) | 433 | 433 | 0 | 0 | 433 |
| php: the static TanzaniaGeo class | 433 | 433 | 0 | 0 | 433 |
| laravel: GeoService resolved from a Laravel application | 433 | 433 | 0 | 0 | 433 |
| laravel-facade: the Geo facade | 433 | 432 | 1 | 0 | 432 |
| laravel-cached: GeoService with the result cache on, second (cached) answer | 433 | 433 | 0 | 0 | 433 |
| dart: the package run on the Dart VM | 433 | 433 | 0 | 0 | 433 |

| SDK | Its own contract test | Tests passed |
|---|---|---|
| JavaScript/TypeScript | `npx vitest run test/contract.test.ts` | 435 |
| Python | `python -m pytest tests/test_contract.py` | 435 |
| PHP | `vendor/bin/phpunit tests/ContractTest.php` | 435 |
| Laravel | `vendor/bin/phpunit tests/ContractTest.php` | 867 |
| Dart/Flutter | `dart test test/contract_test.dart` | 437 |

## Differential testing

157,530 requests were generated from the dataset and answered by the reference implementation and by every SDK. **976,686 comparisons: 976,622 identical, 64 known deviation, 0 unexplained.**

| Asked of | Requests | Identical | Known deviation | Unexplained | Seconds |
|---|---|---|---|---|---|
| javascript: the built package (dist/index.js, ES module) | 157,530 | 157,530 | 0 | 0 | 35.8 |
| python: the source package (src/tanzania_geo) | 157,530 | 157,530 | 0 | 0 | 197.7 |
| php: the static TanzaniaGeo class | 157,530 | 157,530 | 0 | 0 | 33.1 |
| laravel: GeoService resolved from a Laravel application | 157,530 | 157,530 | 0 | 0 | 33.2 |
| laravel-facade: the Geo facade | 157,530 | 157,466 | 64 | 0 | 32.9 |
| laravel-cached: GeoService with the result cache on, second (cached) answer | 31,506 | 31,506 | 0 | 0 | 8.0 |
| dart: the package run on the Dart VM | 157,530 | 157,530 | 0 | 0 | 24.7 |

| Category | Requests | Comparisons | Different |
|---|---|---|---|
| listings and metadata | 5 | 31 | 0 |
| every region | 248 | 1,538 | 0 |
| every district | 1,540 | 9,548 | 0 |
| every ward | 40,800 | 252,960 | 0 |
| every parent-child relationship | 25,590 | 158,658 | 0 |
| duplicate names | 2,826 | 17,521 | 0 |
| invalid identifiers | 580 | 3,596 | 0 |
| empty queries | 441 | 2,734 | 0 |
| search limits | 960 | 5,952 | 64 |
| search ranking | 22,832 | 141,555 | 0 |
| fuzzy search | 40,748 | 252,651 | 0 |
| parent restrictions | 20,690 | 128,268 | 0 |
| search keys | 270 | 1,674 | 0 |

**KD-1: Through the Laravel Geo facade a non-integer limit is converted, not rejected.** The API contract asks for an invalid-argument error when `limit` is not an integer. PHP enforces the `?int` parameter with a TypeError only when the call is made from a file that declares strict_types. Laravel's facade forwards every call from its own file, which does not, so `Geo::searchWards('ma', limit: 1.5)` is truncated to `limit: 1` with a deprecation notice, whatever the caller declares. The injected GeoService and the PHP SDK reject the value when the caller is strict. Documented in the Laravel README under Limitations; changing it would change the package's behaviour and is left to the maintainer.

## Package integration: every check

|  | Repository | Check | Detail |
|---|---|---|---|
| pass |  | the sandbox used for offline runs does deny network access | a request to example.com fails inside it |
| pass | javascript | package.json: name, version, no runtime dependencies, marked private | tanzania-geo 0.1.0, license MIT |
| pass | javascript | builds |  |
| pass | javascript | npm pack makes a tarball |  |
| pass | javascript | the tarball holds only dist/, package.json, the README, the changelog, LICENSE and DATA-NOTICE.md | 9 files, 90.1 kB packed, 212.8 kB unpacked |
| pass | javascript | npm installs the tarball into an empty project with network access denied | node_modules holds tanzania-geo and nothing else |
| pass | javascript | the installed package (ES module) answers the contract cases with network access denied | 433 of 433 identical to the reference |
| pass | javascript | the installed package also loads with require() (CommonJS) | [31,4080,"0.1.0"] |
| pass | python | builds a wheel |  |
| pass | python | the wheel holds only the tanzania_geo package | tanzania_geo-0.1.0-py3-none-any.whl, 10 files, 53.2 kB |
| pass | python | wheel metadata: name, version, no runtime dependencies, upload blocked | Requires-Python >=3.10, classifier Private :: Do Not Upload |
| pass | python | the wheel declares MIT and carries LICENSE and DATA-NOTICE.md | DATA-NOTICE.md, LICENSE |
| pass | python | pip installs the wheel into a new virtual environment with no index and network access denied | the environment holds pip and tanzania-geo and nothing else |
| pass | python | the installed wheel answers the contract cases with network access denied | 433 of 433 identical to the reference |
| pass | php | composer.json: name, requires only php, MIT license for the software | tanzaniadevkit/tanzania-geo, php >=8.2, license MIT |
| pass | php | the distribution holds src/, composer.json, the README, the changelog, LICENSE and DATA-NOTICE.md only | 21 files |
| pass | php | Composer installs it into an empty project with Packagist disabled and network access denied | vendor holds the package and nothing else |
| pass | php | the installed package answers the contract cases with network access denied | 433 of 433 identical to the reference |
| pass | laravel | composer.json: requires php, illuminate/contracts, illuminate/support and the PHP package; the PHP package comes from a path repository | illuminate ^12.0 \|\| ^13.0, tanzania-geo ^0.1.0 |
| pass | laravel | the distribution holds no dataset: src/, config/, lang/ and documents only | 11 files |
| pass | laravel | Composer installs both packages into a new Laravel application from local path repositories | Laravel v13.50.0, laravel-geo and tanzania-geo 0.1.0 |
| pass | laravel | the application discovers the package (php artisan about) | {"tanzania_geo":{"laravel_package":"0.1.0","php_package":"0.1.0","dataset":"0.1.0","api_contract":"1.0.0","records":"31 regions, 154 districts, 4080 wards","result_cache":"off"}} |
| pass | laravel | the Geo facade in the installed application answers the contract cases with network access denied | 432 of 433 identical to the reference; 1 known deviation (KD-1) |
| pass | dart | pubspec.yaml: name, version, no runtime dependencies, publishing blocked | tanzania_geo 0.1.0, publish_to: none |
| pass | dart | dart pub get resolves a path dependency offline with network access denied | the project resolves to tanzania_geo and nothing else |
| pass | dart | the consuming project (Dart VM) answers the contract cases with network access denied | 433 of 433 identical to the reference |
| pass | dart | the consuming project compiled to a native executable answers the contract cases with network access denied | 433 of 433 identical to the reference |
| pass | javascript | its own package check passes (run test:package) |  |
| pass | python | its own package check passes ({python} scripts/check_package.py) |  |
| pass | php | its own package check passes (composer test:package) |  |
| pass | laravel | its own package check passes (composer test:package) |  |
| pass | dart | its own package check passes (run tool/check_package.dart) |  |

## Documentation consistency: every check

|  | Repository | Check | Detail |
|---|---|---|---|
| pass | data | README states the draft status and that no release has been tagged |  |
| pass | data | README gives the approved provenance statement and names the creator |  |
| pass | data | README says the data is not official and that NBS does not endorse the project |  |
| pass | data | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | data | README.md gives the duplicate ward-name figures recomputed from the dataset | 244 shared names, 246 ambiguous lookups |
| pass | data | docs/data-model.md gives the duplicate ward-name figures recomputed from the dataset | 244 shared names, 246 ambiguous lookups |
| pass | data | docs/api-contract.md gives the duplicate ward-name figures recomputed from the dataset | 244 shared names, 246 ambiguous lookups |
| pass | data | docs/data-model.md explains why the three counts (232, 244, 246) differ |  |
| pass | data | LICENSE applies the MIT License to the software and says it does not cover the dataset |  |
| pass | data | DATA-NOTICE.md gives the provenance and says the dataset has no license |  |
| pass | data | LICENSING.md and release.json: software MIT, data license unresolved | tooling MIT, data unresolved |
| pass | javascript | README status notice: 0.1.0 draft, not published to npm |  |
| pass | javascript | README says the package cannot be installed from the registry yet |  |
| pass | javascript | README gives the approved provenance statement and names the creator |  |
| pass | javascript | README says NBS does not endorse the project |  |
| pass | javascript | README says the data is not official and what it is not |  |
| pass | javascript | README: the software is MIT licensed and the dataset is not covered |  |
| pass | javascript | DATA-NOTICE.md gives the provenance and says the dataset has no license |  |
| pass | javascript | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | javascript | the version table names the canonical dataset and contract versions | dataset 0.1.0, contract 1.0.0 |
| pass | javascript | duplicate ward-name figures are the recomputed ones | 244 shared, 246 ambiguous, Majengo in 20 |
| pass | javascript | the quick-start results are what the dataset gives | 53 wards in Arumeru; Arumeru, Arusha, Karatu, Longido, Monduli, Ngorongoro |
| pass | javascript | every method the README mentions exists in the API | 23 names checked |
| pass | javascript | supported versions: the README (Node.js 18 and later) agrees with the manifest | manifest says >=18 |
| pass | javascript | every checksum quoted in the README and changelog is a canonical one | 0 quoted |
| pass | javascript | the README makes no claim of release, endorsement or a licensed dataset |  |
| pass | javascript | the changelog marks 0.1.0 as an unreleased draft |  |
| pass | python | README status notice: 0.1.0 draft, not published to PyPI |  |
| pass | python | README says the package cannot be installed from the registry yet |  |
| pass | python | README gives the approved provenance statement and names the creator |  |
| pass | python | README says NBS does not endorse the project |  |
| pass | python | README says the data is not official and what it is not |  |
| pass | python | README: the software is MIT licensed and the dataset is not covered |  |
| pass | python | DATA-NOTICE.md gives the provenance and says the dataset has no license |  |
| pass | python | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | python | the version table names the canonical dataset and contract versions | dataset 0.1.0, contract 1.0.0 |
| pass | python | duplicate ward-name figures are the recomputed ones | 244 shared, 246 ambiguous, Majengo in 20 |
| pass | python | the quick-start results are what the dataset gives | 53 wards in Arumeru; Arumeru, Arusha, Karatu, Longido, Monduli, Ngorongoro |
| pass | python | every method the README mentions exists in the API | 23 names checked |
| pass | python | supported versions: the README (Python 3.10 and later) agrees with the manifest | manifest says >=3.10 |
| pass | python | every checksum quoted in the README and changelog is a canonical one | 0 quoted |
| pass | python | the README makes no claim of release, endorsement or a licensed dataset |  |
| pass | python | the changelog marks 0.1.0 as an unreleased draft |  |
| pass | php | README status notice: 0.1.0 draft, not published to Packagist |  |
| pass | php | README says the package cannot be installed from the registry yet |  |
| pass | php | README gives the approved provenance statement and names the creator |  |
| pass | php | README says NBS does not endorse the project |  |
| pass | php | README says the data is not official and what it is not |  |
| pass | php | README: the software is MIT licensed and the dataset is not covered |  |
| pass | php | DATA-NOTICE.md gives the provenance and says the dataset has no license |  |
| pass | php | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | php | the version table names the canonical dataset and contract versions | dataset 0.1.0, contract 1.0.0 |
| pass | php | duplicate ward-name figures are the recomputed ones | 244 shared, 246 ambiguous, Majengo in 20 |
| pass | php | the quick-start results are what the dataset gives | 53 wards in Arumeru; Arumeru, Arusha, Karatu, Longido, Monduli, Ngorongoro |
| pass | php | every method the README mentions exists in the API | 23 names checked |
| pass | php | supported versions: the README (PHP 8.2 and later) agrees with the manifest | manifest says >=8.2 |
| pass | php | every checksum quoted in the README and changelog is a canonical one | 0 quoted |
| pass | php | the README makes no claim of release, endorsement or a licensed dataset |  |
| pass | php | the changelog marks 0.1.0 as an unreleased draft |  |
| pass | laravel | README status notice: 0.1.0 draft, not published to Packagist |  |
| pass | laravel | README says the package cannot be installed from the registry yet |  |
| pass | laravel | README gives the approved provenance statement and names the creator |  |
| pass | laravel | README says NBS does not endorse the project |  |
| pass | laravel | README says the data is not official and what it is not |  |
| pass | laravel | README: the software is MIT licensed and the dataset is not covered |  |
| pass | laravel | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | laravel | the version table names the canonical dataset and contract versions | dataset 0.1.0, contract 1.0.0 |
| pass | laravel | duplicate ward-name figures are the recomputed ones | 244 shared, 246 ambiguous, Majengo in 20 |
| pass | laravel | the quick-start results are what the dataset gives | 53 wards in Arumeru; Arumeru, Arusha, Karatu, Longido, Monduli, Ngorongoro |
| pass | laravel | every method the README mentions exists in the API | 32 names checked |
| pass | laravel | supported versions: the README (Laravel 12 and 13) agrees with the manifest | manifest says ^12.0 \|\| ^13.0 |
| pass | laravel | every checksum quoted in the README and changelog is a canonical one | 0 quoted |
| pass | laravel | the README makes no claim of release, endorsement or a licensed dataset |  |
| pass | laravel | the changelog marks 0.1.0 as an unreleased draft |  |
| pass | dart | README status notice: 0.1.0 draft, not published to pub.dev |  |
| pass | dart | README says the package cannot be installed from the registry yet |  |
| pass | dart | README gives the approved provenance statement and names the creator |  |
| pass | dart | README says NBS does not endorse the project |  |
| pass | dart | README says the data is not official and what it is not |  |
| pass | dart | README: the software is MIT licensed and the dataset is not covered |  |
| pass | dart | DATA-NOTICE.md gives the provenance and says the dataset has no license |  |
| pass | dart | the record counts in the README are the dataset's | 31 regions, 154 districts, 4,080 wards |
| pass | dart | the version table names the canonical dataset and contract versions | dataset 0.1.0, contract 1.0.0 |
| pass | dart | duplicate ward-name figures are the recomputed ones | 244 shared, 246 ambiguous, Majengo in 20 |
| pass | dart | the quick-start results are what the dataset gives | 53 wards in Arumeru; Arumeru, Arusha, Karatu, Longido, Monduli, Ngorongoro |
| pass | dart | the number of places matching `ma` is right | 729 |
| pass | dart | every method the README mentions exists in the API | 23 names checked |
| pass | dart | supported versions: the README (Dart 3.0 minimum) agrees with the manifest | manifest says ^3.0.0 |
| pass | dart | every checksum quoted in the README and changelog is a canonical one | 3 quoted |
| pass | dart | the README makes no claim of release, endorsement or a licensed dataset |  |
| pass | dart | the changelog marks 0.1.0 as an unreleased draft |  |
| pass | dart | the Dart README keeps Android, Windows and physical phones marked as not tested |  |
| pass | dart | the Dart README does not list Android among the tested Flutter targets |  |
| pass | laravel | the Laravel README says Laravel 11 is not supported |  |
| pass | laravel | the Laravel README describes the facade's handling of a non-integer limit (KD-1) |  |
| pass | javascript | the JavaScript README says it was not tested in real browsers |  |
| pass |  | every SDK declares the MIT License for its software | javascript: MIT, php: MIT, laravel: MIT, python: MIT, dart: MIT |
| pass |  | every SDK's LICENSE is the MIT text, with the creator's copyright line |  |
| pass |  | the dataset metadata each SDK vendors still records the data license as unresolved | javascript: unresolved, python: unresolved, php: unresolved, dart: unresolved |
| pass | data | its release check still refuses a release | exit 1, 2 reason(s) listed |
| pass | php | its release check still refuses a release | exit 1, 3 reason(s) listed |
| pass | laravel | its release check still refuses a release | exit 1, 3 reason(s) listed |
| pass | dart | its release check still refuses a release | exit 1, 4 reason(s) listed |
| pass | javascript | npm publish is blocked by "private": true |  |
| pass | python | PyPI upload is blocked by the Private :: Do Not Upload classifier |  |
| pass | dart | pub.dev publishing is blocked by publish_to: none |  |

## CI/CD preparation: every check

|  | Repository | Check | Detail |
|---|---|---|---|
| pass | data | has a CI workflow | ci.yml, integration.yml, release.yml |
| pass | data | .github/workflows/ci.yml is valid YAML |  |
| pass | data | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 2 job(s), 7 run step(s) |
| pass | data | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, actions/setup-python@v5 |
| pass | data | .github/workflows/integration.yml is valid YAML |  |
| pass | data | .github/workflows/integration.yml: structure, paths, scripts and working directories exist | 2 job(s), 14 run step(s) |
| pass | data | .github/workflows/integration.yml: every action is given a version | actions/checkout@v4, actions/setup-node@v4, actions/setup-python@v5, actions/upload-artifact@v4, dart-lang/setup-dart@v1, shivammathur/setup-php@v2 |
| pass | data | .github/workflows/release.yml is valid YAML |  |
| pass | data | .github/workflows/release.yml: structure, paths, scripts and working directories exist | 1 job(s), 8 run step(s) |
| pass | data | .github/workflows/release.yml: every action is given a version | actions/checkout@v4, actions/setup-python@v5 |
| pass | data | .github/dependabot.yml is valid and its directories exist | 2 update entries |
| pass | javascript | has a CI workflow | ci.yml, publish.yml |
| pass | javascript | .github/workflows/ci.yml is valid YAML |  |
| pass | javascript | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 2 job(s), 8 run step(s) |
| pass | javascript | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, actions/setup-node@v4 |
| pass | javascript | .github/workflows/publish.yml is valid YAML |  |
| pass | javascript | .github/workflows/publish.yml: structure, paths, scripts and working directories exist | 1 job(s), 5 run step(s) |
| pass | javascript | .github/workflows/publish.yml: every action is given a version | actions/checkout@v4, actions/setup-node@v4 |
| pass | javascript | .github/workflows/publish.yml: publishing starts only from a release or a version tag made by a person | release |
| pass | javascript | .github/dependabot.yml is valid and its directories exist | 2 update entries |
| pass | python | has a CI workflow | ci.yml, publish.yml |
| pass | python | .github/workflows/ci.yml is valid YAML |  |
| pass | python | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 2 job(s), 8 run step(s) |
| pass | python | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, actions/setup-python@v5 |
| pass | python | .github/workflows/publish.yml is valid YAML |  |
| pass | python | .github/workflows/publish.yml: structure, paths, scripts and working directories exist | 2 job(s), 5 run step(s) |
| pass | python | .github/workflows/publish.yml: every action is given a version | actions/checkout@v4, actions/download-artifact@v4, actions/setup-python@v5, actions/upload-artifact@v4, pypa/gh-action-pypi-publish@release |
| pass | python | .github/workflows/publish.yml: publishing starts only from a release or a version tag made by a person | release |
| pass | python | .github/dependabot.yml is valid and its directories exist | 2 update entries |
| pass | php | has a CI workflow | ci.yml, release.yml |
| pass | php | .github/workflows/ci.yml is valid YAML |  |
| pass | php | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 2 job(s), 8 run step(s) |
| pass | php | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, shivammathur/setup-php@v2 |
| pass | php | .github/workflows/release.yml is valid YAML |  |
| pass | php | .github/workflows/release.yml: structure, paths, scripts and working directories exist | 2 job(s), 4 run step(s) |
| pass | php | .github/workflows/release.yml: every action is given a version | actions/checkout@v4, shivammathur/setup-php@v2 |
| pass | php | .github/dependabot.yml is valid and its directories exist | 2 update entries |
| pass | laravel | has a CI workflow | ci.yml, release.yml |
| pass | laravel | .github/workflows/ci.yml is valid YAML |  |
| pass | laravel | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 3 job(s), 10 run step(s) |
| pass | laravel | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, shivammathur/setup-php@v2 |
| pass | laravel | .github/workflows/release.yml is valid YAML |  |
| pass | laravel | .github/workflows/release.yml: structure, paths, scripts and working directories exist | 2 job(s), 4 run step(s) |
| pass | laravel | .github/workflows/release.yml: every action is given a version | actions/checkout@v4, shivammathur/setup-php@v2 |
| pass | laravel | .github/dependabot.yml is valid and its directories exist | 2 update entries |
| pass | dart | has a CI workflow | ci.yml, publish.yml |
| pass | dart | .github/workflows/ci.yml is valid YAML |  |
| pass | dart | .github/workflows/ci.yml: structure, paths, scripts and working directories exist | 3 job(s), 10 run step(s) |
| pass | dart | .github/workflows/ci.yml: every action is given a version | actions/checkout@v4, actions/setup-node@v4, dart-lang/setup-dart@v1, subosito/flutter-action@v2 |
| pass | dart | .github/workflows/publish.yml is valid YAML |  |
| pass | dart | .github/workflows/publish.yml: structure, paths, scripts and working directories exist | 2 job(s), 5 run step(s) |
| pass | dart | .github/workflows/publish.yml: every action is given a version | actions/checkout@v4, actions/setup-node@v4, dart-lang/setup-dart@v1 |
| pass | dart | .github/workflows/publish.yml: publishing starts only from a release or a version tag made by a person | push |
| pass | dart | .github/dependabot.yml is valid and its directories exist | 3 update entries |
| pass | javascript | its CI installs no TanzaniaGeo package from a registry |  |
| pass | python | its CI installs no TanzaniaGeo package from a registry |  |
| pass | php | its CI installs no TanzaniaGeo package from a registry |  |
| pass | laravel | its CI installs no TanzaniaGeo package from a registry |  |
| pass | dart | its CI installs no TanzaniaGeo package from a registry |  |

### What the workflows assume

| Repository | Workflow | Assumption |
|---|---|---|
| data | .github/workflows/integration.yml | checks out the tanzania-geo-dart repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| data | .github/workflows/integration.yml | checks out the tanzania-geo-js repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| data | .github/workflows/integration.yml | checks out the tanzania-geo-laravel repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| data | .github/workflows/integration.yml | checks out the tanzania-geo-php repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| data | .github/workflows/integration.yml | checks out the tanzania-geo-python repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| data | .github/workflows/release.yml | creates a draft GitHub release: needs the repository and contents: write |
| javascript | .github/workflows/publish.yml | publishes to npm: needs the package name to be free, npm trusted publishing configured for the repository, and "private": true removed |
| javascript | .github/workflows/publish.yml | requests an OIDC token: only meaningful once the registry trusts this repository |
| javascript | .github/workflows/publish.yml | uses the GitHub environment "npm": it must be created in the repository settings |
| python | .github/workflows/publish.yml | publishes to PyPI: needs a trusted publisher configured for the repository and the Private :: Do Not Upload classifier removed |
| python | .github/workflows/publish.yml | requests an OIDC token: only meaningful once the registry trusts this repository |
| python | .github/workflows/publish.yml | uses the GitHub environment "pypi": it must be created in the repository settings |
| php | .github/workflows/release.yml | creates a draft GitHub release: needs the repository and contents: write |
| php | .github/workflows/release.yml | relies on Packagist reading tags from a registered public repository: tagging is the release |
| laravel | .github/workflows/ci.yml | checks out the tanzania-geo-php repository of the same owner: it must exist on GitHub and be readable by this workflow (a private repository needs a token) |
| laravel | .github/workflows/release.yml | creates a draft GitHub release: needs the repository and contents: write |
| laravel | .github/workflows/release.yml | installs the tanzania-geo PHP package from Packagist: it must have been released there first |
| laravel | .github/workflows/release.yml | relies on Packagist reading tags from a registered public repository: tagging is the release |
| dart | .github/workflows/publish.yml | publishes to pub.dev: needs one manual first publication, automated publishing enabled for the package, and publish_to: none removed |
| dart | .github/workflows/publish.yml | requests an OIDC token: only meaningful once the registry trusts this repository |
| dart | .github/workflows/publish.yml | uses the GitHub environment "pub.dev": it must be created in the repository settings |

## Each repository's own checks: every check

|  | Repository | Check | Detail |
|---|---|---|---|
| pass | data | python -m ruff check . | 0 s |
| pass | data | python scripts/build_dataset.py --check | 1 s |
| pass | data | python scripts/validate_data.py | 1 s |
| pass | data | python scripts/build_fixtures.py --check | 0 s |
| pass | data | python -m pytest | 17 s; test counts reported: 160 |
| pass | javascript | npm run check | 3 s; test counts reported: 504, 5, 504 |
| pass | python | python scripts/sync_data.py --verify | 0 s |
| pass | python | python scripts/generate_data.py --check | 0 s |
| pass | python | python -m ruff check . | 0 s |
| pass | python | python -m ruff format --check . | 0 s |
| pass | python | python -m mypy | 0 s |
| pass | python | python -m pytest | 1 s; test counts reported: 564 |
| pass | python | python scripts/check_package.py | 7 s |
| pass | php | composer check | 12 s; test counts reported: 481 |
| pass | laravel | composer check | 66 s; test counts reported: 946 |
| pass | dart | dart run tool/check.dart --web | 233 s; test counts reported: 541, 526, 526 |
