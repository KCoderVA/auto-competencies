# Scripts

## PowerShell (`powershell/`), compatible with PowerShell 7+ and Windows PowerShell 5.1

| Script | Purpose |
|---|---|
| `ProjectTools.psm1` | Shared module: VERSION and SemVer, archive paths and index, prefixes, write-boundary checks, committable-file listing, Eastern timestamps |
| `Update-ProjectVersion.ps1` | Start a change set: bump `VERSION`, archive the old copies, open a timestamped CHANGELOG section |
| `Save-ArchiveCopy.ps1` | Copy files or folders, unmodified, into the local `archive/` mirror (indexed; once per change set) |
| `Rename-VersionedFile.ps1` | Archive a prefixed file, rename it to the current version and update references |
| `Get-ReleaseNotes.ps1` | Extract a version's CHANGELOG section (used by the release workflow) |
| `Test-RepoHygiene.ps1` | Validate versioning, CHANGELOG, root allowlist, names, links and sensitive data (used by CI) |
| `PSScriptAnalyzerSettings.psd1` | Analyzer settings shared by VS Code and CI (`Write-Host` is intentional in these console tools) |

## Python (`python/`)

| Script | Purpose |
|---|---|
| `catalog_model.py` | Shared catalog model: master workbook loader and validator, typed SharePoint columns (D-019), roles, verification codes, link sanitizer, canonical JSON and hash |
| `build_catalog.py` | Master workbook → canonical catalog JSON/CSV, change log, build report and the immutable catalog reference page in `docs/catalog/` |
| `build_sp_catalog_workbook.py` | Canonical catalog → SharePoint import workbook, list schema and browser-console provisioning script (`templates/provision-sharepoint-list.js`) |
| `sp_schema.py` | Generic SharePoint list column model: `SchemaXml` for every column type, naming checks (D-019), row-size estimate |
| `submissions_model.py` | Column dictionary of the submissions list (groups A–O, choices, views, migration map) |
| `build_sp_submissions_workbook.py` | Submissions list workbook, schema and provisioning script (structure only, no items) |
| `url_contract.py` | Reference implementation of the URL parameter contract (`pv=1`, `rle-v1`) and generator of the shared test vectors |
| `migrate_source_listing.py` | One-time v0.2.0 migration of the archived original listing into the improved master, with a row-by-row change log |
| `analyze_source_inputs.py` | Profile and reconcile the local-only source inputs (redacted output) |
| `requirements.txt` / `requirements-dev.txt` | `openpyxl`, `python-docx` / plus `pytest` |

Examples:

```powershell
pwsh scripts/powershell/Test-RepoHygiene.ps1
py -3 scripts/python/build_catalog.py --check
py -3 scripts/python/build_sp_catalog_workbook.py
py -3 scripts/python/build_sp_submissions_workbook.py
py -3 scripts/python/url_contract.py --check
```

Install packages only inside the workspace:

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install --no-cache-dir -r scripts/python/requirements-dev.txt
```

Every script refuses to write outside the repository root, and the builders produce byte-identical output for the same input.
