# Cross-SDK integration

This folder checks that the five TanzaniaGeo SDKs are one thing in five
languages: the same dataset, the same answers, the same documents.

Each SDK already tests itself against the 433 shared contract cases. What is
checked here is what no single repository can check: that the SDKs agree with
each other and with the canonical data, far beyond those cases, and that each
package still works after it has been packed and installed somewhere else.

Nothing here publishes, pushes or changes anything in an SDK repository.

## Running it

```bash
python integration/run.py                      # every stage, about 20 minutes
python integration/run.py datasets contract    # only the stages named
python integration/run.py --sample 20          # differential: every 20th request
python integration/run.py --no-report          # do not rewrite reports/
```

It needs:

- the five SDK repositories beside this one (`../tanzania-geo-js`,
  `../tanzania-geo-python`, `../tanzania-geo-php`, `../tanzania-geo-laravel`,
  `../tanzania-geo-dart`), or in the folder named by `TANZANIA_GEO_SDK_DIR`;
- each with its dependencies installed (`npm ci && npm run build`, a virtual
  environment with the development group, `composer install`, `dart pub get`);
- Node.js, Python 3.10 or later, PHP with Composer, Dart, and Ruby (used only
  to read YAML).

The harness itself uses only the Python standard library.

The exit code is 0 only if every check passed. The result is written to
`reports/integration-report.md` (a summary) and
`reports/integration-report.json` (every check, every figure, every
discrepancy). Unlike the other files in `reports/`, these two describe one run
on one machine: they name the date and the runtime versions.

## Stages

| Stage | What it establishes |
|---|---|
| `datasets` | Every SDK vendors byte-identical copies of the canonical files, names the same versions and checksums in its lock file, passes its own data checks, and returns all 4,265 records with the same identifier, name, level and parents as the canonical dataset. |
| `contract` | The 433 shared cases give the expected result in every SDK, asked through a neutral driver and again through the SDK's own contract test. |
| `differential` | About 157,000 requests built from the dataset give, in every SDK, exactly the answer of the contract's reference implementation. |
| `packages` | Each package is built, installed into a clean project from local files, inspected (contents, metadata, dependencies), and then answers the contract cases with all network access denied. |
| `docs` | Every figure, version, checksum, method name and support statement in the READMEs is true, the licensing limits are stated, and every release guard still refuses. |
| `workflows` | Every GitHub Actions workflow parses, refers only to paths and scripts that exist, and what it assumes about repositories and registries is listed. Nothing is run remotely. |
| `checks` | Each repository's own complete check (lint, types, tests, package) passes. |

## How answers are compared

`drivers/` holds one small program per language. Each reads the same file of
requests, one JSON object per line, in the operation and argument names of the
API contract:

```json
{"op":"get_ward_by_name","args":{"name":"Majengo","within":"TZ-REG-TANGA"}}
```

and writes one normalised answer per line:

| Answer | Meaning |
|---|---|
| `{"record":[…]}` | One record |
| `{"records":[[…],…]}` | A list of records, in the order returned |
| `{"none":true}` | Nothing found (`null`) |
| `{"value":"…"}` | A string (`search_key`) |
| `{"info":{…}}` | Dataset information |
| `{"error":"ambiguous_name","records":[[…],…]}` | Ambiguous name, with its matches |
| `{"error":"invalid_argument"}` | Invalid argument |

A record is always the same seven fields in the same order: `id`, `name`,
`level`, `country_code`, `parent_id`, `district_id`, `region_id` (`null` where
a level has none). The driver reads each field from the SDK's own record
object, so a wrong or missing property shows up as a difference.

The expected answer comes from `scripts/tzgeo/reference.py`, the implementation
the contract fixtures are generated from. Two answers are equal when they are
the same JSON value. In practice the files are byte-identical.

The Laravel package is asked in three ways: through `GeoService` resolved from
the container, through the `Geo` facade, and through `GeoService` with its
result cache on (each request made twice, so the second answer is the one read
back from the cache). Its answers are also compared directly with the PHP
SDK's, which it forwards to.

## The requests

`tzint/requests.py` builds them from the canonical dataset, with nothing
random, so a discrepancy can be reproduced:

| Category | What is asked |
|---|---|
| listings and metadata | The four whole listings and the dataset information |
| every region, district, ward | Each record by identifier (at its own level and at the two wrong ones), by name as written and upper-cased with spaces, with and without `within`, its search key, and a search for its name |
| every parent-child relationship | Parent, children and path of every record; districts of, wards of and wards in the region of every record, including records of the wrong level |
| duplicate names | Every ward name that is ambiguous to a lookup, alone and narrowed by each district and region that has it; districts named like a region |
| invalid identifiers | 29 strings that name nothing (wrong case, padded, truncated, another country, injection-shaped, 300 characters) in every operation that takes an identifier |
| empty queries | 21 queries whose search key is empty, in every search and by-name lookup |
| search limits | Valid limits from 1 to 100,000 and invalid ones (0, negative, fractional) on every search, with and without `fuzzy` |
| search ranking | For every third record: its name respelled, a prefix, a later word, an ending, a middle part |
| fuzzy search | For every third record: its name with one, two and three typing mistakes, searched with and without `fuzzy` |
| parent restrictions | For every fifth record: searches and lookups restricted to its own region and district, to others, to itself and to nothing; everything inside each district and region |
| search keys | 54 strings on which a platform's own case mapping or normalisation would give a different key |

## Known deviations

A difference that is understood is recorded in `KNOWN_DEVIATIONS` in
`tzint/stages.py` with its reason. It is counted and reported in every run and
never hidden; any other difference fails the run.

**KD-1.** Through the Laravel `Geo` facade a non-integer `limit` is converted,
not rejected. The contract asks for an invalid-argument error. PHP enforces the
`?int` parameter with a `TypeError` only when the call is made from a file that
declares `strict_types`; Laravel's facade forwards every call from its own
file, which does not, so `Geo::searchWards('ma', limit: 1.5)` runs with
`limit: 1` and a deprecation notice. The injected `GeoService` and the PHP SDK
reject the value when the caller is strict. Removing the deviation means
changing the Laravel package's behaviour, which is the maintainer's decision.

One adaptation is not a deviation. Dart is statically typed, so `limit: 1.5`
does not compile; the Dart driver answers such a request `invalid_argument`
without making a call.

## Offline runs

"With network access denied" means the command ran inside the macOS sandbox
(`sandbox-exec`) with every network operation refused; the stage first proves
that the sandbox does refuse them. On another platform the `packages` stage is
reported as skipped, not as passed.

Two steps download third-party software when it is not already cached, and
neither involves a TanzaniaGeo package: building the Python wheel fetches the
build backend, and creating a new Laravel application fetches Laravel.

## In CI

`.github/workflows/integration.yml` runs the stages that work on Linux. It is
started by hand and has not been run on GitHub yet. It checks out all six
repositories from the GitHub owner of this one. See the comments at the top of
that file.
