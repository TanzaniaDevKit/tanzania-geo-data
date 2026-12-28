# Transformations

Everything that differs between the source file and the published dataset is
listed here. There are two kinds: rules applied to every name, and corrections
applied to individual rows.

The source file itself is never edited. Its SHA-256 is pinned in
`data/metadata/sources.json`, and the build stops if it changes.

## Name rules

These produce `name`. The verbatim source value of every record stays in
`data/registry/ids.csv`.

### T-APOSTROPHE

Typographic quotes `‘` (U+2018) and `’` (U+2019) become the ASCII apostrophe `'`.

Why: 6 ward names use `’` where 57 others in the same file use `'` for the same
sound (`NG’ANZO` beside `NG'APA`). This is a difference of typing, not of
spelling. Affected records are listed in the data-quality report.

### T-WHITESPACE

Leading and trailing whitespace is removed and internal runs become one space.
No record in the current source is affected. Spacing around punctuation is left
alone (`UTENGULE /USONGWE` stays `Utengule /Usongwe`).

### T-CASE

The source is upper-case except for 32 rows in two districts. Names are
published in display case so that applications do not each invent their own
conversion.

1. Each word starts with a capital; the rest is lower-case.
2. Letters after an apostrophe inside a word stay lower-case: `Ng'apa`, `Wanging'ombe`.
3. `CBD`, `II`, `III`, `IV` stay upper-case: `Mpanda CBD`, `Mcholi II`.
4. The connectives `ya`, `wa`, `la`, `cha`, `kwa`, `za`, `na`, `es` are lower-case
   between two other words: `Maji ya Chai`, `Mto wa Mbu`, `Dar es Salaam`.

Rule 4 affects 12 names, all listed in the data-quality report.

Casing cannot recover information the source does not hold. A name that is
properly an acronym is published as an ordinary word (`KIA` becomes `Kia`). No
exception has been added without evidence. To add one, extend `UPPERCASE_TOKENS`
in `scripts/tzgeo/naming.py` and cite the evidence in the pull request.

### What the rules never do

They do not change, add or remove a letter, digit or punctuation mark other than
the quote characters named in T-APOSTROPHE.

## Record corrections

A correction removes or merges a source row. Each is declared in
`data/corrections/corrections.json` with its source lines, the exact values
expected on those lines, a reason, and the evidence.

| Action | Effect |
|---|---|
| `collapse_duplicate` | Rows that are exactly identical are published as one record. |
| `quarantine` | The row is left out of the dataset and listed in the data-quality report. |

Quarantine is not deletion. The row stays in the source, the report lists it, and
lifting the quarantine is a one-entry change once the facts are known.

The build enforces:

- A duplicate row or an empty value with no correction stops the build.
- A correction whose lines no longer hold the stated values stops the build.
- A duplicate correction must list every occurrence.
- No line may be claimed by two corrections.

Current corrections:

| ID | Lines | Source row | Action |
|---|---|---|---|
| C-0001 | 2694, 2695 | `NJOMBE / NJOMBE / MJIMWEMA` | collapse_duplicate |
| C-0002 | 2236 | `MTWARA / DINDUMA SHULENI /` (empty ward) | quarantine |
| C-0003 | 2237 | `MTWARA / MAGOMBYA /` (empty ward) | quarantine |

All three are marked *pending maintainer review*.

## What is deliberately not done

- Similar-looking names are not merged (`Sanu Baray` and `Sanubaray` are both published).
- Spellings are not corrected.
- "CBD" districts are not renamed or merged with a neighbour.
- Missing districts, wards or levels are not filled in.
- No codes, coordinates or other attributes are added.

Each of these needs evidence from a reference source. See
[data-quality.md](data-quality.md) for the open list.

## Name overrides

A name override publishes a different `name` for one record: a corrected
spelling, or a casing the rules cannot produce. The record keeps its identifier.
Overrides are declared under `name_overrides` in the same file:

```json
{
  "id": "N-0001",
  "record_id": "TZ-WRD-KILIMANJARO-HAI-KIA",
  "name": "KIA",
  "reason": "The ward is named after the airport's abbreviation.",
  "evidence": "A public document others can check.",
  "review_status": "pending maintainer review"
}
```

This example is illustrative. **There are no name overrides in 0.1.0.**

An override for a record that does not exist stops the build. Each override is
listed in the data-quality report beside the source value it replaces.

## Proposing a correction

1. Find the record's `id`, and its line number in `data/source/tanzania_locations.csv`.
2. Add a name override (spelling or casing) or a correction (removal or
   duplicate) to `data/corrections/corrections.json`.
3. State the evidence: a public document that others can check. A correction
   without evidence is not accepted.
4. Run the build and commit the regenerated files with the change.

Not yet supported by a correction type: moving a ward to another district, and
giving a quarantined row a district. Both need a decision on the facts first.
Raise an issue.
