#!/usr/bin/env python3
"""Column dictionary of the SharePoint list ``HASCompetencySubmissions`` (deliverable D3).

One item per employee submission. Typed developer names (D-019), grouped A-O as in plan
section 7.3. Routing and signatures use Power Automate Approvals (D-025); recertification
uses 10 annual column groups on the original record, due on the anniversaries of the
classroom training date (D-028). Per-system result columns and topic choices come from the
canonical catalog, so they always match it.

Project: auto-competencies | Last updated in project version 0.3.0 (2026-12-10)
"""

from __future__ import annotations

from sp_schema import ListColumn

LIST_TITLE = "HASCompetencySubmissions"
LIST_DESCRIPTION = ("HAS competency submissions: one item per employee self-attestation, routed by Power Automate "
                    "Approvals (typed developer column names, decision D-019).")

STATUS_CHOICES = ("Submitted", "Awaiting Trainer", "Awaiting Supervisor", "Completed", "Completed - Education Plan",
                  "Not Approved", "Cancelled", "Needs Attention")
ASSESSMENT_CHOICES = ("Initial", "Annual Re-attestation")
ROLE_BY_CODE = {"SCH": "Scheduler", "ENR": "Enrollment", "AOD": "AOD", "SUP": "Supervisor", "ALL": "All Staff (Core)"}
ROLE_CHOICES = tuple(ROLE_BY_CODE.values())
LAUNCH_CHOICES = ("HTML Form", "App Direct")
SUPERVISOR_SOURCE_CHOICES = ("Entra Manager", "Selected by Employee")
DECISION_CHOICES = ("Approve", "Reject")
OVERALL_CHOICES = ("All Competent", "Education Plan Required", "Incomplete - Unanswered Skills")
SYSTEM_RESULT_CHOICES = ("Competent", "Needs Additional Training", "Incomplete", "Not in Scope")
REASSESS_CHOICES = ("Competent", "Still Needs Training")
RECERT_STATE_CHOICES = ("Not Started", "Current", "Due", "Overdue", "Completed", "Retired")
RECERT_YEARS = 10

GROUPS = {
    "A": "Identity and control",
    "B": "Employee (Office365Users.MyProfileV2 snapshot)",
    "C": "Supervisor (Office365Users.ManagerV2 or the employee's selection)",
    "D": "Trainer (Office365Users.UserProfileV2 of the selected trainer)",
    "E": "Classroom training",
    "F": "Employee submission and attestation",
    "G": "Trainer approval (Power Automate Approvals)",
    "H": "Supervisor approval (Power Automate Approvals)",
    "I": "Results summary",
    "J": "Per-skill payload",
    "K": "Per-system results",
    "L": "Per-topic summaries",
    "M": "Education plan (form Part 3)",
    "N": "Annual recertification (10 years)",
    "O": "Audit",
}


def _person_group(group: str, prefix: str, who: str, profile: str, extra: bool) -> list[ListColumn]:
    """Person column plus a demographics snapshot (kept even if the account changes later)."""
    g = group
    cols = [
        ListColumn(f"{prefix}_person", "User", f"{who} (Person).", g, required=True, indexed=True,
                   source=f"Person from {profile}.mail (claims i:0#.f|membership|<mail>)"),
        ListColumn(f"{prefix}Name_text", "Text", f"{who}: display name at submit time.", g, source=f"{profile}.displayName"),
    ]
    if extra:
        cols += [
            ListColumn(f"{prefix}GivenName_text", "Text", f"{who}: given name.", g, source=f"{profile}.givenName"),
            ListColumn(f"{prefix}Surname_text", "Text", f"{who}: surname.", g, source=f"{profile}.surname"),
        ]
    cols += [
        ListColumn(f"{prefix}Email_text", "Text", f"{who}: e-mail address.", g, indexed=True, source=f"{profile}.mail"),
        ListColumn(f"{prefix}UPN_text", "Text", f"{who}: user principal name.", g, source=f"{profile}.userPrincipalName"),
        ListColumn(f"{prefix}ObjectId_text", "Text", f"{who}: Entra ID object ID.", g, source=f"{profile}.id"),
        ListColumn(f"{prefix}JobTitle_text", "Text", f"{who}: job title.", g, source=f"{profile}.jobTitle"),
        ListColumn(f"{prefix}Department_text", "Text", f"{who}: department.", g, source=f"{profile}.department"),
        ListColumn(f"{prefix}Office_text", "Text", f"{who}: office location.", g, source=f"{profile}.officeLocation"),
    ]
    if extra:
        cols += [
            ListColumn(f"{prefix}Company_text", "Text", f"{who}: company name.", g, source=f"{profile}.companyName"),
            ListColumn(f"{prefix}City_text", "Text", f"{who}: city.", g, source=f"{profile}.city"),
            ListColumn(f"{prefix}State_text", "Text", f"{who}: state.", g, source=f"{profile}.state"),
        ]
    cols.append(ListColumn(f"{prefix}Phone_text", "Text", f"{who}: business phone.", g, source=f"First({profile}.businessPhones).Value"))
    return cols


def _approval_group(group: str, prefix: str, who: str) -> list[ListColumn]:
    g, flow = group, "Flow"
    return [
        ListColumn(f"{prefix}NotifiedOn_dt", "DateTime", f"The flow created the {who.lower()} approval (Notified).", g, owner=flow,
                   source="utcNow() after 'Create an approval'"),
        ListColumn(f"{prefix}ReceivedOn_dt", "DateTime",
                   f"The {who.lower()} first opened the record in the app from the approval link (Received). If never opened, the flow sets it to the response time (D-026).",
                   g, owner="App/Flow", source="App: Now() when blank; flow fallback: response date"),
        ListColumn(f"{prefix}SignedOn_dt", "DateTime", f"{who} signature date/time = approval response time.", g, owner=flow,
                   source="responses[0].responseDate of 'Wait for an approval'"),
        ListColumn(f"{prefix}Decision_choice", "Choice", f"{who} approval outcome.", g, choices=DECISION_CHOICES, owner=flow,
                   source="outcome of 'Wait for an approval'"),
        ListColumn(f"{prefix}Comments_mtext", "Note", f"{who} comments (approval response comments).", g, owner=flow,
                   source="responses[0].comments"),
        ListColumn(f"{prefix}SignedBy_text", "Text", f"E-mail of the person who responded to the {who.lower()} approval.", g, owner=flow,
                   source="responses[0].responder.email"),
        ListColumn(f"{prefix}ApprovalId_text", "Text", f"ID of the {who.lower()} approval (traceability).", g, owner=flow,
                   source="name of 'Create an approval'"),
    ]


def submission_columns(document: dict) -> list[ListColumn]:
    """All columns (Title first) for the catalog ``document`` (systems and topics)."""
    a, cols = "A", []
    cols += [
        ListColumn("Title", "Text", "Readable submission ID: CS-<yyyymmdd>-<first 8 characters of SubmissionGuid_text>, set by the app at SUBMIT FORM.",
                   a, required=True, indexed=True, source='"CS-" & Text(Now(), "yyyymmdd") & "-" & Upper(Left(gblSubmissionGuid, 8))'),
        ListColumn("SubmissionGuid_text", "Text", "GUID created when the review screen opens; makes SUBMIT FORM idempotent (the app checks for an existing item first).",
                   a, required=True, indexed=True, unique=True, source="GUID() kept in gblSubmissionGuid"),
        ListColumn("SubmissionStatus_choice", "Choice", "Lifecycle status (plan section 4.3).", a, required=True, indexed=True,
                   choices=STATUS_CHOICES, default="Submitted", owner="App/Flow", source='App: "Submitted"; flows: the later statuses'),
        ListColumn("AssessmentType_choice", "Choice", "Initial assessment or annual full re-attestation (D-028).", a, required=True,
                   choices=ASSESSMENT_CHOICES, default="Initial", param="at", source='If(Param("at") = "A", "Annual Re-attestation", "Initial")'),
        ListColumn("RecertCycle_num", "Number", "0 = initial; 1-10 = year of an annual re-attestation.", a, min_value=0, max_value=RECERT_YEARS,
                   source="0, or the open recert year for an annual re-attestation"),
        ListColumn("ParentSubmissionId_num", "Number", "For an annual re-attestation: SharePoint ID of the initial submission it renews (blank for initial).",
                   a, indexed=True, min_value=1, source="ID of the employee's latest completed initial submission"),
        ListColumn("EmployeeRole_choice", "Choice", "Role the employee attested for (D-017).", a, required=True, choices=ROLE_CHOICES, param="role",
                   source='Switch(Param("role"), "SCH", "Scheduler", "ENR", "Enrollment", "AOD", "AOD", "SUP", "Supervisor", "ALL", "All Staff (Core)")'),
        ListColumn("PositionTitle_text", "Text", "Position title (form identification table).", a, param="pos", source='Coalesce(Param("pos"), gblMe.jobTitle)'),
        ListColumn("ServiceStation_text", "Text", "Service/station (form identification table).", a, source='"HAS / 509 Augusta"'),
        ListColumn("PeriodStart_date", "Date", "Period covered: start (form identification table).", a, param="ps", source='DateValue(Param("ps"))'),
        ListColumn("PeriodEnd_date", "Date", "Period covered: end (form identification table).", a, param="pe", source='DateValue(Param("pe"))'),
        ListColumn("LaunchSource_choice", "Choice", "How the app was opened.", a, choices=LAUNCH_CHOICES, default="App Direct", param="src",
                   source='If(Param("src") = "html", "HTML Form", "App Direct")'),
        ListColumn("FormVersion_text", "Text", "Build version of the HTML form that produced the answers.", a, param="fv", source='Param("fv")'),
        ListColumn("ParamVersion_num", "Number", "URL parameter contract version (pv).", a, min_value=1, param="pv", source='Value(Param("pv"))'),
        ListColumn("CatalogVersion_text", "Text", "Catalog version the answers refer to, e.g. 2026.12.10.", a, required=True, param="cv", source='Param("cv")'),
        ListColumn("CatalogHash_text", "Text", "First 12 hex digits of the catalog content hash the HTML form embedded.", a, param="ch", source='Param("ch")'),
        ListColumn("AppVersion_text", "Text", "Canvas app version that wrote the item.", a, source="gblAppVersion (App.Formulas constant)"),
    ]
    cols += _person_group("B", "Employee", "Employee", "gblMe", extra=True)
    sup = _person_group("C", "Supervisor", "Supervisor", "gblSupervisor", extra=False)
    sup.append(ListColumn("SupervisorSource_choice", "Choice", "Where the supervisor came from.", "C", choices=SUPERVISOR_SOURCE_CHOICES,
                          default="Entra Manager", source='If(gblSupervisorSelected, "Selected by Employee", "Entra Manager")'))
    cols += sup
    trn = _person_group("D", "Trainer", "Trainer", "gblTrainer", extra=False)
    trn.append(ListColumn("TrainerHint_text", "Text", "Trainer hint typed in the HTML form (resolved and confirmed in the app).", "D", param="trn", source='Param("trn")'))
    cols += trn
    e = "E"
    cols += [
        ListColumn("ClassroomCompletedOn_dt", "DateTime", "Date (time optional) the classroom portion was completed; basis of the 10 annual recertification due dates (D-028).",
                   e, required=True, param="ctd", source='DateValue(Param("ctd"))'),
        ListColumn("ClassroomCourse_text", "Text", "Classroom course or session name (optional).", e, source="Text input"),
        ListColumn("ClassroomHours_num", "Number", "Classroom hours (optional).", e, decimals=1, min_value=0, source="Number input"),
    ]
    f = "F"
    cols += [
        ListColumn("HtmlStartedOn_dt", "DateTime", "Employee opened the HTML form (local time, from the form).", f, param="st", source='DateTimeValue(Param("st"))'),
        ListColumn("HtmlCompletedOn_dt", "DateTime", "Employee clicked REVIEW SUBMISSION in the HTML form.", f, param="ft", source='DateTimeValue(Param("ft"))'),
        ListColumn("SubmittedOn_dt", "DateTime", "SUBMIT FORM in the app = employee signature date/time.", f, required=True, indexed=True, source="Now() at Patch"),
        ListColumn("EmployeeAttested_bool", "Boolean", "Employee checked the Part IV attestation before SUBMIT FORM.", f, required=True, source="chkAttestation.Value"),
        ListColumn("EmployeeComments_mtext", "Note", "Employee comments: skills or classroom sessions needing remedial training.", f, param="cmt",
                   source='Param("cmt"), edited in the app'),
        ListColumn("CommentsTruncated_bool", "Boolean", "The HTML form shortened the comments to fit the link (the full text was on the clipboard).", f, param="ct",
                   source='Param("ct") = "1"'),
        ListColumn("RemedialRequested_bool", "Boolean", "Yes when any skill is NAT or the employee requests remedial training.", f,
                   source="gblCountN > 0 || tglRemedial.Value"),
    ]
    cols += _approval_group("G", "Trainer", "Trainer")
    cols += _approval_group("H", "Supervisor", "Supervisor")
    cols.append(ListColumn("FinalCopySentOn_dt", "DateTime", "The flow e-mailed the final copy to the employee, trainer and supervisor.", "H",
                           owner="Flow", source="utcNow() after 'Send an email (V2)'"))
    i = "I"
    cols += [
        ListColumn("InScopeCount_num", "Number", "Skills in scope for the role (ni).", i, required=True, min_value=0, param="ni", source='Value(Param("ni")), verified'),
        ListColumn("CompetentCount_num", "Number", "Skills marked Competent (nc).", i, required=True, min_value=0, param="nc", source='Value(Param("nc")), verified'),
        ListColumn("NatCount_num", "Number", "Skills marked Needs Additional Training (nn).", i, required=True, min_value=0, param="nn", source='Value(Param("nn")), verified'),
        ListColumn("UnansweredCount_num", "Number", "In-scope skills left unanswered (nu); allowed and flagged (D-027).", i, required=True, min_value=0, param="nu",
                   source='Value(Param("nu")), verified'),
        ListColumn("PercentCompetent_num", "Number", "CompetentCount / InScopeCount x 100.", i, decimals=1, min_value=0, max_value=100,
                   source="Round(100 * gblCountC / gblCountInScope, 1)"),
        ListColumn("OverallResult_choice", "Choice", "All Competent; Education Plan Required (any NAT); Incomplete (no NAT, some unanswered).", i,
                   required=True, indexed=True, choices=OVERALL_CHOICES, source="From the counts"),
        ListColumn("NatSkillKeys_mtext", "Note", "SkillKeys marked NAT, separated by ';'.", i, source="Concat of NAT SkillKeys"),
        ListColumn("UnansweredKeys_mtext", "Note", "SkillKeys left unanswered, separated by ';'.", i, source="Concat of unanswered SkillKeys"),
        ListColumn("NatSummary_mtext", "Note", "Readable NAT list: System > Topic > step. skill text, one per line.", i, source="Catalog LookUp per NAT skill"),
    ]
    j = "J"
    cols += [
        ListColumn("ResponseRle_mtext", "Note", "Run-length-encoded responses exactly as received (rs, encoding rle-v1).", j, required=True, param="rs", source='Param("rs")'),
        ListColumn("ResponseString_mtext", "Note", "Decoded responses: one character per ResponseIndex (C, N, X = not in scope, U = unanswered).", j,
                   source="gblResponseString"),
        ListColumn("ResponsesJson_mtext", "Note", 'In-scope answers keyed by SkillKey, e.g. {"CPRS-CON-003":"N"}.', j, source="JSON() of the decoded answers"),
        ListColumn("ResponseEncoding_text", "Text", "Encoding of ResponseRle_mtext.", j, source='"rle-v1"'),
        ListColumn("SkillsReport_html", "NoteHtml", "Readable HTML report built by the app from the catalog: System > Topic > skill with its result (D-022; at most 63,999 characters).",
                   j, source="Concat over the catalog, grouped by system and topic"),
        ListColumn("CatalogReferenceUrl_url", "URL", "Permanent link to the catalog reference page of CatalogVersion_text (D-022).", j,
                   source='"https://kcoderva.github.io/auto-competencies/catalog/" & gblCatalogVersion & "_CompetencyCatalog.html"'),
    ]
    for system in document["systems"]:
        cols.append(ListColumn(f"Sys{system['code']}_choice", "Choice",
                               f"Result for {system['fullName']}: Competent, Needs Additional Training (any NAT), Incomplete (some unanswered) or Not in Scope.",
                               "K", choices=SYSTEM_RESULT_CHOICES, source=f'From the answers of system {system["code"]}'))
    topic_names = tuple(t["name"] for t in document["topics"])
    for name, what in (("TopicsCompetent_choices", "Topics with every in-scope skill Competent."),
                       ("TopicsNeedTraining_choices", "Topics with at least one NAT skill."),
                       ("TopicsIncomplete_choices", "Topics with unanswered skills and no NAT.")):
        cols.append(ListColumn(name, "MultiChoice", what + " Fill-in allowed so new catalog topics need no schema change.", "L",
                               choices=topic_names, fill_in=True, source="From the answers per topic"))
    m = "M"
    cols += [
        ListColumn("EducationPlan_mtext", "Note", "Part 3 education plan: competency, educational intervention(s), reassessment date, verification method.", m,
                   owner="App/Flow", source="Trainer/supervisor input"),
        ListColumn("EducationPlanJson_mtext", "Note", "Education plan per NAT skill as JSON (SkillKey, intervention, reassessment date).", m, owner="App/Flow"),
        ListColumn("ReassessDue_date", "Date", "Reassessment due date for the NAT skills.", m, owner="App/Flow"),
        ListColumn("ReassessDoneOn_dt", "DateTime", "Reassessment completed.", m, owner="App/Flow"),
        ListColumn("ReassessResult_choice", "Choice", "Reassessment outcome.", m, choices=REASSESS_CHOICES, owner="App/Flow"),
    ]
    n = "N"
    for year in range(1, RECERT_YEARS + 1):
        nn = f"{year:02d}"
        cols += [
            ListColumn(f"Recert{nn}Due_date", "Date", f"Year-{year} recertification due date = classroom completion date + {year} year(s) (D-028).", n,
                       source=f"DateAdd(ClassroomCompletedOn, {year}, TimeUnit.Years)"),
            ListColumn(f"Recert{nn}NotifiedOn_dt", "DateTime", f"The daily recertification flow started the year-{year} approvals.", n, owner="Flow"),
            ListColumn(f"Recert{nn}EmployeeSignedOn_dt", "DateTime", f"Employee approved the year-{year} recertification (approval response time).", n, owner="Flow"),
            ListColumn(f"Recert{nn}SupervisorSignedOn_dt", "DateTime", f"Supervisor approved the year-{year} recertification (approval response time).", n, owner="Flow"),
            ListColumn(f"Recert{nn}SubmissionId_num", "Number", f"SharePoint ID of an optional year-{year} full re-attestation submission.", n,
                       min_value=1, owner="App/Flow"),
        ]
    cols += [
        ListColumn("NextRecertDue_date", "Date", "Earliest recertification due date still missing a signature; maintained by the flows.", n, indexed=True,
                   owner="App/Flow", source="App: Recert01Due; flows: next open year"),
        ListColumn("RecertState_choice", "Choice", "Recertification state.", n, choices=RECERT_STATE_CHOICES, default="Not Started", owner="Flow"),
        ListColumn("RecertCyclesDone_num", "Number", "Number of completed annual recertifications (0-10).", n, min_value=0, max_value=RECERT_YEARS, owner="Flow"),
    ]
    o = "O"
    cols += [
        ListColumn("LastActionBy_text", "Text", "Who or what performed the last action (person e-mail or flow name).", o, owner="App/Flow"),
        ListColumn("LastActionOn_dt", "DateTime", "Time of the last action.", o, owner="App/Flow"),
        ListColumn("WorkflowLog_mtext", "Note", "Append-only log from the app and flows, one line per action: <ISO time> | <actor> | <action>.", o, owner="App/Flow"),
        ListColumn("LastFlowRun_url", "URL", "Link to the last flow run (troubleshooting).", o, owner="Flow"),
    ]
    return cols


VIEW_FIELDS = ["Title", "Employee_person", "EmployeeRole_choice", "SubmissionStatus_choice", "SubmittedOn_dt", "Trainer_person",
               "Supervisor_person", "OverallResult_choice", "NextRecertDue_date"]
_ORDER = '<OrderBy><FieldRef Name="SubmittedOn_dt" Ascending="FALSE" /></OrderBy>'
_ME = '<Value Type="Integer"><UserID Type="Integer" /></Value>'


def views() -> list[dict]:
    def status(value: str) -> str:
        return f'<Eq><FieldRef Name="SubmissionStatus_choice" /><Value Type="Text">{value}</Value></Eq>'
    return [
        {"title": "All by Status", "default": True, "rowLimit": 100, "fields": VIEW_FIELDS,
         "query": '<GroupBy Collapse="TRUE" GroupLimit="100"><FieldRef Name="SubmissionStatus_choice" /></GroupBy>' + _ORDER},
        {"title": "My Submissions", "default": False, "rowLimit": 100, "fields": VIEW_FIELDS,
         "query": _ORDER + f'<Where><Eq><FieldRef Name="Employee_person" />{_ME}</Eq></Where>'},
        {"title": "Awaiting Me - Trainer", "default": False, "rowLimit": 100, "fields": VIEW_FIELDS,
         "query": _ORDER + f'<Where><And><Eq><FieldRef Name="Trainer_person" />{_ME}</Eq>{status("Awaiting Trainer")}</And></Where>'},
        {"title": "Awaiting Me - Supervisor", "default": False, "rowLimit": 100, "fields": VIEW_FIELDS,
         "query": _ORDER + f'<Where><And><Eq><FieldRef Name="Supervisor_person" />{_ME}</Eq>{status("Awaiting Supervisor")}</And></Where>'},
        {"title": "Education Plans Open", "default": False, "rowLimit": 100, "fields": VIEW_FIELDS + ["ReassessDue_date"],
         "query": _ORDER + '<Where><And><Eq><FieldRef Name="OverallResult_choice" /><Value Type="Text">Education Plan Required</Value></Eq>'
                           '<IsNull><FieldRef Name="ReassessDoneOn_dt" /></IsNull></And></Where>'},
        {"title": "Recert Due in 60 Days", "default": False, "rowLimit": 100, "fields": VIEW_FIELDS + ["RecertState_choice"],
         "query": '<OrderBy><FieldRef Name="NextRecertDue_date" /></OrderBy><Where><And><IsNotNull><FieldRef Name="NextRecertDue_date" /></IsNotNull>'
                  '<Leq><FieldRef Name="NextRecertDue_date" /><Value Type="DateTime"><Today OffsetDays="60" /></Value></Leq></And></Where>'},
    ]


# Old v0.1.0 list HAS_Training_Competency_Checklist -> new columns (plan section 7.4; decision on existing items: Q-13).
MIGRATION_MAP = [
    ("Trainee", "Employee_person (+ group B snapshot)"),
    ("Trainer", "Trainer_person (+ group D snapshot)"),
    ("Trainee_Supervisor", "Supervisor_person (+ group C snapshot)"),
    ("Status", "SubmissionStatus_choice (values re-mapped)"),
    ("StartDate (text)", "ClassroomCompletedOn_dt (parsed)"),
    ("Trainee_signature / Trainee_Signed_Date", "EmployeeAttested_bool / SubmittedOn_dt"),
    ("Trainer_Signature / Trainer_Signed_Date", "TrainerSignedBy_text / TrainerSignedOn_dt"),
    ("Supervisor_Signature / Trainee_Supervisor_Signed_Date", "SupervisorSignedBy_text / SupervisorSignedOn_dt"),
    ("Trainee_Comments", "EmployeeComments_mtext"),
    ("Trainer_Comments (rich text)", "TrainerComments_mtext (plain)"),
    ("Competency_Issued_Date", "SupervisorSignedOn_dt (completion date)"),
    ("Retrain_Boolian / Retrain_Date / Retrain_Comments", "RemedialRequested_bool / ReassessDue_date / EducationPlan_mtext"),
    ("TrainingType", "AssessmentType_choice"),
    ("Competency_Items", "NatSummary_mtext / ResponsesJson_mtext (not convertible 1:1: the old field lists only trained items)"),
    ("ChecklistLink", "(retired: the record itself is the checklist)"),
]
