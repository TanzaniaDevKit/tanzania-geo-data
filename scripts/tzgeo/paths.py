"""Repository-relative locations of every input and output file."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Inputs (maintained by hand or supplied).
SOURCE_CSV = "data/source/tanzania_locations.csv"
CORRECTIONS = "data/corrections/corrections.json"
REGISTRY = "data/registry/ids.csv"
RELEASE = "data/metadata/release.json"
SOURCES = "data/metadata/sources.json"

# Outputs (generated; never edit by hand).
REGIONS_JSON = "data/generated/regions.json"
DISTRICTS_JSON = "data/generated/districts.json"
WARDS_JSON = "data/generated/wards.json"
LOCATIONS_JSON = "data/generated/locations.json"
REGIONS_CSV = "data/generated/csv/regions.csv"
DISTRICTS_CSV = "data/generated/csv/districts.csv"
WARDS_CSV = "data/generated/csv/wards.csv"
DATASET = "data/metadata/dataset.json"
SOURCE_AUDIT = "reports/source-audit.json"
QUALITY_JSON = "reports/data-quality-report.json"
QUALITY_MD = "reports/data-quality-report.md"

DATA_FILES = (
    REGIONS_JSON,
    DISTRICTS_JSON,
    WARDS_JSON,
    LOCATIONS_JSON,
    REGIONS_CSV,
    DISTRICTS_CSV,
    WARDS_CSV,
)
GENERATED_FILES = (*DATA_FILES, DATASET, SOURCE_AUDIT, QUALITY_JSON, QUALITY_MD)

SCHEMA_DIR = "schemas"
