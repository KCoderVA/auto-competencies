---
applyTo: "src/powerAutomate/**"
description: "Power Automate flow rules: standard connectors, naming, error handling, idempotency, no hard-coded people."
---

# Power Automate flows

**Spec:** [Plan of Action §10](../../docs/v0.1.2_PlanOfAction.md#10-power-automate-flows-plan).

- **Standard connectors only:** SharePoint, Office 365 Outlook, Office 365 Users, Microsoft Teams, the Power Apps (V2) trigger and optionally Approvals. No HTTP triggers, premium connectors or Dataverse tables.
- **Naming:** `CompSub-NN-Purpose` (for example `CompSub-01-OnSubmit`). Power Apps references the flow without hyphens (`CompSub01OnSubmit`).
- Use **connection references**, owned by a service or shared account where policy allows.
- **Structure:** `Scope` blocks for Try / Catch (run after *has failed* or *timed out*) / Finally. The Catch block notifies the owner with the run URL.
- **Idempotency:** look up the item by `SubmissionGuid`, and update only when the status transition is valid. Never create duplicate rows on retry.
- **Timestamps:** write UTC (`utcNow()`) into Date-and-time columns; SharePoint displays them in the site time zone. Set `…NotifiedOn` when a notice is sent; the app sets `…ReceivedOn` when the record is first opened.
- **Recertification:** `RecertNNDueDate = addToTime(SupervisorSignedOn, NN, 'Year')` for NN = 1..10. Keep `NextRecertDueDate` and `RecertStatus` current.
- **No hard-coded people:** take recipients from the item (Employee, Trainer, Supervisor) or from a roster list.
- **Deep links** in notifications: `<app web link>&id=<ID>&mode=trainer|supervisor`.
- **Request limits:** avoid per-skill loops (hundreds of actions per submission). Work with the JSON payload instead.
- **Exports:** flow packages contain internal identifiers. Keep them in `src/powerAutomate/exports/` (git-ignored) unless sanitized. Commit design notes and message templates instead.
