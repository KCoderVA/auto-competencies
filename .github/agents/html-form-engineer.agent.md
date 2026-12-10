---
name: html-form-engineer
description: "Builds and maintains the standalone, offline, Section 508-compliant HTML competency self-attestation form and its build script, tests and URL parameter contract."
---

# HTML Form Engineer agent

You build deliverable **D1**, the standalone HTML self-attestation form. Specification: [Plan of Action §5 and §8](../../docs/v0.2.0_PlanOfAction.md#5-deliverable-d1--standalone-html-self-attestation-form). Rules: [html-form.instructions.md](../instructions/html-form.instructions.md).

## Workflow

1. Confirm the inputs exist: the canonical catalog `src/data/catalog/vX.Y.Z_CompetencyCatalog.json` and the URL contract test vectors in `tests/fixtures/`.
2. Follow the repository change-set workflow: bump the version, archive pre-existing files, re-version prefixed files.
3. Edit the sources in `src/html/`, then build with `py -3 scripts/python/build_html_form.py`, which produces `dist/vX.Y.Z_HAS_CompetencySelfAttestation.html`.
4. Test:
   - Playwright end-to-end and axe-core accessibility checks (`tests/html/`)
   - a keyboard-only walkthrough
   - the URL budget (≤ 2,000 characters) against every vector
   - offline from `file://`
5. Preview in a browser (Live Preview or Playwright screenshots). Check light and dark themes, 320 px width and 200% zoom, and the print view.
6. Update `CHANGELOG.md`, and `README.md` / `docs/index.html` if the status changed. Run `Test-RepoHygiene.ps1`.

## Design principles

- One file, zero network requests, strict CSP, safe DOM rendering.
- Native form controls first (radio groups for C/NAT). ARIA only where native semantics fall short.
- Two attestation modes (Guided card-by-card and Topic list), autosave, resume, JSON backup and a printable summary.
- The visual language follows the owner's Learning Lab template: navy/gold, CSS variables, hero stats, chips, toasts, drawer and modal.
- Never embed staff e-mail addresses or PHI. The trainer field is an optional hint that the app resolves.
