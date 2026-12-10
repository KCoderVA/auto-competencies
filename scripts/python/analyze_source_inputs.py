#!/usr/bin/env python3
"""Profile and reconcile the local-only competency source inputs.

Reads the original (git-ignored) source files in ``docs/source/userInputs/``:

* ``2026.12.10_FullCompetencyListing.xlsx`` (authoritative listing)
* ``2026.12.10_FullCompetencyListing.csv``  (CSV twin; encoding check only)
* ``Official_Competency_Checklist_Form.docx`` (official form)

and prints a Markdown data-profile report: counts, role scoping, system/topic
groups, unlabeled sub-sections (step numbers that restart), verification-method
formats, text-quality findings, a redacted link inventory and an xlsx-to-docx
text reconciliation.

Privacy: every string printed by this script passes through ``redact()``, which
removes e-mail addresses and URL query strings, so the report is safe to paste
into public documentation. The script never writes anything except the optional
``--out`` file, and it never modifies the source inputs.

Usage (from the repository root)::

    py -3 scripts/python/analyze_source_inputs.py
    py -3 scripts/python/analyze_source_inputs.py --out local/source-profile.md

Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
"""

from __future__ import annotations

import argparse
import collections
import difflib
import hashlib
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import openpyxl
    import docx  # python-docx
except ImportError as exc:  # pragma: no cover - environment guidance only
    sys.exit(
        f"Missing dependency: {exc.name}. Install with: "
        "py -3 -m pip install -r scripts/python/requirements.txt"
    )

XLSX_NAME = "2026.12.10_FullCompetencyListing.xlsx"
CSV_NAME = "2026.12.10_FullCompetencyListing.csv"
DOCX_NAME = "Official_Competency_Checklist_Form.docx"

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+(?:@|%40)[A-Za-z0-9.-]+\.[A-Za-z]{2,}", re.I)
URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
SKILL_VERB_RE = re.compile(
    r"^(demonstrate|identify|verbalize|explain|describe|locate|navigate|log|define|"
    r"what|how|show|access|review|create|use|list|state|discuss)\b",
    re.I,
)

# Official-form (docx) section headings mapped to the xlsx (system, topic) pair.
# Headings that are not listed here are treated as sub-headings of the current section.
DOCX_SECTION_MAP: dict[str, tuple[str, str]] = {
    "computer software options": ("Desktop Computer", "Computer Software Options"),
    "vista task: scheduling & appointment management": ("VistA", "VistA Task: Scheduling & Appointment Management"),
    "vista task: pulling reports": ("VistA", "VistA Task: Pulling Reports"),
    "cprs: cover sheet": ("CPRS", "CPRS: Cover Sheet"),
    "cprs: problems": ("CPRS", "CPRS: Problems"),
    "cprs: meds": ("CPRS", "CPRS: Meds"),
    "cprs: orders": ("CPRS", "CPRS: Orders"),
    "cprs: notes": ("CPRS", "CPRS: Notes"),
    "cprs: consults": ("CPRS", "CPRS: Consults"),
    "cprs: surgery": ("CPRS", "CPRS: Surgery"),
    "cprs: d/c summ": ("CPRS", "CPRS: D/C Summ"),
    "cprs: labs": ("CPRS", "CPRS: Labs"),
    "cprs: reports": ("CPRS", "CPRS: Reports"),
    "secure message": ("Secure Messenger", "Secure Message"),
    "integrated scheduling solution (iss)": ("ISS", "Integrated Scheduling Solution"),
    "consult tracking manager (ctm)": ("CTM", "Consult Tracking Manager"),
    "biopoint patient identification (pi) wristband system": ("Biopoint", "Biopoint Patient Identification Wristband System"),
    "vetext": ("VEText", "VEText"),
    "audiocare": ("AudioCARE", "AudioCARE"),
    "enrollment system (es)": ("ES", "Enrollment System"),
    "audits and audit feedback": ("Audits", "Scheduling Audits & Feedback"),
    "vha publications": ("Policies", "Directives, Policies, & Publications"),
    "power bi (power business intelligence)": ("Power BI", "Power BI"),
    "vha support services center (vssc)": ("VSSC", "VHA Support Services Center"),
    "cisco unified intelligence center / finesse": ("Cisco", "Cisco Finesse/Unified Intelligence Center"),
    "microsoft outlook": ("Desktop Computer", "Microsoft Outlook"),
    "microsoft teams": ("Desktop Computer", "Microsoft Teams"),
    "vatas \u2013 va time & attendance": ("VATAS", "VA Time & Attendance System"),
    "has smess board form": ("SMESS", "Tiered Huddle/SMESS Board"),
    "hrsmart": ("HR Smart", "HR Smart"),
    "pats-rs": ("PATS-R", "Patient Advocate Tracking System - Replacement"),
    "epas": ("ePAS", "Electronic Permissions Access System"),
    "piv sponsor": ("PIV", "USAccess PIV Portal"),
    "t&l labor mapping": ("Labor Mapping", "Time & Leave Labor Mapping System"),
    "knowledge of definition": ("Key Definitions", "Key Terms, Phrases, & Definitions"),
    "vha eps (external provider scheduling)": ("EPS", "External Provider Scheduling System"),
    "epas information within yourit": ("ePAS", "Electronic Permissions Access System"),
    "epas: electronic permission access system": ("ePAS", "Electronic Permissions Access System"),
}

KNOWN_TYPO_PATTERNS = {
    r"\bAudiCARE\b": "AudioCARE",
    r"Left Hand Side Pain\b": "Left Hand Side Pane",
}


def redact(value: object) -> str:
    """Return a printable string with e-mails and URL query strings removed."""
    text = "" if value is None else str(value)

    def _url(match: re.Match[str]) -> str:
        url = match.group(0)
        base, sep, _query = url.partition("?")
        return base + ("?[query-redacted]" if sep else "")

    text = URL_RE.sub(_url, text)
    return EMAIL_RE.sub("[email-redacted]", text)


def md_cell(value: object, limit: int = 90) -> str:
    text = redact(value).replace("\r", " ").replace("\n", " \u23ce ").replace("|", "\\|").strip()
    text = re.sub(r"\s{2,}", " ", text)
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def norm(text: object) -> str:
    """Normalize skill text for matching between the xlsx and the docx."""
    value = str(text or "").lower().replace("verbalize;", "verbalize")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def sha256_short(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:12]


def find_repo_root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / "VERSION").is_file():
            return candidate
    raise SystemExit("Could not find the repository root (no VERSION file above this script).")


@dataclass
class XRow:
    row: int  # 1-based worksheet row number
    role: str
    system: str
    topic: str
    step: str
    skill: str
    verification: str
    code: str
    link: str

    @property
    def is_header(self) -> bool:
        return self.step.strip().lower() == "n/a"


@dataclass
class DRow:
    index: int  # 0-based data-row index within the Part 1 table (header excluded)
    text: str
    verification: str
    code: str
    is_heading: bool = False
    section: str = ""
    subsection: str = ""


@dataclass
class Report:
    lines: list[str] = field(default_factory=list)

    def h(self, level: int, title: str) -> None:
        self.lines += ["", "#" * level + " " + title, ""]

    def p(self, text: str = "") -> None:
        self.lines.append(text)

    def table(self, header: list[str], rows: list[list[object]]) -> None:
        self.lines.append("| " + " | ".join(header) + " |")
        self.lines.append("|" + "|".join("---" for _ in header) + "|")
        for row in rows:
            self.lines.append("| " + " | ".join(md_cell(c) for c in row) + " |")

    def text(self) -> str:
        return "\n".join(self.lines).strip() + "\n"


def cell_str(value: object) -> str:
    return "" if value is None else str(value)


def load_xlsx(path: Path) -> list[XRow]:
    sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
    rows: list[XRow] = []
    for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        values = list(values) + [None] * (8 - len(values))
        if all(v in (None, "") for v in values[:8]):
            continue
        rows.append(XRow(number, *[cell_str(v) for v in values[:8]]))
    return rows


def unique_cells(row) -> list[str]:
    out, previous = [], None
    for cell in row.cells:
        if cell._tc is previous:  # merged cell continuation
            continue
        previous = cell._tc
        out.append(cell.text.strip())
    return out


def load_docx(path: Path):
    document = docx.Document(path)
    header_text = [p.text.strip() for s in document.sections for p in s.header.paragraphs if p.text.strip()]
    footer_text = [p.text.strip() for s in document.sections for p in s.footer.paragraphs if p.text.strip()]
    paragraphs = [(p.style.name, p.text.strip()) for p in document.paragraphs if p.text.strip()]
    tables = document.tables
    part1 = max(tables, key=lambda t: len(t.rows))
    drows: list[DRow] = []
    section = subsection = ""
    for index, row in enumerate(part1.rows[1:]):
        cells = unique_cells(row) + ["", "", ""]
        text, verification, code = cells[0], cells[1], cells[2]
        item = DRow(index, text, verification, code)
        key = text.strip().lower()
        if not verification and not SKILL_VERB_RE.match(text):
            item.is_heading = True
            if key in DOCX_SECTION_MAP:
                section, subsection = text, ""
            else:
                subsection = text
        item.section, item.subsection = section, subsection
        drows.append(item)
    other_tables = [
        {"rows": len(t.rows), "cols": len(t.columns), "first_row": unique_cells(t.rows[0])}
        for t in tables
        if t is not part1
    ]
    return header_text, footer_text, paragraphs, drows, other_tables


def verification_codes(raw: str) -> str:
    mapping = {"observation": "OB", "demonstration": "D", "verbalize": "V", "verbalization": "V"}
    parts = [p.strip().lower() for p in raw.replace("/", ";").split(";") if p.strip()]
    codes = [mapping.get(p, p.upper()) for p in parts if p not in ("n/a",)]
    return "/".join(codes) if codes else ("n/a" if raw.strip().lower() == "n/a" else "(blank)")


def analyze(root: Path) -> str:
    src = root / "docs" / "source" / "userInputs"
    xlsx_path, csv_path, docx_path = src / XLSX_NAME, src / CSV_NAME, src / DOCX_NAME
    for required in (xlsx_path, docx_path):
        if not required.is_file():
            raise SystemExit(f"Missing local-only input: {required.relative_to(root)}")

    xrows = load_xlsx(xlsx_path)
    skills = [r for r in xrows if not r.is_header]
    headers = [r for r in xrows if r.is_header]
    header_text, footer_text, paragraphs, drows, other_tables = load_docx(docx_path)
    ditems = [d for d in drows if not d.is_heading]

    rep = Report()
    rep.p("<!-- Generated by scripts/python/analyze_source_inputs.py - do not edit by hand. -->")
    rep.h(1, "Source input data profile (generated)")

    rep.h(2, "1. Inputs analysed")
    inputs = [[p.name, f"{p.stat().st_size:,}", sha256_short(p)] for p in (xlsx_path, csv_path, docx_path) if p.is_file()]
    rep.table(["File (local-only)", "Bytes", "SHA-256 (first 12)"], inputs)

    rep.h(2, "2. Spreadsheet profile")
    rep.table(
        ["Metric", "Value"],
        [
            ["Data rows (excluding header row)", len(xrows)],
            ["Topic header rows (Step # = n/a)", len(headers)],
            ["Skill rows", len(skills)],
            ["Distinct systems", len({r.system for r in xrows})],
            ["Distinct topics", len({r.topic for r in xrows})],
            ["Distinct role-scope values", len({r.role for r in xrows})],
            ["Distinct skill texts", len({r.skill for r in skills})],
        ],
    )

    rep.h(2, "3. Role scoping")
    role_counts = collections.Counter(r.role for r in xrows)
    rep.table(["Target Role value", "Rows", "Skill rows"], [[k, v, sum(1 for s in skills if s.role == k)] for k, v in role_counts.most_common()])
    roles = sorted({t.strip() for r in xrows for t in r.role.split(";") if t.strip()})
    rep.p("")
    rep.p("Distinct role tokens: " + ", ".join(roles))
    odd = [r for r in xrows if r.role not in ("All", "Supervisors;")]
    if odd:
        rep.p("")
        rep.p("Rows with uncommon role scopes:")
        rep.p("")
        rep.table(["Row", "Role", "System", "Topic", "Step", "Skill"], [[r.row, r.role, r.system, r.topic, r.step, r.skill] for r in odd])

    rep.h(2, "4. Systems and topics")
    groups: "collections.OrderedDict[tuple[str, str], list[XRow]]" = collections.OrderedDict()
    for r in xrows:
        groups.setdefault((r.system, r.topic), []).append(r)
    group_rows = []
    for (system, topic), members in groups.items():
        sk = [m for m in members if not m.is_header]
        group_rows.append(
            [
                members[0].row,
                system,
                topic,
                len(sk),
                sum(m.is_header for m in members),
                max((len(m.skill) for m in sk), default=0),
                sum("\n" in m.skill for m in sk),
                "; ".join(f"{k} x{v}" for k, v in collections.Counter(m.role for m in members).items()),
            ]
        )
    rep.table(["First row", "System", "Topic", "Skills", "Header rows", "Max chars", "Multi-line", "Role scopes"], group_rows)

    rep.h(2, "5. Step numbers that restart (unlabeled sub-sections)")
    docx_by_norm: dict[str, list[DRow]] = collections.defaultdict(list)
    for d in ditems:
        docx_by_norm[norm(d.text)].append(d)
    norm_keys = list(docx_by_norm.keys())

    def mapped_topic(d: DRow) -> str:
        return DOCX_SECTION_MAP.get(d.section.strip().lower(), ("", ""))[1]

    def match_docx(text: str, topic: str = "", used: set[int] | None = None) -> tuple[DRow | None, str]:
        """Find the form item for a spreadsheet skill.

        Identical generic items (for example "Identify your Options Under the File
        Section") repeat across CPRS sections, so candidates in the same topic and
        not yet matched are preferred.
        """
        used = used if used is not None else set()
        key = norm(text)
        how = "exact"
        candidates = list(docx_by_norm.get(key, []))
        if not candidates:
            how = "fuzzy"
            for close in difflib.get_close_matches(key, norm_keys, n=3, cutoff=0.80):
                candidates.extend(docx_by_norm[close])
        if not candidates:
            return None, "none"
        topic = topic.strip()
        for prefer in (
            lambda d: d.index not in used and mapped_topic(d) == topic,
            lambda d: mapped_topic(d) == topic,
            lambda d: d.index not in used,
            lambda d: True,
        ):
            for d in candidates:
                if prefer(d):
                    return d, how
        return None, "none"

    restart_rows = []
    for (system, topic), members in groups.items():
        sk = [m for m in members if not m.is_header]
        runs: list[list[XRow]] = []
        for m in sk:
            if not runs or (m.step.isdigit() and int(m.step) == 1):
                runs.append([m])
            else:
                runs[-1].append(m)
        if len(runs) > 1:
            for number, run in enumerate(runs, start=1):
                d, how = match_docx(run[0].skill, run[0].topic)
                restart_rows.append(
                    [
                        system,
                        topic,
                        number,
                        f"rows {run[0].row}-{run[-1].row}",
                        f"steps {run[0].step}-{run[-1].step}",
                        len(run),
                        (d.section + (" > " + d.subsection if d.subsection else "")) if d else "(no docx match)",
                        how,
                    ]
                )
    if restart_rows:
        rep.table(["System", "Topic", "Run", "Sheet rows", "Steps", "Skills", "Official-form heading of first skill", "Match"], restart_rows)
    else:
        rep.p("No restarts found.")

    rep.h(2, "6. Verification methods")
    vm = collections.Counter((r.verification, verification_codes(r.verification)) for r in skills)
    rep.table(["Raw value (skill rows)", "Normalized codes", "Rows"], [[f"`{k[0]}`", k[1], v] for k, v in vm.most_common()])
    blanks = [r for r in skills if not r.verification.strip()]
    if blanks:
        rep.p("")
        rep.p("Skill rows with a blank verification method:")
        rep.p("")
        rep.table(["Row", "System", "Topic", "Step", "Skill"], [[r.row, r.system, r.topic, r.step, r.skill] for r in blanks])

    rep.h(2, "7. Text quality")
    padded_names = sorted(
        {f"{label}: `{value}`" for r in xrows for label, value in (("System", r.system), ("Topic", r.topic)) if value != value.strip()}
    )
    if padded_names:
        rep.p("Category values with leading/trailing whitespace: " + "; ".join(padded_names))
        rep.p("")
    artifacts = [r for r in skills if "verbalize;" in r.skill.lower()]
    double_space = [r for r in skills if "  " in r.skill.strip()]
    trailing = [r for r in skills if r.skill != r.skill.strip()]
    multi = [r for r in skills if "\n" in r.skill]
    long_text = [r for r in skills if len(r.skill) > 255]
    typo_hits = [(r, pat, fix) for r in skills for pat, fix in KNOWN_TYPO_PATTERNS.items() if re.search(pat, r.skill)]
    dupes = [(k, v) for k, v in collections.Counter((r.system, r.topic, norm(r.skill)) for r in skills).items() if v > 1]
    rep.table(
        ["Finding", "Skill rows"],
        [
            ["Skill text contains the find/replace artifact `Verbalize;`", len(artifacts)],
            ["Skill text contains double spaces", len(double_space)],
            ["Skill text has leading/trailing whitespace", len(trailing)],
            ["Multi-line skill text (embedded line breaks)", len(multi)],
            ["Skill text longer than 255 characters (exceeds SharePoint single-line text)", len(long_text)],
            ["Known typo patterns", len(typo_hits)],
            ["Duplicate skill text within the same topic", len(dupes)],
        ],
    )
    if artifacts:
        rep.p("")
        rep.p("Examples of the `Verbalize;` artifact:")
        rep.p("")
        rep.table(["Row", "Topic", "Skill"], [[r.row, r.topic, r.skill] for r in artifacts[:8]])
    if typo_hits:
        rep.p("")
        rep.table(["Row", "Topic", "Pattern", "Suggested fix"], [[r.row, r.topic, f"`{pat}`", fix] for r, pat, fix in typo_hits])
    if long_text:
        rep.p("")
        rep.table(["Row", "Topic", "Chars", "Skill (truncated)"], [[r.row, r.topic, len(r.skill), r.skill] for r in long_text])

    rep.h(2, "8. Supporting links (redacted)")
    links = [r for r in xrows if r.link.strip() and r.link.strip().lower() != "n/a"]
    link_rows = []
    for r in links:
        url = r.link.strip()
        query = url.partition("?")[2]
        params = sorted({kv.split("=")[0] for kv in query.split("&") if kv})
        personal = bool(EMAIL_RE.search(url)) or "ovuser=" in url.lower()
        link_rows.append([r.row, r.system, r.topic, r.step, url, ", ".join(params) or "-", "YES" if personal else "no"])
    rep.table(["Row", "System", "Topic", "Step", "URL (query redacted)", "Query parameter names", "Personal identifier in URL"], link_rows)

    rep.h(2, "9. 'Competency Code' column content")
    codes = collections.Counter(r.code for r in xrows)
    code_rows = []
    for value, count in codes.most_common():
        specials = sorted({f"U+{ord(ch):04X}" for ch in value if ord(ch) > 127})
        code_rows.append([f"`{value}`", count, " ".join(specials) or "-"])
    rep.table(["Value", "Rows", "Non-ASCII code points"], code_rows)

    rep.h(2, "10. CSV twin")
    if csv_path.is_file():
        raw = csv_path.read_bytes()
        try:
            raw.decode("utf-8")
            encoding = "UTF-8"
        except UnicodeDecodeError:
            encoding = "not valid UTF-8 (Windows-1252/ANSI)"
        text = raw.decode("utf-8", errors="replace") if encoding == "UTF-8" else raw.decode("cp1252", errors="replace")
        line_count = sum(1 for _ in text.splitlines())
        rep.table(
            ["Metric", "Value"],
            [["Encoding", encoding], ["BOM present", raw.startswith(b"\xef\xbb\xbf")], ["Physical lines", line_count]],
        )
    else:
        rep.p("CSV twin not present.")

    rep.h(2, "11. Official form (docx) profile")
    rep.table(["Element", "Text"], [["Header", " / ".join(header_text)], ["Footer", " / ".join(footer_text)]])
    rep.p("")
    rep.table(["Paragraph style", "Text"], [[style, text] for style, text in paragraphs])
    rep.p("")
    rep.table(["Other table", "Rows x Cols", "First row"], [[i + 1, f"{t['rows']} x {t['cols']}", " | ".join(t["first_row"])] for i, t in enumerate(other_tables)])
    rep.p("")
    vcount = collections.Counter(d.verification or "(blank)" for d in ditems)
    rep.table(
        ["Part 1 metric", "Value"],
        [
            ["Data rows in the Part 1 table", len(drows)],
            ["Heading rows (blank verification, not an action phrase)", sum(d.is_heading for d in drows)],
            ["Item rows", len(ditems)],
            ["Item rows with blank verification", sum(1 for d in ditems if not d.verification)],
            ["Verification codes used", ", ".join(f"{k} x{v}" for k, v in vcount.most_common())],
            ["Item rows with a pre-filled competency code", sum(1 for d in ditems if d.code)],
        ],
    )
    rep.p("")
    rep.p("Part 1 headings in document order (level 1 = section, level 2 = sub-section):")
    rep.p("")
    rep.table(
        ["Row", "Level", "Heading", "Maps to spreadsheet topic"],
        [
            [
                d.index + 1,
                1 if d.text.strip().lower() in DOCX_SECTION_MAP else 2,
                d.text,
                " > ".join(DOCX_SECTION_MAP.get(d.text.strip().lower(), ("", ""))).strip(" >") or "-",
            ]
            for d in drows
            if d.is_heading
        ],
    )

    rep.h(2, "12. Spreadsheet-to-form text reconciliation")
    matched = collections.Counter()
    unmatched_x = []
    topic_mismatch = []
    used_docx: set[int] = set()
    assignment: list[tuple[XRow, DRow | None]] = []
    for r in skills:
        d, how = match_docx(r.skill, r.topic, used_docx)
        matched[how] += 1
        assignment.append((r, d))
        if d is None:
            unmatched_x.append(r)
            continue
        used_docx.add(d.index)
        expected = DOCX_SECTION_MAP.get(d.section.strip().lower())
        if expected and expected[1] != r.topic.strip():
            topic_mismatch.append((r, d))
    unmatched_d = [d for d in ditems if d.index not in used_docx]
    rep.table(
        ["Metric", "Value"],
        [
            ["Spreadsheet skills matched exactly (normalized)", matched["exact"]],
            ["Spreadsheet skills matched fuzzily (ratio >= 0.80)", matched["fuzzy"]],
            ["Spreadsheet skills with no form match", matched["none"]],
            ["Form items not matched by any spreadsheet skill", len(unmatched_d)],
            ["Matched skills whose form section maps to a different spreadsheet topic", len(topic_mismatch)],
        ],
    )
    if unmatched_x:
        rep.p("")
        rep.p("Spreadsheet skills with no form match:")
        rep.p("")
        rep.table(["Row", "Topic", "Skill"], [[r.row, r.topic, r.skill] for r in unmatched_x])
    if unmatched_d:
        rep.p("")
        rep.p("Form items with no spreadsheet match:")
        rep.p("")
        rep.table(["Form row", "Section", "Item"], [[d.index + 1, d.section, d.text] for d in unmatched_d])
    if topic_mismatch:
        rep.p("")
        rep.p("Topic placement differences (form section vs spreadsheet topic):")
        rep.p("")
        summary = collections.Counter((d.section, r.topic) for r, d in topic_mismatch)
        rep.table(["Form section", "Spreadsheet topic", "Skills"], [[k[0], k[1], v] for k, v in summary.most_common()])

    rep.h(2, "13. Suggested sub-topics from form sub-headings")
    rep.p("Spreadsheet skills whose matching form item sits under a level-2 form heading:")
    rep.p("")
    sub_groups: "collections.OrderedDict[tuple[str, str, str], list[XRow]]" = collections.OrderedDict()
    for r, d in assignment:
        if d is None:
            continue
        if d.subsection:
            label = d.subsection
        elif mapped_topic(d) != r.topic.strip():
            label = f"(form section) {d.section}"
        else:
            continue
        sub_groups.setdefault((r.system, r.topic.strip(), label), []).append(r)
    rep.table(
        ["System", "Topic", "Form heading", "Sheet rows", "Skills"],
        [[k[0], k[1], k[2], f"{v[0].row}-{v[-1].row}", len(v)] for k, v in sub_groups.items()],
    )

    return rep.text()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=None, help="Repository root (default: auto-detect via VERSION).")
    parser.add_argument("--out", type=Path, default=None, help="Optional Markdown output path inside the repository.")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root(Path(__file__).resolve().parent)).resolve()
    report = analyze(root)
    if args.out:
        out = (root / args.out).resolve() if not args.out.is_absolute() else args.out.resolve()
        if root not in out.parents:
            raise SystemExit("Refusing to write outside the repository root.")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(report, encoding="utf-8")
        print(f"Wrote {out.relative_to(root)}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
