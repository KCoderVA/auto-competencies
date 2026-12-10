---
description: "Write timestamped, public-facing CHANGELOG entries for the current version from the work done in this session."
---

# Log changes in CHANGELOG.md

1. Read `VERSION` and the top `## [X.Y.Z]` section of `CHANGELOG.md`. They must match; if they do not, stop and run `Update-ProjectVersion.ps1` first.
2. Make sure the section has the log line `_Logged YYYY-MM-DD HH:MM ±HH:MM (America/New_York) - <title>_`. Get the time from `Get-EasternTime` in `scripts/powershell/ProjectTools.psm1`.
3. Add complete-sentence entries grouped under **Added / Changed / Deprecated / Removed / Fixed / Security / Breaking**:
   - Name affected files in `code` format; use no relative links.
   - Describe only public-facing (committable) changes. Local-only items get a neutral note at most.
   - Never include PHI, staff names or e-mail addresses, or internal links with personal or tracking parameters.
4. Remove the placeholder line `- _Describe the changes in this change set._` if it is still there.
5. Run `pwsh scripts/powershell/Test-RepoHygiene.ps1` (it checks the CHANGELOG structure).

Work to log: ${input:work:Summarize what changed (optional)}
