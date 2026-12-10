---
applyTo: "scripts/**,tests/**"
description: "Automation and test code rules: PowerShell 5.1/7 compatible, ASCII-only, safe writes; Python builders; tests."
---

# Scripts and tests

## PowerShell (`scripts/powershell/`)

- Must run on **Windows PowerShell 5.1 and PowerShell 7+** (CI uses `pwsh` on Ubuntu). Use `Join-Path` and `[System.IO.Path]`, and nothing Windows-only.
- **ASCII-only source.** Windows PowerShell 5.1 misreads non-ASCII characters in files without a BOM.
- Use approved verbs, comment-based help (`.SYNOPSIS`, `.DESCRIPTION`, `.EXAMPLE`, `.NOTES` with *Last updated in project version X.Y.Z*), `Set-StrictMode -Version 3.0` and `$ErrorActionPreference = 'Stop'`.
- Scripts that write: `[CmdletBinding(SupportsShouldProcess)]`, and pass `-WhatIf:$WhatIfPreference` to module functions.
- Put shared logic in `ProjectTools.psm1`. Every write goes through `Assert-InsideRepo` (write-boundary rule).
- Read and write text as UTF-8 through `Read-TextFile` / `Write-TextFile`, preserving an existing BOM.
- Exit codes: 0 = success, 1 = validation errors. In GitHub Actions, emit `::error file=…,line=…::message` annotations.

## Python (`scripts/python/`)

- Python 3.10+ (3.14 is installed locally through `py -3`; CI uses 3.13). Use the standard library plus `scripts/python/requirements.txt` (runtime). `requirements-dev.txt` adds `pytest`.
- Install packages only into the workspace `.venv`, with `--no-cache-dir`: `py -3 -m venv .venv`, then `.venv\Scripts\python -m pip install --no-cache-dir -r scripts/python/requirements-dev.txt`.
- Set `PYTHONDONTWRITEBYTECODE=1` when running a system interpreter.
- Use `argparse` CLIs, a module docstring with usage and the *Last updated in project version* line, and type hints.
- Put shared catalog logic in `catalog_model.py`: typed columns, loading and validation, URL sanitizing, CSV and workbook helpers.
- **Inputs:** read the files in `docs/source/userInputs/` **read-only**.
  - Exception: the one-time `migrate_source_listing.py` (D-021). It reads the archived original and writes the owner's catalog master there.
  - Builders read the master and never modify it.
- **Outputs:** write only to `src/data/`, `src/sharePoint/`, `dist/`, `docs/catalog/` or a `local/` folder.
  - `docs/catalog/` takes new reference pages only; a published page is never rewritten.
- **Redact** e-mail addresses and URL query strings in anything printed or written for publication.
- **Deterministic output:** the same inputs give byte-identical outputs.
  - Use sorted keys, stable ordering, and fixed timestamps taken from `VERSION` or `CatalogVersion`.
  - Pass openpyxl workbooks through `catalog_model.normalize_xlsx`, which pins the document properties and zip entry times.

## Tests (`tests/`)

- `tests/python/`: `pytest` unit tests for the builders: counts, keys, role flags, sanitization, determinism, and committed outputs matching the master. Run `.venv\Scripts\python -m pytest -q tests/python`.
- `tests/js/`: Node built-in test runner, with no npm dependencies. Run `node --test tests/js/provision.test.mjs`.
  - Pass file paths or a glob, never a bare directory: newer Node versions treat a directory argument as a module.
- `tests/html/`: Playwright end-to-end and axe-core accessibility tests for the HTML form (Node is available locally).
- `tests/fixtures/`: version-prefixed shared fixtures, such as the URL contract vectors used by both the HTML and the app.
- `tests/powerApps/`, `tests/flows/`: manual test scripts written as Markdown checklists.
- The *Validate* workflow runs the Python and JavaScript suites on every push and pull request.
- Test data is synthetic. Never use real staff or patient data.
