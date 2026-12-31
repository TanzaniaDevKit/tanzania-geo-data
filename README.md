# TanzaniaGeo Data

**Geographical data made simple.**

TanzaniaGeo is a free, community-driven developer project that provides
consistent, developer-friendly geographical data for Tanzania. It helps
developers integrate standardized location information into their applications,
reduce inconsistencies across systems, and accelerate software development.

This repository holds the canonical dataset behind every TanzaniaGeo SDK:
Tanzania's regions, districts and wards as structured, versioned, validated data
with stable identifiers.

Created by Fikiri SM.

**Documentation:** <https://tanzaniadevkit.github.io/tanzania-geo-docs/> ·
[Data explorer](https://tanzaniadevkit.github.io/tanzania-geo-docs/explorer)

> **Status: draft 0.1.0.** No dataset release has been tagged yet, and
> identifiers may still change before 1.0.0. Eight items are open for
> verification; see [docs/data-quality.md](docs/data-quality.md).

## Where the data comes from

The TanzaniaGeo geographical dataset was compiled by consulting geographical
information published in National Bureau of Statistics (NBS) books and
publications. The project structures this information into developer-friendly
formats to make Tanzanian geographical data easier to access and integrate into
software applications.

TanzaniaGeo is an independent community project. This is **not an official
dataset**: NBS does not endorse, own, maintain or sponsor it, and the records
have not been checked one by one against a current official list. The software in
this repository is released under the MIT License; **the dataset is not covered
by it and has no license assigned**. See [LICENSING.md](LICENSING.md) and
[DATA-NOTICE.md](DATA-NOTICE.md).

## What is in it

| Level | Records |
|---|---|
| Regions | 31 |
| Districts | 154 |
| Wards | 4,080 |

```json
{"id": "TZ-WRD-ARUSHA-ARUMERU-AKHERI", "name": "Akheri", "level": "ward",
 "country_code": "TZ", "parent_id": "TZ-DIS-ARUSHA-ARUMERU",
 "district_id": "TZ-DIS-ARUSHA-ARUMERU", "region_id": "TZ-REG-ARUSHA"}
```

## Files

| File | Contents |
|---|---|
| `data/generated/regions.json`, `districts.json`, `wards.json` | One JSON array per level, sorted by `id` |
| `data/generated/locations.json` | All three levels in one array |
| `data/generated/csv/*.csv` | The same records as CSV, with parent names included |
| `data/metadata/dataset.json` | Version, provenance, license status, counts, file checksums |
| `data/registry/ids.csv` | Every identifier with the verbatim source values it stands for |
| `data/corrections/corrections.json` | Every record-level correction, with reason and evidence |
| `data/source/tanzania_locations.csv` | The original source file, unchanged and checksum-pinned |
| `reports/data-quality-report.md` | Every anomaly found and how it was handled |
| `schemas/*.schema.json` | JSON Schema (draft 2020-12) for each record type |
| `fixtures/contract.json` | 433 API calls with expected results, run by every SDK |
| `integration/` | Checks that the five SDKs agree with this dataset and with each other |
| `reports/integration-report.md` | The result of the last cross-SDK integration run |

Files under `data/generated/`, `data/metadata/dataset.json` and `reports/` are
generated. Never edit them by hand.

## Using the data

Most developers should use an SDK. Each one embeds this dataset and answers the
same questions the same way. All of them are in the
[TanzaniaDevKit](https://github.com/TanzaniaDevKit) organization on GitHub:

| Repository | For |
|---|---|
| [tanzania-geo-js](https://github.com/TanzaniaDevKit/tanzania-geo-js) | JavaScript and TypeScript |
| [tanzania-geo-python](https://github.com/TanzaniaDevKit/tanzania-geo-python) | Python |
| [tanzania-geo-php](https://github.com/TanzaniaDevKit/tanzania-geo-php) | PHP |
| [tanzania-geo-laravel](https://github.com/TanzaniaDevKit/tanzania-geo-laravel) | Laravel |
| [tanzania-geo-dart](https://github.com/TanzaniaDevKit/tanzania-geo-dart) | Dart and Flutter |
| [tanzania-geo-docs](https://github.com/TanzaniaDevKit/tanzania-geo-docs) | Documentation and the data explorer |

To use the data directly, read the JSON:

```python
import json
wards = json.load(open("data/generated/wards.json", encoding="utf-8"))
arumeru = [w for w in wards if w["district_id"] == "TZ-DIS-ARUSHA-ARUMERU"]
```

Three rules for consumers:

1. **Store `id`, not `name`.** Names can be corrected; identifiers do not change.
2. **Never parse an `id`.** It is opaque, and it is not a government code.
3. **Never match a ward by name alone.** 244 ward names occur in more than one
   district (`Majengo` occurs in 20). A lookup by name finds 246 ambiguous,
   because it ignores apostrophes; see [docs/data-model.md](docs/data-model.md#uniqueness).

## Building and verifying

The build needs only Python 3.10+ and its standard library. Validation and tests
need three development tools.

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

.venv/bin/python scripts/audit_source.py          # describe the source, list anomalies
.venv/bin/python scripts/build_dataset.py         # regenerate every output
.venv/bin/python scripts/build_dataset.py --check # fail if committed outputs are stale
.venv/bin/python scripts/validate_data.py         # 12 integrity checks
.venv/bin/python scripts/build_fixtures.py --check  # SDK contract fixtures are current
.venv/bin/python -m pytest                        # test suite
.venv/bin/ruff check .                            # lint
```

## Checking the SDKs against the dataset

With the five SDK repositories checked out beside this one:

```bash
.venv/bin/python integration/run.py     # about 20 minutes; writes reports/integration-report.md
```

It compares every SDK's embedded data with the canonical files, runs the shared
contract cases and about 157,000 further requests through each SDK and the
reference implementation, installs each package into a clean project and uses
it with network access denied, and checks the documents and CI workflows. See
[integration/README.md](integration/README.md).

## Guarantees

- **The source is immutable.** The build stops if the source file's checksum changes.
- **Nothing is dropped or merged silently.** A duplicate or empty value stops the
  build unless a correction with a written reason and evidence covers it.
- **Identifiers are frozen.** They are assigned once and kept in a registry. A
  registered record that disappears stops the build.
- **Builds are reproducible.** The same inputs give byte-identical outputs; CI
  rebuilds and compares.
- **Nothing is invented.** No coordinates, codes, populations or missing places
  have been added.

## What this is not

TanzaniaGeo provides offline lookup of place names and their hierarchy. It does
not verify addresses with any authority, and it is not an official register of
administrative areas.

## Contributing

Corrections, improvements, tests, documentation and integrations are all
welcome. A wrong, missing or misplaced place name is reported with the *Data
correction* issue template; every data change needs a source others can check.
See [CONTRIBUTING.md](CONTRIBUTING.md).

## Documentation

- [Data model](docs/data-model.md) — levels, fields, files
- [SDK API contract](docs/api-contract.md) — the behaviour every SDK must reproduce, with shared fixtures
- [Cross-SDK integration](integration/README.md) — how the SDKs are checked against this dataset and each other
- [Identifiers](docs/identifiers.md) — how IDs are assigned, kept stable and retired
- [Transformations](docs/transformations.md) — every change between source and output
- [Data quality](docs/data-quality.md) — open questions and how to read the report
- [Releasing](docs/releasing.md) — versioning and the release procedure
- [Contributing](CONTRIBUTING.md) · [Licensing](LICENSING.md) · [Dataset notice](DATA-NOTICE.md) · [Changelog](CHANGELOG.md)
