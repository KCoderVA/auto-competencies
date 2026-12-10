---
applyTo: "src/powerApps/**"
description: "Canvas app (Power Fx / .pa.yaml) rules: sync first, archive, Param globals, Office365Users V2, delegation, no hard-coded people."
---

# Canvas app (Power Apps GCC) rules

**Spec:** [Plan of Action §8–§9](../../docs/v0.3.0_PlanOfAction.md#9-canvas-app-integration-plan).

## Before editing

1. If a Canvas Authoring coauthoring session is active, run `sync_canvas` first so the local `.pa.yaml` files are current.
2. Archive the current sources and the `.msapp`: `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path src/powerApps/.unpacked`.
3. Edit the `*.pa.yaml` sources. Validate with `compile_canvas`, the App Checker and the accessibility checker. Never hand-edit `Entropy/`, `Connections/`, `pkgs/` or checksum files.
4. After publishing, export `src/powerApps/.msapp/vX.Y.Z_509HASAutoCompetenciesApp.msapp`. Raw artifacts stay local-only (decision D-006).

## Power Fx conventions

- **Naming:**
  - globals set from `Param()` use `gbl*`
  - collections use `col*`
  - context variables use `loc*`
  - named formulas use `nf*`
  - screens use `scr*`
  - controls get type prefixes (`btn`, `lbl`, `txt`, `gal`, `cmb`, `dte`, `chk`, `tgl`)
- **Parameters:** read each `Param("…")` once in `App.OnStart` into `gbl*` globals and convert types explicitly (`Value`, `DateValue`). Parameter names are case-sensitive; never use reserved names.
- **Start screen:** route with `App.StartScreen` using `Param()` directly. Do not call `Navigate()` in `OnStart`.
- **Decoding `rs`:** `Concat(MatchAll(gblResponseRle, "(?<code>[CNXU])(?<run>\d*)") As r, Concat(Sequence(Coalesce(Value(r.run), 1)), r.code))`.
- **Validate before submit:** contract version, catalog version, decoded length equal to the catalog's maximum `ResponseIndex`, counts equal to `ni`/`nc`/`nn`, no `U` codes, role in the allowed set, classroom date not in the future.
- **Office365Users:** use V2 operations only (`MyProfileV2`, `ManagerV2`, `UserProfileV2`, `SearchUserV2`). Call `MyProfileV2()` once (global or named formula). Wrap `ManagerV2` in `IfError`.
- **No hard-coded people:** no e-mail addresses or names in formulas. Read trainer rosters from data (a SharePoint list or Entra group).
- **Person columns:** patch `{Claims: "i:0#.f|membership|" & Lower(mail), DisplayName, Email, Department, JobTitle, Picture}`, and also write the snapshot text columns.
- **Delegation:** load the catalog in delegable chunks of ≤ 500 rows by `ResponseIndex_num` ranges. Avoid non-delegable filters on large lists. Keep explicit column selection on.
- **SharePoint column names** follow the typed convention (D-019, plan §4.5): `TopicName_text`, `ResponseIndex_num`, `IsActive_bool`, `SubmittedOn_dt`, `SubmissionStatus_choice` (read `.Value`), `Employee_person`. Show friendly labels in the UI; never rename columns to match labels.
- **Submit:** `Patch()` returns the record. Check `IsError`, then call the flow (`CompSub01OnSubmit.Run(rec.ID)`) and navigate to the confirmation screen.
- **Errors and accessibility:** use `IfError`/`Notify` with clear messages. Set an `AccessibleLabel` on every interactive control, keep a logical tab order and meet contrast requirements.
- **Version label:** the app shows `nfAppVersion`, which equals the project `VERSION` at publish time.
