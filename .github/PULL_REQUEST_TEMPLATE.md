## Summary

<!-- What does this change set do and why? Link the issue(s): Closes #123 -->

## Version and changelog

- New `VERSION`: `x.y.z` (bump type: PATCH / MINOR / MAJOR)
- [ ] `CHANGELOG.md` section `[x.y.z]` complete, with a `_Logged … (America/New_York)_` line
- [ ] `README.md` and `docs/index.html` updated (or not affected)

## Archive and naming

- [ ] Every pre-existing file that was modified, moved or deleted has an unmodified copy in the local `archive/` mirror
- [ ] Version-prefixed files were re-versioned (`Rename-VersionedFile.ps1`); no broken references

## Validation

- [ ] `pwsh scripts/powershell/Test-RepoHygiene.ps1` passes
- [ ] Relevant tests pass (list them):

## Privacy and accessibility

- [ ] No PHI, no staff personal data, no internal links with personal or tracking parameters
- [ ] No private paths committed (`archive/`, `local/`, `docs/source/` originals, raw canvas artifacts)
- [ ] UI changes keep Section 508 / WCAG 2.1 AA (keyboard, labels, contrast, focus)

## Notes for reviewers

<!-- Screenshots (sanitized), migration steps, follow-ups -->
