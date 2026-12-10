# Source materials (local-only)

The subfolders here hold the project's **original** inputs and the owner's catalog master. They are git-ignored and never published.

| Folder / file | Contents | Policy |
|---|---|---|
| `userInputs/<yyyy.mm.dd>_FullCompetencyListing.xlsx` | The owner's **catalog master workbook**. Sheets: `README`, `Skills` (one row per skill with stable `Skill Key` and `Response Index`), `Structure` (systems, topics, sub-topics), `ChangesFromSource`, `Legend`. Since v0.2.0 it holds the cleaned and restructured catalog; the unmodified original is archived at `archive/docs/source/userInputs/`. | Local-only. Owner-editable; the date prefix is the catalog version. |
| `userInputs/<yyyy.mm.dd>_FullCompetencyListing.csv` | UTF-8 twin of the `Skills` sheet (the original ANSI CSV is archived). | Local-only |
| `userInputs/Official_Competency_Checklist_Form.docx` | Official checklist form (MCP 1200 Attachment A), used for traceability. | Local-only, read-only |
| `exampleTemplates/` | Two of the owner's earlier single-file HTML projects (design references) | Local-only (D-004) |

## Editing the catalog

1. Follow the master's `README` sheet: never change or reuse a `Skill Key` or `Response Index`, and retire skills with `Active = No`.
2. Archive the master, then save the edited copy under today's date prefix.
3. Rebuild: `py -3 scripts/python/build_catalog.py`, then `py -3 scripts/python/build_sp_catalog_workbook.py`.

`scripts/python/migrate_source_listing.py` produced the master once (v0.2.0) from the archived original. It is kept for traceability and is not part of the regular workflow.
