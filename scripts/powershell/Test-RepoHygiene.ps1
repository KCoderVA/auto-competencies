#Requires -Version 5.1
<#
.SYNOPSIS
    Validates repository hygiene against the owner's rules.

.DESCRIPTION
    Checks (Project Conventions, docs/project/vX.Y.Z_ProjectConventions.md):
      1. VERSION is MAJOR.MINOR.PATCH.
      2. Required files exist; the root contains only allowlisted entries.
      3. CHANGELOG.md: [Unreleased] present, newest released section equals VERSION, dated,
         newest-first, unique, each with a "_Logged YYYY-MM-DD HH:MM +-HH:MM" line, no placeholders.
      4. LICENSE is the Apache License 2.0.
      5. No private/local-only path is committable (detects .gitignore gaps once Git is initialized).
      6. File-name prefixes: docs/**/*.md (except README.md), dist/**, src/data/**,
         src/sharePoint/** and tests/fixtures/** carry vX.Y.Z_ or yyyy.mm.dd_; no prefix is newer
         than VERSION; date prefixes are valid dates.
      7. Relative links in Markdown/HTML resolve and never point at local-only paths.
      8. Sensitive data: VA e-mail addresses, personal URL parameters, SSN-like numbers, private keys.
      9. README.md and docs/index.html state the current version.

    Exit code 0 = no errors (warnings allowed unless -Strict); 1 = errors found.
    In GitHub Actions, issues are emitted as workflow annotations.

.EXAMPLE
    pwsh scripts/powershell/Test-RepoHygiene.ps1

.EXAMPLE
    pwsh scripts/powershell/Test-RepoHygiene.ps1 -Strict

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
[CmdletBinding()]
param(
    [switch]$Strict,
    [switch]$SkipLinks,
    [switch]$SkipSensitiveScan
)
Set-StrictMode -Version 3.0
$ErrorActionPreference = 'Stop'
Import-Module (Join-Path $PSScriptRoot 'ProjectTools.psm1') -Force

$root = Get-RepoRoot -StartPath $PSScriptRoot
$inCI = ($env:GITHUB_ACTIONS -eq 'true')
$issues = New-Object System.Collections.Generic.List[object]

function Add-Issue {
    param(
        [Parameter(Mandatory)][ValidateSet('error', 'warning')][string]$Level,
        [Parameter(Mandatory)][string]$Message,
        [string]$File = '',
        [int]$Line = 0
    )
    $issues.Add([pscustomobject]@{ Level = $Level; File = $File; Line = $Line; Message = $Message })
}

function Get-LineNumber {
    param([string]$Text, [int]$Index)
    if ($Index -le 0) { return 1 }
    return ($Text.Substring(0, [Math]::Min($Index, $Text.Length)) -split "`n").Count
}

# --- 1. VERSION ---------------------------------------------------------------------------
$version = $null
$versionObject = $null
try {
    $version = Get-ProjectVersion -RepoRoot $root
    $versionObject = ConvertTo-VersionObject -Version $version
}
catch {
    Add-Issue -Level error -Message $_.Exception.Message -File 'VERSION'
}

# --- 2. Required files and root allowlist ------------------------------------------------
$required = @('README.md', 'CHANGELOG.md', 'LICENSE', 'VERSION', 'AGENTS.md', '.gitignore', '.gitattributes', '.editorconfig', 'docs/index.html')
foreach ($r in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $root $r) -PathType Leaf)) {
        Add-Issue -Level error -Message 'Required file is missing.' -File $r
    }
}
$allowedRootFiles = @('README.md', 'CHANGELOG.md', 'LICENSE', 'VERSION', 'AGENTS.md', '.gitignore', '.gitattributes', '.editorconfig')
$allowedRootDirs = @('.git', '.github', '.vscode', '.claude', 'archive', 'dist', 'docs', 'scripts', 'src', 'tests', '.venv')
foreach ($entry in @(Get-ChildItem -LiteralPath $root -Force)) {
    if ($entry.PSIsContainer -and $allowedRootDirs -notcontains $entry.Name) {
        Add-Issue -Level error -Message 'Unexpected folder in the repository root (root allowlist, Conventions section 8).' -File $entry.Name
    }
    elseif (-not $entry.PSIsContainer -and $allowedRootFiles -notcontains $entry.Name) {
        Add-Issue -Level error -Message 'Unexpected file in the repository root (root allowlist, Conventions section 8).' -File $entry.Name
    }
}

# --- 3. CHANGELOG -------------------------------------------------------------------------
$changelogPath = Join-Path $root 'CHANGELOG.md'
if (Test-Path -LiteralPath $changelogPath) {
    $clLines = (Read-TextFile -Path $changelogPath) -split "`r?`n"
    $sections = New-Object System.Collections.Generic.List[object]
    for ($i = 0; $i -lt $clLines.Count; $i++) {
        if ($clLines[$i] -match '^## \[(?<v>[^\]]+)\](?:\s+-\s+(?<d>\d{4}-\d{2}-\d{2}))?\s*$') {
            $sections.Add([pscustomobject]@{ Version = $Matches['v']; Date = $Matches['d']; Line = $i + 1 })
        }
        elseif ($clLines[$i] -match '^## ') {
            Add-Issue -Level warning -Message 'Unrecognized level-2 heading (expected "## [X.Y.Z] - YYYY-MM-DD").' -File 'CHANGELOG.md' -Line ($i + 1)
        }
    }
    if (-not ($sections | Where-Object { $_.Version -eq 'Unreleased' })) {
        Add-Issue -Level warning -Message 'CHANGELOG has no "## [Unreleased]" section.' -File 'CHANGELOG.md'
    }
    $released = @($sections | Where-Object { $_.Version -ne 'Unreleased' })
    if ($released.Count -eq 0) {
        Add-Issue -Level error -Message 'CHANGELOG has no released version section.' -File 'CHANGELOG.md'
    }
    else {
        if ($version -and $released[0].Version -ne $version) {
            Add-Issue -Level error -Message "Newest released CHANGELOG section is [$($released[0].Version)] but VERSION is $version." -File 'CHANGELOG.md' -Line $released[0].Line
        }
        $seen = @{}
        for ($k = 0; $k -lt $released.Count; $k++) {
            $s = $released[$k]
            $valid = $s.Version -match '^\d+\.\d+\.\d+$'
            if (-not $valid) { Add-Issue -Level error -Message "Invalid version heading [$($s.Version)]." -File 'CHANGELOG.md' -Line $s.Line }
            if (-not $s.Date) { Add-Issue -Level error -Message "Section [$($s.Version)] has no date." -File 'CHANGELOG.md' -Line $s.Line }
            if ($seen.ContainsKey($s.Version)) { Add-Issue -Level error -Message "Duplicate section [$($s.Version)]." -File 'CHANGELOG.md' -Line $s.Line }
            $seen[$s.Version] = $true
            if ($k -gt 0 -and $valid -and $released[$k - 1].Version -match '^\d+\.\d+\.\d+$') {
                if ((ConvertTo-VersionObject -Version $s.Version) -ge (ConvertTo-VersionObject -Version $released[$k - 1].Version)) {
                    Add-Issue -Level error -Message 'Released sections must be ordered newest first.' -File 'CHANGELOG.md' -Line $s.Line
                }
            }
            $stop = if ($k + 1 -lt $released.Count) { $released[$k + 1].Line - 2 } else { $clLines.Count - 1 }
            $body = if ($stop -ge $s.Line) { ($clLines[$s.Line..$stop] -join "`n") } else { '' }
            if ($body -notmatch '(?m)^_Logged \d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{2}:\d{2}') {
                Add-Issue -Level warning -Message "Section [$($s.Version)] has no '_Logged YYYY-MM-DD HH:MM +-HH:MM' line." -File 'CHANGELOG.md' -Line $s.Line
            }
            if ($body -match '_Describe the changes in this change set\._') {
                Add-Issue -Level error -Message "Placeholder text left in section [$($s.Version)]." -File 'CHANGELOG.md' -Line $s.Line
            }
        }
    }
}

# --- 4. LICENSE ---------------------------------------------------------------------------
$licensePath = Join-Path $root 'LICENSE'
if (Test-Path -LiteralPath $licensePath) {
    $license = Read-TextFile -Path $licensePath
    if ($license -notmatch 'Apache License' -or $license -notmatch 'Version 2\.0, January 2004') {
        Add-Issue -Level error -Message 'LICENSE is not the Apache License 2.0 text (decision D-001).' -File 'LICENSE'
    }
}

# --- 5. Committable files ---------------------------------------------------------------
$files = @(Get-RepoFileList -RepoRoot $root | ForEach-Object {
        [pscustomobject]@{ Full = $_; Rel = (Get-RelativeRepoPath -FullPath $_ -RepoRoot $root) }
    })
foreach ($f in $files) {
    if (Test-PrivatePath -RelativePath $f.Rel) {
        Add-Issue -Level error -Message 'Private/local-only path would be committed - fix .gitignore.' -File $f.Rel
    }
}

# --- 6. File-name prefixes -----------------------------------------------------------------
foreach ($f in $files) {
    $name = ($f.Rel -split '/')[-1]
    $parts = Split-PrefixedName -Name $name
    $needsPrefix = (
        ($f.Rel -match '^docs/' -and $f.Rel -match '\.md$' -and $name -ne 'README.md') -or
        ($f.Rel -match '^dist/' -and $name -ne 'README.md') -or
        ($f.Rel -match '^src/(data|sharepoint)/' -and $name -ne 'README.md') -or
        ($f.Rel -match '^tests/fixtures/' -and $name -ne 'README.md')
    )
    if ($needsPrefix -and $parts.Kind -eq 'None') {
        Add-Issue -Level error -Message 'File must carry a vX.Y.Z_ or yyyy.mm.dd_ prefix (Conventions section 4).' -File $f.Rel
    }
    if ($parts.Kind -eq 'Version' -and $null -ne $versionObject) {
        $prefixVersion = ConvertTo-VersionObject -Version ($parts.Prefix.TrimStart('v').TrimEnd('_'))
        if ($prefixVersion -gt $versionObject) {
            Add-Issue -Level error -Message "Prefix v$prefixVersion is newer than VERSION $version." -File $f.Rel
        }
    }
    if ($parts.Kind -eq 'Date') {
        $parsed = [datetime]::MinValue
        $ok = [datetime]::TryParseExact($parts.Prefix.TrimEnd('_'), 'yyyy.MM.dd', [System.Globalization.CultureInfo]::InvariantCulture, [System.Globalization.DateTimeStyles]::None, [ref]$parsed)
        if (-not $ok) { Add-Issue -Level warning -Message 'Date prefix is not a valid yyyy.mm.dd date.' -File $f.Rel }
    }
}

# --- 7. Relative links ----------------------------------------------------------------------
if (-not $SkipLinks) {
    foreach ($f in @($files | Where-Object { $_.Rel -match '\.(md|html?)$' })) {
        $content = Read-TextFile -Path $f.Full
        $isMarkdown = $f.Rel -match '\.md$'
        $targets = New-Object System.Collections.Generic.List[object]
        if ($isMarkdown) {
            # Drop fenced code blocks (keeping line breaks) and inline code before scanning.
            $clean = [regex]::Replace($content, '(?ms)^[ \t]*```.*?^[ \t]*```', { param($m) ($m.Value -replace '[^\n]', '') })
            $clean = [regex]::Replace($clean, '`[^`\n]*`', '')
            foreach ($m in [regex]::Matches($clean, '!?\[[^\]\n]*\]\((?<t>[^)\s]+)(?:\s+"[^"]*")?\)')) {
                $targets.Add([pscustomobject]@{ Target = $m.Groups['t'].Value; Line = (Get-LineNumber -Text $clean -Index $m.Index) })
            }
            foreach ($m in [regex]::Matches($clean, '(?m)^[ ]{0,3}\[[^\]\n]+\]:[ \t]*(?<t>\S+)')) {
                $targets.Add([pscustomobject]@{ Target = $m.Groups['t'].Value; Line = (Get-LineNumber -Text $clean -Index $m.Index) })
            }
        }
        else {
            foreach ($m in [regex]::Matches($content, '(?i)\s(?:href|src)\s*=\s*"(?<t>[^"]+)"')) {
                $targets.Add([pscustomobject]@{ Target = $m.Groups['t'].Value; Line = (Get-LineNumber -Text $content -Index $m.Index) })
            }
        }
        foreach ($t in $targets) {
            $target = $t.Target.Trim('<', '>')
            if ($target -match '^(?i)(https?:|mailto:|tel:|data:|javascript:|#)') { continue }
            $pathPart = ($target -split '[#?]')[0]
            if ([string]::IsNullOrWhiteSpace($pathPart)) { continue }
            $decoded = [System.Uri]::UnescapeDataString($pathPart)
            $resolved = [System.IO.Path]::GetFullPath((Join-Path (Split-Path -Parent $f.Full) $decoded))
            try {
                $targetRel = Get-RelativeRepoPath -FullPath $resolved -RepoRoot $root
            }
            catch {
                Add-Issue -Level error -Message "Link points outside the repository: $target" -File $f.Rel -Line $t.Line
                continue
            }
            if (-not (Test-Path -LiteralPath $resolved)) {
                Add-Issue -Level error -Message "Broken relative link: $target" -File $f.Rel -Line $t.Line
            }
            elseif (Test-PrivatePath -RelativePath $targetRel) {
                Add-Issue -Level error -Message "Link points to a local-only path (broken on GitHub): $target" -File $f.Rel -Line $t.Line
            }
            elseif (-not $isMarkdown -and $f.Rel -match '^docs/' -and $targetRel -notmatch '^docs/') {
                Add-Issue -Level warning -Message "GitHub Pages serves docs/ only; use an absolute GitHub URL instead of: $target" -File $f.Rel -Line $t.Line
            }
        }
    }
}

# --- 8. Sensitive data ------------------------------------------------------------------------
if (-not $SkipSensitiveScan) {
    $patterns = @(
        @{ Name = 'VA e-mail address'; Regex = '(?i)\b[A-Z0-9._%+-]+@va\.gov\b' },
        @{ Name = 'Personal identifier URL parameter (ovuser)'; Regex = '(?i)[?&]ovuser=' },
        @{ Name = 'SSN-like number'; Regex = '\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b' },
        @{ Name = 'Private key block'; Regex = '-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----' }
    )
    $scanExtensions = @('.md', '.html', '.htm', '.yml', '.yaml', '.json', '.ps1', '.psm1', '.psd1', '.py', '.txt', '.csv', '.js', '.ts', '.css', '.xml', '.code-workspace', '')
    foreach ($f in $files) {
        if ($f.Rel -eq 'LICENSE') { continue }
        if ($scanExtensions -notcontains [System.IO.Path]::GetExtension($f.Full).ToLowerInvariant()) { continue }
        $lines = (Read-TextFile -Path $f.Full) -split "`r?`n"
        for ($n = 0; $n -lt $lines.Count; $n++) {
            foreach ($pattern in $patterns) {
                if ($lines[$n] -match $pattern.Regex) {
                    Add-Issue -Level error -Message "$($pattern.Name) found - remove or sanitize before committing." -File $f.Rel -Line ($n + 1)
                }
            }
        }
    }
}

# --- 9. README / project page state the current version -----------------------------------
if ($version) {
    $readmePath = Join-Path $root 'README.md'
    if ((Test-Path -LiteralPath $readmePath) -and ((Read-TextFile -Path $readmePath) -notmatch ('\*\*Version:\*\* `' + [regex]::Escape($version) + '`'))) {
        Add-Issue -Level warning -Message "README.md status line does not show **Version:** ``$version``." -File 'README.md'
    }
    $pagePath = Join-Path $root 'docs/index.html'
    if ((Test-Path -LiteralPath $pagePath) -and ((Read-TextFile -Path $pagePath) -notmatch ('id="projectVersion"[^>]*>v?' + [regex]::Escape($version) + '<'))) {
        Add-Issue -Level warning -Message "docs/index.html #projectVersion does not show $version." -File 'docs/index.html'
    }
}

# --- Report -----------------------------------------------------------------------------------
$errors = @($issues | Where-Object { $_.Level -eq 'error' })
$warnings = @($issues | Where-Object { $_.Level -eq 'warning' })
foreach ($issue in $issues) {
    if ($inCI) {
        $location = ''
        if ($issue.File) {
            $location = " file=$($issue.File)"
            if ($issue.Line -gt 0) { $location += ",line=$($issue.Line)" }
        }
        Write-Output ('::{0}{1}::{2}' -f $issue.Level, $location, $issue.Message)
    }
    else {
        $where = if ($issue.File) { $issue.File + $(if ($issue.Line -gt 0) { ":$($issue.Line)" } else { '' }) } else { '(repository)' }
        $color = if ($issue.Level -eq 'error') { 'Red' } else { 'Yellow' }
        Write-Host ('[{0}] {1} - {2}' -f $issue.Level.ToUpperInvariant(), $where, $issue.Message) -ForegroundColor $color
    }
}
$mode = if (Test-GitWorkTree -RepoRoot $root) { 'git index' } else { 'filesystem walk (Git not initialized)' }
Write-Host ('Repository hygiene: {0} committable files ({1}); VERSION {2}; {3} error(s), {4} warning(s).' -f $files.Count, $mode, $version, $errors.Count, $warnings.Count)
if ($errors.Count -gt 0 -or ($Strict -and $warnings.Count -gt 0)) { exit 1 }
exit 0
