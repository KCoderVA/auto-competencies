# AGENTS.md — Operating rules for AI coding agents (and humans)

> These rules apply to **every** AI agent working in this repository: GitHub Copilot (chat, agent mode or coding agent), Claude, Codex, Gemini or any other LLM. Human contributors follow them too. Read this file completely before changing anything.
>
> Detailed source of truth: [Project Conventions](docs/project/v0.1.2_ProjectConventions.md) · Master plan: [Plan of Action](docs/v0.3.0_PlanOfAction.md) · Decisions: [Decision Log](docs/project/v0.3.0_DecisionLog.md)

*Last updated in project version 0.3.0 (2026-12-10).*

## 1. Project in one paragraph

**509 HAS Auto-Competencies** digitizes the Health Administration Service *Position Specific Competency Assessment Checklist* (Charlie Norwood VA Medical Center, Augusta, GA). An employee completes a **standalone HTML self-attestation form**: role-scoped skills marked *Competent (C)* or *Needs Additional Training (NAT)*, plus comments. **REVIEW SUBMISSION** opens the existing **Power Apps canvas app (GCC)** with the answers as URL parameters. The app pre-fills demographics through **Office365Users**, looks up the **SharePoint Competency Catalog**, and on **SUBMIT FORM** uses `Patch()` to write to the **SharePoint Competency Submissions** list. **Power Automate** flows then route the record to the trainer and supervisor for e-signature and track 10 years of annual recertification.

## 2. Non-negotiable rules

1. **Write only inside this workspace.**
   - Read anything you need (local files, settings, the web), but never create, modify or delete files outside the repository root.
   - No global installs and no `git config --global`. Python packages go into a workspace `.venv` installed with `--no-cache-dir`; set `PYTHONDONTWRITEBYTECODE=1` for system interpreters.
   - If a task seems to need an outside write, stop and ask.
2. **Version every change set.**
   - Bump [`VERSION`](VERSION) (SemVer) at the **start** of each change set, using `scripts/powershell/Update-ProjectVersion.ps1`.
   - PATCH = docs and fixes; MINOR = new deliverables or features; MAJOR (after 1.0) = breaking changes to the contract or schema.
3. **Archive before you touch.**
   - Before modifying, renaming, moving or deleting any file that existed before your task began, copy it **unmodified** into `archive/`, mirroring its path (`scripts/powershell/Save-ArchiveCopy.ps1`).
   - `archive/` is local-only and append-only. Never edit or clean it.
4. **Use version and date prefixes.**
   - Version-prefixed files (`docs/**` documents, `dist/**`, `src/data/**`, `src/sharePoint/**`, `.msapp` packages, test fixtures) are named `vX.Y.Z_Name.ext`. Point-in-time records are named `yyyy.mm.dd_Name.ext`.
   - When you modify a version-prefixed file in a newer version, re-version it with `scripts/powershell/Rename-VersionedFile.ps1`, which archives the old copy, renames the file and updates references.
   - Fixed-name files are exempt: root files, `.github/**`, `.vscode/**`, `.claude/**`, `docs/index.html`, folder READMEs, and code referenced by name.
5. **Log every public-facing change** in [`CHANGELOG.md`](CHANGELOG.md) (Keep a Changelog). Each version section carries a `_Logged YYYY-MM-DD HH:MM ±HH:MM_` line in America/New_York time. Name files in `code` format; do not use relative links in the changelog.
6. **Keep [`README.md`](README.md) and [`docs/index.html`](docs/index.html) current** (version, status, links) and concise.
7. **Keep the root clean.**
   - Allowed root files: `README.md`, `CHANGELOG.md`, `LICENSE`, `VERSION`, `AGENTS.md`, `.gitignore`, `.gitattributes`, `.editorconfig`.
   - Everything else goes into a subfolder. Community files live in `.github/`.
8. **Never commit private content**:
   - `archive/`, any `local/` folder, `docs/source/userInputs/` and `docs/source/exampleTemplates/`
   - the raw canvas app artifacts (`src/powerApps/.msapp|.unpacked|.zip`)
   - secrets
   - **PHI**, staff e-mail addresses or other personal data, and URLs containing personal or tracking parameters

   Sanitize first, and check with `git status --ignored`.
9. **Canvas apps:** if a Canvas Authoring coauthoring session is active, run `sync_canvas` before editing any `.pa.yaml`. Archive the sources before edits. Never hard-code staff e-mail addresses in formulas.
10. **Validate before you finish.** Run `pwsh scripts/powershell/Test-RepoHygiene.ps1` and fix every error, then run the relevant tests.

## 3. Change-set workflow

```text
1. Read the plan or the relevant docs; confirm the scope (ask the owner when a decision is needed).
2. pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch -Title "<change-set title>"
3. pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <pre-existing files you will modify, move or delete>
4. pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <version-prefixed files you will modify>
5. Make the changes (only inside the workspace; root stays clean).
6. Add timestamped CHANGELOG entries; update README.md / docs/index.html / the plan / the decision log if affected.
7. pwsh scripts/powershell/Test-RepoHygiene.ps1   (must pass)
8. Commit: Conventional Commit message (.github/commit-template.txt) + Co-authored-by trailer; tag vX.Y.Z.
```

## 4. Repository map

| Path | Contents |
|---|---|
| `docs/` | `index.html` (public page), the plan, and the `project/` (conventions, decisions), `data/` (analysis) and `catalog/` (immutable catalog reference pages) folders. `source/` holds the local-only originals and the catalog master workbook. |
| `src/data/` | Canonical **sanitized** catalog data (`catalog/vX.Y.Z_CompetencyCatalog.json` and `.csv`, change log, build report), generated from the local-only master |
| `src/html/` | Source for the standalone HTML self-attestation form |
| `src/sharePoint/` | List schemas (exact internal names, `SchemaXml`, views) and, if *Create list from Excel* was used, column maps |
| `src/powerApps/` | Canvas app. Raw artifacts are local-only; sanitized `.pa.yaml` sources may be committed later (D-006). |
| `src/powerAutomate/` | Flow designs, message templates, sanitized exports |
| `scripts/powershell/` | Versioning, archiving, re-versioning, release notes, repository hygiene |
| `scripts/python/` | Source analysis, the one-time catalog migration, and the catalog and SharePoint workbook builders (the HTML builder comes later) |
| `tests/` | Python tests (`tests/python/`, pytest), JavaScript tests (`tests/js/`, Node test runner); later HTML end-to-end and accessibility tests, contract fixtures and manual test scripts |
| `dist/` | Built deliverables (`vX.Y.Z_*.xlsx`, `vX.Y.Z_*.js`, later `vX.Y.Z_*.html`), attached to GitHub Releases |
| `archive/` | **Local-only** mirror of superseded file states (git-ignored) |

## 5. Commands

| Task | Command |
|---|---|
| Validate the repository | `pwsh scripts/powershell/Test-RepoHygiene.ps1` |
| Bump the version | `pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch\|Minor\|Major -Title "..."` |
| Archive files or folders | `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <paths> [-WhatIf]` |
| Re-version a file | `pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <file> [-WhatIf]` |
| Release notes for a version | `pwsh scripts/powershell/Get-ReleaseNotes.ps1 -Version 0.1.1` |
| Profile the source inputs | `py -3 scripts/python/analyze_source_inputs.py --out docs/data/local/<yyyy.mm.dd>_SourceDataProfile.generated.md` |
| Build the catalog (needs the local master) | `py -3 scripts/python/build_catalog.py` (`--check` validates only) |
| Build the SharePoint catalog workbook, schema and provisioning script | `py -3 scripts/python/build_sp_catalog_workbook.py` |
| Build the SharePoint submissions workbook, schema and provisioning script | `py -3 scripts/python/build_sp_submissions_workbook.py` |
| Generate / check the URL contract test vectors | `py -3 scripts/python/url_contract.py` (`--check` verifies) |
| Create the test environment (once) | `py -3 -m venv .venv` then `.venv\Scripts\python -m pip install --no-cache-dir -r scripts/python/requirements-dev.txt` |
| Run the tests | `.venv\Scripts\python -m pytest -q tests/python` and `node --test tests/js/provision.test.mjs` |

The same commands are available as VS Code tasks (`.vscode/tasks.json`).

## 6. Area-specific guidance

The path-specific instruction files in `.github/instructions/` apply automatically to matching files:

| File | Applies to |
|---|---|
| `repo-governance.instructions.md` | All files |
| `docs.instructions.md` | Documentation |
| `html-form.instructions.md` | `src/html/**` (Section 508, self-contained, CSP, URL contract) |
| `power-fx.instructions.md` | `src/powerApps/**` (Param globals, delegation, Office365Users V2, no hard-coded people) |
| `sharepoint-data.instructions.md` | `src/sharePoint/**`, `src/data/**` (Excel-import rules, append-only keys, sanitization) |
| `power-automate.instructions.md` | `src/powerAutomate/**` (standard connectors, error scopes, idempotency) |
| `scripts.instructions.md` | `scripts/**`, `tests/**` (PowerShell 5.1/7 compatible, ASCII-only, no outside writes) |

Custom agents live in `.github/agents/` (release manager, HTML form engineer, Power Platform integrator). Reusable prompts live in `.github/prompts/`.

## 7. Commit, pull request, tag and release conventions

- Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): summary [vX.Y.Z]`.
  - **Types:** `feat`, `fix`, `docs`, `data`, `build`, `ci`, `chore`, `refactor`, `test`, `perf`, `revert`
  - **Scopes:** `plan`, `governance`, `html`, `catalog`, `sharepoint`, `powerapps`, `flows`, `scripts`, `ci`, `docs`, `release`
- The body explains what changed and why, the archive copies made and the validation performed. End with `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`.
- Pull requests use `.github/PULL_REQUEST_TEMPLATE.md`.
- Tags are `vX.Y.Z` and must equal `VERSION`. Pushing a tag runs `.github/workflows/release.yml`, which builds the notes from the CHANGELOG and attaches `dist/vX.Y.Z_*`.

## 8. Definition of done

- [ ] `VERSION` bumped; CHANGELOG section complete, with a timestamp
- [ ] Archive copies made for every pre-existing file changed, moved or deleted
- [ ] Version-prefixed files re-versioned; no broken references
- [ ] README and `docs/index.html` updated if affected
- [ ] `Test-RepoHygiene.ps1` passes; relevant tests pass
- [ ] No private data or PHI committed; nothing written outside the workspace
