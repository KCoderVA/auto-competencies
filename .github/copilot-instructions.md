# Copilot instructions — auto-competencies

Follow **[AGENTS.md](../AGENTS.md)** for all rules and **[Project Conventions](../docs/project/v0.1.2_ProjectConventions.md)** for the details. The essentials:

1. **Write only inside this workspace.** Reading anything is fine. No global installs, no global Git config, no files outside the repository root.
2. **Bump `VERSION`** at the start of every change set: `pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch|Minor|Major -Title "..."`.
3. **Archive before you touch.** Before modifying, renaming, moving or deleting any file that already existed, run `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <file>`. Re-version prefixed files with `Rename-VersionedFile.ps1`.
4. **Name versioned files** `vX.Y.Z_Name.ext` (dated records: `yyyy.mm.dd_Name.ext`). Fixed-name files (root files, `.github/**`, `.vscode/**`, folder READMEs, referenced code) keep their names.
5. **Log public-facing changes** in `CHANGELOG.md` under the current version, with the `_Logged … (America/New_York)_` line. Keep `README.md` and `docs/index.html` current and concise.
6. **Keep the root clean.** Never commit `archive/`, any `local/` folder, `docs/source/` originals, raw canvas app artifacts, secrets, **PHI**, staff e-mail addresses or tracking URLs.
7. **Canvas apps.** If a Canvas Authoring session is active, run `sync_canvas` before editing `.pa.yaml`. Never hard-code people in formulas; use the Office365Users V2 operations.
8. **Finish** with `pwsh scripts/powershell/Test-RepoHygiene.ps1`. It must pass.

**Platform context:** Power Apps **GCC** (`apps.gov.powerapps.us`), SharePoint Online (VHAAUGHAS site), standard connectors only, **Section 508 / WCAG 2.1 AA** required. The master plan is [docs/v0.3.0_PlanOfAction.md](../docs/v0.3.0_PlanOfAction.md).
