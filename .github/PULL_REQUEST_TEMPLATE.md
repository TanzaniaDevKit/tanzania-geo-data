## What this changes

<!-- One or two sentences. -->

## Type

- [ ] Data correction
- [ ] Tooling, schema or tests
- [ ] Documentation

## For data changes

- Records affected (`id`):
- Evidence (a source others can check):

## Checklist

- [ ] I did not edit `data/source/`, `data/generated/` or `reports/` by hand
- [ ] `python scripts/build_dataset.py` was run and the regenerated files are committed
- [ ] `python scripts/validate_data.py` and `python -m pytest` pass
- [ ] No existing `id` changed in `data/registry/ids.csv`
- [ ] `CHANGELOG.md` updated
