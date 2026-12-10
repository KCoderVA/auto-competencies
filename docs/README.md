# Documentation index

| Document | Purpose |
|---|---|
| [Plan of Action](v0.1.2_PlanOfAction.md) | Master plan: architecture, deliverable specifications (HTML form, SharePoint workbooks, canvas app, flows), URL contract, roadmap, risks, open questions |
| [Project Conventions](project/v0.1.2_ProjectConventions.md) | Owner rules: versioning, file naming, archive, local-only content, changelog, commits and releases |
| [Decision Log](project/v0.1.2_DecisionLog.md) | Decisions made and their status |
| [Source Data Analysis](data/v0.1.1_SourceDataAnalysis.md) | Profile and reconciliation of the competency spreadsheet and the official form |
| [Project page](index.html) | Public landing page (GitHub Pages) |

## Folder layout

- `project/`: governance documents (conventions, decision log)
- `data/`: data analysis. `data/local/` holds generated profiles and is local-only.
- `source/`: **local-only** original inputs and example templates (see [source/README.md](source/README.md))
- `architecture/`, `guides/`: added in later phases (URL contract, user and admin guides)

Documents are version-prefixed (`vX.Y.Z_Name.md`). When you change one, re-version it with `scripts/powershell/Rename-VersionedFile.ps1`, which also updates the links on this page.
