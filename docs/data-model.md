# Data model

Schema version 1.0.0.

## Hierarchy

```text
Tanzania (country_code "TZ")
  └── Region      31
       └── District   154
            └── Ward     4,080
```

Only the three levels present in the source are modelled. Nothing below the ward
(village, street, hamlet, shehia) is included, because the source has none.

### What "district" means here

The source has a single column called `district`, and this dataset keeps that
label. Its contents are not uniform:

- Five entries are named `… CBD` (Mpanda, Kigoma, Mbeya, Kibaha, Tabora). "CBD"
  is not an official administrative term. These are probably urban councils.
- Elsewhere a town and its surrounding rural area appear as one entry.

So an entry at this level may be a district, a council, or a merger of two
councils. Treat `level: "district"` as "the second level of this dataset", not
as a legal category. See [data-quality.md](data-quality.md).

### Mainland and Zanzibar

The source does not distinguish them, so the dataset does not either. Zanzibar's
administrative structure differs from the Mainland's, and whether the entries
under its five regions are complete has not been verified. No assumption that
every level means the same thing everywhere is built into the model.

## Records

Every record, at every level, has the same five fields:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Stable identifier. Opaque. See [identifiers.md](identifiers.md). |
| `name` | string | Display name. |
| `level` | string | `region`, `district` or `ward`. |
| `country_code` | string | Always `TZ`. |
| `parent_id` | string or null | `id` of the record one level up; `null` for a region. |

Districts and wards add convenience references:

| Field | On | Meaning |
|---|---|---|
| `region_id` | district, ward | The region it belongs to. |
| `district_id` | ward | The district it belongs to. |

`parent_id` always equals `region_id` on a district and `district_id` on a ward.
It is repeated so that generic code can walk the tree using only `level` and
`parent_id`.

```json
{"id": "TZ-REG-ARUSHA", "name": "Arusha", "level": "region", "country_code": "TZ", "parent_id": null}
{"id": "TZ-DIS-ARUSHA-ARUMERU", "name": "Arumeru", "level": "district", "country_code": "TZ", "parent_id": "TZ-REG-ARUSHA", "region_id": "TZ-REG-ARUSHA"}
{"id": "TZ-WRD-ARUSHA-ARUMERU-AKHERI", "name": "Akheri", "level": "ward", "country_code": "TZ", "parent_id": "TZ-DIS-ARUSHA-ARUMERU", "district_id": "TZ-DIS-ARUSHA-ARUMERU", "region_id": "TZ-REG-ARUSHA"}
```

The formal definitions are in `schemas/`.

### Uniqueness

- `id` is unique across the whole dataset.
- `name` is unique only among records with the same parent.
- 14 districts share their region's name (`Arusha` region, `Arusha` district).
- 244 ward names occur in more than one district (`Majengo` in 20). 570 of the
  4,080 wards have such a name.
- 246 ward names are ambiguous to a lookup by name (574 wards). A lookup
  compares search keys, which ignore apostrophes, so two pairs of differently
  spelled wards become one name to it: `Kimanga` and `Kimang'a`, and `Ngapa`
  and `Ng'apa`. They are separate records with separate identifiers; nothing
  was merged or respelled.

Both figures are recomputed on every build and written to
`reports/data-quality-report.json` (`ward_name_repetition`). That report also
gives a third figure, 232, which counts the source file's own spellings: the
source writes 32 ward rows in mixed case, so some names appear there under two
spellings until display casing makes them one. Use 244 for the dataset and 246
for lookups; 232 describes only the source file.

### Source names

`name` is the source value after the rules in [transformations.md](transformations.md).
The verbatim source value of every record is kept in `data/registry/ids.csv`
(`source_region`, `source_district`, `source_ward`), so the original spelling is
never lost.

## Files and ordering

Each JSON file is an array with one record per line, sorted by `id` in plain
code-point order. That order is for stable diffs. SDKs define their own
user-facing sort order.

`locations.json` is `regions.json`, `districts.json` and `wards.json`
concatenated in that order.

## Search normalisation

Names are never replaced by a normalised form. Matching and sorting use a
separate *search key*, computed identically by every SDK: case-insensitive,
accent-insensitive and apostrophe-insensitive, so `Ng'apa`, `NG’APA` and `ngapa`
all match.

The exact rule, the ranking of search results and the rest of the SDK behaviour
are specified in [api-contract.md](api-contract.md). The reference
implementation is `search_key` in `scripts/tzgeo/naming.py`.

## Extending the model

New levels and fields can be added without breaking existing consumers:

- **A new level** (for example villages) gets a new `level` value, a new
  identifier prefix and its own file. Existing records do not change. Code that
  walks `parent_id` keeps working.
- **A new field** is added to the schema as optional first. Consumers must
  ignore fields they do not know.
- **A removed or renamed field**, or a change in a field's meaning, is a
  breaking change and requires a new major schema version.

Fields that would need a source the project does not have (coordinates,
official codes, population, postcodes) are deliberately absent.
