# Identifiers

Every record has an `id` that applications can store permanently.

```text
TZ-REG-ARUSHA                     region
TZ-DIS-ARUSHA-ARUMERU             district
TZ-WRD-ARUSHA-ARUMERU-AKHERI      ward
```

Format: `TZ-` + level prefix (`REG`, `DIS`, `WRD`) + upper-case letters, digits
and single hyphens. Longest identifier in 0.1.0: 48 characters.

## The contract

1. An identifier never changes and is never reused for another place.
2. An identifier is **opaque**. It resembles the place's name on the day it was
   assigned, and nothing more. Do not split it, and do not derive a parent or a
   name from it. Use `parent_id`, `region_id`, `district_id` and `name`.
3. An identifier is **not a government code**. These are TanzaniaGeo identifiers
   and have no official standing.

## How an identifier is assigned

Once, when a record is first seen, from its verbatim source names:

1. Unicode NFKD; remove combining marks; upper-case.
2. Remove apostrophes and quotation marks.
3. Replace every run of other non-alphanumeric characters with one hyphen; trim hyphens.
4. Join the region, district and ward parts with hyphens after the prefix.

| Source | Identifier |
|---|---|
| `DAR ES SALAAM` | `TZ-REG-DAR-ES-SALAAM` |
| `MANYARA` / `HANANG'` | `TZ-DIS-MANYARA-HANANG` |
| `TANGA` / `LUSHOTO` / `DULE "B"` | `TZ-WRD-TANGA-LUSHOTO-DULE-B` |
| `LINDI` / `RUANGWA` / `MBWEMKURU (MACHANG'ANJA)` | `TZ-WRD-LINDI-RUANGWA-MBWEMKURU-MACHANGANJA` |

The result does not depend on row order or on any other record.

## The registry

`data/registry/ids.csv` is the source of truth. The build never recomputes an
identifier for a registered record; it looks it up.

| Column | Meaning |
|---|---|
| `id` | The identifier |
| `level` | `region`, `district` or `ward` |
| `source_region`, `source_district`, `source_ward` | Verbatim source values the identifier stands for |
| `status` | `active` or `retired` |
| `since` | Dataset version that introduced it |
| `replaced_by` | For a retired identifier, its successor if there is one |

Because the registry holds the verbatim source values, it is also the crosswalk
from any published record back to the source.

The build enforces:

- A record with no registry row stops the build, unless `--mint-ids` is given.
- An active registry row with no matching source record stops the build.
- Two rows can never share an identifier or an active source key.
- If two different names would produce the same identifier, minting stops. A
  maintainer adds the row by hand with a distinct identifier.

## Procedures

### A new place is added

Run `python scripts/build_dataset.py --mint-ids`. New rows are appended; existing
rows are untouched. Review the registry diff: it must contain additions only.

### A name is corrected

Add a name override to `data/corrections/corrections.json` (see
[transformations.md](transformations.md#name-overrides)). The registry is not
touched and the `id` stays the same, even though it no longer resembles the name.
This is the intended result.

### A new source file names a place differently

When a later source file replaces the current one and a place appears under a
new name, the build stops twice: the new name has no identifier, and the old
registry row has no source record. Edit the `source_*` columns of the existing
row to the new values. Do **not** run `--mint-ids` for a rename; that would
create a second identity for the same place.

### A place moves to another district or region

With a new source file, the same as above: edit the `source_*` columns of its
row. Its identifier is kept, and `district_id` and `region_id` change in the
output. Its children are handled the same way, row by row.

### A place is removed or turns out to be an error

Set `status` to `retired`. The row stays in the registry for ever, so the
identifier can never be handed to another place. The build then omits the record.

### Two records are merged, or one is split

Retire the identifiers that stop existing and set `replaced_by` to the survivor.
For a split, retire the original and mint identifiers for the parts.

Every one of these is recorded in `CHANGELOG.md`. Retiring an identifier is a
breaking change for consumers and requires a new major dataset version.

## Why readable identifiers

Readable identifiers are easy to recognise in a database, a log or a bug report.
The cost is that after a rename or a move an identifier can look out of date.
The contract above makes that harmless, provided consumers treat identifiers as
opaque.

The alternative considered was a short hash (for example `TZ-W-7K3F9Q2M`), which
can never look out of date but tells a developer nothing. Switching is a one-line
change in `candidate_id` and is only possible before the first public release.
