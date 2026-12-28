# Changelog

All notable changes to the dataset are recorded here. The dataset follows
[semantic versioning](docs/releasing.md#versioning), independently of any SDK.

## [0.1.0] - unreleased draft

First import. No release has been tagged.

### Added

- 31 regions, 154 districts and 4,080 wards from `tanzania_locations.csv`
  (SHA-256 `628c83ac…1a11e`, received 2026-12-26).
- Stable identifiers for every record, frozen in `data/registry/ids.csv`.
- JSON and CSV outputs, JSON Schemas, dataset metadata with file checksums.
- Source audit and data-quality report. The report counts ward names used in
  more than one district three ways (`ward_name_repetition`): 232 as the source
  spells them, 244 by published `name`, and 246 as a by-name lookup compares
  them. The documents previously quoted the source figure, 232, for the dataset.
- SDK API contract 1.0.0 (`docs/api-contract.md`) with 433 shared fixture cases
  (`fixtures/contract.json`) generated from a reference implementation.

- Cross-SDK integration checks (`integration/`): dataset consistency, the
  contract cases, differential testing against the reference implementation,
  clean-project installation, documents and CI workflows, for the JavaScript,
  Python, PHP, Laravel and Dart SDKs. Results in `reports/integration-report.md`.

### Source rows handled by a documented correction

- `C-0001`: `NJOMBE / NJOMBE / MJIMWEMA` appears on lines 2694 and 2695; published once.
- `C-0002`: line 2236, `MTWARA / DINDUMA SHULENI /` (empty ward) — quarantined.
- `C-0003`: line 2237, `MTWARA / MAGOMBYA /` (empty ward) — quarantined.

### Names

- Display casing applied to every name (`ARUSHA` → `Arusha`).
- Six typographic apostrophes normalised (`NG’ANZO` → `Ng'anzo`).
- No spelling was changed. No records were merged.

### Known limitations

- The dataset was compiled by consulting National Bureau of Statistics (NBS) books and
  publications. The publications consulted are not itemised, the terms for
  redistributing the information are not yet verified, and no license has been
  assigned; see `LICENSING.md`.
- The records have not been checked one by one against a current official list.
- Eight items open for verification; see `docs/data-quality.md`.
