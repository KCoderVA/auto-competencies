#!/usr/bin/env python3
"""One-time migration of the owner's competency listing into the improved catalog master.

Reads the ORIGINAL listing from the archive mirror (immutable input)::

    archive/docs/source/userInputs/2026.12.10_FullCompetencyListing.xlsx

and the official checklist form (for traceability), applies the approved cleanup
(decision D-021, rules R1-R15 below; R0 records the archive copy) and writes the improved, owner-editable master
workbook in place of the original (which was archived first)::

    docs/source/userInputs/2026.12.10_FullCompetencyListing.xlsx   (sheets: README, Skills,
                                                                    Structure, ChangesFromSource, Legend)
    docs/source/userInputs/2026.12.10_FullCompetencyListing.csv    (UTF-8 twin of the Skills sheet)

Both outputs are local-only (git-ignored). Every change is logged row by row in the
``ChangesFromSource`` sheet. The script refuses to run unless the archived original is
present, and it never modifies the archive.

Rules:
  R1  whitespace and bullet normalization       R9  stable SkillKey / ResponseIndex
  R2  'Verbalize;' find/replace artifact        R10 display order follows the official form
  R3  verification text -> codes                R11 sub-topics for long topics
  R4  CPRS: Consults split out of CPRS: Notes    R12 heading rows converted to sub-topic labels
  R5  ePAS restructured into three topics       R13 exact duplicates removed (flagged)
  R6  typo and wording fixes                    R14 'How to ...' items start with an action verb
  R7  role scope normalization (Audits = SUP)   R15 incomplete statements completed
  R8  links sanitized (personal/tracking parameters removed)

Usage (from the repository root)::

    py -3 scripts/python/migrate_source_listing.py            # writes the master + CSV
    py -3 scripts/python/migrate_source_listing.py --dry-run  # prints the summary only

Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import re
import sys
from collections import Counter, OrderedDict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import openpyxl  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402
from openpyxl.worksheet.table import Table, TableStyleInfo  # noqa: E402

import catalog_model as cm  # noqa: E402
from analyze_source_inputs import DOCX_SECTION_MAP, load_docx, norm  # noqa: E402

CATALOG_VERSION = "2026.12.10"
ORIGINAL_NAME = f"{CATALOG_VERSION}_FullCompetencyListing.xlsx"
ORIGINAL_SHA256 = "f5bcbd53b400"  # first 12 hex characters of the archived original
ARCHIVED_ORIGINAL = Path("archive") / "docs" / "source" / "userInputs" / ORIGINAL_NAME
FORM_DOCX = cm.MASTER_DIR / "Official_Competency_Checklist_Form.docx"

# --------------------------------------------------------------------------------------
# Structure (R4, R5, R10, R11): systems in the official form's order
# --------------------------------------------------------------------------------------

SYSTEMS = [
    # code, owner's system name, full name, order
    ("DESK", "Desktop Computer", "Desktop Computer and Microsoft 365", 10),
    ("VSTA", "VistA", "VistA (Veterans Health Information Systems and Technology Architecture)", 20),
    ("CPRS", "CPRS", "Computerized Patient Record System (CPRS)", 30),
    ("SMSG", "Secure Messenger", "Secure Messaging", 40),
    ("ISS", "ISS", "Integrated Scheduling Solution (ISS)", 50),
    ("CTM", "CTM", "Consult Tracking Manager (CTM)", 60),
    ("BIOP", "Biopoint", "Biopoint Patient Identification Wristband System", 70),
    ("VTXT", "VEText", "VEText", 80),
    ("AUDC", "AudioCARE", "AudioCARE", 90),
    ("ES", "ES", "Enrollment System (ES)", 100),
    ("AUDT", "Audits", "Scheduling Audits and Feedback", 110),
    ("POL", "Policies", "VHA Directives, Policies and Publications", 120),
    ("PBI", "Power BI", "Power BI (509 HAS Leadership App)", 130),
    ("VSSC", "VSSC", "VHA Support Service Center (VSSC)", 140),
    ("CISC", "Cisco", "Cisco Finesse / Unified Intelligence Center", 150),
    ("VATS", "VATAS", "VA Time and Attendance System (VATAS)", 160),
    ("SMES", "SMESS", "Tiered Huddle / SMESS Board", 170),
    ("HRS", "HR Smart", "HR Smart", 180),
    ("PATS", "PATS-R", "Patient Advocate Tracking System – Replacement (PATS-R)", 190),
    ("EPAS", "ePAS", "Electronic Permission Access System (ePAS)", 200),
    ("PIV", "PIV", "USAccess PIV Sponsorship", 210),
    ("TLLM", "Labor Mapping", "Time and Leave Labor Mapping", 220),
    ("KDEF", "Key Definitions", "Key Terms, Phrases and Definitions", 230),
    ("EPS", "EPS", "External Provider Scheduling (EPS)", 240),
    ("YRIT", "yourIT", "yourIT Service Portal", 250),
]

TOPICS = [
    # code, system code, source topic name, new topic name, order within system
    ("DESK-SW", "DESK", "Computer Software Options", "Computer Software Options", 10),
    ("DESK-OUT", "DESK", "Microsoft Outlook", "Microsoft Outlook", 20),
    ("DESK-TMS", "DESK", "Microsoft Teams", "Microsoft Teams", 30),
    ("VSTA-SCH", "VSTA", "VistA Task: Scheduling & Appointment Management", "VistA Task: Scheduling & Appointment Management", 10),
    ("VSTA-RPT", "VSTA", "VistA Task: Pulling Reports", "VistA Task: Pulling Reports", 20),
    ("CPRS-CVR", "CPRS", "CPRS: Cover Sheet", "CPRS: Cover Sheet", 10),
    ("CPRS-PRB", "CPRS", "CPRS: Problems", "CPRS: Problems", 20),
    ("CPRS-MED", "CPRS", "CPRS: Meds", "CPRS: Meds", 30),
    ("CPRS-ORD", "CPRS", "CPRS: Orders", "CPRS: Orders", 40),
    ("CPRS-NOT", "CPRS", "CPRS: Notes", "CPRS: Notes", 50),
    ("CPRS-CON", "CPRS", None, "CPRS: Consults", 60),
    ("CPRS-SUR", "CPRS", "CPRS: Surgery", "CPRS: Surgery", 70),
    ("CPRS-DCS", "CPRS", "CPRS: D/C Summ", "CPRS: D/C Summ", 80),
    ("CPRS-LAB", "CPRS", "CPRS: Labs", "CPRS: Labs", 90),
    ("CPRS-RPT", "CPRS", "CPRS: Reports", "CPRS: Reports", 100),
    ("SMSG", "SMSG", "Secure Message", "Secure Message", 10),
    ("ISS", "ISS", "Integrated Scheduling Solution", "Integrated Scheduling Solution", 10),
    ("CTM", "CTM", "Consult Tracking Manager", "Consult Tracking Manager", 10),
    ("BIOP", "BIOP", "Biopoint Patient Identification Wristband System", "Biopoint Patient Identification Wristband System", 10),
    ("VTXT", "VTXT", "VEText", "VEText", 10),
    ("AUDC", "AUDC", "AudioCARE", "AudioCARE", 10),
    ("ES", "ES", "Enrollment System", "Enrollment System", 10),
    ("AUDT", "AUDT", "Scheduling Audits & Feedback", "Scheduling Audits & Feedback", 10),
    ("POL", "POL", "Directives, Policies, & Publications", "Directives, Policies, & Publications", 10),
    ("PBI", "PBI", "Power BI", "Power BI", 10),
    ("VSSC", "VSSC", "VHA Support Services Center", "VHA Support Services Center", 10),
    ("CISC", "CISC", "Cisco Finesse/Unified Intelligence Center", "Cisco Finesse/Unified Intelligence Center", 10),
    ("VATS", "VATS", "VA Time & Attendance System", "VA Time & Attendance System", 10),
    ("SMES", "SMES", "Tiered Huddle/SMESS Board", "Tiered Huddle/SMESS Board", 10),
    ("HRS", "HRS", "HR Smart", "HR Smart", 10),
    ("PATS", "PATS", "Patient Advocate Tracking System - Replacement", "Patient Advocate Tracking System - Replacement", 10),
    ("EPAS-NAV", "EPAS", None, "ePAS: Overview and Navigation", 10),
    ("EPAS-REQ", "EPAS", None, "ePAS: Access Request Template – Setup and Request Screen", 20),
    ("EPAS-ACC", "EPAS", None, "ePAS: Access Request Template – Type of Access, Comments and Instructions", 30),
    ("PIV", "PIV", "USAccess PIV Portal", "USAccess PIV Portal", 10),
    ("TLLM", "TLLM", "Time & Leave Labor Mapping System", "Time & Leave Labor Mapping System", 10),
    ("KDEF", "KDEF", "Key Terms, Phrases, & Definitions", "Key Terms, Phrases, & Definitions", 10),
    ("EPS", "EPS", "External Provider Scheduling System", "External Provider Scheduling System", 10),
    ("YRIT", "YRIT", "yourIT Service Portal", "yourIT Service Portal", 10),
]

# Topic assignment by original row range (overrides the source system/topic).
TOPIC_ROW_OVERRIDES = [
    ((153, 162), "CPRS-CON"),  # R4: header + 9 skills were filed under CPRS: Notes
    ((265, 282), "EPAS-NAV"),  # R5: first ePAS run
    ((283, 318), "EPAS-REQ"),  # R5: second run + start of the third (General Information)
    ((319, 358), "EPAS-ACC"),  # R5: rest of the third run
]

SUBTOPICS = [
    # code, topic, name, order, original row ranges (inclusive)
    ("CPRS-CVR.01", "CPRS-CVR", "Patient Selection", 10, [(40, 44)]),
    ("CPRS-CVR.02", "CPRS-CVR", "Patient Inquiry Screen", 20, [(45, 66)]),
    ("CPRS-CVR.03", "CPRS-CVR", "Cover Sheet Sections", 30, [(67, 82)]),
    ("CPRS-CVR.04", "CPRS-CVR", "Menus and Tools", 40, [(83, 98)]),
    ("VSTA-RPT.01", "VSTA-RPT", "Scheduling and Patient Reports", 10, [(604, 616)]),
    ("VSTA-RPT.02", "VSTA-RPT", "Encounter and Workload Reports", 20, [(617, 627)]),
    ("VSTA-RPT.03", "VSTA-RPT", "Clinic Reports", 30, [(628, 637)]),
    ("VSTA-RPT.04", "VSTA-RPT", "Scheduling Menus", 40, [(638, 643)]),
    ("VSTA-RPT.05", "VSTA-RPT", "MailMan and Alerts", 50, [(644, 651)]),
    ("VSTA-RPT.06", "VSTA-RPT", "Enrollment and Eligibility", 60, [(652, 657)]),
    ("VSTA-RPT.07", "VSTA-RPT", "Employee Menu and User Toolbox", 70, [(658, 663)]),
    ("HRS.01", "HRS", "Staffing, Position Actions and Recruitment", 10, [(395, 407), (418, 418)]),
    ("HRS.02", "HRS", "Phases of the Hiring Process", 20, [(408, 417)]),
    ("KDEF.01", "KDEF", "Scheduling Dates", 10, [(437, 440)]),
    ("KDEF.02", "KDEF", "Community Care Opt-In and Opt-Out", 20, [(441, 442)]),
    ("KDEF.03", "KDEF", "Eligibility Documents and Identification Cards", 30, [(443, 447)]),
    ("KDEF.04", "KDEF", "Consult Statuses", 40, [(448, 454)]),
    ("KDEF.05", "KDEF", "Priority Groups", 50, [(455, 462)]),
    ("KDEF.06", "KDEF", "ICARE Values", 60, [(463, 463)]),
    ("SMES.01", "SMES", "Daily DMS Documentation", 10, [(533, 533)]),
    ("SMES.02", "SMES", "DMS Board Form Fields", 20, [(534, 546)]),
    ("SMES.03", "SMES", "Issue Categories", 30, [(547, 551)]),
    ("SMES.04", "SMES", "Details, Notes and Submission", 40, [(552, 557)]),
    ("EPAS-NAV.01", "EPAS-NAV", "Navigation and Documents", 10, [(266, 277)]),
    ("EPAS-NAV.02", "EPAS-NAV", "Help and Rules of Behavior", 20, [(278, 282)]),
    ("EPAS-REQ.01", "EPAS-REQ", "Getting Started", 10, [(284, 288)]),
    ("EPAS-REQ.02", "EPAS-REQ", "Select Templates", 20, [(290, 294)]),
    ("EPAS-REQ.03", "EPAS-REQ", "Request Screen – Request Section", 30, [(297, 299)]),
    ("EPAS-REQ.04", "EPAS-REQ", "Request Screen – General Information", 40, [(300, 313), (315, 318)]),
    ("EPAS-ACC.01", "EPAS-ACC", "Type of Access Screen – Network", 10, [(320, 322)]),
    ("EPAS-ACC.02", "EPAS-ACC", "Type of Access Screen – VistA/CPRS/CAPRI", 20, [(324, 334)]),
    ("EPAS-ACC.03", "EPAS-ACC", "Type of Access Screen – CPRS", 30, [(335, 343)]),
    ("EPAS-ACC.04", "EPAS-ACC", "Type of Access Screen – Other Authorizations", 40, [(344, 346)]),
    ("EPAS-ACC.05", "EPAS-ACC", "Affirmations", 50, [(347, 347)]),
    ("EPAS-ACC.06", "EPAS-ACC", "Security and Privacy", 60, [(348, 350)]),
    ("EPAS-ACC.07", "EPAS-ACC", "Comments Section", 70, [(352, 352)]),
    ("EPAS-ACC.08", "EPAS-ACC", "Instructions Section", 80, [(354, 357)]),
    ("EPAS-ACC.09", "EPAS-ACC", "Save or Delete Template", 90, [(358, 358)]),
]

# R12: heading rows (not skills) -> sub-topic labels
HEADING_ROWS = {
    289: "Became the sub-topic label 'Select Templates' (EPAS-REQ.02).",
    295: "Became part of the sub-topic labels 'Request Screen – …' (EPAS-REQ.03, EPAS-REQ.04).",
    296: "Became the sub-topic label 'Request Screen – Request Section' (EPAS-REQ.03).",
    319: "Became part of the sub-topic labels 'Type of Access Screen – …' (EPAS-ACC.01 to EPAS-ACC.04).",
    323: "Became the sub-topic label 'Type of Access Screen – VistA/CPRS/CAPRI' (EPAS-ACC.02).",
    351: "Became the sub-topic label 'Comments Section' (EPAS-ACC.07).",
    353: "Became the sub-topic label 'Instructions Section' (EPAS-ACC.08).",
}

# R13: exact duplicates within a topic (kept: the first occurrence)
DUPLICATE_ROWS = {
    116: "Exact duplicate of row 112 'Identify View Orders Section' (the official form repeats it 4 times).",
    117: "Exact duplicate of row 112 'Identify View Orders Section' (the official form repeats it 4 times).",
    118: "Exact duplicate of row 112 'Identify View Orders Section' (the official form repeats it 4 times).",
    144: "Exact duplicate of row 143 'Demonstrate How to Create a New Progress Note from the Action Tab'.",
    389: "Duplicate of row 390 (same Directive 1604 question without the quotation marks; also repeated on the official form).",
    405: "Exact duplicate of row 402 'Knowledge of Job Aid – Create New Position Action' (also repeated on the official form).",
}

DUTY_TITLE_TEXT = (
    "Options available for “Duty Title”:\n"
    "• HAS Advanced Medical Support Assistants type in all caps: ADV MED SUP ASSISTANT\n"
    "• HAS Lead Medical Support Assistants type in all caps: LEAD MEDICAL SUPPORT ASSISTANT\n"
    "• HAS Health Administrative Specialist on Duty type in all caps: HOD (Note: Formerly known as “Administrative Officer on Duty / AOD”)\n"
    "• HAS Health Benefits Advisors type in all caps: PROGRAM ASSISTANT\n"
    "• HAS Transportation Assistant type in all caps: TRANSPORTATION ASSISTANT\n"
    "• HAS Supervisory Program Specialist type in all caps: SUPERVISORY PROGRAM SPECIALIST\n"
    "• HAS Deputy Chief type in all caps: DEPUTY CHIEF/HAS\n"
    "• HAS Section Chief type in all caps: SECTION CHIEF/HAS"
)
LEFT_PANE_TEXT = (
    "Verbalize the Left-Hand Side Pane options:\n"
    "• Options for “Your Name”\n"
    "• Manage Document Collections and Types\n"
    "• Submit Document\n"
    "• Approve\n"
    "• My Documents – Documents I Approved, Documents I Rejected, Documents Others Submitted, Documents I can manage\n"
    "• Search\n"
    "• User Manual\n"
    "• Request Assistance"
)

# Explicit text replacements: row -> (new text, rule, reason, review needed)
TEXT_OVERRIDES: dict[int, tuple[str, str, str, bool]] = {
    3: ("Log into AudioCARE", "R6", "Typo: AudiCARE -> AudioCARE.", False),
    30: ("Locate Stock Reports", "R15", "Completed apparently truncated text 'Locate Stock' (Cisco Unified Intelligence Center Stock reports); also truncated on the official form.", True),
    47: ("Identify the following within Patient Inquiry screen: Temporary Mailing Address/Phone", "R6", "Typo: Pone -> Phone.", False),
    91: ("Navigate to Secure Message", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors.", False),
    92: ("Navigate to Calculator", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors.", False),
    93: ("Navigate to VistA WebMail", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors; Vista -> VistA.", False),
    95: ("Navigate to Wristbands", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors.", False),
    96: ("Navigate to Group Notes", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors.", False),
    98: ("Navigate to CPRS Info Training", "R14", "'How to Navigate to …' rewritten in the imperative style of its neighbors.", False),
    109: ("Identify Non-VA Medications", "R6", "Capitalization: Non-Va -> Non-VA.", False),
    285: (LEFT_PANE_TEXT, "R12", "Heading-style row (blank verification) converted into a skill with verification V, as on the official form; typo Pain -> Pane.", True),
    292: ("In the “Template Name” field, type “New HAS Scheduling Employee”", "R6", "Typo: filed -> field.", False),
    306: ("What goes into – Supervisor’s Email?", "R6", "Apostrophe added (Supervisors -> Supervisor’s).", False),
    308: ("What goes into – Chief’s Email?", "R6", "Apostrophe added (Chiefs -> Chief’s).", False),
    313: (DUTY_TITLE_TEXT, "R6", "Typos: Advance -> Advanced, Formally -> Formerly; stray closing quote removed.", False),
    337: ("Understand what goes into CPRS Order Menus.", "R6", "Trailing colon replaced with a period.", False),
    346: ("Understand what “National Provider Identifier (NPI)” is.", "R6", "Typo: Indentifier -> Identifier.", False),
    348: ("Identify and verbalize what type of proof is needed for Security and Privacy and where to obtain it.", "R2", "'Verbalize;' artifact removed; typo 'obtain if' -> 'obtain it'.", False),
    392: ("Identify the monthly review % or # of administrative data entries required through random samples within ES.", "R6", "Typo: entrees -> entries.", False),
    441: ("Identify and explain (COI) Community Opt-In", "R6", "Artifact: #COI# -> (COI), matching the neighboring items.", False),
    442: ("Identify and explain (COO) Community Opt-Out", "R6", "Artifact: #COO# -> (COO), matching the neighboring items.", False),
    444: ("What is HEC (Health Eligibility Center)", "R6", "Typo: Edibility -> Eligibility (also on the official form).", False),
    450: ("Verbalize and explain the Consult Status of (s)", "R2", "'Verbalize;' artifact removed; wording aligned with the neighboring items.", False),
    451: ("Verbalize and explain the Consult Status of (c)", "R2", "'Verbalize;' artifact removed; wording aligned with the neighboring items.", False),
    452: ("Verbalize and explain the Consult Status of (x)", "R2", "'Verbalize;' artifact removed; wording aligned with the neighboring items.", False),
    453: ("Verbalize and explain the Consult Status of (dc)", "R2", "'Verbalize;' artifact removed; wording aligned with the neighboring items.", False),
    454: ("Verbalize and explain the Consult Status of (pr)", "R2", "'Verbalize;' artifact removed; wording aligned with the neighboring items.", False),
    484: ("Locate VHA Publications (Brochures, Directives, Handbooks, Policies, VA Forms, Memos, etc.)", "R8", "Public URL moved from the text into the supporting link.", False),
    502: ("Knowledge of VHA Directive 1162.06 - Veteran Justice Programs", "R6", "'Knowledge of' added for consistency with the neighboring items.", False),
    503: ("Knowledge of VHA Directive 1601D.02 - Treatment of Allied Beneficiaries", "R6", "'Knowledge of' added for consistency with the neighboring items.", False),
    528: ("Demonstrate how to retrieve a secure message", "R15", "Completed so the statement is clear outside its topic (e.g. in a training-needs list).", False),
    529: ("Demonstrate how to respond to a secure message", "R15", "Completed so the statement is clear outside its topic.", False),
    530: ("Demonstrate how to forward a secure message", "R15", "Completed so the statement is clear outside its topic.", False),
    531: ("Demonstrate how to complete a secure message", "R15", "Completed so the statement is clear outside its topic.", False),
    533: ("Identify, verbalize, and demonstrate where to document your daily DMS information", "R2", "'Verbalize; ,' artifact removed.", False),
    547: ("Verbalize what is considered a Safety issue/concern", "R2", "'Verbalize; :' artifact removed.", False),
    548: ("Verbalize what is considered a Method issue/concern", "R2", "'Verbalize; :' artifact removed.", False),
    549: ("Verbalize what is considered an Equipment issue/concern", "R2", "'Verbalize; :' artifact removed.", False),
    550: ("Verbalize what is considered a Supply issue/concern", "R2", "'Verbalize; :' artifact removed.", False),
    551: ("Verbalize what is considered a Staffing issue/concern", "R2", "'Verbalize; :' artifact removed.", False),
    555: ("Demonstrate how to submit the DMS Board form", "R6", "Duplicated words 'how to How to' removed; object added for clarity.", False),
    562: ("Demonstrate how to approve a leave request", "R15", "Completed so the statement is clear outside its topic.", False),
    563: ("Demonstrate how to deny a leave request", "R15", "Completed so the statement is clear outside its topic.", False),
    564: ("Demonstrate how to revert a leave request", "R15", "'Demonstrate revert leave request' completed.", False),
    599: ("Make a Recall Reminder Within Patient Home Screen (RR)", "R14", "'How to …' rewritten in the imperative style of the VistA menu items.", False),
    600: ("View/Edit a Recall Reminder Within Patient Home Screen (RR)", "R14", "'How to …' rewritten in the imperative style of the VistA menu items.", False),
    601: ("Display Team Information Within Patient Home Screen (TI)", "R14", "'How to …' rewritten in the imperative style of the VistA menu items.", False),
    626: ("TOFU Trend of Facility Uniques by 12 Month Date Range", "R6", "Apostrophe removed (Unique’s -> Uniques; also on the official form).", False),
}

VERIFICATION_OVERRIDES = {285: ("V", "The official form verifies each Left-Hand Side Pane option by verbalization (V).")}

LINK_OVERRIDES = {484: "https://www.va.gov/vhapublications/publications.cfm?Pub=1"}
LINK_LABELS = {
    266: "ePAS (VA network)",
    284: "ePAS (VA network)",
    399: "HAS SharePoint Manager Guide",
    482: "Sponsor Quick Reference Guide (PDF)",
    484: "VHA Publications",
    556: "HAS SMESS SharePoint List",
}

REVIEW_NOTES = {
    30: "Text completed from 'Locate Stock' (truncated on the official form too). Please verify the intended wording.",
    112: "Three exact duplicates of this item were removed; if different Orders sections were intended, add them as new skills.",
    143: "An exact duplicate of this item was removed.",
    154: "'App Consults' appears on the official form too; possibly 'All Consults'. Please verify.",
    285: "Converted from a heading-style row with an option list. Please confirm the wording.",
    390: "A duplicate of this question without quotation marks was removed.",
    402: "An exact duplicate of this item was removed; if a different job aid was intended, add it as a new skill.",
    418: "Moved into sub-topic 'Staffing, Position Actions and Recruitment' (it followed the hiring phases).",
    516: "'VAOS Reminder information' – possibly 'VAOS information'. Please verify.",
    569: "Similar to the previous step 'Log into VEText'; keep both only if they differ.",
}

ROLE_NOTE = (
    "The Audits topic header row listed 'Schedulers; AODs; Supervisors' while its 6 skills were "
    "'Supervisors;' only. The owner confirmed Audits is Supervisor-only (D-017)."
)

# --------------------------------------------------------------------------------------


class Change:
    def __init__(self, rule: str, row: int | None, key: str, change: str, old: str = "", new: str = "", review: bool = False):
        self.rule, self.row, self.key, self.change, self.old, self.new, self.review = rule, row, key, change, old, new, review


def fix_verbalize_artifact(text: str) -> str:
    text = re.sub(r"\bVerbalize;\s*,\s*", "verbalize, ", text)
    text = re.sub(r"^Verbalize;\s*:\s*", "Verbalize ", text)

    def repl(match: re.Match[str]) -> str:
        return "Verbalize " if match.start() == 0 else "verbalize "

    return re.sub(r"\bVerbalize;\s*", repl, text)


def fix_how_to(text: str, verification: str) -> str:
    match = re.match(r"^How to\s+(\S+)(.*)$", text, flags=re.S)
    if not match:
        return text
    word, rest = match.group(1), match.group(2)
    if word[:1].isupper() and not word.isupper() and word.isalpha():
        word = word[:1].lower() + word[1:]
    verb = "Demonstrate" if "D" in verification.split("/") else "Verbalize"
    return f"{verb} how to {word}{rest}"


def in_ranges(row: int, ranges: list[tuple[int, int]]) -> bool:
    return any(lo <= row <= hi for lo, hi in ranges)


def sha12(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def match_form_sections(source_rows: list[dict], form_items) -> dict[int, str]:
    """Map original spreadsheet rows to 'Section > Sub-section' on the official form."""
    by_norm: dict[str, list] = {}
    for item in form_items:
        by_norm.setdefault(norm(item.text), []).append(item)
    keys = list(by_norm)
    used: set[int] = set()
    out: dict[int, str] = {}
    for rec in source_rows:
        key = norm(rec["skill"])
        candidates = list(by_norm.get(key, []))
        if not candidates:
            for close in difflib.get_close_matches(key, keys, n=3, cutoff=0.8):
                candidates.extend(by_norm[close])
        if not candidates:
            continue
        expected = rec["source_topic"].strip()
        pick = None
        for prefer in (
            lambda d: d.index not in used and DOCX_SECTION_MAP.get(d.section.strip().lower(), ("", ""))[1] == expected,
            lambda d: d.index not in used,
            lambda d: True,
        ):
            pick = next((d for d in candidates if prefer(d)), None)
            if pick:
                break
        used.add(pick.index)
        label = pick.section + (f" > {pick.subsection.rstrip(':')}" if pick.subsection else "")
        out[rec["row"]] = label
    return out


def migrate(root: Path) -> tuple[list[dict], list[tuple], list[Change], dict]:
    original = root / ARCHIVED_ORIGINAL
    if not original.is_file():
        raise SystemExit(f"Archived original not found: {ARCHIVED_ORIGINAL}. Archive it first (Save-ArchiveCopy.ps1).")
    if sha12(original) != ORIGINAL_SHA256:
        raise SystemExit(f"Archived original hash mismatch ({sha12(original)} != {ORIGINAL_SHA256}).")

    sheet = openpyxl.load_workbook(original, read_only=True, data_only=True).worksheets[0]
    source_rows = []
    for number, values in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        role, system, topic, step, skill, verification, _code, link = [("" if v is None else str(v)) for v in list(values)[:8]]
        source_rows.append({"row": number, "role": role, "system": system, "source_topic": topic.strip(), "step": step,
                            "skill": skill, "verification": verification, "link": link})

    _h, _f, _p, drows, _t = load_docx(root / FORM_DOCX)
    form_items = [d for d in drows if not d.is_heading]
    sections = match_form_sections([r for r in source_rows if r["step"].strip().lower() != "n/a"], form_items)

    topic_by_source = {(t[1], t[2]): t[0] for t in TOPICS if t[2]}
    system_code_by_name = {s[1]: s[0] for s in SYSTEMS}
    topic_meta = {t[0]: t for t in TOPICS}
    sub_by_row = {}
    for code, topic, _name, _order, ranges in SUBTOPICS:
        for lo, hi in ranges:
            for r in range(lo, hi + 1):
                sub_by_row[r] = code
    sub_meta = {s[0]: s for s in SUBTOPICS}

    changes: list[Change] = []
    changes.append(Change("R0", None, "", f"Original archived before any change: {ARCHIVED_ORIGINAL.as_posix()} (SHA-256 {ORIGINAL_SHA256}…). This workbook replaces it.", "", "", False))
    kept = []
    removed_headers = 0
    for rec in source_rows:
        row = rec["row"]
        if rec["step"].strip().lower() == "n/a":
            removed_headers += 1
            continue
        if row in HEADING_ROWS:
            changes.append(Change("R12", row, "", HEADING_ROWS[row], cm.clean_text(rec["skill"]), "(not a skill)", False))
            continue
        if row in DUPLICATE_ROWS:
            changes.append(Change("R13", row, "", "Removed: " + DUPLICATE_ROWS[row], cm.clean_text(rec["skill"]), "(removed)", True))
            continue
        topic_code = next((code for (lo, hi), code in TOPIC_ROW_OVERRIDES if lo <= row <= hi), None)
        system_code = system_code_by_name[rec["system"]]
        if topic_code is None:
            topic_code = topic_by_source[(system_code, rec["source_topic"])]
        subtopic_code = sub_by_row.get(row, "")
        if subtopic_code and sub_meta[subtopic_code][1] != topic_code:
            raise SystemExit(f"Row {row}: sub-topic {subtopic_code} does not belong to topic {topic_code}.")

        # verification (R3)
        verification = cm.normalize_verification(rec["verification"]) if rec["verification"].strip() else ""
        if row in VERIFICATION_OVERRIDES:
            new_ver, reason = VERIFICATION_OVERRIDES[row]
            changes.append(Change("R3", row, "", "Verification: " + reason, rec["verification"] or "(blank)", new_ver, False))
            verification = new_ver

        # text (R1, R2, R6, R12, R14, R15)
        original_text = rec["skill"]
        cleaned = cm.clean_text(original_text)
        if row in TEXT_OVERRIDES:
            new_text, rule, reason, review = TEXT_OVERRIDES[row]
            text = cm.clean_text(new_text)
            changes.append(Change(rule, row, "", reason, cleaned, text, review))
        else:
            text = cleaned
            if cleaned != original_text.replace("\r\n", "\n"):
                changes.append(Change("R1", row, "", "Whitespace/bullets normalized.", original_text, cleaned, False))
            step1 = fix_verbalize_artifact(text)
            if step1 != text:
                changes.append(Change("R2", row, "", "'Verbalize;' find/replace artifact removed.", text, step1, False))
                text = step1
            step2 = fix_how_to(text, verification)
            if step2 != text:
                changes.append(Change("R14", row, "", "Statement starts with an action verb.", text, step2, False))
                text = step2

        # links (R8)
        link_raw = LINK_OVERRIDES.get(row, rec["link"])
        link = cm.sanitize_url(link_raw) if link_raw.strip() and link_raw.strip().lower() != "n/a" else ""
        if link and link != link_raw.strip():
            had_personal = "ovuser=" in link_raw.lower()
            raw_display = re.sub(r"\?.*$", "?[query removed]", link_raw.strip()) if had_personal else link_raw.strip()
            changes.append(Change("R8", row, "", "Link sanitized (personal identifier and tracking parameters removed)." if had_personal else "Link normalized (trailing spaces and tracking parameters removed).", raw_display, link, False))
        elif row in LINK_OVERRIDES:
            changes.append(Change("R8", row, "", "Public link taken from the skill text.", "", link, False))

        roles = cm.normalize_roles(rec["role"])
        kept.append({
            "row": row, "system": system_code, "topic": topic_code, "subtopic": subtopic_code,
            "text": text, "roles": roles, "verification": verification, "link": link,
            "link_label": LINK_LABELS.get(row, ""), "review": REVIEW_NOTES.get(row, ""),
            "form_section": sections.get(row, ""), "orig_topic": rec["source_topic"], "orig_step": rec["step"],
        })

    # Order (R10): system order, topic order, sub-topic order, original row.
    sys_order = {s[0]: s[3] for s in SYSTEMS}
    sub_order = {s[0]: s[3] for s in SUBTOPICS}
    kept.sort(key=lambda k: (sys_order[k["system"]], topic_meta[k["topic"]][4], sub_order.get(k["subtopic"], 0), k["row"]))
    step_in_topic: Counter = Counter()
    for index, k in enumerate(kept, start=1):
        step_in_topic[k["topic"]] += 1
        k["step"] = step_in_topic[k["topic"]]
        k["key"] = f"{k['topic']}-{k['step']:03d}"
        k["index"] = index
        if (k["orig_topic"] != topic_meta[k["topic"]][3]) and k["topic"] in ("CPRS-CON", "EPAS-NAV", "EPAS-REQ", "EPAS-ACC"):
            rule = "R4" if k["topic"] == "CPRS-CON" else "R5"
            changes.append(Change(rule, k["row"], k["key"], f"Topic: moved to '{topic_meta[k['topic']][3]}'.", k["orig_topic"], topic_meta[k["topic"]][3], False))
    for c in changes:
        if c.row and not c.key:
            match = next((k for k in kept if k["row"] == c.row), None)
            if match:
                c.key = match["key"]

    # Summary-level changes
    ver_counts = Counter((r["verification"], cm.normalize_verification(r["verification"]) if r["verification"].strip() else "")
                         for r in source_rows if r["step"].strip().lower() != "n/a")
    for (raw, codes), count in sorted(ver_counts.items(), key=lambda x: -x[1]):
        if raw.strip():
            changes.append(Change("R3", None, "", f"Verification text converted to codes ({count} rows).", raw, codes, False))
    role_counts = Counter((r["role"], cm.normalize_roles(r["role"])) for r in source_rows if r["step"].strip().lower() != "n/a")
    for (raw, normalized), count in sorted(role_counts.items(), key=lambda x: -x[1]):
        changes.append(Change("R7", None, "", f"Target role normalized ({count} rows).", raw, normalized, False))
    changes.append(Change("R7", None, "", ROLE_NOTE, "Schedulers; AODs; Supervisors", "Supervisor", False))
    changes.append(Change("R4", None, "", "New topic 'CPRS: Consults' (CPRS-CON) created from the second, unlabeled run of 'CPRS: Notes' (rows 153-162).", "CPRS: Notes", "CPRS: Consults", False))
    changes.append(Change("R5", None, "", "ePAS split into three topics: Overview and Navigation (EPAS-NAV), Access Request Template – Setup and Request Screen (EPAS-REQ), and – Type of Access, Comments and Instructions (EPAS-ACC). Sub-topics follow the official form's headings; the spurious third header row (row 314) split 'General Information' in two and was removed.", "Electronic Permissions Access System", "3 topics", False))
    for code, topic, name, _order, ranges in SUBTOPICS:
        spans = ", ".join(f"{lo}-{hi}" if lo != hi else f"{lo}" for lo, hi in ranges)
        changes.append(Change("R11", None, "", f"Sub-topic {code} '{name}' added to {topic} (original rows {spans}).", "", name, False))
    changes.append(Change("R9", None, "", f"Stable keys assigned: SkillKey = <TopicCode>-<NNN> and ResponseIndex 1..{len(kept)} in display order. Keys are immutable once published (D-012).", "Competency Code legend text", "SkillKey + ResponseIndex", False))
    changes.append(Change("R10", None, "", "Display order follows the official checklist form (systems grouped). Change 'System Order', 'Topic Order' and 'Step #' to reorder.", "alphabetical by system", "official form order", False))
    changes.append(Change("R1", None, "", f"{removed_headers} topic header rows ('Step # = n/a') removed; topics are defined on the Structure sheet.", "", "", False))
    changes.append(Change("R1", None, "", "Topic name trailing space removed.", "VistA Task: Scheduling & Appointment Management␠", "VistA Task: Scheduling & Appointment Management", False))

    structure = []
    sub_by_topic: dict[str, list] = {}
    for s in SUBTOPICS:
        sub_by_topic.setdefault(s[1], []).append(s)
    sys_meta = {s[0]: s for s in SYSTEMS}
    for code, system, _src, name, order in TOPICS:
        s = sys_meta[system]
        subs = sub_by_topic.get(code) or [None]
        for sub in subs:
            structure.append((s[0], s[1], s[2], s[3], code, name, order,
                              sub[0] if sub else "", sub[2] if sub else "", sub[3] if sub else None))
    stats = {"source_rows": len(source_rows), "headers_removed": removed_headers, "skills": len(kept),
             "headings_converted": len(HEADING_ROWS), "duplicates_removed": len(DUPLICATE_ROWS)}
    return kept, structure, changes, stats


# --------------------------------------------------------------------------------------
# Workbook writing
# --------------------------------------------------------------------------------------

HEADER_FILL = PatternFill("solid", fgColor="112E51")
HEADER_FONT = Font(bold=True, color="FFFFFF")
WRAP = Alignment(wrap_text=True, vertical="top")
TOP = Alignment(vertical="top")


def _table(ws, name: str, ncols: int, nrows: int, style: str = "TableStyleMedium2") -> None:
    ref = f"A1:{get_column_letter(ncols)}{max(nrows + 1, 2)}"
    table = Table(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(name=style, showRowStripes=True)
    ws.add_table(table)


def _header(ws, headers: list[str]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.fill, cell.font, cell.alignment = HEADER_FILL, HEADER_FONT, Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "A2"


def write_master(path: Path, kept: list[dict], structure: list[tuple], changes: list[Change], stats: dict) -> None:
    wb = openpyxl.Workbook()
    readme = wb.active
    readme.title = "README"
    sys_names = {s[0]: s[1] for s in SYSTEMS}
    topic_names = {t[0]: t[3] for t in TOPICS}
    sub_names = {s[0]: s[2] for s in SUBTOPICS}
    lines = [
        ("HAS Competency Catalog – master workbook", "title"),
        (f"Catalog version {CATALOG_VERSION} · {stats['skills']} skills · {len({t[0] for t in TOPICS})} topics · {len(SYSTEMS)} systems", "sub"),
        ("", ""),
        ("This is the owner-editable source of the competency catalog. It replaced the original listing on 2026-12-10;", ""),
        (f"the unmodified original is kept in the local archive: {ARCHIVED_ORIGINAL.as_posix()}.", ""),
        ("Every change from the original is listed on the ChangesFromSource sheet (filter 'Review needed' = Yes for items to check).", ""),
        ("", ""),
        ("How to edit", "h"),
        ("1. Never change or reuse a Skill Key or Response Index: older submissions decode by them.", ""),
        ("2. To retire a skill, set Active = No and fill 'Retired In Catalog'. Do not delete rows.", ""),
        ("3. To add a skill, add a row with the next free Response Index and the next number in its topic (e.g. CPRS-CON-010).", ""),
        ("   Use 'Step #' to position it (decimals such as 5.5 are fine; the build renumbers steps).", ""),
        ("4. New topics or sub-topics are added on the Structure sheet first.", ""),
        ("5. Save a changed workbook under today's date prefix (yyyy.mm.dd_FullCompetencyListing.xlsx) after archiving the old one;", ""),
        ("   the date prefix becomes the new catalog version.", ""),
        ("6. Rebuild: py -3 scripts/python/build_catalog.py, then py -3 scripts/python/build_sp_catalog_workbook.py.", ""),
        ("", ""),
        ("Columns (Skills sheet)", "h"),
        ("Target Role: All (every role) or a list such as 'Enrollment; AOD; Supervisor'. Verification Method: codes from the Legend sheet.", ""),
        ("Local-only: this workbook is git-ignored. The published catalog is generated into src/data/catalog/.", ""),
    ]
    for text, kind in lines:
        readme.append([text])
        cell = readme.cell(row=readme.max_row, column=1)
        if kind == "title":
            cell.font = Font(bold=True, size=16, color="112E51")
        elif kind == "sub":
            cell.font = Font(italic=True, color="5B616B")
        elif kind == "h":
            cell.font = Font(bold=True, size=12, color="205493")
    readme.column_dimensions["A"].width = 140

    skills = wb.create_sheet("Skills")
    _header(skills, cm.MASTER_SKILL_HEADERS)
    for k in kept:
        skills.append([
            k["key"], k["index"], k["roles"], sys_names[k["system"]], topic_names[k["topic"]],
            sub_names.get(k["subtopic"], ""), k["step"], k["text"], k["verification"], k["link"] or None,
            k["link_label"] or None, "Yes", CATALOG_VERSION, None, k["review"] or None, k["row"], k["form_section"] or None,
        ])
    widths = [14, 9, 16, 16, 34, 30, 7, 90, 10, 40, 26, 7, 11, 11, 50, 8, 40]
    for i, width in enumerate(widths, start=1):
        skills.column_dimensions[get_column_letter(i)].width = width
    for row in skills.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP if cell.column in (8, 15) else TOP
    skills.freeze_panes = "C2"
    _table(skills, "tblSkills", len(cm.MASTER_SKILL_HEADERS), len(kept))
    n = len(kept) + 1
    role_dv = DataValidation(type="list", formula1='"All,Scheduler,Enrollment,AOD,Supervisor,Enrollment; AOD; Supervisor,Enrollment; Supervisor"', allow_blank=False, errorStyle="warning", showErrorMessage=True,
                             errorTitle="Target Role", error="Use All, a single role, or a list such as 'Enrollment; AOD; Supervisor'.")
    ver_dv = DataValidation(type="list", formula1='"OB/D/V,V,D,D/V,OB/V,OB,OB/D,C,M,T,DR,O,AV,I,N/R"', errorStyle="warning", showErrorMessage=True,
                            errorTitle="Verification Method", error="Use codes from the Legend sheet, joined with '/'.")
    act_dv = DataValidation(type="list", formula1='"Yes,No"', errorStyle="stop", showErrorMessage=True)
    for dv, col in ((role_dv, "C"), (ver_dv, "I"), (act_dv, "L")):
        dv.add(f"{col}2:{col}{max(n, 2) + 500}")
        skills.add_data_validation(dv)

    struct = wb.create_sheet("Structure")
    _header(struct, cm.MASTER_STRUCTURE_HEADERS)
    for row in structure:
        struct.append(list(row))
    for i, width in enumerate([10, 18, 44, 9, 12, 60, 9, 14, 46, 10], start=1):
        struct.column_dimensions[get_column_letter(i)].width = width
    _table(struct, "tblStructure", len(cm.MASTER_STRUCTURE_HEADERS), len(structure))

    ch = wb.create_sheet("ChangesFromSource")
    headers = ["#", "Rule", "Original Row", "Skill Key", "Change", "Original Value", "New Value", "Review Needed"]
    _header(ch, headers)
    for i, c in enumerate(changes, start=1):
        ch.append([i, c.rule, c.row, c.key or None, c.change, c.old or None, c.new or None, "Yes" if c.review else "No"])
    for i, width in enumerate([6, 7, 9, 14, 70, 60, 60, 9], start=1):
        ch.column_dimensions[get_column_letter(i)].width = width
    for row in ch.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP if cell.column in (5, 6, 7) else TOP
    _table(ch, "tblChanges", len(headers), len(changes), "TableStyleLight9")

    legend = wb.create_sheet("Legend")
    legend.append(["Roles (Target Role)", "Meaning"])
    legend.append(["All", "Applies to every role (core competency)."])
    for _code, name, _col, _token in cm.ROLES:
        legend.append([name, f"In scope for the {name} role."])
    legend.append([])
    legend.append(["Verification Method code", "Meaning (official form legend)"])
    for code, name in cm.VERIFICATION_METHODS:
        legend.append([code, name])
    legend.append([])
    legend.append(["Competency Code", "Meaning"])
    for code, name in cm.COMPETENCY_CODES:
        legend.append([code, name])
    for row in legend.iter_rows():
        if row and row[0].value in ("Roles (Target Role)", "Verification Method code", "Competency Code"):
            for cell in row:
                cell.font, cell.fill = HEADER_FONT, HEADER_FILL
    legend.column_dimensions["A"].width = 28
    legend.column_dimensions["B"].width = 60

    wb.properties.title = "HAS Competency Catalog – master"
    wb.properties.creator = "auto-competencies (migrate_source_listing.py)"
    stamp = datetime(2026, 12, 10)
    wb.properties.created = stamp
    wb.properties.modified = stamp
    wb.active = 1
    wb.save(path)
    cm.normalize_xlsx(path, stamp)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Migrate the original competency listing into the improved catalog master.")
    parser.add_argument("--dry-run", action="store_true", help="Print the summary without writing files.")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    root = cm.find_repo_root()
    kept, structure, changes, stats = migrate(root)
    counts = Counter(c.rule for c in changes)
    print(f"Source rows: {stats['source_rows']} | header rows removed: {stats['headers_removed']} | heading rows converted: "
          f"{stats['headings_converted']} | duplicates removed: {stats['duplicates_removed']} | skills kept: {stats['skills']}")
    print("Changes by rule: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print(f"Changes needing owner review: {sum(1 for c in changes if c.review)}")
    if args.dry_run:
        return 0

    target = cm.ensure_inside(root, root / cm.MASTER_DIR / ORIGINAL_NAME)
    write_master(target, kept, structure, changes, stats)
    rows = []
    sys_names = {s[0]: s[1] for s in SYSTEMS}
    topic_names = {t[0]: t[3] for t in TOPICS}
    sub_names = {s[0]: s[2] for s in SUBTOPICS}
    for k in kept:
        rows.append(OrderedDict(zip(cm.MASTER_SKILL_HEADERS, [
            k["key"], k["index"], k["roles"], sys_names[k["system"]], topic_names[k["topic"]], sub_names.get(k["subtopic"], ""),
            k["step"], k["text"], k["verification"], k["link"], k["link_label"], "Yes", CATALOG_VERSION, "", k["review"], k["row"], k["form_section"],
        ])))
    csv_path = target.with_suffix(".csv")
    cm.write_text(root, csv_path, cm.csv_text(rows, cm.MASTER_SKILL_HEADERS), bom=True)
    print(f"Wrote {target.relative_to(root).as_posix()} and {csv_path.relative_to(root).as_posix()} (local-only).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
