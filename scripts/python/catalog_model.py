#!/usr/bin/env python3
"""Shared model and helpers for the HAS competency catalog build scripts.

The catalog has three layers:

* the **master workbook** (owner-editable, local-only):
  ``docs/source/userInputs/<yyyy.mm.dd>_FullCompetencyListing.xlsx``, with the
  sheets ``Skills`` (one row per skill) and ``Structure`` (systems, topics and
  sub-topics);
* the **canonical catalog** (committed): ``src/data/catalog/vX.Y.Z_CompetencyCatalog.json``
  and ``.csv``;
* the **deliverables** generated from the canonical catalog: the SharePoint import
  workbook, the list schema, the provisioning script and the catalog reference page.

SharePoint column names follow decision D-019: ``<PascalCaseName>_<typeSuffix>``,
used as both display and internal name, at most 32 characters.

Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

SCHEMA_VERSION = 1
MASTER_GLOB = "*_FullCompetencyListing.xlsx"
MASTER_DIR = Path("docs") / "source" / "userInputs"
CATALOG_DIR = Path("src") / "data" / "catalog"
SP_LIST_TITLE = "HASCompetencyCatalog"
SP_TEXT_MAX = 255
SP_NOTE_MAX = 63999
SP_INTERNAL_NAME_MAX = 32

# --------------------------------------------------------------------------------------
# Vocabularies
# --------------------------------------------------------------------------------------

ROLES = [
    # code, display name, scope column, master/source token
    ("SCH", "Scheduler", "ScopeScheduler_bool", "Scheduler"),
    ("ENR", "Enrollment", "ScopeEnrollment_bool", "Enrollment"),
    ("AOD", "AOD", "ScopeAOD_bool", "AOD"),
    ("SUP", "Supervisor", "ScopeSupervisor_bool", "Supervisor"),
]
ROLE_ALL = ("ALL", "All staff (core competencies)", "ScopeAll_bool", "All")
ROLE_TOKEN_ALIASES = {
    "all": "All",
    "scheduler": "Scheduler",
    "schedulers": "Scheduler",
    "enrollment": "Enrollment",
    "aod": "AOD",
    "aods": "AOD",
    "supervisor": "Supervisor",
    "supervisors": "Supervisor",
}

# Verification method legend from the official form.
VERIFICATION_METHODS = [
    ("C", "Course/Class"),
    ("M", "Mandatory Review"),
    ("OB", "Observation"),
    ("D", "Demonstration"),
    ("V", "Verbalization"),
    ("T", "Test/Quiz"),
    ("DR", "Document Review"),
    ("O", "Other"),
    ("AV", "Audiovisual"),
    ("I", "Inservice"),
    ("N/R", "Not Applicable"),
]
VERIFICATION_NAMES = dict(VERIFICATION_METHODS)
COMPETENCY_CODES = [("C", "Competent"), ("NAT", "Needs Additional Training")]

# Query parameters that are functional and may be kept in published links (everything
# else, including personal identifiers and tracking parameters, is removed).
URL_PARAM_ALLOWLIST = {"id", "pub", "viewid", "folderid"}

# --------------------------------------------------------------------------------------
# Master workbook layout (human-friendly headers; owner-editable)
# --------------------------------------------------------------------------------------

MASTER_SKILL_HEADERS = [
    "Skill Key",
    "Response Index",
    "Target Role",
    "Software/System Name",
    "Competency Topic",
    "Sub-Topic",
    "Step #",
    "Competency Individual Activity/Skill",
    "Verification Method",
    "Supporting Document Link",
    "Supporting Document Label",
    "Active",
    "Added In Catalog",
    "Retired In Catalog",
    "Review Notes",
    "Source Row",
    "Official Form Section",
]
MASTER_STRUCTURE_HEADERS = [
    "System Code",
    "Software/System Name",
    "System Full Name",
    "System Order",
    "Topic Code",
    "Competency Topic",
    "Topic Order",
    "Sub-Topic Code",
    "Sub-Topic",
    "Sub-Topic Order",
]

SKILL_KEY_RE = re.compile(r"^[A-Z]{2,5}(?:-[A-Z]{2,4})?-\d{3}$")
TOPIC_CODE_RE = re.compile(r"^[A-Z]{2,5}(?:-[A-Z]{2,4})?$")
SUBTOPIC_CODE_RE = re.compile(r"^[A-Z]{2,5}(?:-[A-Z]{2,4})?\.\d{2}$")

# --------------------------------------------------------------------------------------
# SharePoint list columns (catalog) - typed developer names (D-019)
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SpColumn:
    name: str
    sp_type: str  # Text | Note | Number | Boolean | URL
    description: str
    required: bool = False
    indexed: bool = False
    unique: bool = False
    max_length: int | None = None
    used_by: str = "HTML, App"

    @property
    def type_label(self) -> str:
        return {
            "Text": "Single line of text",
            "Note": "Multiple lines of text (plain)",
            "Number": "Number",
            "Boolean": "Yes/No",
            "URL": "Hyperlink",
        }[self.sp_type]


CATALOG_COLUMNS: list[SpColumn] = [
    SpColumn("Title", "Text", "SkillKey: stable, never reused ID of the skill, e.g. CPRS-CON-003. Built-in column.", True, True, True, 255, "HTML, App, Flows"),
    SpColumn("ResponseIndex_num", "Number", "Position of the skill in the URL response string (1..N). Append-only, never reused.", True, True, True, None, "HTML, App"),
    SpColumn("SortOrder_num", "Number", "Global display order (gaps of 10).", True, True),
    SpColumn("StepNumber_num", "Number", "Step number within the topic (display).", True),
    SpColumn("SkillText_mtext", "Note", "Full activity/skill text; line breaks preserved.", True, max_length=SP_NOTE_MAX),
    SpColumn("SkillTextShort_text", "Text", "Display-safe text, at most 255 characters (ellipsis when shortened).", True, max_length=SP_TEXT_MAX),
    SpColumn("SystemCode_text", "Text", "Software/system code, e.g. CPRS.", True, True, max_length=SP_TEXT_MAX),
    SpColumn("SystemName_text", "Text", "Software/system name, e.g. CPRS.", True, max_length=SP_TEXT_MAX),
    SpColumn("SystemOrder_num", "Number", "Display order of the system.", True),
    SpColumn("TopicCode_text", "Text", "Topic code, e.g. CPRS-CON.", True, True, max_length=SP_TEXT_MAX),
    SpColumn("TopicName_text", "Text", "Competency topic name, e.g. CPRS: Consults.", True, max_length=SP_TEXT_MAX),
    SpColumn("TopicOrder_num", "Number", "Display order of the topic within the catalog.", True),
    SpColumn("SubtopicCode_text", "Text", "Sub-topic code, e.g. EPAS-REQ.04 (blank when the topic has no sub-topics).", max_length=SP_TEXT_MAX),
    SpColumn("SubtopicName_text", "Text", "Sub-topic name (blank when the topic has no sub-topics).", max_length=SP_TEXT_MAX),
    SpColumn("SubtopicOrder_num", "Number", "Display order of the sub-topic within its topic."),
    SpColumn("TargetRoles_text", "Text", "Readable role scope: All, or e.g. Enrollment; AOD; Supervisor.", True, max_length=SP_TEXT_MAX),
    SpColumn("ScopeAll_bool", "Boolean", "Yes when the skill is tagged All (core competency for every role).", True),
    SpColumn("ScopeScheduler_bool", "Boolean", "Yes when the skill is in scope for the Scheduler role.", True),
    SpColumn("ScopeEnrollment_bool", "Boolean", "Yes when the skill is in scope for the Enrollment role.", True),
    SpColumn("ScopeAOD_bool", "Boolean", "Yes when the skill is in scope for the AOD role.", True),
    SpColumn("ScopeSupervisor_bool", "Boolean", "Yes when the skill is in scope for the Supervisor role.", True),
    SpColumn("VerifyCodes_text", "Text", "Verification method codes, e.g. OB/D/V.", True, max_length=SP_TEXT_MAX),
    SpColumn("VerifyText_text", "Text", "Verification methods in words, e.g. Observation; Demonstration; Verbalization.", True, max_length=SP_TEXT_MAX),
    SpColumn("VerifyObservation_bool", "Boolean", "Yes when verified by observation (OB)."),
    SpColumn("VerifyDemonstration_bool", "Boolean", "Yes when verified by demonstration (D)."),
    SpColumn("VerifyVerbalization_bool", "Boolean", "Yes when verified by verbalization (V)."),
    SpColumn("SupportLink_url", "URL", "Sanitized supporting-document link (VA network) with a friendly description."),
    SpColumn("IsActive_bool", "Boolean", "No when the skill is retired (kept so older submissions still resolve).", True, True, used_by="HTML, App, Flows"),
    SpColumn("CatalogVersion_text", "Text", "Catalog version of the last update of this row, e.g. 2026.12.10.", True, max_length=SP_TEXT_MAX, used_by="App"),
    SpColumn("AddedInCatalog_text", "Text", "Catalog version in which the skill was introduced.", True, max_length=SP_TEXT_MAX, used_by="Reporting"),
    SpColumn("RetiredInCatalog_text", "Text", "Catalog version in which the skill was retired (blank while active).", max_length=SP_TEXT_MAX, used_by="Reporting"),
    SpColumn("SourceRow_num", "Number", "Row in the original 2026.12.10 listing (traceability).", used_by="Reporting"),
    SpColumn("SourceFormSection_text", "Text", "Matching section heading on the official checklist form.", max_length=SP_TEXT_MAX, used_by="Reporting"),
    SpColumn("ReviewNotes_mtext", "Note", "Cleanup notes and open review flags.", max_length=SP_NOTE_MAX, used_by="Owner"),
]
CATALOG_COLUMN_NAMES = [c.name for c in CATALOG_COLUMNS]

# --------------------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------------------


@dataclass
class System:
    code: str
    name: str
    full_name: str
    order: int


@dataclass
class Topic:
    code: str
    system: str
    name: str
    order: int


@dataclass
class Subtopic:
    code: str
    topic: str
    name: str
    order: int


@dataclass
class Skill:
    key: str
    index: int
    system_name: str
    topic_name: str
    subtopic_name: str
    step: float
    text: str
    target_roles: str
    verification: str
    link: str = ""
    link_label: str = ""
    active: bool = True
    added_in: str = ""
    retired_in: str = ""
    review_notes: str = ""
    source_row: int | None = None
    form_section: str = ""
    # resolved during validation
    topic_code: str = ""
    subtopic_code: str = ""
    step_number: int = 0
    sort_order: int = 0


@dataclass
class Catalog:
    catalog_version: str
    systems: list[System] = field(default_factory=list)
    topics: list[Topic] = field(default_factory=list)
    subtopics: list[Subtopic] = field(default_factory=list)
    skills: list[Skill] = field(default_factory=list)
    source_file: str = ""


class CatalogError(Exception):
    """Raised when the master workbook or catalog is invalid."""


# --------------------------------------------------------------------------------------
# Paths and files
# --------------------------------------------------------------------------------------


def find_repo_root(start: Path | None = None) -> Path:
    start = (start or Path(__file__)).resolve()
    for candidate in [start, *start.parents]:
        if (candidate / "VERSION").is_file():
            return candidate
    raise CatalogError("Repository root not found (no VERSION file above this script).")


def project_version(root: Path) -> str:
    value = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise CatalogError(f"VERSION value {value!r} is not MAJOR.MINOR.PATCH.")
    return value


def version_tuple(value: str) -> tuple[int, int, int]:
    major, minor, patch = (int(p) for p in value.split("."))
    return major, minor, patch


def ensure_inside(root: Path, path: Path) -> Path:
    resolved = path.resolve()
    root = root.resolve()
    if resolved != root and root not in resolved.parents:
        raise CatalogError(f"Refusing to write outside the repository: {resolved}")
    return resolved


def write_text(root: Path, path: Path, text: str, bom: bool = False) -> Path:
    target = ensure_inside(root, path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = text.replace("\r\n", "\n")
    with open(target, "w", encoding="utf-8-sig" if bom else "utf-8", newline="\n") as handle:
        handle.write(data)
    return target


def find_master(root: Path) -> Path:
    folder = root / MASTER_DIR
    candidates = sorted(folder.glob(MASTER_GLOB)) if folder.is_dir() else []
    candidates = [c for c in candidates if re.match(r"^\d{4}\.\d{2}\.\d{2}_", c.name)]
    if not candidates:
        raise CatalogError(f"No master workbook found ({MASTER_DIR / MASTER_GLOB}). It is local-only.")
    return candidates[-1]


def catalog_version_from_name(path: Path) -> str:
    match = re.match(r"^(\d{4}\.\d{2}\.\d{2})_", path.name)
    if not match:
        raise CatalogError(f"Master file name {path.name!r} has no yyyy.mm.dd_ prefix.")
    return match.group(1)


def latest_catalog_json(root: Path) -> Path | None:
    folder = root / CATALOG_DIR
    found = []
    for path in folder.glob("v*_CompetencyCatalog.json") if folder.is_dir() else []:
        match = re.match(r"^v(\d+\.\d+\.\d+)_", path.name)
        if match:
            found.append((version_tuple(match.group(1)), path))
    return max(found)[1] if found else None


def normalize_xlsx(path: Path, when: datetime) -> None:
    """Rewrite an .xlsx so its bytes are deterministic (fixed zip timestamps and order)."""
    with zipfile.ZipFile(path) as source:
        entries = [(info.filename, source.read(info.filename)) for info in source.infolist()]
    stamp = (when.year, when.month, when.day, 0, 0, 0)
    iso = when.strftime("%Y-%m-%dT00:00:00Z").encode("ascii")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as target:
        for name, data in entries:
            if name == "docProps/core.xml":
                # openpyxl stamps 'modified' with the current time on save; pin it for reproducible bytes.
                data = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)", rb"\g<1>" + iso + rb"\g<2>", data)
            info = zipfile.ZipInfo(name, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            target.writestr(info, data)
    payload = buffer.getvalue()
    for attempt in range(1, 6):
        try:
            path.write_bytes(payload)
            return
        except PermissionError:
            # Network shares can briefly hold the handle openpyxl just released.
            if attempt == 5:
                raise
            time.sleep(attempt)


# --------------------------------------------------------------------------------------
# Text, role, verification and link helpers
# --------------------------------------------------------------------------------------


def clean_text(value: object) -> str:
    """Trim, collapse runs of spaces/tabs, normalize line breaks and bullet lines."""
    text = "" if value is None else str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines = []
    for line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", line).strip()
        line = re.sub(r"^•\s*", "• ", line)
        if line:
            lines.append(line)
    return "\n".join(lines)


def short_text(text: str, limit: int = SP_TEXT_MAX) -> str:
    flat = re.sub(r"\s*\n\s*", " ", text).strip()
    if len(flat) <= limit:
        return flat
    cut = flat[: limit - 1]
    space = cut.rfind(" ")
    if space > limit * 0.6:
        cut = cut[:space]
    return cut.rstrip(" ,;:-–") + "…"


def normalize_roles(value: str) -> str:
    """Return the readable, normalized role scope (e.g. 'All', 'Enrollment; AOD; Supervisor')."""
    tokens = [t.strip() for t in re.split(r"[;,/]", value or "") if t.strip()]
    mapped = []
    for token in tokens:
        canonical = ROLE_TOKEN_ALIASES.get(token.lower())
        if not canonical:
            raise CatalogError(f"Unknown role token {token!r} in {value!r}.")
        if canonical not in mapped:
            mapped.append(canonical)
    if not mapped:
        raise CatalogError("Target role is blank.")
    if "All" in mapped:
        return "All"
    order = [r[3] for r in ROLES]
    return "; ".join(sorted(mapped, key=order.index))


def role_scope(target_roles: str) -> dict[str, bool]:
    """Effective scope flags (All expands to every role)."""
    normalized = normalize_roles(target_roles)
    tokens = {t.strip() for t in normalized.split(";")}
    is_all = normalized == "All"
    scope = {ROLE_ALL[2]: is_all}
    for _code, _name, column, token in ROLES:
        scope[column] = is_all or token in tokens
    return scope


def normalize_verification(value: str) -> str:
    """Return verification codes joined with '/', in legend order (e.g. 'OB/D/V')."""
    raw = (value or "").strip()
    if not raw:
        return ""
    words = {
        "observation": "OB", "ob": "OB",
        "demonstration": "D", "demonstrate": "D", "d": "D",
        "verbalization": "V", "verbalize": "V", "v": "V",
        "course/class": "C", "course": "C", "class": "C", "c": "C",
        "mandatory review": "M", "m": "M",
        "test/quiz": "T", "test": "T", "quiz": "T", "t": "T",
        "document review": "DR", "dr": "DR",
        "other": "O", "o": "O",
        "audiovisual": "AV", "av": "AV",
        "inservice": "I", "i": "I",
        "not applicable": "N/R", "n/r": "N/R", "n/a": "N/R",
    }
    parts = [p.strip().lower() for p in re.split(r"[;/,]", raw) if p.strip()]
    if raw.upper() == "N/R":
        parts = ["n/r"]
    codes = []
    for part in parts:
        code = words.get(part)
        if not code:
            raise CatalogError(f"Unknown verification method {part!r} in {value!r}.")
        if code not in codes:
            codes.append(code)
    order = [c for c, _ in VERIFICATION_METHODS]
    return "/".join(sorted(codes, key=order.index))


def verification_words(codes: str) -> str:
    return "; ".join(VERIFICATION_NAMES[c] for c in codes.split("/") if c)


def sanitize_url(url: str) -> str:
    """Keep scheme, host, path and allowlisted functional parameters; drop everything else."""
    url = (url or "").strip()
    if not url or url.lower() == "n/a":
        return ""
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        raise CatalogError(f"Not an absolute http(s) URL: {url!r}")
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() in URL_PARAM_ALLOWLIST]
    query = urlencode(kept, quote_via=quote, safe="")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, query, ""))


# --------------------------------------------------------------------------------------
# Loading and validating the master workbook
# --------------------------------------------------------------------------------------


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _read_table(sheet, headers: list[str]) -> list[dict[str, object]]:
    rows = sheet.iter_rows(values_only=True)
    try:
        header_row = [(_cell(h)) for h in next(rows)]
    except StopIteration:
        raise CatalogError(f"Sheet {sheet.title!r} is empty.")
    missing = [h for h in headers if h not in header_row]
    if missing:
        raise CatalogError(f"Sheet {sheet.title!r} is missing columns: {', '.join(missing)}")
    index = {h: header_row.index(h) for h in headers}
    out = []
    for number, row in enumerate(rows, start=2):
        values = list(row) + [None] * (len(header_row) - len(row))
        record = {h: values[i] for h, i in index.items()}
        if all(_cell(v) == "" for v in record.values()):
            continue
        record["_row"] = number
        out.append(record)
    return out


def _as_int(value: object, what: str, row: int) -> int:
    text = _cell(value)
    if not re.fullmatch(r"\d+", text):
        raise CatalogError(f"Row {row}: {what} must be a whole number (got {text!r}).")
    return int(text)


def _as_bool(value: object, row: int) -> bool:
    if isinstance(value, bool):
        return value
    text = _cell(value).lower()
    if text in ("yes", "y", "true", "1"):
        return True
    if text in ("no", "n", "false", "0"):
        return False
    raise CatalogError(f"Row {row}: Active must be Yes or No (got {text!r}).")


def load_master(path: Path) -> Catalog:
    import openpyxl  # local import keeps the module importable without openpyxl

    workbook = openpyxl.load_workbook(path, data_only=True)
    for sheet_name in ("Skills", "Structure"):
        if sheet_name not in workbook.sheetnames:
            raise CatalogError(f"{path.name}: sheet {sheet_name!r} not found.")
    catalog = Catalog(catalog_version=catalog_version_from_name(path), source_file=path.name)

    systems: dict[str, System] = {}
    topics: dict[str, Topic] = {}
    subtopics: dict[str, Subtopic] = {}
    for rec in _read_table(workbook["Structure"], MASTER_STRUCTURE_HEADERS):
        row = rec["_row"]
        scode, tcode, stcode = _cell(rec["System Code"]), _cell(rec["Topic Code"]), _cell(rec["Sub-Topic Code"])
        if not re.fullmatch(r"[A-Z]{2,5}", scode):
            raise CatalogError(f"Structure row {row}: invalid System Code {scode!r}.")
        if not TOPIC_CODE_RE.fullmatch(tcode) or not tcode.startswith(scode):
            raise CatalogError(f"Structure row {row}: invalid Topic Code {tcode!r} for system {scode}.")
        system = System(scode, _cell(rec["Software/System Name"]), _cell(rec["System Full Name"]), _as_int(rec["System Order"], "System Order", row))
        if scode in systems and systems[scode] != system:
            raise CatalogError(f"Structure row {row}: system {scode} is defined inconsistently.")
        systems[scode] = system
        topic = Topic(tcode, scode, _cell(rec["Competency Topic"]), _as_int(rec["Topic Order"], "Topic Order", row))
        if tcode in topics and topics[tcode] != topic:
            raise CatalogError(f"Structure row {row}: topic {tcode} is defined inconsistently.")
        topics[tcode] = topic
        if stcode:
            if not SUBTOPIC_CODE_RE.fullmatch(stcode) or not stcode.startswith(tcode + "."):
                raise CatalogError(f"Structure row {row}: invalid Sub-Topic Code {stcode!r}.")
            sub = Subtopic(stcode, tcode, _cell(rec["Sub-Topic"]), _as_int(rec["Sub-Topic Order"], "Sub-Topic Order", row))
            if stcode in subtopics:
                raise CatalogError(f"Structure row {row}: duplicate Sub-Topic Code {stcode}.")
            subtopics[stcode] = sub

    catalog.systems = sorted(systems.values(), key=lambda s: (s.order, s.code))
    catalog.topics = sorted(topics.values(), key=lambda t: (systems[t.system].order, t.order, t.code))
    catalog.subtopics = sorted(subtopics.values(), key=lambda s: (s.topic, s.order))

    for rec in _read_table(workbook["Skills"], MASTER_SKILL_HEADERS):
        row = rec["_row"]
        key, idx = _cell(rec["Skill Key"]), _cell(rec["Response Index"])
        if not key or not idx:
            raise CatalogError(
                f"Skills row {row}: Skill Key and Response Index are required. New skills need the next free "
                "Response Index and the next number in their topic (keys are never reused)."
            )
        step_text = _cell(rec["Step #"])
        try:
            step = float(step_text)
        except ValueError:
            raise CatalogError(f"Skills row {row}: Step # must be a number (got {step_text!r}).")
        source_row = _cell(rec["Source Row"])
        catalog.skills.append(
            Skill(
                key=key,
                index=_as_int(idx, "Response Index", row),
                system_name=_cell(rec["Software/System Name"]),
                topic_name=_cell(rec["Competency Topic"]),
                subtopic_name=_cell(rec["Sub-Topic"]),
                step=step,
                text=clean_text(rec["Competency Individual Activity/Skill"]),
                target_roles=_cell(rec["Target Role"]),
                verification=_cell(rec["Verification Method"]),
                link=_cell(rec["Supporting Document Link"]),
                link_label=_cell(rec["Supporting Document Label"]),
                active=_as_bool(rec["Active"], row),
                added_in=_cell(rec["Added In Catalog"]),
                retired_in=_cell(rec["Retired In Catalog"]),
                review_notes=clean_text(rec["Review Notes"]),
                source_row=int(source_row) if source_row.isdigit() else None,
                form_section=_cell(rec["Official Form Section"]),
            )
        )
    resolve_and_validate(catalog)
    return catalog


def resolve_and_validate(catalog: Catalog) -> None:
    """Resolve codes, compute display order and check every catalog invariant."""
    errors: list[str] = []
    systems = {s.code: s for s in catalog.systems}
    topic_by_name = {(systems[t.system].name, t.name): t for t in catalog.topics}
    sub_by_name = {(s.topic, s.name): s for s in catalog.subtopics}
    seen_keys: dict[str, int] = {}
    seen_index: dict[int, str] = {}
    for skill in catalog.skills:
        where = f"Skill {skill.key or '?'}"
        if not SKILL_KEY_RE.fullmatch(skill.key):
            errors.append(f"{where}: invalid Skill Key format (expected e.g. CPRS-CON-003).")
        if skill.key in seen_keys:
            errors.append(f"{where}: duplicate Skill Key.")
        seen_keys[skill.key] = skill.index
        if skill.index < 1:
            errors.append(f"{where}: Response Index must be >= 1.")
        if skill.index in seen_index:
            errors.append(f"{where}: Response Index {skill.index} already used by {seen_index[skill.index]}.")
        seen_index[skill.index] = skill.key
        topic = topic_by_name.get((skill.system_name, skill.topic_name))
        if not topic:
            errors.append(f"{where}: system/topic {skill.system_name!r} / {skill.topic_name!r} is not in the Structure sheet.")
            continue
        skill.topic_code = topic.code
        if not skill.key.startswith(topic.code + "-"):
            # Keys never change, so a moved skill keeps its old prefix; only warn via notes.
            pass
        if skill.subtopic_name:
            sub = sub_by_name.get((topic.code, skill.subtopic_name))
            if not sub:
                errors.append(f"{where}: sub-topic {skill.subtopic_name!r} is not defined for topic {topic.code}.")
            else:
                skill.subtopic_code = sub.code
        try:
            skill.target_roles = normalize_roles(skill.target_roles)
        except CatalogError as exc:
            errors.append(f"{where}: {exc}")
        try:
            skill.verification = normalize_verification(skill.verification)
            if not skill.verification:
                errors.append(f"{where}: verification method is blank.")
        except CatalogError as exc:
            errors.append(f"{where}: {exc}")
        try:
            clean = sanitize_url(skill.link)
            if clean != skill.link and skill.link:
                errors.append(f"{where}: link is not sanitized (expected {clean}).")
        except CatalogError as exc:
            errors.append(f"{where}: {exc}")
        if not skill.text:
            errors.append(f"{where}: skill text is blank.")
        if len(skill.text) > SP_NOTE_MAX:
            errors.append(f"{where}: skill text exceeds {SP_NOTE_MAX} characters.")
        if not skill.active and not skill.retired_in:
            errors.append(f"{where}: retired skills need 'Retired In Catalog'.")
        if not skill.added_in:
            skill.added_in = catalog.catalog_version
    if errors:
        raise CatalogError("Catalog validation failed:\n  - " + "\n  - ".join(errors))

    # Display order: system order, topic order, sub-topic order, step, response index.
    topic_rank = {t.code: (systems[t.system].order, t.order) for t in catalog.topics}
    sub_rank = {s.code: s.order for s in catalog.subtopics}
    catalog.skills.sort(key=lambda s: (topic_rank[s.topic_code], sub_rank.get(s.subtopic_code, 0), s.step, s.index))
    step_counter: dict[str, int] = {}
    for position, skill in enumerate(catalog.skills, start=1):
        step_counter[skill.topic_code] = step_counter.get(skill.topic_code, 0) + 1
        skill.step_number = step_counter[skill.topic_code]
        skill.sort_order = position * 10


# --------------------------------------------------------------------------------------
# Canonical representation
# --------------------------------------------------------------------------------------


def skill_roles(skill: Skill) -> list[str]:
    scope = role_scope(skill.target_roles)
    return [code for code, _n, column, _t in ROLES if scope[column]]


def catalog_content(catalog: Catalog) -> dict:
    """The hashed content of the catalog (excludes build metadata)."""
    counts_by_topic: dict[str, int] = {}
    for s in catalog.skills:
        counts_by_topic[s.topic_code] = counts_by_topic.get(s.topic_code, 0) + 1
    return {
        "roles": [{"code": c, "name": n, "scopeColumn": col} for c, n, col, _t in ROLES]
        + [{"code": ROLE_ALL[0], "name": ROLE_ALL[1], "scopeColumn": ROLE_ALL[2]}],
        "verificationMethods": [{"code": c, "name": n} for c, n in VERIFICATION_METHODS],
        "competencyCodes": [{"code": c, "name": n} for c, n in COMPETENCY_CODES],
        "systems": [{"code": s.code, "name": s.name, "fullName": s.full_name, "order": s.order} for s in catalog.systems],
        "topics": [
            {"code": t.code, "system": t.system, "name": t.name, "order": t.order, "skillCount": counts_by_topic.get(t.code, 0)}
            for t in catalog.topics
        ],
        "subtopics": [{"code": s.code, "topic": s.topic, "name": s.name, "order": s.order} for s in catalog.subtopics],
        "skills": [
            {
                "key": s.key,
                "index": s.index,
                "topic": s.topic_code,
                "subtopic": s.subtopic_code or None,
                "step": s.step_number,
                "sort": s.sort_order,
                "text": s.text,
                "targetRoles": s.target_roles,
                "scopeAll": s.target_roles == "All",
                "roles": skill_roles(s),
                "verification": s.verification,
                "link": s.link or None,
                "linkLabel": s.link_label or None,
                "active": s.active,
                "addedIn": s.added_in,
                "retiredIn": s.retired_in or None,
                "sourceRow": s.source_row,
                "formSection": s.form_section or None,
                "reviewNotes": s.review_notes or None,
            }
            for s in catalog.skills
        ],
    }


def content_hash(content: dict) -> str:
    canonical = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def catalog_document(catalog: Catalog, project_ver: str) -> dict:
    content = catalog_content(catalog)
    active = [s for s in catalog.skills if s.active]
    by_role = {code: sum(1 for s in active if code in skill_roles(s)) for code, *_ in ROLES}
    by_role[ROLE_ALL[0]] = sum(1 for s in active if s.target_roles == "All")
    document = {
        "schemaVersion": SCHEMA_VERSION,
        "catalogVersion": catalog.catalog_version,
        "catalogHash": content_hash(content),
        "projectVersion": project_ver,
        "generator": "scripts/python/build_catalog.py",
        "counts": {
            "systems": len(catalog.systems),
            "topics": len(catalog.topics),
            "subtopics": len(catalog.subtopics),
            "skills": len(catalog.skills),
            "activeSkills": len(active),
            "maxResponseIndex": max((s.index for s in catalog.skills), default=0),
            "activeSkillsByRole": by_role,
        },
    }
    document.update(content)
    return document


def load_catalog_json(path: Path) -> dict:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schemaVersion") != SCHEMA_VERSION:
        raise CatalogError(f"{path.name}: unsupported schemaVersion {document.get('schemaVersion')!r}.")
    content = {k: document[k] for k in ("roles", "verificationMethods", "competencyCodes", "systems", "topics", "subtopics", "skills")}
    if content_hash(content) != document.get("catalogHash"):
        raise CatalogError(f"{path.name}: catalogHash does not match the content (file edited by hand?).")
    return document


def sp_row(document: dict, skill: dict) -> dict:
    """SharePoint column values (typed names) for one canonical skill."""
    topics = {t["code"]: t for t in document["topics"]}
    systems = {s["code"]: s for s in document["systems"]}
    subs = {s["code"]: s for s in document["subtopics"]}
    topic = topics[skill["topic"]]
    system = systems[topic["system"]]
    sub = subs.get(skill["subtopic"]) if skill["subtopic"] else None
    scope = role_scope(skill["targetRoles"])
    codes = skill["verification"].split("/")
    return {
        "Title": skill["key"],
        "ResponseIndex_num": skill["index"],
        "SortOrder_num": skill["sort"],
        "StepNumber_num": skill["step"],
        "SkillText_mtext": skill["text"],
        "SkillTextShort_text": short_text(skill["text"]),
        "SystemCode_text": system["code"],
        "SystemName_text": system["name"],
        "SystemOrder_num": system["order"],
        "TopicCode_text": topic["code"],
        "TopicName_text": topic["name"],
        "TopicOrder_num": topic["order"],
        "SubtopicCode_text": sub["code"] if sub else "",
        "SubtopicName_text": sub["name"] if sub else "",
        "SubtopicOrder_num": sub["order"] if sub else None,
        "TargetRoles_text": skill["targetRoles"],
        "ScopeAll_bool": scope[ROLE_ALL[2]],
        "ScopeScheduler_bool": scope["ScopeScheduler_bool"],
        "ScopeEnrollment_bool": scope["ScopeEnrollment_bool"],
        "ScopeAOD_bool": scope["ScopeAOD_bool"],
        "ScopeSupervisor_bool": scope["ScopeSupervisor_bool"],
        "VerifyCodes_text": skill["verification"],
        "VerifyText_text": verification_words(skill["verification"]),
        "VerifyObservation_bool": "OB" in codes,
        "VerifyDemonstration_bool": "D" in codes,
        "VerifyVerbalization_bool": "V" in codes,
        "SupportLink_url": skill["link"] or "",
        "IsActive_bool": skill["active"],
        "CatalogVersion_text": document["catalogVersion"],
        "AddedInCatalog_text": skill["addedIn"],
        "RetiredInCatalog_text": skill["retiredIn"] or "",
        "SourceRow_num": skill["sourceRow"],
        "SourceFormSection_text": skill["formSection"] or "",
        "ReviewNotes_mtext": skill["reviewNotes"] or "",
    }


def csv_text(rows: list[dict], columns: list[str]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("TRUE" if v is True else "FALSE" if v is False else "" if v is None else v) for k, v in row.items()})
    return buffer.getvalue()


def check_column_names() -> list[str]:
    """Return problems with the catalog column names (D-019)."""
    problems = []
    for column in CATALOG_COLUMNS:
        if len(column.name) > SP_INTERNAL_NAME_MAX:
            problems.append(f"{column.name}: longer than {SP_INTERNAL_NAME_MAX} characters")
        if column.name != "Title" and not re.fullmatch(r"[A-Z][A-Za-z0-9]*_(text|mtext|html|num|bool|date|dt|choice|choices|person|url|lookup)", column.name):
            problems.append(f"{column.name}: does not follow <PascalCaseName>_<typeSuffix>")
    return problems
