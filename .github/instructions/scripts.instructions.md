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

- Python 3.10+ (3.14 is installed locally through `py -3`). Use the standard library plus `scripts/python/requirements.txt`, installed into a workspace `.venv` with `--no-cache-dir`.
- Use `argparse` CLIs, a module docstring with usage and the *Last updated in project version* line, and type hints.
- Read the original inputs from `docs/source/userInputs/` **read-only**. Write sanitized outputs only to `src/data/`, `dist/` or a `local/` folder.
- **Redact** e-mail addresses and URL query strings in anything printed or written for publication.
- **Deterministic output:** the same inputs give byte-identical outputs (sorted keys, stable ordering, fixed timestamps taken from `VERSION` or `CatalogVersion`).

## Tests (`tests/`)

- `tests/python/`: `pytest` unit tests for the builders (counts, keys, role flags, sanitization, determinism).
- `tests/html/`: Playwright end-to-end and axe-core accessibility tests for the HTML form (Node is available locally).
- `tests/fixtures/`: version-prefixed shared fixtures, such as the URL contract vectors used by both the HTML and the app.
- `tests/powerApps/`, `tests/flows/`: manual test scripts written as Markdown checklists.
- Test data is synthetic. Never use real staff or patient data.
