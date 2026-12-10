# 509 HAS Auto-Competencies

> Digital competency self-attestation and sign-off for Health Administration Service (HAS) at the Charlie Norwood VA Medical Center, Augusta, GA (station 509). A standalone HTML form hands off to a Power Apps canvas app, which saves to SharePoint lists, and Power Automate routes each record for signatures.

[![Validate](https://github.com/KCoderVA/auto-competencies/actions/workflows/validate.yml/badge.svg)](https://github.com/KCoderVA/auto-competencies/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/KCoderVA/auto-competencies?include_prereleases&sort=semver)](https://github.com/KCoderVA/auto-competencies/releases)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**Version:** `0.3.0` · **Status:** Phase 3 is done. The SharePoint **Competency Submissions** list is designed (181 typed columns; routing and 10 years of annual recertification through Power Automate Approvals), and the URL parameter contract between the HTML form and the canvas app is approved, with 20 shared test vectors. Next is Phase 4: the standalone HTML form. See the [Plan of Action](docs/v0.3.0_PlanOfAction.md).

## How it works

1. **Standalone HTML form.** After classroom training, an employee picks a role and marks every role-relevant skill as *Competent* or *Needs Additional Training*. They can add remedial-training comments, then click **REVIEW SUBMISSION**.
2. **Canvas app.** It opens with those answers as URL parameters and auto-fills the employee, supervisor and trainer details from Office 365. The employee reviews and selects **SUBMIT FORM**.
3. **SharePoint lists.** The *Competency Catalog* holds every skill, keyed and role-tagged. *Competency Submissions* is the permanent record: signatures, timestamps and 10 years of annual recertification dates.
4. **Power Automate.** Routes each submission to the trainer, then the supervisor, for e-signature, and sends recertification reminders.

```mermaid
flowchart LR
    H["HTML form"] -- "deep link" --> A["Canvas app"]
    C[("Catalog list")] --> A
    A -- "Patch()" --> S[("Submissions list")]
    S --> F["Flows"] --> T["Trainer sign-off"] --> V["Supervisor sign-off"]
```

## Deliverables and status

| Deliverable | Target version | Status |
|---|---|---|
| Plan of action and repository scaffold | 0.1.1 | Done |
| Owner decisions and GitHub publication | 0.1.2 | Done |
| Competency Catalog — cleanup and SharePoint import workbook | 0.2.0 | Done (owner review open) |
| Competency Submissions — SharePoint import workbook and URL contract | 0.3.0 | Done |
| Standalone HTML self-attestation form | 0.4.0 | Next |
| Canvas app integration | 0.5.0 | Planned |
| Power Automate flows | 0.6.0 | Planned |
| Production release | 1.0.0 | Planned |

## Repository map

```text
.github/   Copilot instructions, agents, prompts, workflows, templates, community files
docs/      Public page (index.html), plan of action, conventions, decisions, data analysis
src/       data/ · html/ · sharePoint/ · powerApps/ · powerAutomate/
scripts/   powershell/ (versioning, archive, hygiene, release notes) · python/ (analysis, builders)
tests/     Automated and manual test assets
dist/      Built deliverables (vX.Y.Z_*), also attached to GitHub Releases
```

## Documentation

- [Plan of Action](docs/v0.3.0_PlanOfAction.md): architecture, deliverable specifications, roadmap, risks, open questions
- [Project Conventions](docs/project/v0.1.2_ProjectConventions.md): versioning, file naming, archive, privacy and release rules
- [Decision Log](docs/project/v0.3.0_DecisionLog.md) · [Source Data Analysis](docs/data/v0.1.1_SourceDataAnalysis.md) · [Changelog](CHANGELOG.md)
- Project page: [`docs/index.html`](docs/index.html) (published with GitHub Pages)

## Competency catalog (v0.2.0)

- [Catalog reference page 2026.12.10](docs/catalog/2026.12.10_CompetencyCatalog.html): every skill by system, topic and step, with a role filter ([live page](https://kcoderva.github.io/auto-competencies/catalog/2026.12.10_CompetencyCatalog.html))
- Canonical data: [`src/data/catalog/`](src/data/catalog/) (JSON, CSV, change log, [build report](src/data/catalog/v0.2.0_CatalogBuildReport.md))
- SharePoint list `HASCompetencyCatalog`: the [import workbook](dist/v0.2.0_SP_HASCompetencyCatalog_Import.xlsx) and the [provisioning script](dist/v0.2.0_SP_HASCompetencyCatalog_Provision.js), both also attached to the [release](https://github.com/KCoderVA/auto-competencies/releases). Steps are in [src/sharePoint/README.md](src/sharePoint/README.md).
- Rebuild and test from the repository root. The catalog build needs the owner's local master workbook; the other commands run anywhere.

  ```powershell
  py -3 scripts/python/build_catalog.py; py -3 scripts/python/build_sp_catalog_workbook.py
  py -3 scripts/python/build_sp_submissions_workbook.py; py -3 scripts/python/url_contract.py
  .venv\Scripts\python.exe -m pytest -q tests/python; node --test tests/js/provision.test.mjs
  ```

## Submissions list and URL contract (v0.3.0)

- SharePoint list `HASCompetencySubmissions`:
  - the [import workbook](dist/v0.3.0_SP_HASCompetencySubmissions_Import.xlsx), which includes the column dictionary with Power Fx and flow sources
  - the [provisioning script](dist/v0.3.0_SP_HASCompetencySubmissions_Provision.js) (structure only)
  - the [schema](src/sharePoint/v0.3.0_HASCompetencySubmissions_Schema.json)
- [URL parameter contract `pv=1`](docs/architecture/v0.3.0_UrlParameterContract.md) and its [test vectors](tests/fixtures/v0.3.0_UrlContractVectors.json), with the reference implementation `scripts/python/url_contract.py`.

## Contributing (humans and AI agents)

Read [AGENTS.md](AGENTS.md) and [CONTRIBUTING](.github/CONTRIBUTING.md) first. Every change set bumps [`VERSION`](VERSION), archives pre-existing files before changing them, re-versions prefixed files, and logs a timestamped CHANGELOG entry.

```powershell
pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch -Title "Short change-set title"
pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <file-you-will-change>
pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <versioned-file-you-will-change>
pwsh scripts/powershell/Test-RepoHygiene.ps1
```

## Privacy and data handling

- **No patient information (PHI)** anywhere in the repository, the forms or test data.
- The original source documents, raw canvas app exports and the local `archive/` never leave the owner's machine. Only sanitized, generated data is published.
- Report concerns privately as described in [SECURITY](.github/SECURITY.md).

## License

Licensed under the [Apache License 2.0](LICENSE). Contributors are listed in [CONTRIBUTORS](.github/CONTRIBUTORS.md).
