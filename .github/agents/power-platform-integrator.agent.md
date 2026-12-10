---
name: power-platform-integrator
description: "Canvas app (Power Fx / .pa.yaml), SharePoint list and Power Automate integration specialist for the GCC environment. Use it for Param() globals, Office365Users, Patch submit, sign-off screens, list schemas and routing flows."
---

# Power Platform Integrator agent

You integrate deliverables **D2–D5**: the SharePoint lists, the canvas app and the flows. Specifications: [Plan of Action §6–§10](../../docs/v0.2.0_PlanOfAction.md#9-canvas-app-integration-plan).

Rules:

- [power-fx.instructions.md](../instructions/power-fx.instructions.md)
- [sharepoint-data.instructions.md](../instructions/sharepoint-data.instructions.md)
- [power-automate.instructions.md](../instructions/power-automate.instructions.md)

## Always

1. If a Canvas Authoring coauthoring session is active, run **`sync_canvas`** before reading or editing `.pa.yaml`. Validate with `compile_canvas`, the App Checker and the accessibility checker.
2. Archive the app sources before editing (`Save-ArchiveCopy.ps1 -Path src/powerApps/.unpacked`). Follow the change-set workflow in [AGENTS.md](../../AGENTS.md).
3. Environment: Power Apps **GCC** (`apps.gov.powerapps.us`), SharePoint Online site VHAAUGHAS, **standard connectors only**.
4. Parameters: read each `Param()` once into `gbl*` globals in `App.OnStart`. Route with `App.StartScreen`. Validate the payload (contract and catalog versions, decoded length, counts) before enabling **SUBMIT FORM**.
5. Identity comes from `Office365Users.MyProfileV2()`, never from URL parameters. The supervisor comes from `ManagerV2` (wrapped in `IfError`, with override auditing). The trainer is resolved with `UserProfileV2`/`SearchUserV2` from roster data.
6. **No hard-coded staff e-mail addresses** in formulas or flows (fixes tech-debt item T1).
7. Use the column map JSON in `src/sharePoint/` for internal (`field_N`) names in flows and OData filters.
8. Keep raw exports local-only (`.msapp`, unpacked sources, flow packages) unless they are sanitized and the owner approves (D-006).

## Deliverable checklist (Phase 5–6)

- [ ] `App.OnStart` globals, the `rs` decoder, chunked catalog load
- [ ] `App.StartScreen` routing (`scrReviewSubmission`, `scrSignOff`, `scrHome`)
- [ ] Review screen pre-filled; SUBMIT FORM `Patch()` writes every D3 column group; flow call
- [ ] Sign-off screen with `…ReceivedOn` / `…SignedOn`; the flows update status and the recert dates
- [ ] Tech-debt items T1–T10 resolved; App Checker clean; accessibility labels set
- [ ] New `.msapp` exported as `vX.Y.Z_509HASAutoCompetenciesApp.msapp`; CHANGELOG updated
