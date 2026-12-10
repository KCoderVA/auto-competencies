#!/usr/bin/env python3
"""Generic SharePoint list schema helpers (typed developer column names, decision D-019).

Defines a list column model covering every type the project's lists use, renders the
``SchemaXml`` passed to ``fields/createfieldasxml`` (so each column gets its exact internal
name), checks the naming convention and estimates the row size (plan Appendix C).

Used by ``build_sp_submissions_workbook.py``. The catalog builder keeps its own, simpler
schema code so its published outputs stay byte-identical.

Project: auto-competencies | Last updated in project version 0.3.0 (2026-12-10)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape, quoteattr

INTERNAL_NAME_MAX = 32
TEXT_MAX = 255
NOTE_MAX = 63999
USABLE_ROW_BYTES = 7700
LOOKUP_THRESHOLD = 12  # list view lookup threshold (Person/Lookup columns, incl. Created By / Modified By)

SUFFIX_BY_TYPE = {
    "Text": "text",
    "Note": "mtext",
    "NoteHtml": "html",
    "Number": "num",
    "Boolean": "bool",
    "Date": "date",
    "DateTime": "dt",
    "Choice": "choice",
    "MultiChoice": "choices",
    "User": "person",
    "URL": "url",
}

TYPE_LABELS = {
    "Text": "Single line of text",
    "Note": "Multiple lines of text (plain)",
    "NoteHtml": "Multiple lines of text (enhanced rich text)",
    "Number": "Number",
    "Boolean": "Yes/No",
    "Date": "Date only",
    "DateTime": "Date and time",
    "Choice": "Choice (single)",
    "MultiChoice": "Choice (multiple selections)",
    "User": "Person",
    "URL": "Hyperlink",
}

# Planning estimate per column (plan Appendix C, from the published SharePoint column sizes).
ROW_BYTES = {
    "Text": 30, "Choice": 30, "Note": 22, "NoteHtml": 22, "MultiChoice": 22,
    "Date": 14, "DateTime": 14, "Number": 14, "User": 10, "URL": 30, "Boolean": 7,
}

NAME_RE = re.compile(r"[A-Z][A-Za-z0-9]*_(text|mtext|html|num|bool|date|dt|choice|choices|person|url|lookup)")


@dataclass(frozen=True)
class ListColumn:
    name: str
    sp_type: str  # a key of SUFFIX_BY_TYPE (Title uses "Text")
    description: str
    group: str = ""
    required: bool = False
    indexed: bool = False
    unique: bool = False
    choices: tuple[str, ...] = ()
    default: str | None = None
    fill_in: bool = False
    decimals: int = 0
    min_value: float | None = None
    max_value: float | None = None
    max_length: int | None = None
    source: str = ""  # Power Fx / flow expression that fills the column
    owner: str = "App"  # App | Flow | App/Flow | Admin
    param: str = ""  # URL parameter of the contract, if any
    tags: tuple[str, ...] = field(default=())

    @property
    def type_label(self) -> str:
        return TYPE_LABELS[self.sp_type]


def schema_xml(column: ListColumn) -> str:
    """Field XML for createfieldasxml: Name, StaticName and DisplayName are the typed name."""
    base_type = {"NoteHtml": "Note", "Date": "DateTime"}.get(column.sp_type, column.sp_type)
    attrs = {
        "Type": base_type,
        "Name": column.name,
        "StaticName": column.name,
        "DisplayName": column.name,
        "Description": column.description,
        "Required": "TRUE" if column.required and column.sp_type != "Boolean" else "FALSE",
    }
    kind = column.sp_type
    if kind == "Text":
        attrs["MaxLength"] = str(column.max_length or TEXT_MAX)
    elif kind == "Note":
        attrs.update({"NumLines": "6", "RichText": "FALSE", "AppendOnly": "FALSE"})
    elif kind == "NoteHtml":
        attrs.update({"NumLines": "12", "RichText": "TRUE", "RichTextMode": "FullHtml", "IsolateStyles": "TRUE", "AppendOnly": "FALSE"})
    elif kind == "Number":
        attrs["Decimals"] = str(column.decimals)
        if column.min_value is not None:
            attrs["Min"] = f"{column.min_value:g}"
        if column.max_value is not None:
            attrs["Max"] = f"{column.max_value:g}"
    elif kind in ("Date", "DateTime"):
        attrs.update({"Format": "DateOnly" if kind == "Date" else "DateTime", "FriendlyDisplayFormat": "Disabled"})
    elif kind in ("Choice", "MultiChoice"):
        attrs["FillInChoice"] = "TRUE" if column.fill_in else "FALSE"
        if kind == "Choice":
            attrs["Format"] = "Dropdown"
    elif kind == "User":
        attrs.update({"List": "UserInfo", "UserSelectionMode": "PeopleOnly", "UserSelectionScope": "0", "ShowField": "ImnName"})
    elif kind == "URL":
        attrs["Format"] = "Hyperlink"
    if column.indexed:
        attrs["Indexed"] = "TRUE"
    if column.unique:
        attrs["EnforceUniqueValues"] = "TRUE"
    body = "".join(f" {k}={quoteattr(v)}" for k, v in attrs.items())
    inner = ""
    if kind == "Boolean":
        inner = "<Default>0</Default>"
    elif kind in ("Choice", "MultiChoice"):
        if column.default:
            inner += f"<Default>{escape(column.default)}</Default>"
        inner += "<CHOICES>" + "".join(f"<CHOICE>{escape(c)}</CHOICE>" for c in column.choices) + "</CHOICES>"
    return f"<Field{body}>{inner}</Field>" if inner else f"<Field{body} />"


def check_columns(columns: list[ListColumn]) -> list[str]:
    """Problems with names, types and choices (empty list = OK)."""
    problems = []
    seen = set()
    for column in columns:
        name = column.name
        if name in seen:
            problems.append(f"{name}: duplicate column name")
        seen.add(name)
        if column.sp_type not in SUFFIX_BY_TYPE:
            problems.append(f"{name}: unknown type {column.sp_type}")
            continue
        if len(name) > INTERNAL_NAME_MAX:
            problems.append(f"{name}: longer than {INTERNAL_NAME_MAX} characters")
        if name == "Title":
            continue
        if not NAME_RE.fullmatch(name):
            problems.append(f"{name}: does not follow <PascalCaseName>_<typeSuffix>")
        elif not name.endswith("_" + SUFFIX_BY_TYPE[column.sp_type]):
            problems.append(f"{name}: suffix does not match type {column.sp_type} (_{SUFFIX_BY_TYPE[column.sp_type]})")
        if column.sp_type in ("Choice", "MultiChoice"):
            if not column.choices:
                problems.append(f"{name}: choice column without choices")
            if column.default and column.default not in column.choices:
                problems.append(f"{name}: default {column.default!r} is not a choice")
        elif column.choices:
            problems.append(f"{name}: choices on a non-choice column")
    return problems


def row_size(columns: list[ListColumn]) -> dict:
    """Byte estimate per type (Appendix C) for the custom columns plus Title."""
    by_type: dict[str, dict] = {}
    for column in columns:
        entry = by_type.setdefault(column.sp_type, {"type": column.sp_type, "label": TYPE_LABELS[column.sp_type], "count": 0, "bytesEach": ROW_BYTES[column.sp_type]})
        entry["count"] += 1
    rows = sorted(by_type.values(), key=lambda e: -e["count"] * e["bytesEach"])
    for entry in rows:
        entry["subtotal"] = entry["count"] * entry["bytesEach"]
    total = sum(e["subtotal"] for e in rows)
    lookups = sum(1 for c in columns if c.sp_type == "User") + 2  # + Created By, Modified By
    return {"rows": rows, "columns": len(columns), "totalBytes": total, "usableBytes": USABLE_ROW_BYTES,
            "percentOfUsable": round(100 * total / USABLE_ROW_BYTES, 1), "lookupColumns": lookups, "lookupThreshold": LOOKUP_THRESHOLD}
