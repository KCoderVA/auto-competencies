---
applyTo: "src/html/**,dist/**/*.html,tests/html/**"
description: "Standalone HTML self-attestation form: single file, offline, Section 508, CSP, URL parameter contract."
---

# Standalone HTML self-attestation form

**Spec:** [Plan of Action §5 and §8](../../docs/v0.3.0_PlanOfAction.md#5-deliverable-d1--standalone-html-self-attestation-form).

## Hard requirements

- **One self-contained file** in `dist/vX.Y.Z_HAS_CompetencySelfAttestation.html`, built by `scripts/python/build_html_form.py` from `src/html/` and `src/data/catalog/`:
  - inline CSS, JS and SVG only
  - **no external requests** of any kind: no CDNs, fonts, analytics or fetches
- A `Content-Security-Policy` meta tag that allows no external origins (`default-src 'none'`, inline style and script, `img-src data:`, `form-action 'none'`).
- **Section 508 / WCAG 2.1 AA:**
  - native radio inputs in `fieldset`/`legend` for C/NAT, styled as segmented buttons
  - a skip link, landmarks and a logical heading order
  - visible focus; focus moves to the step heading on step change
  - `aria-live` progress announcements
  - contrast ≥ 4.5:1; status is never conveyed by color alone
  - works at 200% zoom and 320 px width; honors `prefers-reduced-motion`
- **Safe rendering:** use `textContent` or an escaping helper for all catalog and user text. No `eval`, no unsafe `innerHTML`. External links use `rel="noopener noreferrer"`.

## URL parameter contract (pv=1)

- Build the deep link from `CONFIG.appBaseUrl` + `?tenantId=` + parameters encoded with `encodeURIComponent`.
- Parameter names (case-sensitive): `pv`, `src`, `fv`, `cv`, `role`, `at`, `ctd`, `ps`, `pe`, `trn`, `pos`, `rs`, `ni`, `nc`, `nn`, `cmt`, `ct`, `st`, `ft`. **Never** use Microsoft's reserved names (`source`, `theme`, `locale`, `location`, `site`, `hint`, `debug`, `tenantId` as a custom parameter, and so on).
- `rs` = run-length encoding over `ResponseIndex` order with codes `C`/`N`/`X`/`U`, omitting the count when it is 1.
- `role` codes: `SCH`, `ENR`, `AOD`, `SUP`. `ALL` is reserved for an optional *All staff (core only)* choice (D-017).
- Hard budget: **total URL ≤ 2,000 characters.** If the comments do not fit, trim them at a word boundary, set `ct=1`, copy the full text to the clipboard and tell the user.
- Keep the shared test vectors in `tests/fixtures/` passing whenever the encoder changes.

## UX conventions

- VA navy/gold palette with CSS variables (see the owner's Learning Lab template patterns).
- A five-step wizard (Welcome → About → Competencies → Comments → Review), with Guided and Topic-list modes.
- Autosave to `localStorage` key `hasCompetency:v1:<catalogVersion>`. Provide *Start over* and JSON export/import.
- Light and dark themes, a print stylesheet that mirrors the paper form's Parts 1, 3 and IV, and toasts for feedback.
- Show `formVersion`, `catalogVersion` and the build date in the footer.
