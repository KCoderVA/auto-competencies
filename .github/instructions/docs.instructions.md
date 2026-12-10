---
applyTo: "docs/**,**/*.md"
description: "Documentation rules: version-prefixed documents, relative links, changelog format, concise public docs."
---

# Documentation rules

- Documents in `docs/` are version-prefixed (`vX.Y.Z_Title.md`). Exceptions: `docs/README.md` (index) and `docs/index.html` (GitHub Pages).
- Start every document with a small metadata table: document version, purpose and status.
- Use **relative links** between repository files (they are checked by `Test-RepoHygiene.ps1`). Never link to local-only paths (`docs/source/**`, `archive/`, `local/`).
- `docs/index.html` is served by GitHub Pages from `docs/` only. Link to other repository files with absolute `https://github.com/KCoderVA/auto-competencies/blob/main/...` URLs, and keep `<span id="projectVersion">` equal to `VERSION`.
- **`CHANGELOG.md`** follows Keep a Changelog:
  - section format `## [X.Y.Z] - YYYY-MM-DD`, then `_Logged YYYY-MM-DD HH:MM ±HH:MM (America/New_York) - title_`
  - categories: Added / Changed / Deprecated / Removed / Fixed / Security / Breaking
  - name files in `code` format; do not use relative links (the changelog is never rewritten)
- Keep `README.md` concise. It shows a status line in the form ``**Version:** `X.Y.Z` ``.
- Mermaid diagrams are welcome (they render on GitHub). Keep node labels short and avoid `;` inside sequence-diagram messages.
- When a decision is made, add it to `docs/project/v*_DecisionLog.md` and update the plan's open-questions table.
- Never include PHI, staff names linked to people or staff e-mail addresses, or internal links with personal or tracking parameters.
