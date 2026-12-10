# Contributing to 509 HAS Auto-Competencies

Thank you for helping improve this project. These rules apply to people **and** AI agents.

## Before you start

1. Read [AGENTS.md](../AGENTS.md) and the [Project Conventions](../docs/project/v0.1.2_ProjectConventions.md).
2. Check the [Plan of Action](../docs/v0.2.0_PlanOfAction.md) and open issues so that work is not duplicated.
3. For catalog content changes (new, changed or retired skills), open a **Competency catalog change** issue first. The HAS training owner must approve content changes.

## Workflow

1. Create a short-lived branch from `main` (`feat/html-form`, `fix/catalog-typos`, `docs/plan-update`).
2. Bump the version at the start: `pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch|Minor|Major -Title "..."`.
3. Archive every pre-existing file before you change it: `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <file>`. Re-version prefixed files with `pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <file>`.
4. Make the change. Keep the repository root clean and write only inside the workspace.
5. Add timestamped entries to `CHANGELOG.md`; update `README.md` and `docs/index.html` if affected.
6. Validate: `pwsh scripts/powershell/Test-RepoHygiene.ps1`, plus any relevant tests.
7. Commit using [Conventional Commits](https://www.conventionalcommits.org/). The template is in `.github/commit-template.txt`; enable it with `git config commit.template .github/commit-template.txt`.
8. Open a pull request using the template. The `Validate` workflow must pass.

## Privacy rules (blocking)

- No patient information (PHI) anywhere: not in code, test data, screenshots or issues.
- No staff personal data in committed files (VA e-mail addresses, names linked to people, phone numbers). Use role placeholders such as `trainer@example.org`.
- Never commit `archive/`, `local/` folders, `docs/source/` originals or raw canvas app exports. Sanitize URLs: remove personal and tracking parameters.

## Coding standards

- **HTML form:** single self-contained file; no external requests; Section 508 / WCAG 2.1 AA; see `.github/instructions/html-form.instructions.md`.
- **Power Fx:** see `.github/instructions/power-fx.instructions.md`.
- **PowerShell:** compatible with 5.1 and 7, ASCII-only, comment-based help, `-WhatIf` for writes.
- **Python:** 3.10+, standard library plus `scripts/python/requirements.txt`; see `.github/instructions/scripts.instructions.md`.

## Contributors

Add yourself to [CONTRIBUTORS.md](CONTRIBUTORS.md) in your first pull request.
