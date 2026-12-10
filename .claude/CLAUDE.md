# CLAUDE.md — Claude Code project memory

All AI-agent rules for this repository live in the root `AGENTS.md`. It is imported below so Claude Code always loads it:

@../AGENTS.md

## Quick reminders

- Write only inside this workspace. Bump `VERSION` first. Archive pre-existing files before changing them. Re-version `vX.Y.Z_` files. Log timestamped CHANGELOG entries.
- Never commit `archive/`, `local/` folders, `docs/source/` originals, raw canvas app artifacts, secrets, PHI or staff personal data.
- If a Canvas Authoring coauthoring session is active, run `sync_canvas` before editing `.pa.yaml` files.
- Finish with `pwsh scripts/powershell/Test-RepoHygiene.ps1` (0 errors).
