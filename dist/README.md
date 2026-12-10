# Distributables

Built deliverables, always version-prefixed with the project version that produced them. Each `vX.Y.Z` tag attaches its matching `dist/vX.Y.Z_*` files to the GitHub Release.

| File | Phase | Contents |
|---|---|---|
| `v0.2.0_SP_HASCompetencyCatalog_Import.xlsx` | 2 | Catalog list workbook. Sheets: `README`, `CompetencyCatalog` (import table with typed column names), `CatalogOutline` (collapsible System ▸ Topic ▸ Sub-topic view), `ColumnDictionary`, `Values`, `ChangesFromSource`. |
| `v0.2.0_SP_HASCompetencyCatalog_Provision.js` | 2 | Browser-console script that creates the `HASCompetencyCatalog` list with exact internal names and loads every skill (see its header). |
| `vX.Y.Z_SP_HASCompetencySubmissions_Import.xlsx` | 3 | Submissions list workbook (planned) |
| `vX.Y.Z_HAS_CompetencySelfAttestation.html` | 4 | Standalone self-attestation form (planned) |

- The builders in `scripts/python/` generate these files deterministically. Never edit them by hand; a test fails if they are out of date.
- When a deliverable is rebuilt in a newer version, re-version the old file first. It then moves to the local `archive/dist/` mirror, while Git history and Releases keep the published copies.
- The files contain only sanitized data. An uploaded workbook is copied into the SharePoint site's Site Assets.
