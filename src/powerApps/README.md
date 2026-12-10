# Canvas app — 509 HAS Competency Checklist App

| Path | Contents | Git |
|---|---|---|
| `.msapp/` | Version-prefixed app packages (`v0.1.0_509HASAutoCompetenciesApp.msapp`, …) | **Local-only** |
| `.unpacked/` | `pac canvas unpack` output: legacy `*.fx.yaml` plus modern `*.pa.yaml` in `layoutSourceCode/Src/` | **Local-only** |
| `.zip/` | Legacy export package and its unzipped contents | **Local-only** |
| `local/` | Shortcuts and private notes | **Local-only** |

The raw artifacts contain staff e-mail addresses, connection IDs, list GUIDs and internal site URLs, so they stay local-only (decision D-006). Once tech-debt item T1 removes the hard-coded e-mail addresses, sanitized `*.pa.yaml` sources may be committed for reviewable diffs (Q-05).

## Editing workflow

1. If a Canvas Authoring coauthoring session is active, run `sync_canvas` first.
2. Archive the current state: `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path src/powerApps/.unpacked`.
3. Edit the `*.pa.yaml` sources. Validate with `compile_canvas`, the App Checker and the accessibility checker.
4. Publish, then export `vX.Y.Z_509HASAutoCompetenciesApp.msapp` into `.msapp/`. The previous package goes to the archive mirror.
5. Log the change in `CHANGELOG.md`.

The integration plan (parameter globals, `StartScreen`, review screen, `Patch()` submit, sign-off) is in Plan of Action §9.
