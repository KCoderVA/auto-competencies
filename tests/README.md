# Tests

| Folder (added in its phase) | Contents |
|---|---|
| `python/` | `pytest` unit tests for the catalog and workbook builders (Phase 2+) |
| `html/` | Playwright end-to-end and axe-core accessibility tests for the HTML form (Phase 4+) |
| `fixtures/` | Version-prefixed shared fixtures, for example `vX.Y.Z_ParamContractVectors.json` (Phase 3+) |
| `powerApps/` | Manual canvas app test scripts as Markdown checklists (Phase 5+) |
| `flows/` | Manual flow test scripts and run-history checks (Phase 6+) |

Repository-level validation runs today: `pwsh scripts/powershell/Test-RepoHygiene.ps1`, locally and in the *Validate* GitHub workflow.

All test data is synthetic. Never use real staff or patient data.
