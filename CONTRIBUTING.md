# Contributing

Thank you for helping to make Tanzanian place data more reliable.

TanzaniaGeo is a free, community-driven project, and contributions of every
kind are welcome: data corrections, improvements to the tooling, tests,
documentation, and integrations that use the data.

## Ways to contribute

| You want to | Do this |
|---|---|
| Report a wrong, missing or misplaced place | Open an issue with the *Data correction* template |
| Report a problem with the build scripts, schemas or checks | Open an issue with the *Tooling bug* template |
| Suggest an improvement or a new feature | Open an issue with the *Feature request* template |
| Fix something yourself | Open a pull request; see below |
| Report a security problem | Follow [SECURITY.md](SECURITY.md); do not open a public issue |

A problem with one SDK belongs in that SDK's repository:
[JavaScript](https://github.com/TanzaniaDevKit/tanzania-geo-js/issues),
[Python](https://github.com/TanzaniaDevKit/tanzania-geo-python/issues),
[PHP](https://github.com/TanzaniaDevKit/tanzania-geo-php/issues),
[Laravel](https://github.com/TanzaniaDevKit/tanzania-geo-laravel/issues) or
[Dart](https://github.com/TanzaniaDevKit/tanzania-geo-dart/issues).
A problem with the documentation site belongs in
[tanzania-geo-docs](https://github.com/TanzaniaDevKit/tanzania-geo-docs/issues).

The most valuable contribution is **local knowledge backed by a source others can
check**: a ward that is misspelled, missing, duplicated or under the wrong
district.

## The one rule

**Every change to the data needs evidence.** A public document, an official
notice, a published list. "I live there" is welcome context but cannot be the
only basis, because the next person has to be able to verify it.

The project does not invent data. Do not add coordinates, codes, populations or
places from memory.

## Reporting a data problem

Open an issue with the *Data correction* template. Give the record's `id`, what
is wrong, what it should be, and your evidence.

## Proposing a data change yourself

1. Read [docs/transformations.md](docs/transformations.md) and
   [docs/identifiers.md](docs/identifiers.md).
2. Never edit `data/source/`, `data/generated/`, `data/metadata/dataset.json` or
   `reports/`. The source is immutable and the rest is generated.
3. Make your change in `data/corrections/corrections.json`, with `reason` and
   `evidence` filled in.
4. Rebuild and check:

   ```bash
   python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
   .venv/bin/python scripts/build_dataset.py
   .venv/bin/python scripts/validate_data.py
   .venv/bin/python -m pytest
   .venv/bin/ruff check .
   ```

5. Commit your change **together with** the regenerated files, and add a line to
   `CHANGELOG.md`.

Never change or reuse an `id`. If the registry diff shows an existing identifier
changing, something is wrong.

## Changing the tooling

- The build (`scripts/build_dataset.py` and `scripts/tzgeo/`) uses the Python
  standard library only. Keep it that way.
- Supported Python: 3.10 and later.
- Add a test with every behaviour change.
- Output must stay deterministic: no timestamps, no dependence on row order.

## Changing what the SDKs must do

Behaviour shared by the SDKs is defined here, in `docs/api-contract.md`, in the
reference implementation (`scripts/tzgeo/reference.py`) and in the fixtures
generated from it. Change those first, then each SDK. Afterwards, and after any
new dataset release has been vendored by the SDKs, run the integration checks
with the SDK repositories beside this one:

```bash
.venv/bin/python integration/run.py
```

Never make an SDK pass by weakening the contract or by adding to the list of
known deviations in `integration/tzint/stages.py`. A deviation is added only
when the difference is understood, documented for users, and accepted by a
maintainer. See [integration/README.md](integration/README.md).

## Pull requests

Keep each pull request to one subject. CI must pass: lint, a byte-for-byte
rebuild check, validation and tests.

## Governance

TanzaniaGeo was created by Fikiri SM, who maintains it and decides on data
corrections, releases and licensing. Decisions on data are made on evidence and
recorded in `corrections.json` and `CHANGELOG.md`. As regular contributors
emerge, maintainers will be added and this section will be extended.

## Conduct and security

See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and [SECURITY.md](SECURITY.md).

## Licensing of contributions

The software in this repository is released under the MIT License, and
contributions to it are accepted under the same license. The dataset has no
license assigned (see [LICENSING.md](LICENSING.md)). Please contribute only
material you have the right to share, and say where any data comes from.
