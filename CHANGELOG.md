# Changelog

All notable public-facing changes to **509 HAS Auto-Competencies** are documented here.

- Format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Versioning: [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).
- Timestamps are America/New_York with the UTC offset.
- File names are given in `code` format. This log is never rewritten when files are re-versioned.
- Versions 0.1.0 and 0.1.1 predate the Git repository; the first commit and tag are `v0.1.2`.

## [Unreleased]

## [0.1.2] - 2026-12-10

_Logged 2026-12-10 14:00 -05:00 (America/New_York) - Owner answers incorporated (Q-01, Q-04, Q-06, Q-17, Q-20); first publication (change set started 13:45 -05:00)_

### Added

- New decisions D-017 to D-022 in `docs/project/v0.1.2_DecisionLog.md`:
  - D-017: role vocabulary `All`, Scheduler, Enrollment, AOD, Supervisor; *Audits* is Supervisor-only
  - D-018: publishing the app link is allowed
  - D-019: developer-style typed SharePoint column names, provisioned with clean internal names
  - D-020: public publication and a privacy-preserving commit identity
  - D-021: catalog cleanup approved
  - D-022: the owner's readable skills report and permanent catalog link for submission records

  D-011 and D-012 (short response references expanded by the app, immutable keys) are now accepted.
- Section 4.5 in `docs/v0.1.2_PlanOfAction.md` defines the SharePoint column naming convention: `<Name>_<typeSuffix>` with `_text`, `_mtext`, `_html`, `_num`, `_bool`, `_date`, `_dt`, `_choice`, `_choices`, `_person`, `_url`, `_lookup`; at most 32 characters, the SharePoint limit for list internal names.
- Archive index: `scripts/powershell/ProjectTools.psm1` records every archive copy in the local-only `archive/_index.tsv`, and no longer re-archives a file that was already archived during the current change set. `scripts/powershell/Update-ProjectVersion.ps1` records its copies under the new change set. Documented in section 5.4 of `docs/project/v0.1.2_ProjectConventions.md`.

### Changed

- Re-versioned the plan, decision log and conventions to `docs/v0.1.2_PlanOfAction.md`, `docs/project/v0.1.2_DecisionLog.md` and `docs/project/v0.1.2_ProjectConventions.md`. All references were updated.
- `docs/v0.1.2_PlanOfAction.md`:
  - the status is now *Active*; Phase 1 is done and Phase 2 is next
  - questions Q-01, Q-04, Q-06, Q-17 and Q-20 are marked resolved
  - catalog provisioning now creates clean internal names (section 6.4), with Excel import kept as a fallback
  - the approved cleanup and role rules R5–R7 are recorded
  - role code `ALL` is reserved in the URL contract
  - the owner's skills-report and catalog-link ideas are added to the submissions design (section 7.2)
  - the owner is identified by GitHub handle only
- `.github/instructions/sharepoint-data.instructions.md` now describes the typed naming and provisioning rules. `.github/instructions/power-fx.instructions.md` and `.github/instructions/html-form.instructions.md` cover the typed column names and role codes.
- Script help text refers to the conventions document by placeholder name, so later re-versioning does not rewrite code files.

## [0.1.1] - 2026-12-10

_Logged 2026-12-10 11:44 -05:00 (America/New_York) - Plan of action and repository scaffold (change set started 10:43 -05:00)_

### Added

- Master project plan `docs/v0.1.1_PlanOfAction.md`. It covers:
  - goals and success criteria
  - an analysis of the baseline canvas app and SharePoint lists
  - the target architecture (component, sequence and lifecycle diagrams)
  - full specifications for the standalone HTML self-attestation form, the SharePoint *Competency Catalog* and *Competency Submissions* import workbooks, the canvas app integration and the Power Automate flows
  - the HTML-to-app URL parameter contract (run-length-encoded responses, 2,000-character budget)
  - a ten-phase roadmap with target versions
  - testing, security, privacy and accessibility strategy, risks, and 20 open questions
- Project governance documents:
  - `docs/project/v0.1.1_ProjectConventions.md`: versioning, file naming, archive mirror, local-only content, changelog, commit and release rules
  - `docs/project/v0.1.1_DecisionLog.md`: decisions D-001 to D-016
- Sanitized source-data findings in `docs/data/v0.1.1_SourceDataAnalysis.md`: counts, role scoping, the missing *CPRS: Consults* topic, unlabeled ePAS sub-sections, text-quality issues, link sanitization needs and the spreadsheet-to-form reconciliation.
- Repository root files: `VERSION` (`0.1.1`), `README.md`, `AGENTS.md` (rules for all AI agents), `LICENSE` (Apache License 2.0, verbatim from apache.org), `.gitignore` (keeps local-only and private content out of Git), `.gitattributes` and `.editorconfig`.
- GitHub configuration:
  - `.github/copilot-instructions.md`
  - seven path-specific instruction files in `.github/instructions/`
  - three custom agents in `.github/agents/` (release manager, HTML form engineer, Power Platform integrator)
  - three reusable prompts in `.github/prompts/`
  - issue forms, including a *Competency catalog change* form
  - `.github/PULL_REQUEST_TEMPLATE.md`, `.github/CODEOWNERS` and `.github/commit-template.txt`
  - community files: `CONTRIBUTING.md`, `CONTRIBUTORS.md`, `SECURITY.md`, `SUPPORT.md`, `CODE_OF_CONDUCT.md`
- GitHub Actions: `.github/workflows/validate.yml` (repository hygiene, PSScriptAnalyzer and Python syntax checks) and `.github/workflows/release.yml` (tag-triggered GitHub Releases with notes taken from this changelog), plus `.github/dependabot.yml`.
- Automation scripts:
  - `scripts/powershell/ProjectTools.psm1` (shared module)
  - `scripts/powershell/Update-ProjectVersion.ps1`, `Save-ArchiveCopy.ps1`, `Rename-VersionedFile.ps1`, `Get-ReleaseNotes.ps1` and `Test-RepoHygiene.ps1`, plus the shared analyzer settings `scripts/powershell/PSScriptAnalyzerSettings.psd1`
  - `scripts/python/analyze_source_inputs.py` (redacted source-input profiler) with `scripts/python/requirements.txt`
- Public project page `docs/index.html` (GitHub Pages), the documentation index `docs/README.md`, and folder guides for `docs/source/`, `src/` (`data/`, `html/`, `sharePoint/`, `powerApps/`, `powerAutomate/`), `scripts/`, `tests/` and `dist/`.
- Claude Code project memory `.claude/CLAUDE.md`, and VS Code workspace settings, recommended extensions and tasks in `.vscode/`.

### Security

- Original source inputs, example templates, the raw canvas app artifacts (which contain staff e-mail addresses and connection identifiers), `archive/` and every `local/` folder are git-ignored. Only sanitized derivatives will be published.
- `Test-RepoHygiene.ps1` blocks VA e-mail addresses, personal URL parameters, SSN-like numbers and private keys in committable files.

## [0.1.0] - 2026-12-10

_Logged 2026-12-10 10:42 -05:00 (America/New_York) - Baseline captured by the project owner_

### Added

- Baseline state before any agent work. The owner downloaded canvas app *509 HAS Competency Checklist App* v0.1.0 (Power Apps GCC), unpacked it with the Power Platform CLI, and placed the source inputs (official checklist form, competency listing spreadsheet) and two design-reference templates in the workspace. All of these are local-only and not published.

[Unreleased]: https://github.com/KCoderVA/auto-competencies/compare/v0.1.2...HEAD
[0.1.2]: https://github.com/KCoderVA/auto-competencies/releases/tag/v0.1.2
