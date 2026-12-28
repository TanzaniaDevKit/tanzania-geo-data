# Licensing

TanzaniaGeo is a free, community-driven project. This file records the licensing
status of the two things in this repository, which are treated separately
because they have different origins: the **software** written for the project,
and the **geographical data**.

**No license has been assigned yet** to either. Until one is, this file is the
whole statement of terms.

## Data

The TanzaniaGeo geographical dataset was compiled by consulting geographical
information published in National Bureau of Statistics (NBS) books and
publications. The project structures this information into developer-friendly
formats to make Tanzanian geographical data easier to access and integrate into
software applications.

| Question | Status |
|---|---|
| Where does the data come from? | Compiled by consulting NBS books and publications |
| Which publications, editions and years? | Not recorded in this repository |
| Under what terms may that information be redistributed? | **Not yet verified** |
| Is this an official dataset? | **No** |
| Does NBS endorse, own, maintain or sponsor TanzaniaGeo? | **No** |

What follows from that:

- No data license has been assigned, and there is no `LICENSE` file for the data.
- `data/metadata/dataset.json` records the data license as `unresolved`.
- The release workflow refuses to run while that is so (see
  [docs/releasing.md](docs/releasing.md)).
- Nothing here may be described as official, authoritative or
  government-endorsed.

### What is needed to settle the data license

1. The terms under which the publications consulted allow reuse and
   redistribution of the information in them.
2. Any attribution wording those terms require.
3. The project's choice of data license, compatible with both.

Once settled, the answer is recorded in `data/metadata/sources.json` and
`data/metadata/release.json`, and the license text is added.

## Software

The scripts, schemas, tests and workflows were written for this project. MIT is
proposed for them. It has not been assigned yet; the choice is the project
creator's to make.

## Documentation

Same status as the software.

## Contributions

Please contribute only material you have the right to share, and say where any
data comes from. See [CONTRIBUTING.md](CONTRIBUTING.md).
