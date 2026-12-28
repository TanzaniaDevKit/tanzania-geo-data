"""Reference implementation of the SDK API contract (docs/api-contract.md).

It exists to generate the shared fixtures that every SDK is tested against. It
is written for clarity, not speed, and works directly on the canonical records.
"""

from __future__ import annotations

from .naming import search_key

LEVELS = ("region", "district", "ward")


class AmbiguousName(Exception):
    def __init__(self, matches: list[dict]) -> None:
        super().__init__(f"{len(matches)} records share this name")
        self.matches = matches


class InvalidArgument(Exception):
    pass


def edit_distance(a: str, b: str) -> int:
    """Levenshtein distance: insertions, deletions and substitutions cost 1."""
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (char_a != char_b))
            )
        previous = current
    return previous[-1]


def max_distance(query_key: str) -> int:
    if len(query_key) < 4:
        return 0
    return 1 if len(query_key) < 8 else 2


class Reference:
    def __init__(self, regions: list[dict], districts: list[dict], wards: list[dict],
                 dataset: dict) -> None:
        self.dataset = dataset
        self.key = {r["id"]: search_key(r["name"]) for r in (*regions, *districts, *wards)}
        self.by_level = {
            "region": self._name_order(regions),
            "district": self._name_order(districts),
            "ward": self._name_order(wards),
        }
        self.by_id = {r["id"]: r for records in self.by_level.values() for r in records}

    def _name_order(self, records: list[dict]) -> list[dict]:
        return sorted(records, key=lambda r: (self.key[r["id"]], r["id"]))

    # -- generic -------------------------------------------------------------
    def get_all_locations(self) -> list[dict]:
        return [r for level in LEVELS for r in self.by_level[level]]

    def get_location_by_id(self, id: str) -> dict | None:
        return self.by_id.get(id)

    def get_parent(self, id: str) -> dict | None:
        record = self.by_id.get(id)
        return self.by_id.get(record["parent_id"]) if record and record["parent_id"] else None

    def get_children(self, id: str) -> list[dict]:
        return [r for r in self.get_all_locations() if r["parent_id"] == id]

    def get_location_hierarchy(self, id: str) -> list[dict] | None:
        record = self.by_id.get(id)
        if record is None:
            return None
        path = [record]
        while path[0]["parent_id"]:
            path.insert(0, self.by_id[path[0]["parent_id"]])
        return path

    def _within(self, record: dict, ancestor_id: str) -> bool:
        parent_id = record["parent_id"]
        while parent_id:
            if parent_id == ancestor_id:
                return True
            parent_id = self.by_id[parent_id]["parent_id"]
        return False

    # -- per level -------------------------------------------------------------
    def _list(self, level: str) -> list[dict]:
        return list(self.by_level[level])

    def _by_id(self, level: str, id: str) -> dict | None:
        record = self.by_id.get(id)
        return record if record and record["level"] == level else None

    def _by_name(self, level: str, name: str, within: str | None = None) -> dict | None:
        key = search_key(name)
        if not key:
            return None
        matches = [r for r in self.by_level[level] if self.key[r["id"]] == key
                   and (within is None or self._within(r, within))]
        if len(matches) > 1:
            raise AmbiguousName(matches)
        return matches[0] if matches else None

    def _search(self, levels: tuple[str, ...], query: str, within: str | None = None,
                limit: int | None = None, fuzzy: bool = False) -> list[dict]:
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)
                                  or limit < 1):
            raise InvalidArgument("limit must be a positive integer")
        q = search_key(query)
        if not q:
            return []
        tolerance = max_distance(q) if fuzzy else 0
        hits = []
        for level_index, level in enumerate(levels):
            for record in self.by_level[level]:
                if within is not None and not self._within(record, within):
                    continue
                key = self.key[record["id"]]
                distance = 0
                if key == q:
                    rank = 0
                elif key.startswith(q):
                    rank = 1
                elif f" {q}" in key:
                    rank = 2
                elif q in key:
                    rank = 3
                elif tolerance and abs(len(key) - len(q)) <= tolerance \
                        and (distance := edit_distance(q, key)) <= tolerance:
                    rank = 4
                else:
                    continue
                hits.append((rank, distance, level_index, key, record["id"], record))
        hits.sort(key=lambda hit: hit[:5])
        return [hit[5] for hit in hits[:limit]]

    def get_regions(self): return self._list("region")
    def get_districts(self): return self._list("district")
    def get_wards(self): return self._list("ward")

    def get_region_by_id(self, id): return self._by_id("region", id)
    def get_district_by_id(self, id): return self._by_id("district", id)
    def get_ward_by_id(self, id): return self._by_id("ward", id)

    def get_region_by_name(self, name): return self._by_name("region", name)
    def get_district_by_name(self, name, within=None):
        return self._by_name("district", name, within)
    def get_ward_by_name(self, name, within=None): return self._by_name("ward", name, within)

    def get_districts_by_region(self, region_id):
        return [r for r in self.by_level["district"] if r["region_id"] == region_id]
    def get_wards_by_district(self, district_id):
        return [r for r in self.by_level["ward"] if r["district_id"] == district_id]
    def get_wards_by_region(self, region_id):
        return [r for r in self.by_level["ward"] if r["region_id"] == region_id]

    def search_regions(self, query, **options): return self._search(("region",), query, **options)
    def search_districts(self, query, **options):
        return self._search(("district",), query, **options)
    def search_wards(self, query, **options): return self._search(("ward",), query, **options)
    def search_locations(self, query, **options): return self._search(LEVELS, query, **options)

    def get_dataset_info(self) -> dict:
        return {
            "dataset_version": self.dataset["dataset_version"],
            "schema_version": self.dataset["schema_version"],
            "country_code": self.dataset["country_code"],
            "record_counts": {level + "s": len(self.by_level[level]) for level in LEVELS},
        }

    def search_key(self, value: str) -> str:
        return search_key(value)
