# Scripts

## PowerShell (`powershell/`), compatible with PowerShell 7+ and Windows PowerShell 5.1

| Script | Purpose |
|---|---|
| `ProjectTools.psm1` | Shared module: VERSION and SemVer, archive paths, prefixes, write-boundary checks, committable-file listing, Eastern timestamps |
| `Update-ProjectVersion.ps1` | Start a change set: bump `VERSION`, archive the old copies, open a timestamped CHANGELOG section |
| `Save-ArchiveCopy.ps1` | Copy files or folders, unmodified, into the local `archive/` mirror |
| `Rename-VersionedFile.ps1` | Archive a prefixed file, rename it to the current version and update references |
| `Get-ReleaseNotes.ps1` | Extract a version's CHANGELOG section (used by the release workflow) |
| `Test-RepoHygiene.ps1` | Validate versioning, CHANGELOG, root allowlist, names, links and sensitive data (used by CI) |
| `PSScriptAnalyzerSettings.psd1` | Analyzer settings shared by VS Code and CI (`Write-Host` is intentional in these console tools) |

Examples:

```powershell
pwsh scripts/powershell/Test-RepoHygiene.ps1
pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch -Title "Fix catalog typos" -WhatIf
pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path README.md
pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path docs/vX.Y.Z_Document.md -WhatIf
```

## Python (`python/`)

| Script | Purpose |
|---|---|
| `analyze_source_inputs.py` | Profile and reconcile the local-only source spreadsheet and form. Output is redacted. |
| `requirements.txt` | `openpyxl`, `python-docx` |
| *(Phase 2–4)* `build_catalog.py`, `build_sp_catalog_workbook.py`, `build_sp_submissions_workbook.py`, `build_html_form.py` | Builders for the deliverables |

Install packages only inside the workspace:

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install --no-cache-dir -r scripts/python/requirements.txt
```

Every script refuses to write outside the repository root.
