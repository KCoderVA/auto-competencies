#Requires -Version 5.1
<#
.SYNOPSIS
    Bumps the project version (VERSION file) and opens a timestamped CHANGELOG section.

.DESCRIPTION
    Run at the START of every change set (owner rule). Steps:
      1. Reads VERSION and computes the next version (-Part) or validates -Version.
      2. Archives the unmodified VERSION and CHANGELOG.md (archive mirror).
      3. Writes the new VERSION.
      4. Inserts "## [X.Y.Z] - YYYY-MM-DD" with a "_Logged ..." line (America/New_York) under
         [Unreleased], moving any [Unreleased] entries into the new section, and updates the
         compare links at the bottom of the CHANGELOG.

.PARAMETER Part
    Major, Minor or Patch.

.PARAMETER Version
    Explicit new version (MAJOR.MINOR.PATCH); must be greater than the current version.

.PARAMETER Title
    Short change-set title written on the "_Logged ..." line.

.PARAMETER NoChangelog
    Only update VERSION (not recommended).

.EXAMPLE
    pwsh scripts/powershell/Update-ProjectVersion.ps1 -Part Patch -Title "Fix catalog typos"

.EXAMPLE
    pwsh scripts/powershell/Update-ProjectVersion.ps1 -Version 0.2.0 -Title "Catalog workbook" -WhatIf

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName = 'Part')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Part')]
    [ValidateSet('Major', 'Minor', 'Patch')]
    [string]$Part,

    [Parameter(Mandatory, ParameterSetName = 'Explicit')]
    [string]$Version,

    [string]$Title = '',

    [switch]$NoChangelog
)
Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'ProjectTools.psm1') -Force

$root = Get-RepoRoot -StartPath $PSScriptRoot
$current = Get-ProjectVersion -RepoRoot $root
$new = if ($PSCmdlet.ParameterSetName -eq 'Part') { Step-SemVer -Version $current -Part $Part } else { $Version.Trim().TrimStart('v') }
if ((ConvertTo-VersionObject -Version $new) -le (ConvertTo-VersionObject -Version $current)) {
    throw "New version $new must be greater than the current version $current."
}

$versionPath = Join-Path $root 'VERSION'
$changelogPath = Join-Path $root 'CHANGELOG.md'
$now = Get-EasternTime
$date = $now.Time.ToString('yyyy-MM-dd')
$logged = '_Logged {0} {1} ({2})' -f $now.Time.ToString('yyyy-MM-dd HH:mm'), $now.Offset, $now.Zone
if ($Title) { $logged += ' - ' + $Title.Trim() }
$logged += '_'

Write-Host "Version: $current -> $new"

# 1. Archive the unmodified files first (owner rule). They are recorded under the NEW change set.
$toArchive = @($versionPath)
if (-not $NoChangelog -and (Test-Path -LiteralPath $changelogPath)) { $toArchive += $changelogPath }
Save-ProjectArchiveCopy -Path $toArchive -RepoRoot $root -ChangeSet $new -WhatIf:$WhatIfPreference | Format-Table -AutoSize | Out-String -Width 200 | Write-Host

# 2. VERSION
if ($PSCmdlet.ShouldProcess('VERSION', "Set to $new")) {
    Write-TextFile -Path $versionPath -Content ($new + "`n")
}

# 3. CHANGELOG
if (-not $NoChangelog) {
    if (-not (Test-Path -LiteralPath $changelogPath)) { throw 'CHANGELOG.md not found.' }
    $text = Read-TextFile -Path $changelogPath
    $newline = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($l in ($text -split "`r?`n")) { $lines.Add($l) }

    $unreleased = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^## \[Unreleased\]\s*$') { $unreleased = $i; break } }
    if ($unreleased -lt 0) { throw 'CHANGELOG.md has no "## [Unreleased]" heading.' }
    $next = $lines.Count
    for ($i = $unreleased + 1; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^## \[' -or $lines[$i] -match '^\[[^\]]+\]:\s') { $next = $i; break }
    }
    if ($lines.Count -gt $next -and $lines[$next] -match ('^## \[' + [regex]::Escape($new) + '\]')) {
        throw "CHANGELOG.md already contains a section for $new."
    }

    $moved = @()
    if ($next -gt $unreleased + 1) { $moved = @($lines.GetRange($unreleased + 1, $next - $unreleased - 1)) }
    while ($moved.Count -gt 0 -and [string]::IsNullOrWhiteSpace($moved[0])) { $moved = @($moved | Select-Object -Skip 1) }
    while ($moved.Count -gt 0 -and [string]::IsNullOrWhiteSpace($moved[-1])) { $moved = @($moved | Select-Object -SkipLast 1) }

    $section = New-Object System.Collections.Generic.List[string]
    $section.Add('')
    $section.Add("## [$new] - $date")
    $section.Add('')
    $section.Add($logged)
    $section.Add('')
    if ($moved.Count -gt 0) { foreach ($m in $moved) { $section.Add($m) } }
    else { $section.Add('### Changed'); $section.Add(''); $section.Add('- _Describe the changes in this change set._') }
    $section.Add('')

    $output = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -le $unreleased; $i++) { $output.Add($lines[$i]) }
    foreach ($s in $section) { $output.Add($s) }
    for ($i = $next; $i -lt $lines.Count; $i++) { $output.Add($lines[$i]) }

    # Compare links: [Unreleased]: <repo>/compare/vOLD...HEAD  ->  vNEW...HEAD, plus [NEW]: <repo>/compare/vOLD...vNEW
    for ($i = 0; $i -lt $output.Count; $i++) {
        if ($output[$i] -match '^\[Unreleased\]:\s*(?<repo>https://github\.com/[^/\s]+/[^/\s]+)/compare/v(?<old>[0-9.]+)\.\.\.HEAD\s*$') {
            $repo = $Matches['repo']
            $old = $Matches['old']
            $output[$i] = "[Unreleased]: $repo/compare/v$new...HEAD"
            $output.Insert($i + 1, "[$new]: $repo/compare/v$old...v$new")
            break
        }
    }

    $result = ($output -join $newline)
    if (-not $result.EndsWith($newline)) { $result += $newline }
    if ($PSCmdlet.ShouldProcess('CHANGELOG.md', "Add section [$new] - $date")) {
        Write-TextFile -Path $changelogPath -Content $result
    }
}

Write-Host ''
Write-Host "Next steps for change set $new :"
Write-Host '  1. Save-ArchiveCopy.ps1 -Path <pre-existing files you will modify, move or delete>'
Write-Host '  2. Rename-VersionedFile.ps1 -Path <version-prefixed files you will modify>'
Write-Host '  3. Fill in the CHANGELOG section, update README.md / docs/index.html if affected'
Write-Host '  4. Test-RepoHygiene.ps1'
