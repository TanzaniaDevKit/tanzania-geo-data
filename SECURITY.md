# Security

## Scope

This repository contains data files and the Python scripts that build them. It
runs no service and handles no personal data.

Things worth reporting:

- A way for a crafted source file, correction or pull request to make the build
  run unintended code or write outside the repository.
- A weakness in the release workflow, or in how releases can be verified.
- Any credential or secret committed by mistake.

A wrong place name is a data issue, not a security issue. Use the *Data
correction* issue template.

## Reporting

Please do not open a public issue for a security problem. Use **Security →
Report a vulnerability** in this repository (GitHub private vulnerability
reporting). The report is visible only to the maintainers.

## Verifying a release

`data/metadata/dataset.json` lists the SHA-256 of every data file, and
`data/metadata/sources.json` the SHA-256 of the source file.
`python scripts/validate_data.py` checks them all.
