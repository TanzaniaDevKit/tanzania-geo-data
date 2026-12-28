"""The differential test's requests, built from the canonical dataset.

Nothing here is random: the same dataset always gives the same requests, so a
discrepancy can be reproduced. A request is ``(category, op, args)`` with the
operation and argument names of the API contract (docs/api-contract.md).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator

Request = tuple[str, str, dict]

SEARCHES = ("search_regions", "search_districts", "search_wards", "search_locations")
LEVEL_SEARCH = {"region": "search_regions", "district": "search_districts",
                "ward": "search_wards"}
LEVEL_BY_ID = {"region": "get_region_by_id", "district": "get_district_by_id",
               "ward": "get_ward_by_id"}
LEVEL_BY_NAME = {"region": "get_region_by_name", "district": "get_district_by_name",
                 "ward": "get_ward_by_name"}

# Identifiers that name nothing. Identifiers are matched exactly, so each of
# these must find no record, list nothing and restrict a search to nothing.
INVALID_IDS = (
    "", " ", "nothing", "0", "null", "undefined", "TZ", "TZ-", "TZ-REG", "TZ-REG-",
    "TZ-REG-NOWHERE", "TZ-DIS-ARUSHA", "TZ-WRD-ARUSHA-ARUMERU", "TZ-XXX-ARUSHA",
    "tz-reg-arusha", "Tz-Reg-Arusha", " TZ-REG-ARUSHA", "TZ-REG-ARUSHA ", "TZ-REG-ARUSHA\n",
    "TZ-REG-ARUSHA-", "TZ_REG_ARUSHA", "TZ-REG-ARUSHA/..", "KE-REG-ARUSHA", "Arusha",
    "TZ-REG-ARÜSHA", "TZ-REG-ARUSHA' OR '1'='1", "%", "*", "TZ-REG-" + "A" * 300,
)

# Queries and names whose search key is empty: they must find nothing.
EMPTY_QUERIES = ("", " ", "   ", "\t", "\n", " \t\n ", "'", "''", "’", "`", "-", "--", " - ",
                 ".", "/", "()", "\"\"", "?!", "日本", "😀", "\u0301")

# Inputs on which a platform's own case mapping, normalisation or string
# handling could give a different search key.
SEARCH_KEY_INPUTS = (
    "Morogoro", "  MOROGORO  ", "Ng'apa", "NG’APA", "ng`ombe", "Ng´apa", "Ngʼapa", "N‘g",
    "Dar es Salaam", "dar-es-salaam", "Dar  es\tSalaam", "DAR_ES_SALAAM", 'Dule "B"',
    "Ushiri/Ikuini", "Oljoro No.5", "Mbwemkuru (Machang'anja)", "São Tomé", "Sa\u0303o",
    "Straße", "İstanbul", "ISTANBUL", "ıstanbul", "Łódź", "Ærø", "Œuvre", "Þór", "Đà",
    "日本", "a\u212ab", "aфb", "Maſai", "ﬁne", "a😀b", "e\u0301", "é", "A1b2", "１２３",
    "  a  b  ", "a\u00a0b", "a\u200bb", "x\u0000y", "ÀÁÂÃÄÅ", "àáâãäå", "ÇçÑñ", "ŠšŽž",
    "Ωmega", "µm", "a--b", "a'b'c", "''a''", "O'Neil-Smith", "K.K.K.T.", "Mji Mpya", "MJI  MPYA",
)

LIMITS_VALID = (1, 2, 3, 5, 10, 50, 1000, 100000)
LIMITS_INVALID = (0, -1, -100, 1.5, 0.5, -2.5)
LIMIT_QUERIES = ("ma", "a", "moro", "dar", "kilimanjro", "mji mpya", "zzzz", "")


def _typos(name: str) -> Iterator[str]:
    """What a person might type instead of ``name``: one or two slips."""
    middle = len(name) // 2
    yield name[:middle] + name[middle + 1:]                                # a letter dropped
    yield name[:middle] + ("q" if name[middle:middle + 1] != "q" else "x") + name[middle + 1:]
    yield name[:middle] + "x" + name[middle:]                              # a letter added
    if len(name) >= 4:
        yield name[:middle - 1] + name[middle] + name[middle - 1] + name[middle + 1:]  # swapped
        yield ("x" if name[0].lower() != "x" else "q") + name[1:]          # wrong first letter
        yield name[:-1]                                                    # last letter missing
    if len(name) >= 8:
        yield name[:1] + name[2:-2] + "x" + name[-1:]                      # two slips
        yield name[:2] + "xx" + name[2:]                                   # two letters added
        yield name[:3] + name[6:]                                          # three dropped: too far


def _fragments(name: str) -> Iterator[str]:
    """Parts and respellings of ``name`` that exercise every rank of the search."""
    yield name
    yield name.upper()
    yield name.lower()
    yield f"  {name}  "
    yield name[:3]
    yield name[-4:]
    if len(name) >= 6:
        yield name[2:-1]
    words = name.split()
    if len(words) > 1:
        yield words[-1]
        yield words[-1][:3]
        yield "-".join(words)
        yield " ".join(reversed(words))
    if "'" in name:
        yield name.replace("'", "")
        yield name.replace("'", "’")


def build_requests(regions: list[dict], districts: list[dict], wards: list[dict],
                   search_key: Callable[[str], str]) -> list[Request]:
    requests: list[Request] = []

    def add(category: str, op: str, **args) -> None:
        requests.append((category, op, args))

    everything = [*regions, *districts, *wards]
    other_region = {r["id"]: regions[(i + 1) % len(regions)]["id"] for i, r in enumerate(regions)}
    other_district = {d["id"]: districts[(i + 1) % len(districts)]["id"]
                      for i, d in enumerate(districts)}

    # -- whole listings and metadata ------------------------------------------
    for op in ("get_regions", "get_districts", "get_wards", "get_all_locations",
               "get_dataset_info"):
        add("listings and metadata", op)

    # -- every record, by identifier and by name -------------------------------
    for record in everything:
        level, id, name = record["level"], record["id"], record["name"]
        category = f"every {level}"
        add(category, "get_location_by_id", id=id)
        for by_id_op in LEVEL_BY_ID.values():          # the right level, and the two wrong ones
            add(category, by_id_op, id=id)
        add(category, "search_key", value=name)
        add(category, LEVEL_BY_NAME[level], name=name)
        add(category, LEVEL_BY_NAME[level], name=f" {name.upper()} ")
        if level == "district":
            add(category, "get_district_by_name", name=name, within=record["region_id"])
            add(category, "get_district_by_name", name=name.lower(),
                within=other_region[record["region_id"]])
        if level == "ward":
            add(category, "get_ward_by_name", name=name, within=record["district_id"])
            add(category, "get_ward_by_name", name=name.lower(), within=record["region_id"])
        add(category, LEVEL_SEARCH[level], query=name)

    # -- every parent-child relationship ---------------------------------------
    for record in everything:
        id = record["id"]
        add("every parent-child relationship", "get_parent", id=id)
        add("every parent-child relationship", "get_children", id=id)
        add("every parent-child relationship", "get_location_hierarchy", id=id)
        # Each listing is asked of every record, so a parent of the wrong level
        # (wards of a region id passed as a district, and so on) is covered too.
        add("every parent-child relationship", "get_districts_by_region", region_id=id)
        add("every parent-child relationship", "get_wards_by_district", district_id=id)
        add("every parent-child relationship", "get_wards_by_region", region_id=id)

    # -- duplicate names ---------------------------------------------------------
    groups: dict[str, list[dict]] = defaultdict(list)
    for ward in wards:
        groups[search_key(ward["name"])].append(ward)
    for group in groups.values():
        if len(group) < 2:
            continue
        spellings = sorted({ward["name"] for ward in group})
        for spelling in spellings:
            add("duplicate names", "get_ward_by_name", name=spelling)
            add("duplicate names", "search_wards", query=spelling)
            add("duplicate names", "search_locations", query=spelling, limit=3)
            add("duplicate names", "search_locations", query=spelling, fuzzy=True)
        for ward in group:
            add("duplicate names", "get_ward_by_name", name=spellings[0],
                within=ward["district_id"])
            add("duplicate names", "get_ward_by_name", name=spellings[-1],
                within=ward["region_id"])
            add("duplicate names", "search_wards", query=ward["name"], within=ward["region_id"])
    region_names = {search_key(r["name"]) for r in regions}
    for district in districts:                      # districts named like a region
        if search_key(district["name"]) in region_names:
            for op in (*LEVEL_BY_NAME.values(), *SEARCHES):
                key = "query" if op.startswith("search") else "name"
                add("duplicate names", op, **{key: district["name"]})
            add("duplicate names", "get_ward_by_name", name=district["name"],
                within=district["id"])

    # -- invalid identifiers -----------------------------------------------------
    for id in INVALID_IDS:
        for op in ("get_location_by_id", *LEVEL_BY_ID.values(), "get_parent", "get_children",
                   "get_location_hierarchy"):
            add("invalid identifiers", op, id=id)
        add("invalid identifiers", "get_districts_by_region", region_id=id)
        add("invalid identifiers", "get_wards_by_region", region_id=id)
        add("invalid identifiers", "get_wards_by_district", district_id=id)
        for op in SEARCHES:
            add("invalid identifiers", op, query="ma", within=id)
            add("invalid identifiers", op, query="arusha", within=id, fuzzy=True, limit=5)
        add("invalid identifiers", "get_district_by_name", name="Arusha", within=id)
        add("invalid identifiers", "get_ward_by_name", name="Majengo", within=id)

    # -- empty queries -----------------------------------------------------------
    for query in EMPTY_QUERIES:
        for op in SEARCHES:
            add("empty queries", op, query=query)
            add("empty queries", op, query=query, fuzzy=True)
            add("empty queries", op, query=query, limit=1)
            add("empty queries", op, query=query, within="TZ-REG-ARUSHA", fuzzy=True, limit=3)
        for op in LEVEL_BY_NAME.values():
            add("empty queries", op, name=query)
        add("empty queries", "get_ward_by_name", name=query, within="TZ-REG-ARUSHA")
        add("empty queries", "search_key", value=query)

    # -- search limits -----------------------------------------------------------
    for query in LIMIT_QUERIES:
        for op in SEARCHES:
            for limit in (*LIMITS_VALID, *LIMITS_INVALID):
                add("search limits", op, query=query, limit=limit)
                add("search limits", op, query=query, limit=limit, fuzzy=True)
            add("search limits", op, query=query, limit=4, within="TZ-REG-MOROGORO")
            add("search limits", op, query=query, limit=0, within="nothing")

    # -- search ranking, fuzzy search and parent restrictions --------------------
    # Every third record for ranking, every third (the next one along) for
    # typing mistakes, every fifth for restrictions: together they touch most
    # of the dataset without asking the same question of each record.
    for index, record in enumerate(everything):
        level, name = record["level"], record["name"]
        own_region = record.get("region_id") or record["id"]
        if index % 3 == 0:
            for query in dict.fromkeys(_fragments(name)):
                add("search ranking", "search_locations", query=query)
                add("search ranking", LEVEL_SEARCH[level], query=query)
            add("search ranking", "search_locations", query=name[:2], limit=25)
            add("search ranking", "search_locations", query=name[:1], limit=40)
        if index % 3 == 1:
            for query in dict.fromkeys(_typos(name)):
                add("fuzzy search", "search_locations", query=query, fuzzy=True)
                add("fuzzy search", LEVEL_SEARCH[level], query=query, fuzzy=True)
                add("fuzzy search", "search_locations", query=query, fuzzy=True, limit=5)
                add("fuzzy search", "search_locations", query=query)        # the same, strict
        if index % 5 == 2:
            prefix = name[:3]
            for within in dict.fromkeys((
                own_region, other_region[own_region], record.get("district_id"),
                other_district.get(record.get("district_id")), record["id"], "nothing",
            )):
                if within is None:
                    continue
                add("parent restrictions", "search_locations", query=prefix, within=within)
                add("parent restrictions", LEVEL_SEARCH[level], query=name, within=within,
                    fuzzy=True)
                add("parent restrictions", "search_wards", query=prefix, within=within, limit=7)
                if level != "region":
                    add("parent restrictions", LEVEL_BY_NAME[level], name=name, within=within)
    for district in districts:                 # everything inside each district and region
        add("parent restrictions", "search_wards", query="a", within=district["id"])
        add("parent restrictions", "search_locations", query="m", within=district["id"])
    for region in regions:
        for op in SEARCHES:
            add("parent restrictions", op, query="a", within=region["id"])
            add("parent restrictions", op, query="ki", within=region["id"], fuzzy=True)

    # -- search keys ---------------------------------------------------------------
    for value in SEARCH_KEY_INPUTS:
        add("search keys", "search_key", value=value)
        add("search keys", "search_locations", query=value, fuzzy=True)
        for op in LEVEL_BY_NAME.values():
            add("search keys", op, name=value)

    return requests
