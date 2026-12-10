# SharePoint lists

Planned contents (version-prefixed):

- `vX.Y.Z_HASCompetencyCatalog_ColumnMap.json` and `vX.Y.Z_HASCompetencySubmissions_ColumnMap.json`: display name ↔ internal name (`field_N`) maps, recorded after each *Create list from Excel* import. Flows and OData filters must use internal names.
- View and index definitions, and the post-import configuration checklists.

The import workbooks themselves are built into `dist/` (`vX.Y.Z_SP_*_Import.xlsx`). See Plan of Action §6–§7 and `.github/instructions/sharepoint-data.instructions.md`.
