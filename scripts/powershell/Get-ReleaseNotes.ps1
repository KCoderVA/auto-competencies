#Requires -Version 5.1
<#
.SYNOPSIS
    Prints (or writes) the release notes for one version, extracted from CHANGELOG.md.

.DESCRIPTION
    Used by .github/workflows/release.yml and locally before tagging. The notes are the body of
    the "## [X.Y.Z] - date" section, followed by a link to the full CHANGELOG at that tag.

.PARAMETER Version
    Version to extract (default: the VERSION file). A leading "v" is accepted.

.PARAMETER OutFile
    Optional output path inside the repository (UTF-8, no BOM).

.EXAMPLE
    pwsh scripts/powershell/Get-ReleaseNotes.ps1 -Version 0.1.1

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
[CmdletBinding()]
param(
    [string]$Version,
    [string]$OutFile
)
Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'ProjectTools.psm1') -Force

$root = Get-RepoRoot -StartPath $PSScriptRoot
if (-not $Version) { $Version = Get-ProjectVersion -RepoRoot $root }
$Version = $Version.Trim().TrimStart('v')
[void](ConvertTo-VersionObject -Version $Version)

$text = Read-TextFile -Path (Join-Path $root 'CHANGELOG.md')
$lines = $text -split "`r?`n"
$start = -1
for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match ('^## \[' + [regex]::Escape($Version) + '\]')) { $start = $i; break }
}
if ($start -lt 0) { throw "CHANGELOG.md has no section for version $Version." }
$end = $lines.Count
for ($i = $start + 1; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match '^## \[' -or $lines[$i] -match '^\[[^\]]+\]:\s') { $end = $i; break }
}
$body = @()
if ($end -gt $start + 1) { $body = @($lines[($start + 1)..($end - 1)]) }
while ($body.Count -gt 0 -and [string]::IsNullOrWhiteSpace($body[0])) { $body = @($body | Select-Object -Skip 1) }
while ($body.Count -gt 0 -and [string]::IsNullOrWhiteSpace($body[-1])) { $body = @($body | Select-Object -SkipLast 1) }

$repo = 'https://github.com/KCoderVA/auto-competencies'
$repoMatch = [regex]::Match($text, '(?m)^\[Unreleased\]:\s*(https://github\.com/[^/\s]+/[^/\s]+)/')
if ($repoMatch.Success) { $repo = $repoMatch.Groups[1].Value }

$notes = (($body -join "`n") + "`n`n---`n`nFull changelog: $repo/blob/v$Version/CHANGELOG.md`n")

if ($OutFile) {
    $target = Resolve-FullPath -Path $OutFile
    Assert-InsideRepo -FullPath $target -RepoRoot $root
    Write-TextFile -Path $target -Content $notes
    Write-Host "Release notes for v$Version written to $(Get-RelativeRepoPath -FullPath $target -RepoRoot $root)"
}
else {
    Write-Output $notes
}
