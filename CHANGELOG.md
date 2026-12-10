# Changelog

All notable public-facing changes to **509 HAS Auto-Competencies** are documented here.

- Format: [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Versioning: [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).
- Timestamps are America/New_York with the UTC offset.
- File names are given in `code` format. This log is never rewritten when files are re-versioned.
- Versions 0.1.0 and 0.1.1 predate the Git repository; the first commit and tag are `v0.1.2`.

## [Unreleased]

## [0.3.0] - 2026-12-10

_Logged 2026-12-10 16:55 -05:00 (America/New_York) - Competency Submissions list, URL parameter contract and test vectors (Phase 3; change set started 16:10 -05:00)_

### Added

- End-of-day progress log `docs/project/2026.12.10_ProgressLog.md`: change sets 0.1.1–0.3.0, deliverable status, open owner items and the plan for the next session.
- **D3 deliverable: SharePoint Competency Submissions list** (`HASCompetencySubmissions`). One item per employee self-attestation: 181 typed columns (D-019) in groups A–O.
  - **Identity and control.**
  - **Demographics:** Office365Users snapshots of the employee, supervisor and trainer, each with a Person column.
  - **Classroom training** and **employee submission**.
  - **Trainer and supervisor Approvals:** notified, received, signed (date/time), decision, comments, responder and approval ID.
  - **Results:** counts (including unanswered), overall result, NAT and unanswered keys, readable NAT summary.
  - **Per-skill payload:** response string, JSON, an HTML skills report and the catalog reference link.
  - **Summaries:** 25 per-system results and 3 per-topic summaries.
  - **Education plan** (form Part 3).
  - **10 years of annual recertification:** due date, notified, employee signed, supervisor signed and optional re-attestation per year, plus the next due date and state.
  - **Audit columns.**

  Its files:
  - `dist/v0.3.0_SP_HASCompetencySubmissions_Import.xlsx`, with these sheets:
    - `README`
    - `CompetencySubmissions`: the import table, with 2 synthetic TEST rows
    - `ColumnDictionary`: group, type, flags, choices, owner (App or Flow), URL parameter, Power Fx/flow source and `SchemaXml`
    - `Choices`, `RowSizeBudget`, `Views` and `MigrationMap`
  - `dist/v0.3.0_SP_HASCompetencySubmissions_Provision.js`: a browser-console script that creates the list, columns, indexes and 6 views, and never touches items.
  - `src/sharePoint/v0.3.0_HASCompetencySubmissions_Schema.json`: the list schema.

  The estimated row size is about 3,941 bytes (51% of the usable ~7,700), with 5 lookup columns.
- **URL parameter contract `pv=1`** (`docs/architecture/v0.3.0_UrlParameterContract.md`):
  - parameters, the run-length response encoding `rle-v1`, the comment-fitting algorithm for the 2,000-character link budget, app-side reading and validation, and versioning
  - new parameters `ch` (catalog hash prefix) and `nu` (unanswered count)
  - reference implementation in `scripts/python/url_contract.py`
  - 20 shared test vectors generated from the catalog in `tests/fixtures/v0.3.0_UrlContractVectors.json`; the HTML form and the app must reproduce them
- New builders and modules:
  - `scripts/python/sp_schema.py`: generic SharePoint column model with `SchemaXml` for every type, naming checks and the row-size estimate
  - `scripts/python/submissions_model.py`: the column dictionary, views and migration map
  - `scripts/python/build_sp_submissions_workbook.py`
  - VS Code tasks for both builders
- Tests: `tests/python/test_submissions.py` and `tests/python/test_url_contract.py`. The Python suite now has 35 tests.
- Decisions D-025 to D-030 in `docs/project/v0.3.0_DecisionLog.md`. They record the owner's answers to Q-02, Q-07, Q-08, Q-09, Q-10, Q-11 and Q-19:
  - Approvals routing
  - Notified and Received dates
  - unanswered skills allowed
  - recertification on the classroom-date anniversary, with an optional linked re-attestation
  - no per-skill list
  - the implementation choices

### Changed

- Re-versioned the plan and decision log to `docs/v0.3.0_PlanOfAction.md` and `docs/project/v0.3.0_DecisionLog.md`. All references were updated. In the plan:
  - Section 4.3 (lifecycle) and the sequence diagram follow the Approvals design.
  - Section 7 documents the implemented submissions list.
  - Section 8 points to the contract and adds `ch`, `nu` and unanswered skills.
  - The section 9.4 SUBMIT FORM sketch uses the typed names and writes the recert due dates.
  - Section 10 describes the Approvals and annual-recertification flows.
  - Phase 3 is marked done, the questions in section 18 are resolved, section 19 lists the next steps, and Appendix C has the computed budget.
- These files describe the new deliverables and commands: `README.md`, `docs/index.html`, `docs/README.md`, `AGENTS.md`, and the READMEs in `src/sharePoint/`, `dist/`, `tests/` and `scripts/`.
- `.github/instructions/power-automate.instructions.md`: Approvals is now a required connector for signatures, and the naming examples follow the new flows (`CompSub-01-Routing`, `CompSub-03-AnnualRecert`).

## [0.2.0] - 2026-12-10

_Logged 2026-12-10 15:51 -05:00 (America/New_York) - Competency catalog cleanup, canonical catalog and SharePoint catalog workbook (Phase 2; change set started 14:17 -05:00)_

### Added

- **Catalog master (local-only).** The owner's listing `docs/source/userInputs/2026.12.10_FullCompetencyListing.xlsx` and its CSV twin were archived unmodified first, with the SHA-256 recorded.
  - The new one-time `scripts/python/migrate_source_listing.py` then rebuilt the listing as an owner-editable master. Sheets: `README`, `Skills` (an Excel table with data validation), `Structure`, `ChangesFromSource` and `Legend`.
  - Cleanup rules R1–R15 (decision D-021):
    - **622 skills** in 25 systems, **39 topics** and 38 sub-topics. The 635 tagged rows lost 7 heading rows and 6 exact duplicates.
    - New topic **CPRS: Consults**, split out of *CPRS: Notes*.
    - ePAS split into three topics, with sub-topics from the official form.
    - Sub-topics for the long topics (CPRS Cover Sheet, VistA reports, Tiered Huddle/SMESS board, HR Smart, Key Terms).
    - `Verbalize;` artifacts removed. 17 typo and wording fixes, 18 "How to …" items rewritten with action verbs, 8 incomplete statements completed.
    - Verification text converted to codes. Role scopes normalized; *Audits* is Supervisor-only (D-017).
    - Display order follows the official checklist form.
  - **320 logged changes, 8 of them flagged for owner review.**
- **Canonical catalog** (catalog version `2026.12.10`, with a content hash), built by the new `scripts/python/build_catalog.py`:
  - `src/data/catalog/v0.2.0_CompetencyCatalog.json` and `.csv`
  - `src/data/catalog/v0.2.0_CatalogChangesFromSource.csv`: the sanitized change log
  - `src/data/catalog/v0.2.0_CatalogBuildReport.md`: skills per role (Scheduler 431, Enrollment 443, AOD 442, Supervisor 622) and the owner review items

  The builder keeps `SkillKey` (`<TopicCode>-<NNN>`, e.g. `CPRS-CON-003`) and `ResponseIndex` (1–622) immutable and append-only, checked against the latest published catalog (D-012).
- **Catalog reference page** `docs/catalog/2026.12.10_CompetencyCatalog.html`:
  - immutable and self-contained, with every skill by system, topic and step
  - anchors for each topic and skill
  - a role filter with `#role=SCH`-style deep links, light/dark themes and print styles
  - it is the target of the submissions' `CatalogReferenceUrl` (D-022) and is published on GitHub Pages
- **D2 deliverable: SharePoint Competency Catalog.** Built from the committed catalog by the new `scripts/python/build_sp_catalog_workbook.py`, which also runs in CI.
  - `dist/v0.2.0_SP_HASCompetencyCatalog_Import.xlsx`, with these sheets:
    - `README`
    - `CompetencyCatalog`: the import table `tblCompetencyCatalog`, one row per skill
    - `CatalogOutline`: collapsible System ▸ Topic ▸ Sub-topic outline
    - `ColumnDictionary`, with each column's `SchemaXml`
    - `Values`
    - `ChangesFromSource`
  - `dist/v0.2.0_SP_HASCompetencyCatalog_Provision.js`: a browser-console script that provisions the list `HASCompetencyCatalog`.
    - 34 typed columns with exact internal names (D-019), plus indexes, three views and all items
    - idempotent, with `dryRun` and `skipItems` options; no app registration, admin rights or premium connector needed
  - `src/sharePoint/v0.2.0_HASCompetencyCatalog_Schema.json`: the list schema.
- Shared code: the catalog module `scripts/python/catalog_model.py` and the template `scripts/python/templates/provision-sharepoint-list.js`.
- Tests and tooling:
  - `tests/python/test_catalog.py` (pytest): keys, counts, roles, sanitization, privacy, determinism, and committed outputs matching the master.
  - `tests/js/provision.test.mjs` (Node test runner).
  - `scripts/python/requirements-dev.txt` and VS Code tasks for the catalog builds and tests.
- Decisions in `docs/project/v0.2.0_DecisionLog.md`: D-023 (catalog structure: skill rows only, local master, catalog version = master date, immutable reference pages, provisioning script) and D-024 (test tooling).

### Changed

- Re-versioned the plan and decision log to `docs/v0.2.0_PlanOfAction.md` and `docs/project/v0.2.0_DecisionLog.md`. All references were updated.
  - Plan section 6 now documents the implemented catalog design (columns, cleanup rules, provisioning, acceptance).
  - Phases 1 and 2 are marked done.
  - The URL contract examples use the 622-skill catalog, and section 19 lists the next steps.
- `.github/workflows/validate.yml` now also runs the Python tests (Python 3.13) and the JavaScript tests (Node 22).
- `scripts/python/requirements.txt`: python-docx `>=1.2.0,<2`. This includes the Dependabot update proposed in pull request #1.
- These files now describe the catalog files, builders and test commands:
  - `README.md`, `docs/index.html`, `docs/README.md` and `AGENTS.md`
  - `.github/instructions/scripts.instructions.md`
  - the folder READMEs in `src/data/`, `src/sharePoint/`, `dist/`, `docs/source/`, `scripts/` and `tests/`
- `.github/ISSUE_TEMPLATE/competency_catalog_change.yml`: the example key now uses the new format (`CPRS-CON-003`).

### Security

- Supporting-document links are sanitized with a parameter allow-list (`id`, `pub`, `viewid`, `folderid`), so personal identifiers and tracking parameters from the source links are not published. A test fails if an e-mail address or a personal link parameter appears in any published catalog output.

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

[Unreleased]: https://github.com/KCoderVA/auto-competencies/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/KCoderVA/auto-competencies/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/KCoderVA/auto-competencies/compare/v0.1.2...v0.2.0
[0.1.2]: https://github.com/KCoderVA/auto-competencies/releases/tag/v0.1.2
