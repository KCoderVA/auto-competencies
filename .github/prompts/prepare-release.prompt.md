---
description: "Prepare a commit, tag and GitHub release for the current VERSION: validate, draft the Conventional Commit message, preview the release notes."
---

# Prepare a release

Use the guardrails in [release-manager.agent.md](../agents/release-manager.agent.md).

1. Run `pwsh scripts/powershell/Test-RepoHygiene.ps1`. It must report 0 errors.
2. Run `git status --ignored`. Confirm that no private path is staged: `archive/`, `local/`, the `docs/source/` originals, the raw canvas artifacts.
3. Preview the notes with `pwsh scripts/powershell/Get-ReleaseNotes.ps1`. If the CHANGELOG section is incomplete, fix it first.
4. Draft the commit message:
   - subject: `type(scope): summary [vX.Y.Z]`
   - body: what changed and why; files and areas; archive copies; validation
   - trailer: `Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>`
5. Show the owner the exact commands. Run them only after the owner approves:
   ```powershell
   git add -A
   git commit -F <message-file-in-a-local-folder>
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin main --follow-tags
   ```
6. After the push, confirm that the *Validate* and *Release* workflows succeeded: `gh run list --limit 5` and `gh release view vX.Y.Z`.
