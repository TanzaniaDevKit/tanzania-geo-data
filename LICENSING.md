# Licensing

TanzaniaGeo is a free, community-driven project. This repository holds two
things with different origins, and they are licensed separately: the
**software** written for the project, and the **geographical data**.

| | Status |
|---|---|
| Software and its documentation | **MIT License.** Copyright (c) 2026 Fikiri SM. See [LICENSE](LICENSE) |
| Geographical dataset | **No license assigned.** Not covered by the MIT License. See [DATA-NOTICE.md](DATA-NOTICE.md) |

## Software

The scripts, schemas, tests, workflows and integration tooling were written for
this project, and so was the documentation that accompanies them. They are
released under the MIT License; the full text is in [LICENSE](LICENSE).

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
| Is the dataset covered by the MIT License? | **No** |
| Is this an official dataset? | **No** |
| Does NBS endorse, own, maintain or sponsor TanzaniaGeo? | **No** |

What follows from that:

- No data license has been assigned. The MIT License in `LICENSE` does not
  extend to the dataset, wherever a copy of it appears: here, inside an SDK
  package, or in the documentation site's data explorer.
- `data/metadata/dataset.json` records the data license as `unresolved`.
- The release workflow refuses to run while that is so (see
  [docs/releasing.md](docs/releasing.md)), and each SDK's release check refuses
  for the same reason.
- Every copy of the data carries [DATA-NOTICE.md](DATA-NOTICE.md), which gives
  the source attribution and says what has not been established.
- Nothing here may be described as official, authoritative or
  government-endorsed.

### What is needed to settle the data license

1. The publications that were consulted: titles, editions and dates.
2. The terms under which those publications allow reuse and redistribution of
   the information in them.
3. Any attribution wording those terms require.
4. The project's choice of data license, compatible with all of that.

Once settled, the answer is recorded in `data/metadata/sources.json` and
`data/metadata/release.json`, and the license text is added.

## Contributions

Contributions to the software are accepted under the MIT License, the license
of the software. Please contribute only material you have the right to share,
and say where any data comes from. See [CONTRIBUTING.md](CONTRIBUTING.md).
