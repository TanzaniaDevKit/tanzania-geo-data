# Versioning and releasing

No release has been made yet. A release is always a deliberate step taken by a
maintainer; nothing is released automatically.

## Versioning

The dataset has its own semantic version, `dataset_version` in
`data/metadata/release.json`. It is independent of every SDK's version.

| Change | Version |
|---|---|
| An identifier is retired, merged or split | **major** |
| A record moves to a different parent | **major** |
| A field is removed, renamed, or changes meaning | **major** (and a major `schema_version`) |
| Records are added | minor |
| A name is corrected (identifier unchanged) | minor |
| An optional field is added | minor (and a minor `schema_version`) |
| Documentation, reports or metadata wording only | patch |

Versions below 1.0.0 are drafts: anything may change, including identifiers.
Identifier stability is promised from 1.0.0.

`schema_version` describes the shape of the records, not their content, and
changes only when the schemas do.

## How SDKs consume the dataset

Each SDK embeds one specific dataset release. It must:

1. Take the files from a tagged release of this repository, never from a branch.
2. Verify each file against the SHA-256 in `data/metadata/dataset.json`.
3. Expose the embedded `dataset_version` in its public API.
4. Never edit the data. Corrections are made here and reach SDKs through a new release.

## Release checklist

1. All open errors resolved; `reports/data-quality-report.md` reviewed.
2. Data license resolved and recorded (`LICENSING.md`, `DATA-NOTICE.md`, `release.json`, `sources.json`).
   The MIT License of the software does not settle this.
3. `release.json`: set `dataset_version`, `last_updated`, and `release_status` to `released`.
4. `CHANGELOG.md`: add a section headed `## [<version>]`.
5. Rebuild and verify:

   ```bash
   python scripts/build_dataset.py
   python scripts/build_dataset.py --check
   python scripts/validate_data.py
   python scripts/build_fixtures.py --check
   python -m pytest
   python scripts/check_release.py v<version>
   ```

6. Review the diff of `data/registry/ids.csv`. It must contain only what the
   changelog describes.
7. Commit, tag `v<version>`, push the tag.

Pushing the tag runs `.github/workflows/release.yml`. It repeats every check and
creates a **draft** GitHub release with the data attached. A person must review
and publish the draft; the workflow never publishes on its own.

`scripts/check_release.py` refuses a release while the data license is
unresolved, while `release_status` is not `released`, when the tag does not match
`dataset_version`, or when the changelog has no section for the version.
It currently fails, as intended.
