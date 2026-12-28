"""The per-release data-quality report (JSON and a Markdown rendering of it)."""

from __future__ import annotations

from collections import Counter, defaultdict

from .naming import search_key

RULE_HANDLING = {
    "SURROUNDING_WHITESPACE": "Normalised in `name` by rule T-WHITESPACE; source value kept.",
    "TYPOGRAPHIC_APOSTROPHE": "Normalised in `name` by rule T-APOSTROPHE; source value kept.",
    "MIXED_CASE": "Made consistent by display-casing rule T-CASE; source value kept.",
}
UNCHANGED = {
    "warning": "Kept unchanged. Open: needs verification against a reference source.",
    "info": "Kept unchanged. Informational.",
    "error": "UNRESOLVED.",
}
ACTION_HANDLING = {
    "quarantine": "Quarantined (left out of the dataset) by correction {id}.",
    "collapse_duplicate": "Collapsed into one record by correction {id}.",
}


def _handling(anomaly: dict, correction_by_line: dict) -> str:
    if anomaly["code"] in RULE_HANDLING:
        return RULE_HANDLING[anomaly["code"]]
    if anomaly["severity"] == "error":
        found = {correction_by_line[line] for line in anomaly["lines"]
                 if line in correction_by_line}
        if len(found) == 1:
            correction = found.pop()
            return ACTION_HANDLING[correction.action].format(id=correction.id)
    return UNCHANGED[anomaly["severity"]]


def ward_name_repetition(audit: dict, wards: list[dict]) -> dict:
    """Three counts of ward names used more than once. They differ, and each is right.

    The source count compares names exactly as the source spells them, so
    `MAJENGO` and `Majengo` are two names. The published count is taken after
    display casing has made such spellings one name. The lookup count is what a
    by-name lookup sees: it compares search keys, which also ignore apostrophes.
    """
    def repeated(key) -> dict[str, list[dict]]:
        groups: dict[str, list[dict]] = defaultdict(list)
        for ward in wards:
            groups[key(ward["name"])].append(ward)
        return {name: group for name, group in groups.items()
                if len({ward["district_id"] for ward in group}) > 1}

    def count(groups: dict[str, list[dict]]) -> dict:
        return {"names": len(groups), "wards": sum(len(g) for g in groups.values()),
                "most_frequent": max((len(g) for g in groups.values()), default=0)}

    by_name, by_key = repeated(lambda name: name), repeated(search_key)
    source = next((a for a in audit["anomalies"]
                   if a["code"] == "WARD_NAME_REPEATED_ACROSS_DISTRICTS"), None)
    return {
        "source_spellings": {
            "names": source["distinct_names"] if source else 0,
            "occurrences": source["district_occurrences"] if source else 0,
        },
        "published_names": count(by_name),
        "lookup_names": {
            **count(by_key),
            "spellings_sharing_a_search_key": sorted(
                sorted({ward["name"] for ward in group}) for group in by_key.values()
                if len({ward["name"] for ward in group}) > 1),
        },
    }


def quality_report(*, release, audit, assembly, corrections, transformations) -> dict:
    correction_by_line = {line: c for c in corrections for line in c.source_lines}
    anomalies = [{**a, "handling": _handling(a, correction_by_line)}
                 for a in audit["anomalies"]]

    by_severity = Counter(a["severity"] for a in anomalies)
    unresolved = [a for a in anomalies if a["handling"] == UNCHANGED["error"]]
    open_items = [a for a in anomalies if a["handling"] == UNCHANGED["warning"]]

    handling_by_code: dict[str, set[str]] = defaultdict(set)
    for anomaly in anomalies:
        handling_by_code[anomaly["code"]].add(anomaly["handling"])
    anomaly_summary = {
        code: {**entry, "handling": sorted(handling_by_code[code])}
        for code, entry in audit["anomaly_summary"].items()
    }

    statistics = audit["statistics"]
    counts = {"regions": len(assembly.regions), "districts": len(assembly.districts),
              "wards": len(assembly.wards)}
    return {
        "report": "data-quality",
        "dataset_version": release["dataset_version"],
        "schema_version": release["schema_version"],
        "release_status": release["release_status"],
        "source": {"path": audit["source"]["path"], "sha256": audit["source"]["sha256"]},
        "summary": {
            "source_data_rows": statistics["data_rows"],
            "quarantined_rows": len(assembly.quarantined),
            "duplicate_rows_collapsed": len(assembly.collapsed),
            "record_corrections": len(corrections),
            "anomalies_by_severity": {s: by_severity[s] for s in ("error", "warning", "info")},
            "unresolved_errors": len(unresolved),
            "open_for_verification": len(open_items),
        },
        "reconciliation": {
            "source_data_rows": statistics["data_rows"],
            "minus_quarantined_rows": len(assembly.quarantined),
            "minus_duplicate_rows_collapsed": len(assembly.collapsed),
            "equals_ward_records": counts["wards"],
            "source_district_values": statistics["district_values"],
            "minus_district_values_only_in_quarantined_rows":
                statistics["district_values"] - counts["districts"],
            "equals_district_records": counts["districts"],
            "source_regions": statistics["regions"],
            "equals_region_records": counts["regions"],
        },
        "record_counts": counts,
        "ward_name_repetition": ward_name_repetition(audit, assembly.wards),
        "transformation_rules": transformations,
        "record_corrections": [c.as_dict() for c in corrections],
        "name_overrides": assembly.name_overrides,
        "quarantined_records": assembly.quarantined,
        "collapsed_duplicates": assembly.collapsed,
        "anomaly_summary": anomaly_summary,
        "anomalies": anomalies,
    }


def _lines(lines: list[int]) -> str:
    return ", ".join(str(line) for line in lines) or "-"


def _record(record: dict) -> str:
    return " / ".join(f"`{value}`" if value else "*(empty)*" for value in record.values())


def _anomaly_rows(code: str, items: list[dict]) -> list[str]:
    if code == "WARD_NAME_REPEATED_ACROSS_DISTRICTS":
        item = items[0]
        top = list(item["names"].items())[:15]
        return [
            f"{item['distinct_names']} ward names, compared exactly as the source spells "
            f"them, occur in more than one district ({item['district_occurrences']} "
            "occurrences). Most frequent: "
            + ", ".join(f"`{name}` ({count})" for name, count in top)
            + ". The full list is in the JSON report. The published dataset has more: "
            "see \"Ward names used more than once\" above.",
        ]
    if code == "MIXED_CASE":
        groups: dict[tuple[str, str], list[int]] = defaultdict(list)
        for item in items:
            groups[(item["record"]["region"], item["record"]["district"])].append(
                item["lines"][0])
        return ["| Region / district | Rows | Lines |", "|---|---|---|"] + [
            f"| `{region}` / `{district}` | {len(lines)} | {lines[0]}-{lines[-1]} |"
            for (region, district), lines in groups.items()
        ]
    if code == "DISTRICT_NAME_EQUALS_REGION_NAME":
        return [", ".join(f"`{item['district']}`" for item in items)]
    if code == "NON_STANDARD_DISTRICT_LABEL":
        return ["| Region | District | Ward rows | Plain-named district also present |",
                "|---|---|---|---|"] + [
            f"| `{i['region']}` | `{i['district']}` | {i['ward_rows']} | "
            f"{'yes' if i['plain_counterpart_exists'] else 'no'} |" for i in items
        ]
    if code.startswith("SIBLING_NAMES"):
        return ["| Lines | Region / district | Ward A | Ward B |", "|---|---|---|---|"] + [
            f"| {_lines(i['lines'])} | `{i['region']}` / `{i['district']}` | "
            f"`{i['wards'][0]}` | `{i['wards'][1]}` |" for i in items
        ]
    if code == "ROW_OUT_OF_ORDER":
        return ["| Line | Row | Previous row |", "|---|---|---|"] + [
            f"| {_lines(i['lines'])} | `{' / '.join(i['current'])}` | "
            f"`{' / '.join(i['previous'])}` |" for i in items
        ]
    return ["| Lines | Region / district / ward |", "|---|---|"] + [
        f"| {_lines(i['lines'])} | {_record(i['record'])} |" for i in items
    ]


def _repetition_section(repetition: dict) -> list[str]:
    source, published, lookup = (repetition["source_spellings"],
                                 repetition["published_names"], repetition["lookup_names"])
    pairs = ", ".join(" and ".join(f"`{name}`" for name in group)
                      for group in lookup["spellings_sharing_a_search_key"])
    return [
        "## Ward names used more than once",
        "",
        "A ward name is unique only within its district. Three counts describe how "
        "often names repeat. They differ because they compare names differently.",
        "",
        "| Counted on | Names in more than one district | Wards with such a name |",
        "|---|---|---|",
        f"| The source, exactly as spelled | {source['names']} | {source['occurrences']} |",
        f"| The published dataset, by `name` | {published['names']} | {published['wards']} |",
        f"| The published dataset, as a by-name lookup compares | {lookup['names']} | "
        f"{lookup['wards']} |",
        "",
        "- The source writes some rows in mixed case, so one name can appear there under "
        "two spellings. Display casing (rule T-CASE) makes them one name.",
        "- A by-name lookup ignores case, accents and apostrophes, so it cannot tell these "
        f"apart: {pairs or 'none'}. No spelling was changed and no records were merged; "
        "they remain separate records with separate identifiers.",
        f"- The most repeated name is used by {published['most_frequent']} wards.",
        "",
    ]


def render_markdown(report: dict) -> str:
    summary, recon = report["summary"], report["reconciliation"]
    out = [
        f"# Data-quality report - dataset {report['dataset_version']}",
        "",
        "Generated by `scripts/build_dataset.py`. Do not edit by hand; the "
        "machine-readable version is `reports/data-quality-report.json`.",
        "",
        f"- Release status: **{report['release_status']}**",
        f"- Source: `{report['source']['path']}` (SHA-256 `{report['source']['sha256']}`)",
        f"- Schema version: {report['schema_version']}",
        "",
        "## Summary",
        "",
        "| Measure | Value |",
        "|---|---|",
        f"| Regions | {report['record_counts']['regions']} |",
        f"| Districts | {report['record_counts']['districts']} |",
        f"| Wards | {report['record_counts']['wards']} |",
        f"| Record-level corrections applied | {summary['record_corrections']} |",
        f"| Unresolved errors | {summary['unresolved_errors']} |",
        f"| Items open for verification | {summary['open_for_verification']} |",
        "",
        "## Reconciliation with the source",
        "",
        "| Step | Wards | Districts | Regions |",
        "|---|---|---|---|",
        f"| Source | {recon['source_data_rows']} rows | "
        f"{recon['source_district_values']} values | {recon['source_regions']} |",
        f"| Quarantined | -{recon['minus_quarantined_rows']} | "
        f"-{recon['minus_district_values_only_in_quarantined_rows']} | 0 |",
        f"| Duplicate rows collapsed | -{recon['minus_duplicate_rows_collapsed']} | 0 | 0 |",
        f"| **Dataset** | **{recon['equals_ward_records']}** | "
        f"**{recon['equals_district_records']}** | **{recon['equals_region_records']}** |",
        "",
        *_repetition_section(report["ward_name_repetition"]),
        "## Record-level corrections",
        "",
        "| ID | Action | Lines | Record | Reason | Review |",
        "|---|---|---|---|---|---|",
    ]
    for c in report["record_corrections"]:
        out.append(f"| {c['id']} | {c['action']} | {_lines(c['source_lines'])} | "
                   f"{_record(c['match'])} | {c['reason']} | {c['review_status']} |")
    if report["name_overrides"]:
        out += ["", "## Name overrides", "",
                "| ID | Record | Source value | Published name | Reason | Review |",
                "|---|---|---|---|---|---|"]
        out += [f"| {o['id']} | `{o['record_id']}` | `{o['source_name']}` | {o['name']} | "
                f"{o['reason']} | {o['review_status']} |" for o in report["name_overrides"]]
    out += ["", "## Transformation rules", "", "| Rule | What it does | Records affected |",
            "|---|---|---|"]
    for rule in report["transformation_rules"]:
        out.append(f"| {rule['id']} | {rule['description']} | {rule['affected_count']} |")
    for rule in report["transformation_rules"]:
        listed = rule.get("affected") or rule.get("names_with_lowercase_connectives")
        if not listed:
            continue
        title = (f"{rule['id']}: affected records" if rule.get("affected")
                 else f"{rule['id']}: names with a lower-case connective")
        out += ["", f"### {title}", "", "| ID | Source value | Published name |", "|---|---|---|"]
        out += [f"| `{i['id']}` | `{i['source_name']}` | {i['name']} |" for i in listed]

    out += ["", "## Anomalies", "",
            "| Code | Severity | Count | Handling |", "|---|---|---|---|"]
    for code, entry in report["anomaly_summary"].items():
        out.append(f"| `{code}` | {entry['severity']} | {entry['count']} | "
                   f"{' '.join(entry['handling'])} |")
    by_code: dict[str, list[dict]] = defaultdict(list)
    for anomaly in report["anomalies"]:
        by_code[anomaly["code"]].append(anomaly)
    for code, entry in report["anomaly_summary"].items():
        out += ["", f"### `{code}` ({entry['severity']}, {entry['count']})", "",
                entry["description"], "", *_anomaly_rows(code, by_code[code])]
    return "\n".join(out) + "\n"
