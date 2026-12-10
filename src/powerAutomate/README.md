# Power Automate flows

Planned (Phase 6, standard connectors only):

| Flow | Trigger | Purpose |
|---|---|---|
| `CompSub-01-OnSubmit` | Power Apps (V2) | Route a new submission to the trainer; send a receipt to the employee |
| `CompSub-02-OnTrainerSigned` | Power Apps (V2) | Record the trainer sign-off; route to the supervisor |
| `CompSub-03-OnSupervisorSigned` | Power Apps (V2) | Complete the record; compute the 10 annual recertification due dates |
| `CompSub-04-RecertReminders` | Recurrence (daily) | Recertification reminders at 60/30/7 days and when overdue |
| `CompSub-05-StaleItemReminders` | Recurrence (weekdays) | Nudge, then escalate, items waiting on a trainer or supervisor |

Commit design notes and message templates here. Raw flow exports go to `exports/`, which is git-ignored until sanitized. Rules: `.github/instructions/power-automate.instructions.md`.
