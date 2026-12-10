# Security and Privacy Policy

## Supported versions

Only the latest release on `main` receives fixes. Before 1.0.0, every `0.y.z` release is a pre-release.

## Reporting a vulnerability or accidental data exposure

**Do not open a public issue.** Instead:

1. Use GitHub **private vulnerability reporting**: *Security → Report a vulnerability* (`/security/advisories/new`).
2. Include what was exposed or vulnerable (file, commit or release) and how you found it. **Do not copy the sensitive data itself into the report.**

The maintainer will acknowledge the report as soon as practical. If data was exposed, the maintainer will:

- remove it from the repository and its history
- rotate any affected credentials
- notify the appropriate VA privacy and security officers under local policy

## What counts as sensitive here

- Patient information (PHI) of any kind
- Staff personal data: e-mail addresses, names linked to people, phone numbers, employee IDs
- Internal URLs that contain personal identifiers or tracking parameters
- Credentials, connection strings, tokens or keys
- Raw Power Platform exports (`.msapp`, unpacked sources, flow packages) that have not been sanitized

## Preventive controls in this repository

- `.gitignore` keeps `archive/`, `local/` folders, the original source inputs and raw canvas artifacts out of Git.
- `scripts/powershell/Test-RepoHygiene.ps1` (run locally and in CI) blocks VA e-mail addresses, personal URL parameters, SSN-like numbers and private keys.
- Dependabot keeps GitHub Actions and Python dependencies current.
