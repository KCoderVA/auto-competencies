#!/usr/bin/env python3
"""Build the SharePoint deliverables for the HAS Competency Catalog list.

Input (committed): the latest ``src/data/catalog/vX.Y.Z_CompetencyCatalog.json`` and its
``vX.Y.Z_CatalogChangesFromSource.csv``. Runs anywhere (CI included); it does not need the
local-only master workbook.

Outputs::

    dist/vX.Y.Z_SP_HASCompetencyCatalog_Import.xlsx        review/import workbook (typed column names)
    dist/vX.Y.Z_SP_HASCompetencyCatalog_Provision.js       browser-console provisioning script
    src/sharePoint/vX.Y.Z_HASCompetencyCatalog_Schema.json list schema (columns, SchemaXml, views)

Column names follow decision D-019 and are provisioned as exact internal names.

Usage (from the repository root)::

    py -3 scripts/python/build_sp_catalog_workbook.py

Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import quoteattr

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog_model as cm  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent / "templates" / "provision-sharepoint-list.js"
LIST_DESCRIPTION = "HAS competency catalog: one item per skill (typed developer column names, decision D-019)."
VIEW_FIELDS = ["Title", "StepNumber_num", "SkillText_mtext", "SubtopicName_text", "TargetRoles_text", "VerifyCodes_text", "SupportLink_url"]


# --------------------------------------------------------------------------------------
# Schema
# --------------------------------------------------------------------------------------


def schema_xml(column: cm.SpColumn) -> str:
    attrs = {
        "Type": column.sp_type,
        "Name": column.name,
        "StaticName": column.name,
        "DisplayName": column.name,
        "Description": column.description,
        "Required": "TRUE" if column.required and column.sp_type != "Boolean" else "FALSE",
    }
    if column.sp_type == "Text":
        attrs["MaxLength"] = str(column.max_length or cm.SP_TEXT_MAX)
    elif column.sp_type == "Note":
        attrs.update({"NumLines": "6", "RichText": "FALSE", "AppendOnly": "FALSE"})
    elif column.sp_type == "Number":
        attrs.update({"Decimals": "0", "Min": "0"})
    elif column.sp_type == "URL":
        attrs["Format"] = "Hyperlink"
    if column.indexed:
        attrs["Indexed"] = "TRUE"
    if column.unique:
        attrs["EnforceUniqueValues"] = "TRUE"
    body = "".join(f" {k}={quoteattr(v)}" for k, v in attrs.items())
    if column.sp_type == "Boolean":
        return f"<Field{body}><Default>0</Default></Field>"
    return f"<Field{body} />"


def list_schema(document: dict, project_ver: str) -> dict:
    title = next(c for c in cm.CATALOG_COLUMNS if c.name == "Title")
    fields = []
    for column in cm.CATALOG_COLUMNS:
        if column.name == "Title":
            continue
        fields.append({
            "name": column.name,
            "type": column.sp_type,
            "typeLabel": column.type_label,
            "required": column.required and column.sp_type != "Boolean",
            "indexed": column.indexed,
            "unique": column.unique,
            "maxLength": column.max_length,
            "description": column.description,
            "schemaXml": schema_xml(column),
        })
    order = '<OrderBy><FieldRef Name="SortOrder_num" Ascending="TRUE" /></OrderBy>'
    return {
        "schemaVersion": 1,
        "projectVersion": project_ver,
        "catalogVersion": document["catalogVersion"],
        "list": {"title": cm.SP_LIST_TITLE, "description": LIST_DESCRIPTION, "baseTemplate": 100, "enableVersioning": True},
        "title": {"name": "Title", "description": title.description, "indexed": True, "unique": True},
        "fields": fields,
        "views": [
            {
                "title": "By System and Topic",
                "default": True,
                "rowLimit": 100,
                "query": '<GroupBy Collapse="TRUE" GroupLimit="100"><FieldRef Name="SystemName_text" /><FieldRef Name="TopicName_text" /></GroupBy>'
                + order + '<Where><Eq><FieldRef Name="IsActive_bool" /><Value Type="Boolean">1</Value></Eq></Where>',
                "fields": VIEW_FIELDS,
            },
            {
                "title": "Supervisor Only",
                "default": False,
                "rowLimit": 100,
                "query": order + '<Where><Eq><FieldRef Name="TargetRoles_text" /><Value Type="Text">Supervisor</Value></Eq></Where>',
                "fields": ["Title", "TopicName_text", "SkillText_mtext", "VerifyCodes_text"],
            },
            {
                "title": "Review Notes",
                "default": False,
                "rowLimit": 100,
                "query": order + '<Where><IsNotNull><FieldRef Name="ReviewNotes_mtext" /></IsNotNull></Where>',
                "fields": ["Title", "TopicName_text", "SkillText_mtext", "ReviewNotes_mtext"],
            },
        ],
    }


def provisioning_items(document: dict) -> list[dict]:
    labels = {s["key"]: s.get("linkLabel") for s in document["skills"]}
    items = []
    for skill in document["skills"]:
        row = cm.sp_row(document, skill)
        url = row.pop("SupportLink_url")
        item = {}
        for name in cm.CATALOG_COLUMN_NAMES:
            if name == "SupportLink_url":
                item[name] = {"url": url, "description": labels.get(skill["key"]) or url} if url else None
            else:
                item[name] = row[name]
        items.append(item)
    return items


def provisioning_script(document: dict, schema: dict, items: list[dict]) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    if "/*__SPEC__*/null" not in template or "/*__ITEMS__*/[]" not in template:
        raise cm.CatalogError("Provisioning template placeholders not found.")
    spec_json = json.dumps(schema, ensure_ascii=False, indent=1)
    items_json = "[\n" + ",\n".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) for i in items) + "\n]"
    header = (
        "/*\n"
        f" * HAS Competency Catalog - SharePoint provisioning script (GENERATED - do not edit)\n"
        f" * Catalog {document['catalogVersion']} | project v{schema['projectVersion']} | list {schema['list']['title']} | "
        f"{len(schema['fields']) + 1} columns | {len(items)} items\n"
        " * Generated by scripts/python/build_sp_catalog_workbook.py from src/data/catalog.\n"
        " *\n"
        " * HOW TO RUN (as a site owner, in Microsoft Edge):\n"
        " *   1. Open the target SharePoint site (a test site first), e.g. https://<tenant>.sharepoint.com/sites/<site>.\n"
        " *   2. Press F12 > Console. If asked, type: allow pasting\n"
        " *   3. Optional preview: change dryRun to true in OPTIONS below.\n"
        " *   4. Paste this whole file and press Enter. Progress and a final summary are logged.\n"
        " * Safe to re-run: existing columns and views are kept; items are matched by Title and updated.\n"
        " */\n"
    )
    script = template.replace("/*__SPEC__*/null", spec_json).replace("/*__ITEMS__*/[]", items_json)
    return header + script


# --------------------------------------------------------------------------------------
# Workbook
# --------------------------------------------------------------------------------------


def write_workbook(path: Path, document: dict, schema: dict, changes: list[dict], project_ver: str) -> None:
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    header_fill = PatternFill("solid", fgColor="112E51")
    header_font = Font(bold=True, color="FFFFFF")
    wrap = Alignment(wrap_text=True, vertical="top")
    top = Alignment(vertical="top")

    def header(ws, names):
        ws.append(names)
        for cell in ws[1]:
            cell.fill, cell.font, cell.alignment = header_fill, header_font, Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "A2"

    def table(ws, name, ncols, nrows, style="TableStyleMedium2"):
        t = Table(displayName=name, ref=f"A1:{get_column_letter(ncols)}{max(nrows + 1, 2)}")
        t.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
        ws.add_table(t)

    counts = document["counts"]
    cv = document["catalogVersion"]
    wb = openpyxl.Workbook()

    # README
    readme = wb.active
    readme.title = "README"
    text = [
        ("HAS Competency Catalog – SharePoint list workbook", "title"),
        (f"Catalog {cv} · project v{project_ver} · {counts['skills']} skills · {counts['topics']} topics · list '{cm.SP_LIST_TITLE}' · {len(cm.CATALOG_COLUMNS)} columns", "sub"),
        ("", ""),
        ("What this is", "h"),
        ("The CompetencyCatalog sheet holds one row per skill with the exact SharePoint column names (decision D-019: <Name>_<typeSuffix>, ≤ 32 characters).", ""),
        ("Generated from src/data/catalog — do not edit here. Change the owner's master workbook and rebuild instead.", ""),
        ("", ""),
        ("How to create the list (clean internal names)", "h"),
        (f"Option A (recommended): run dist/v{project_ver}_SP_HASCompetencyCatalog_Provision.js in the browser console of the target site (see its header).", ""),
        ("   It creates the list, every column with its exact internal name, indexes, views, and all items. Safe to re-run.", ""),
        (f"Option B: a one-time Power Automate flow with 'Send an HTTP request to SharePoint': POST _api/web/lists/getbytitle('{cm.SP_LIST_TITLE}')/fields/createfieldasxml", ""),
        (f"   for each fields[].schemaXml in src/sharePoint/v{project_ver}_HASCompetencyCatalog_Schema.json (Options = 12), then add the rows from this workbook.", ""),
        ("Option C: create a blank list and add each column from the ColumnDictionary sheet with its exact name (the name typed at creation becomes the internal name).", ""),
        ("Fallback only: Create list from Excel with the CompetencyCatalog table. Display names match, but internal names become field_N; record them before building flows.", ""),
        ("", ""),
        ("After creating the list", "h"),
        ("Check: Title indexed + unique, ResponseIndex_num unique, version history on, default view 'By System and Topic'. Import into a test site first.", ""),
        ("Never edit Title (SkillKey) or ResponseIndex_num: submissions decode by them. Retire skills with IsActive_bool = No.", ""),
        ("", ""),
        ("Sheets", "h"),
        ("CompetencyCatalog (import table) · CatalogOutline (collapsible System ▸ Topic ▸ Sub-topic view) · ColumnDictionary · Values · ChangesFromSource", ""),
    ]
    for line, kind in text:
        readme.append([line])
        cell = readme.cell(row=readme.max_row, column=1)
        if kind == "title":
            cell.font = Font(bold=True, size=16, color="112E51")
        elif kind == "sub":
            cell.font = Font(italic=True, color="5B616B")
        elif kind == "h":
            cell.font = Font(bold=True, size=12, color="205493")
    readme.column_dimensions["A"].width = 150

    # Import table
    rows = [cm.sp_row(document, s) for s in document["skills"]]
    data = wb.create_sheet("CompetencyCatalog")
    header(data, cm.CATALOG_COLUMN_NAMES)
    for row in rows:
        data.append([row[c] for c in cm.CATALOG_COLUMN_NAMES])
    widths = {"Title": 14, "SkillText_mtext": 80, "SkillTextShort_text": 50, "TopicName_text": 34, "SubtopicName_text": 30,
              "TargetRoles_text": 22, "VerifyText_text": 34, "SupportLink_url": 40, "SourceFormSection_text": 34, "ReviewNotes_mtext": 40}
    for i, name in enumerate(cm.CATALOG_COLUMN_NAMES, start=1):
        data.column_dimensions[get_column_letter(i)].width = widths.get(name, 16)
    skill_col = cm.CATALOG_COLUMN_NAMES.index("SkillText_mtext") + 1
    for row_cells in data.iter_rows(min_row=2):
        for cell in row_cells:
            cell.alignment = wrap if cell.column == skill_col else top
    data.freeze_panes = "C2"
    table(data, "tblCompetencyCatalog", len(cm.CATALOG_COLUMN_NAMES), len(rows))

    # Outline (collapsible)
    outline = wb.create_sheet("CatalogOutline")
    outline.sheet_properties.outlinePr.summaryBelow = False
    header(outline, ["System ▸ Topic ▸ Sub-topic", "Step", "Skill Key", "Skill", "Role scope", "Verification"])
    systems = {s["code"]: s for s in document["systems"]}
    topics = {t["code"]: t for t in document["topics"]}
    subs = {s["code"]: s for s in document["subtopics"]}
    sys_fill = PatternFill("solid", fgColor="DCE7F5")
    topic_fill = PatternFill("solid", fgColor="EEF3FA")
    last_sys = last_topic = last_sub = None
    for skill in document["skills"]:
        topic = topics[skill["topic"]]
        if topic["system"] != last_sys:
            last_sys = topic["system"]
            outline.append([systems[last_sys]["fullName"]])
            r = outline.max_row
            for c in range(1, 7):
                outline.cell(row=r, column=c).fill = sys_fill
            outline.cell(row=r, column=1).font = Font(bold=True, size=12, color="112E51")
        if skill["topic"] != last_topic:
            last_topic, last_sub = skill["topic"], None
            outline.append([f"  {topic['name']}  ({topic['skillCount']} skills · {topic['code']})"])
            r = outline.max_row
            outline.row_dimensions[r].outline_level = 1
            for c in range(1, 7):
                outline.cell(row=r, column=c).fill = topic_fill
            outline.cell(row=r, column=1).font = Font(bold=True, color="205493")
        level = 2
        if skill["subtopic"] and skill["subtopic"] != last_sub:
            last_sub = skill["subtopic"]
            outline.append([f"    {subs[last_sub]['name']}"])
            r = outline.max_row
            outline.row_dimensions[r].outline_level = 2
            outline.cell(row=r, column=1).font = Font(italic=True, bold=True, color="4A5059")
        if skill["subtopic"]:
            level = 3
        outline.append(["", skill["step"], skill["key"], skill["text"], skill["targetRoles"], skill["verification"]])
        r = outline.max_row
        outline.row_dimensions[r].outline_level = level
        outline.cell(row=r, column=4).alignment = wrap
    for col, width in zip("ABCDEF", (52, 6, 14, 90, 24, 11)):
        outline.column_dimensions[col].width = width

    # Column dictionary
    dictionary = wb.create_sheet("ColumnDictionary")
    names = ["Column (display = internal name)", "SharePoint type", "Required", "Indexed", "Unique", "Max length", "Description", "Example", "Used by", "SchemaXml"]
    header(dictionary, names)
    xml_by_name = {f["name"]: f["schemaXml"] for f in schema["fields"]}
    example = rows[0] if rows else {}
    for column in cm.CATALOG_COLUMNS:
        value = example.get(column.name)
        dictionary.append([
            column.name, column.type_label, "Yes" if column.required and column.sp_type != "Boolean" else "No",
            "Yes" if column.indexed else "No", "Yes" if column.unique else "No", column.max_length,
            column.description, "" if value is None else str(value)[:120], column.used_by,
            xml_by_name.get(column.name, "(built-in Title column; set Indexed and EnforceUniqueValues)"),
        ])
    for col, width in zip("ABCDEFGHIJ", (28, 26, 9, 8, 8, 10, 70, 30, 16, 90)):
        dictionary.column_dimensions[col].width = width
    for row_cells in dictionary.iter_rows(min_row=2):
        for cell in row_cells:
            cell.alignment = wrap if cell.column in (7, 10) else top
    table(dictionary, "tblColumnDictionary", len(names), len(cm.CATALOG_COLUMNS), "TableStyleLight9")

    # Values
    values = wb.create_sheet("Values")
    values.append(["Systems", "Code", "Name", "Full name", "Order"])
    for s in document["systems"]:
        values.append(["", s["code"], s["name"], s["fullName"], s["order"]])
    values.append([])
    values.append(["Topics", "Code", "Name", "System", "Skills"])
    for t in document["topics"]:
        values.append(["", t["code"], t["name"], t["system"], t["skillCount"]])
    values.append([])
    values.append(["Sub-topics", "Code", "Name", "Topic", "Order"])
    for s in document["subtopics"]:
        values.append(["", s["code"], s["name"], s["topic"], s["order"]])
    values.append([])
    values.append(["Roles", "Code", "Name", "Scope column", "Active skills"])
    for r in document["roles"]:
        values.append(["", r["code"], r["name"], r["scopeColumn"], counts["activeSkillsByRole"].get(r["code"], 0)])
    values.append([])
    values.append(["Verification methods", "Code", "Name"])
    for v in document["verificationMethods"]:
        values.append(["", v["code"], v["name"]])
    for row_cells in values.iter_rows():
        if row_cells[0].value:
            for cell in row_cells:
                cell.font, cell.fill = header_font, header_fill
    for col, width in zip("ABCDE", (22, 14, 70, 40, 12)):
        values.column_dimensions[col].width = width

    # Changes
    changes_ws = wb.create_sheet("ChangesFromSource")
    change_headers = ["Change No", "Rule", "Original Row", "Skill Key", "Change", "Original Value", "New Value", "Review Needed"]
    header(changes_ws, change_headers)
    for change in changes:
        changes_ws.append([change.get(h, "") or None for h in change_headers])
    for col, width in zip("ABCDEFGH", (6, 7, 9, 14, 70, 60, 60, 9)):
        changes_ws.column_dimensions[col].width = width
    for row_cells in changes_ws.iter_rows(min_row=2):
        for cell in row_cells:
            cell.alignment = wrap if cell.column in (5, 6, 7) else top
    table(changes_ws, "tblChanges", len(change_headers), len(changes), "TableStyleLight9")

    stamp = datetime.strptime(cv, "%Y.%m.%d")
    wb.properties.title = f"HAS Competency Catalog {cv} – SharePoint list workbook"
    wb.properties.creator = "auto-competencies (build_sp_catalog_workbook.py)"
    wb.properties.created = stamp
    wb.properties.modified = stamp
    wb.active = 1
    wb.save(path)
    cm.normalize_xlsx(path, stamp)


def read_changes_csv(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def build(root: Path, dist_dir: Path, sp_dir: Path) -> list[Path]:
    project_ver = cm.project_version(root)
    catalog_path = cm.latest_catalog_json(root)
    if not catalog_path:
        raise cm.CatalogError("No canonical catalog found in src/data/catalog. Run build_catalog.py first.")
    document = cm.load_catalog_json(catalog_path)
    prefix = catalog_path.name.split("_", 1)[0]  # e.g. v0.2.0 - outputs follow the catalog file's version
    changes = read_changes_csv(catalog_path.with_name(f"{prefix}_CatalogChangesFromSource.csv"))
    schema = list_schema(document, prefix[1:])
    items = provisioning_items(document)
    dist_dir.mkdir(parents=True, exist_ok=True)
    sp_dir.mkdir(parents=True, exist_ok=True)
    workbook = dist_dir / f"{prefix}_SP_HASCompetencyCatalog_Import.xlsx"
    write_workbook(workbook, document, schema, changes, prefix[1:])
    script_path = dist_dir / f"{prefix}_SP_HASCompetencyCatalog_Provision.js"
    script_path.write_text(provisioning_script(document, schema, items), encoding="utf-8", newline="\n")
    schema_path = sp_dir / f"{prefix}_HASCompetencyCatalog_Schema.json"
    schema_path.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    if project_ver != prefix[1:]:
        print(f"Note: outputs use the catalog file's version {prefix} (VERSION is {project_ver}).")
    return [workbook, script_path, schema_path]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the SharePoint catalog workbook, schema and provisioning script.")
    parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    root = cm.find_repo_root()
    for path in build(root, root / "dist", root / "src" / "sharePoint"):
        print(f"wrote {path.relative_to(root).as_posix()}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except cm.CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
