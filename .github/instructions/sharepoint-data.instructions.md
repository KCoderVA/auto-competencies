---
applyTo: "src/sharePoint/**,src/data/**,dist/**/*.xlsx"
description: "SharePoint list and catalog data rules: typed column names, provisioning with clean internal names, append-only keys, sanitization."
---

# SharePoint lists and catalog data

**Specs:** [Plan of Action §4.5 (naming), §6 (Catalog) and §7 (Submissions)](../../docs/v0.2.0_PlanOfAction.md#45-sharepoint-column-naming-convention-d-019).

## Column naming (decision D-019)

- Pattern: `<PascalCaseName>_<typeSuffix>`. The same name is the **display name and the internal name**. At most **32 characters** (the SharePoint limit for list internal names). ASCII letters and digits, with one underscore before the suffix. No spaces and no leading underscore.
- Suffixes:

  | Suffix | Column type |
  |---|---|
  | `_text` | single line (≤ 255) |
  | `_mtext` | multiple lines plain (≤ 63,999) |
  | `_html` | enhanced rich text |
  | `_num` | number |
  | `_bool` | Yes/No |
  | `_date` | date only |
  | `_dt` | date and time |
  | `_choice` | single choice |
  | `_choices` | multi-choice |
  | `_person` | Person |
  | `_url` | Hyperlink |
  | `_lookup` | Lookup (reserved) |

- The built-in `Title` column keeps its name and holds the list's readable key (the catalog `SkillKey`).

## Provisioning (clean internal names)

- Lists are **provisioned** from the generated schema (`src/sharePoint/vX.Y.Z_<List>_Schema.json`), using the SharePoint REST API (`createfieldasxml` with the exact `Name`/`StaticName`). The package runs as the signed-in owner. Do not rely on *Create list from Excel* for production lists, because it generates `field_N` internal names.
- *Create list from Excel* is a documented fallback only. If it is used, record the `field_N` map in `src/sharePoint/vX.Y.Z_<List>_ColumnMap.json` before building flows.

## Import and review workbooks

- The import data sits in a real Excel **table** (for example `tblCompetencyCatalog`) with ≤ 5,000 rows, one header row, and no merged cells, blank rows or formulas. The headers are the typed column names.
- Value formats:
  - booleans are `TRUE`/`FALSE`
  - numbers are numeric
  - dates are real Excel dates
  - single-line text is ≤ 255 characters; longer text goes in `_mtext` columns
- Companion sheets (`README`, `ColumnDictionary`, `Choices`, `CatalogOutline`, `ChangesFromSource`, `RowSizeBudget`, `MigrationMap`) are for humans and are not imported.
- Any workbook uploaded to SharePoint is copied to **Site Assets**, so it must contain only sanitized data.

## Catalog rules

- `SkillKey` (`Title`) and `ResponseIndex_num` are **append-only and immutable** once published. Never reuse or renumber them. Retire a skill with `IsActive_bool = FALSE`.
- Every catalog release stamps `CatalogVersion` and `CatalogHash`. Submissions store both. Each catalog version also gets an **immutable** reference page (`docs/catalog/<CatalogVersion>_CompetencyCatalog.html`) that submissions link to.
- Role scope is stored per skill: the core flag (`All`) plus the effective Scheduler, Enrollment, AOD and Supervisor flags, and readable `TargetRoles` text. The *Audits* topic is Supervisor-only (D-017).
- The build scripts in `scripts/python/` apply every normalization rule (plan §6.3), never by hand. Every edit is logged in `ChangesFromSource`.
- The original inputs and the owner's catalog master workbook in `docs/source/userInputs/` are local-only. Only sanitized outputs go into `src/data/`, `src/sharePoint/`, `docs/catalog/` and `dist/`.

## Submissions list rules

- Use layered result storage: per-system Choice columns, per-topic multi-choice summaries, a per-skill payload (`ResponseString`, `ResponsesJson`) plus the readable `SkillsReport_html` and the catalog reference link (D-010, D-022). **No one-column-per-skill designs.**
- Demographic snapshots hold work-profile fields only. Exclude birthday, hire date, home address and personal phone.
- Keep the row-size estimate in the `RowSizeBudget` sheet under ~60% of the usable bytes.
