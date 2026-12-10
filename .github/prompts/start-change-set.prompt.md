---
description: "Start a change set the right way: bump VERSION, archive pre-existing files, re-version prefixed files, then make the change."
---

# Start a change set (version, archive, re-version)

Follow [AGENTS.md](../../AGENTS.md). For the change described below:

1. Decide the bump type: PATCH (docs, fixes, data corrections), MINOR (new deliverable or feature) or MAJOR (breaking change after 1.0). Explain the choice in one sentence.
2. Run `pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part <type> -Title "<short title>"`.
3. List every **pre-existing** file you will modify, move or delete, and archive them all: `pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path <files>`.
4. For each version-prefixed file in that list whose prefix is older than `VERSION`, run `pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <file> -WhatIf`, review the output, then run it without `-WhatIf`.
5. Make the change, writing only inside the workspace and keeping the root clean.
6. Fill in the new `CHANGELOG.md` section (replace the placeholder), and update `README.md` / `docs/index.html` if affected.
7. Run `pwsh scripts/powershell/Test-RepoHygiene.ps1` and fix everything until it reports 0 errors.
8. Summarize: the new version, the files changed, the archive copies made and the validation result. Propose a Conventional Commit message.

Change to make: ${input:change:Describe the change set}
