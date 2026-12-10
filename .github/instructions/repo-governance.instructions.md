---
applyTo: "**"
description: "Repository governance rules for every file: versioning, archive-before-modify, naming, write boundary, privacy."
---

# Repository governance (applies to all files)

- **Write boundary:** create, modify or delete files only inside this workspace. Reading elsewhere is fine. No global installs or global Git config.
- **Start of change set:** run `pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch|Minor|Major -Title "..."` once, before editing.
- **Before modifying, renaming, moving or deleting a pre-existing file:** run `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <file>`. Never edit anything under `archive/`.
- **Version-prefixed files** (`docs/**/*.md` except README, `dist/**`, `src/data/**`, `src/sharePoint/**`, `tests/fixtures/**`, `.msapp`): if the prefix is older than `VERSION`, run `pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <file>` before editing.
- **New files:**
  - documents and deliverables get the prefix `v<VERSION>_` (point-in-time records get `yyyy.mm.dd_`)
  - fixed-name files keep their names and carry a *Last updated in project version X.Y.Z (date)* note where comments are possible
- **Root folder:** only `README.md`, `CHANGELOG.md`, `LICENSE`, `VERSION`, `AGENTS.md`, `.gitignore`, `.gitattributes`, `.editorconfig`. Put everything else in a subfolder.
- **Privacy:** never write PHI, staff e-mail addresses or other personal data, internal URLs with personal or tracking parameters, or secrets into committed files. Use placeholders like `trainer@example.org`.
- **Local-only paths** (never link to them from committed docs): `archive/`, `**/local/`, `docs/source/userInputs/`, `docs/source/exampleTemplates/`, `src/powerApps/.msapp|.unpacked|.zip/`.
- **Finish:**
  - add CHANGELOG entries under the current version (with the `_Logged … (America/New_York)_` line)
  - update `README.md` and `docs/index.html` if the version, status or links changed
  - run `pwsh scripts/powershell/Test-RepoHygiene.ps1` until it passes
