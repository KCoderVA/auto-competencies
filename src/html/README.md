# HTML self-attestation form (source)

Phase 4 adds the source of deliverable **D1**:

- the template, styles and script modules (fixed names; referenced by the build script)
- a build with `scripts/python/build_html_form.py`, which injects the catalog JSON and the configuration into one self-contained file: `dist/vX.Y.Z_HAS_CompetencySelfAttestation.html`

Requirements: single file, no external requests, strict CSP, Section 508 / WCAG 2.1 AA, URL contract `pv=1`, and a total deep-link length ≤ 2,000 characters. See `.github/instructions/html-form.instructions.md` and Plan of Action §5 and §8.
