HAS COMPETENCY SIDECAR  -  README
=================================

WHAT THIS IS
  A "sidecar" that sits next to the interactive competency form (HAS_Competency_Form.html).
  Employees double-click one shortcut. A small launcher script:

    1. identifies them from their Windows sign-in (name / e-mail from Active Directory),
    2. looks them up in the central database (Data\Submissions.csv) and decides whether this
       session is a new INITIAL assessment or an ANNUAL re-assessment (which cycle, when due),
    3. opens the form in Edge, pre-filled (identity, previous role/trainer/supervisor, live
       skill catalog, "last time you marked NAT" badges),
    4. watches the user's Downloads folder for the receipt file the form creates when they click
       REVIEW SUBMISSION, and writes it to the central database,
    5. tells the form "saved" (green banner) through ack.js.

  The form still opens the canvas PowerApp (with all the URL parameters) exactly as before - the
  PowerApp remains the place where the official SubmitForm / Patch() to SharePoint happens.
  The sidecar database is an additional, network-share record plus the source for Initial/Annual
  detection. (See "How this relates to SharePoint" below.)

FOLDER LAYOUT (this folder)
  HAS Competency Form.lnk        shortcut for employees (target: powershell.exe ... Start-CompetencyForm.ps1)
  Start-CompetencyForm.ps1       launcher + watcher (the thing that runs on the user's PC)
  Start-CompetencyForm.cmd       same thing as a double-clickable batch file (backup)
  Sidecar.Common.ps1             shared helper functions
  Merge-Inbox.ps1                admin script: merges Inbox\ receipts into the CSV database (idempotent)
  HAS_Competency_Form.html       the interactive form (copied to a fresh local temp folder on every launch)
  Config\sidecar.config.json     settings (see below)
  Config\catalog.json            the skill catalog the form loads at launch (replace to update skills)
  Data\Submissions.csv           ONE ROW PER RECEIPT (append-only; a re-review of the same form adds -R2, -R3 ...)
  Data\SubmissionExceptions.csv  ONE ROW PER Needs-training (N) / N/R (R) skill of each receipt
  Data\EmployeeStatus.csv        ONE ROW PER EMPLOYEE: InitialDate, Latest*, SubmissionCount, NextDueDate,
                                 and Recert01..10 Due / EmpDate / SupDate columns (filled in as annual cycles arrive)
  Data\Catalog_Reference.csv     readable copy of the catalog (reference only)
  Inbox\                         raw receipt JSON, one file per receipt:  <sam>_<receiptId>.json
  Logs\Launcher_yyyyMM.log       one line per event (start, decision, receipt saved/failed ...)
  Docs\                          this file, TEST-PLAN.txt, ACL-Hardening.txt

HOW INITIAL vs ANNUAL IS DECIDED  (done by the launcher, shown by the form)
  * No rows for this user in Submissions.csv  ->  INITIAL.
  * Any earlier row (latest receipt per FormId)  ->  ANNUAL, cycle = (annual forms so far) + 1, related to the
    user's first Initial form.
  * Due status uses annual.intervalDays (365) from the LAST submission:
        early   = next due date is more than annual.dueWindowDays (60) away
        due     = due within the window      overdue = past due
  * The employee can override the suggestion in the form (a confirmation is shown); the override is recorded
    (TypeOverridden = True) so supervisors can see it.

THE RECEIPT HAND-OFF (why Downloads?)
  A web page opened from a file cannot write to a network share. When the user clicks REVIEW SUBMISSION the page
  downloads  HAS-CC-RECEIPT_<FormId>-R<n>.json  (a normal browser download). The launcher polls the Downloads
  folder (it checks Edge's configured download folder, the Windows Downloads folder, and config "downloadFolder"),
  validates the file (schema, receipt-id pattern, size <= 2 MB, and that it belongs to the SAME Windows user),
  writes it to the central Inbox, appends it to the CSVs under a share-wide lock, and removes the local copy.
  If the user closes the launcher early, the file simply waits in Downloads and is uploaded the next time they
  start the launcher. If the share is unreachable, the receipt is kept in %LOCALAPPDATA%\HAS_Competency\Outbox
  and uploaded automatically later; it also counts as history for the next launch.

CONFIG (Config\sidecar.config.json)
  writeMode                 "Direct"    launcher writes Inbox file AND the CSVs (prototype default; users need modify
                                         rights on Data\).
                            "InboxOnly" launcher only drops the Inbox file; a scheduled Merge-Inbox.ps1 (service
                                         account) updates the CSVs. Recommended for production (see ACL-Hardening.txt).
  downloadFolder            force a specific folder to watch ("" = auto-detect)
  deleteLocalReceiptAfterSave   true = remove the receipt from Downloads once it is safely stored
  requireIdentityMatch      true = reject receipts whose user.sam differs from the Windows user running the launcher
  adLookup                  true = use Active Directory for display name / e-mail / title
  lockTimeoutSeconds        how long to wait for the CSV write lock before leaving the receipt in the Inbox
  sessionRetentionDays      how long local temp session folders are kept
  watch.maxMinutes          the launcher stops watching after this long (default 120)
  watch.idleMinutesAfterReceipt  ... or this long after the last receipt (default 15)
  annual.intervalDays / dueWindowDays / maxCycles   re-assessment rules (365 / 60 / 10)

DEVELOPER SWITCHES  (run from PowerShell in this folder)
  .\Start-CompetencyForm.ps1 -SelfTest                  checks access to every folder, identity, Edge, Downloads
  .\Start-CompetencyForm.ps1 -TestUser "sam|e-mail|Name"  behave as another user (no AD needed)
  .\Start-CompetencyForm.ps1 -NoBrowser                 build the session but do not open Edge
  .\Start-CompetencyForm.ps1 -ProcessOnce               process receipts already in Downloads, then exit
  .\Start-CompetencyForm.ps1 -WatchSeconds 60           short watch window for testing
  .\Merge-Inbox.ps1 [-WhatIf]                           merge any receipts the CSVs do not have yet

UPDATING THINGS
  * New launcher / form version: re-run Setup-Sidecar.ps1 (program files refresh; Config and Data are kept).
  * New skill catalog: in the form open "Administrator tools" > Catalog > Export catalog.json, and drop the file
    into Config\ (employees get it on their next launch). Keep ResultIndex numbers permanent.
  * Change annual rules / write mode: edit Config\sidecar.config.json.

PRIVACY / SECURITY NOTES (please read)
  * Submissions.csv holds names, e-mails, results and comments. In the prototype the launcher reads that file to find
    the signed-in user's rows, which means anyone who can run the launcher can open the file. For production, use
    InboxOnly mode and the per-user ACL ideas in ACL-Hardening.txt, or move the data to SharePoint / SQL.
  * Values typed into the form are not trusted: the launcher stamps hostname/time itself, rejects receipts from a
    different user, and neutralizes spreadsheet-formula text (a leading = + - @) in CSV cells.
  * Do not put Veteran/patient information in the comments box (the form warns about this).
  * The launcher only reads the Downloads folder for files named HAS-CC-RECEIPT_*.json.

HOW THIS RELATES TO SHAREPOINT / THE POWERAPP
  The PowerApp is still the system of record for the official submission, signatures and Power Automate flows.
  The sidecar CSVs are (a) a network-share copy of every self-assessment receipt, (b) the lookup that tells the form
  whether to run Initial or Annual. You can later import Submissions.csv into the SharePoint list, or have the
  PowerApp read ccType / ccCycle / ccRel (new URL parameters) which the form now passes along.

KNOWN LIMITS OF THE PROTOTYPE
  * A receipt is created when the user clicks REVIEW SUBMISSION (self-assessment completed), not when the
    final SUBMIT FORM button is pressed inside the PowerApp (the page cannot see that).
  * CSV files are fine for hundreds of employees; for thousands, or if you need real row-level security, use SQL/SharePoint.
  * Edge must be allowed to open file:// pages and to download .json files without a blocking prompt.
  * Supervisor re-certification dates (Recert##SupDate) are placeholders for a later step; nothing fills them yet.
