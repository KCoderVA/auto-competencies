# Tests

| Folder | Contents | Run |
|---|---|---|
| `python/` | `pytest` tests: catalog model helpers, integrity and privacy of the committed catalog, cleanup decisions, the SharePoint builder (outputs current and deterministic), and a master-to-catalog rebuild check (skipped without the local-only master) | `.venv\Scripts\python -m pytest -q tests/python` |
| `js/` | `node:test` tests: the provisioning script runs against an in-memory mock of the SharePoint REST API (fresh site, idempotent re-run, dry run, full catalog) | `node --test tests/js/provision.test.mjs` |
| `fixtures/` | Version-prefixed shared fixtures, such as the URL contract vectors (Phase 3+) | — |
| `html/`, `powerApps/`, `flows/` | HTML end-to-end and accessibility tests, and manual app and flow test scripts (Phases 4–6) | — |

Repository-level validation: `pwsh scripts/powershell/Test-RepoHygiene.ps1`. CI (`.github/workflows/validate.yml`) runs the hygiene check, script analysis and both test suites on every push and pull request.

All test data is synthetic. Never use real staff or patient data.
