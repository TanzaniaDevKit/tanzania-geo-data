# SDK API contract

Contract version 1.0.0.

Every TanzaniaGeo SDK implements the operations below with identical results.
The contract is enforced by shared fixtures: `fixtures/contract.json` holds 433
calls and their expected results, generated from a reference implementation
(`scripts/tzgeo/reference.py`). An SDK is conformant when it reproduces every one.

Operation and field names are written here in `snake_case`. Each SDK uses its
language's convention (`getRegionById`, `get_region_by_id`, …) and documents the
mapping.

## General rules

- **Offline.** No network, no database. Data is embedded in the package.
- **Identifiers are case-sensitive and matched exactly.** `tz-reg-arusha` and
  ` TZ-REG-ARUSHA` are not found.
- **Names are matched through the search key** (below): case-insensitive,
  accent-insensitive and apostrophe-insensitive.
- **Not found is not an error.** A lookup returns null; a listing returns an
  empty list. Only an ambiguous name or an invalid option raises an error.
- **Records are immutable.** Returned lists are new lists the caller may modify.

## Name order

Every list is in *name order* unless stated otherwise: ascending by the search
key of `name`, compared by Unicode code point, ties broken by `id` compared by
code point. No locale-dependent collation is used.

## Search key

Used for matching and sorting. Never shown to users and never stored as a name.

1. Delete combining marks U+0300–U+036F.
2. Replace each character found in the fold table (`fixtures/search-fold.json`,
   176 accented Latin letters from U+00C0–U+017F) with its ASCII replacement.
3. Lower-case `A`–`Z`. ASCII only; no locale or Unicode case mapping.
4. Delete apostrophes and quotation marks: `'` `"` `‘` `’` `ʼ` `` ` `` `´`.
5. Replace every run of characters other than `a`–`z` and `0`–`9` with one space,
   then trim.

| Input | Search key |
|---|---|
| `Ng'apa`, `NG’APA`, `ngapa` | `ngapa` |
| `Dar es Salaam`, `dar-es-salaam` | `dar es salaam` |
| `Dule "B"` | `dule b` |
| `São Tomé` | `sao tome` |
| `日本` | *(empty)* |

The rule avoids platform Unicode normalisation on purpose: it gives the same
answer in every language without a dependency. Characters outside the fold table
act as separators.

## Operations

### Listing

| Operation | Returns |
|---|---|
| `get_regions()` | All regions |
| `get_districts()` | All districts |
| `get_wards()` | All wards |
| `get_all_locations()` | Regions, then districts, then wards; each group in name order |
| `get_districts_by_region(region_id)` | Districts of that region |
| `get_wards_by_district(district_id)` | Wards of that district |
| `get_wards_by_region(region_id)` | Wards of every district of that region |
| `get_children(id)` | Records whose parent is `id` |

An identifier that is unknown, or is of the wrong level, gives an empty list.

### Lookup by identifier

| Operation | Returns |
|---|---|
| `get_region_by_id(id)` | The region, or null |
| `get_district_by_id(id)` | The district, or null |
| `get_ward_by_id(id)` | The ward, or null |
| `get_location_by_id(id)` | The record of any level, or null |
| `get_parent(id)` | The parent record; null for a region or an unknown `id` |
| `get_location_hierarchy(id)` | The path from the region down to the record itself, top first; null for an unknown `id` |

A level-specific lookup given an identifier of another level returns null.

### Lookup by name

| Operation | Options |
|---|---|
| `get_region_by_name(name)` | — |
| `get_district_by_name(name, within?)` | `within`: a region id |
| `get_ward_by_name(name, within?)` | `within`: a region or district id |

A record matches when its search key equals the search key of `name`.

- No match, or a `name` whose search key is empty: null.
- Exactly one match: that record.
- More than one match: an **ambiguous name** error carrying every match in name
  order. The SDK never picks one. In dataset 0.1.0, 246 ward names are ambiguous
  in this way: 244 names that occur in more than one district, and two pairs of
  names that differ only by an apostrophe and so share a search key
  (`Kimanga` and `Kimang'a`; `Ngapa` and `Ng'apa`).

`within` keeps only descendants of that record.

### Search

`search_regions`, `search_districts`, `search_wards` and `search_locations` take
a `query` and these options:

| Option | Meaning | Default |
|---|---|---|
| `within` | Keep only descendants of this record. An unknown id matches nothing. | all records |
| `limit` | Return at most this many. Must be an integer ≥ 1. | no limit |
| `fuzzy` | Also return near-misses (rank 4). | off |

Let `q` be the search key of `query`. If `q` is empty the result is empty. A
record with search key `k` is given the first rank that applies:

| Rank | Condition |
|---|---|
| 0 | `k` equals `q` |
| 1 | `k` starts with `q` |
| 2 | a later word of `k` starts with `q` (`k` contains a space followed by `q`) |
| 3 | `k` contains `q` |
| 4 | only if `fuzzy`: the edit distance between `q` and `k` is within the tolerance |

Records with no rank are not returned.

**Tolerance** depends on the length of `q`: fewer than 4 characters, 0 (no fuzzy
matches); 4 to 7, 1; 8 or more, 2. **Edit distance** is Levenshtein distance
between `q` and the whole of `k`: insertions, deletions and substitutions each
cost 1.

Results are ordered by rank, then edit distance, then level (region, district,
ward), then name order. `limit` is applied last.

An invalid `limit` raises an **invalid argument** error, even when the query is empty.

### Other

| Operation | Returns |
|---|---|
| `get_dataset_info()` | `dataset_version`, `schema_version`, `country_code`, `record_counts`. Each SDK also reports the contract version it implements. |
| `search_key(value)` | The search key of `value` |

## Errors

| Error | When | Carries |
|---|---|---|
| ambiguous name | A by-name lookup matches more than one record | The matches |
| invalid argument | `limit` is not an integer ≥ 1 | — |

Each SDK maps these to its language's idiom and documents the type. Passing a
value of the wrong type (a number where a string is expected) is handled by each
language's own conventions and is outside the shared fixtures.

## Fixture format

```json
{"op": "get_ward_by_name", "args": {"name": "Majengo", "within": "TZ-DIS-TANGA-TANGA"},
 "expect": {"id": "TZ-WRD-TANGA-TANGA-MAJENGO"}}
```

| `expect` | Meaning |
|---|---|
| `{"id": "…"}` or `{"id": null}` | A single record, or null |
| `{"ids": […]}` or `{"ids": null}` | A list in this exact order, or null |
| `{"value": …}` | A plain value, compared exactly |
| `{"error": "ambiguous_name", "ids": […]}` | The error, with these matches in order |
| `{"error": "invalid_argument"}` | The error |

Fixtures compare identifiers. Each SDK separately tests that every record it
returns has the same field values as the canonical data.

## Changing the contract

Any change to results is a new contract version, agreed here first and then
implemented in every SDK. The fixtures are regenerated with
`python scripts/build_fixtures.py`; CI fails if they are stale.
