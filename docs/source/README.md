# Source materials (local-only)

The subfolders here hold **original** project inputs. They are git-ignored and never published:

| Folder | Contents | Policy |
|---|---|---|
| `userInputs/` | `Official_Competency_Checklist_Form.docx` (official checklist, MCP 1200 Attachment A), `2026.12.10_FullCompetencyListing.xlsx` (owner's re-organized listing, the authoritative input) and its `.csv` twin (Windows-1252 encoded) | Local-only (decision D-003). Only sanitized, generated derivatives are committed, to `src/data/` and `dist/`. |
| `exampleTemplates/` | Two of the owner's earlier single-file HTML projects, used as design references | Local-only (decision D-004) |

- Treat these files as **read-only**. Builders read them; nothing writes to them.
- To refresh the data profile: `py -3 scripts/python/analyze_source_inputs.py --out docs/data/local/<yyyy.mm.dd>_SourceDataProfile.generated.md`.
- New inputs should use a date prefix (`yyyy.mm.dd_Name.ext`). Superseded inputs move to the local `archive/` mirror (`archive/docs/source/userInputs/…`).
