#Requires -Version 5.1
<#
.SYNOPSIS
    Shared helpers for auto-competencies repository automation.

.DESCRIPTION
    Implements the owner's repository rules (Project Conventions, docs/project/vX.Y.Z_ProjectConventions.md):
      - VERSION file / Semantic Versioning helpers
      - archive-mirror destinations with collision-safe naming
      - version/date prefixed file names
      - path safety: nothing is ever written outside the repository root
      - enumeration of committable files (git-aware, private paths excluded)
      - America/New_York timestamps for CHANGELOG entries

    Compatible with Windows PowerShell 5.1 and PowerShell 7+. ASCII-only by design.

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
Set-StrictMode -Version 3.0

$script:SemVerPattern = '^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$'
$script:VersionPrefixPattern = '^v(\d+)\.(\d+)\.(\d+)_(.+)$'
$script:DatePrefixPattern = '^(\d{4})\.(\d{2})\.(\d{2})_(.+)$'
$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$script:Utf8Bom = New-Object System.Text.UTF8Encoding($true)

# Relative path prefixes (lower-case, forward slashes) that are private/local-only.
$script:PrivatePrefixes = @(
    '.git/',
    'archive/',
    'docs/source/userinputs/',
    'docs/source/exampletemplates/',
    'src/powerapps/.msapp/',
    'src/powerapps/.unpacked/',
    'src/powerapps/.zip/',
    'src/powerautomate/exports/'
)
$script:ExcludedSegmentPattern = '(^|/)(local|node_modules|\.venv|venv|__pycache__|\.pytest_cache|\.mypy_cache|\.ruff_cache|playwright-report|test-results|blob-report)(/|$)'
$script:ExcludedFilePattern = '(?i)(\.(msapp|msapr|url|lnk|log|tmp|bak|swp|pyc|pem|key|pfx|p12|cer|crt)$)|(^~\$)|(^\.env)|(^(thumbs\.db|ehthumbs\.db|desktop\.ini|\.ds_store)$)'

function Get-RepoRoot {
    <# .SYNOPSIS Returns the repository root: the nearest folder (upwards) that contains a VERSION file. #>
    [CmdletBinding()]
    param([string]$StartPath = $PSScriptRoot)
    $item = Get-Item -LiteralPath $StartPath -ErrorAction Stop
    $dir = if ($item.PSIsContainer) { $item } else { $item.Directory }
    while ($null -ne $dir) {
        if (Test-Path -LiteralPath (Join-Path $dir.FullName 'VERSION') -PathType Leaf) { return $dir.FullName }
        $dir = $dir.Parent
    }
    throw "Repository root not found: no VERSION file above '$StartPath'."
}

function Read-TextFile {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Path)
    return [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
}

function Test-Utf8Bom {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Path)
    $bytes = New-Object byte[] 3
    $stream = [System.IO.File]::OpenRead($Path)
    try { $read = $stream.Read($bytes, 0, 3) } finally { $stream.Dispose() }
    return ($read -eq 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF)
}

function Write-TextFile {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][AllowEmptyString()][string]$Content,
        [switch]$Bom
    )
    $encoding = if ($Bom) { $script:Utf8Bom } else { $script:Utf8NoBom }
    [System.IO.File]::WriteAllText($Path, $Content, $encoding)
}

function Resolve-FullPath {
    <# .SYNOPSIS Resolves a (possibly non-existent) path against the current location. #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Path)
    if ([System.IO.Path]::IsPathRooted($Path)) { return [System.IO.Path]::GetFullPath($Path) }
    return [System.IO.Path]::GetFullPath((Join-Path (Get-Location).ProviderPath $Path))
}

function Assert-InsideRepo {
    <# .SYNOPSIS Throws unless the path is the repository root or inside it (write-boundary rule). #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$FullPath, [Parameter(Mandatory)][string]$RepoRoot)
    $root = [System.IO.Path]::GetFullPath($RepoRoot).TrimEnd('\', '/')
    $sep = [System.IO.Path]::DirectorySeparatorChar
    $inside = $FullPath.Equals($root, [System.StringComparison]::OrdinalIgnoreCase) -or
        $FullPath.StartsWith($root + $sep, [System.StringComparison]::OrdinalIgnoreCase)
    if (-not $inside) { throw "Refusing to operate outside the repository root: '$FullPath'." }
}

function Get-RelativeRepoPath {
    <# .SYNOPSIS Returns the path relative to the repository root using forward slashes. #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$FullPath, [Parameter(Mandatory)][string]$RepoRoot)
    Assert-InsideRepo -FullPath $FullPath -RepoRoot $RepoRoot
    $root = [System.IO.Path]::GetFullPath($RepoRoot).TrimEnd('\', '/')
    if ($FullPath.Length -le $root.Length) { return '' }
    return $FullPath.Substring($root.Length + 1).Replace('\', '/')
}

function Test-PrivatePath {
    <# .SYNOPSIS True when a repository-relative path is local-only/private (never committed). #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][AllowEmptyString()][string]$RelativePath)
    $p = $RelativePath.Replace('\', '/').ToLowerInvariant()
    foreach ($prefix in $script:PrivatePrefixes) {
        if ($p.StartsWith($prefix) -or ($p + '/') -eq $prefix) { return $true }
    }
    if ($p -match $script:ExcludedSegmentPattern) { return $true }
    $leaf = ($p -split '/')[-1]
    if ($leaf -and $leaf -match $script:ExcludedFilePattern) { return $true }
    if ($p -match '^release-notes[^/]*\.md$') { return $true }
    return $false
}

function Get-ProjectVersion {
    [CmdletBinding()]
    param([string]$RepoRoot = (Get-RepoRoot))
    $raw = (Read-TextFile -Path (Join-Path $RepoRoot 'VERSION')).Trim()
    if ($raw -notmatch $script:SemVerPattern) { throw "VERSION value '$raw' is not MAJOR.MINOR.PATCH." }
    return $raw
}

function ConvertTo-VersionObject {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Version)
    $v = $Version.Trim().TrimStart('v')
    if ($v -notmatch $script:SemVerPattern) { throw "'$Version' is not MAJOR.MINOR.PATCH." }
    return New-Object System.Version ([int]$Matches[1]), ([int]$Matches[2]), ([int]$Matches[3])
}

function Step-SemVer {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$Version,
        [Parameter(Mandatory)][ValidateSet('Major', 'Minor', 'Patch')][string]$Part
    )
    $v = ConvertTo-VersionObject -Version $Version
    switch ($Part) {
        'Major' { return ('{0}.0.0' -f ($v.Major + 1)) }
        'Minor' { return ('{0}.{1}.0' -f $v.Major, ($v.Minor + 1)) }
        'Patch' { return ('{0}.{1}.{2}' -f $v.Major, $v.Minor, ($v.Build + 1)) }
    }
}

function Split-PrefixedName {
    <# .SYNOPSIS Splits "v1.2.3_Name.ext" / "2026.12.10_Name.ext" into Prefix, Base and Extension. #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Name)
    $prefix = ''
    $kind = 'None'
    $rest = $Name
    if ($Name -match '^(v\d+\.\d+\.\d+_)(.+)$') { $prefix = $Matches[1]; $rest = $Matches[2]; $kind = 'Version' }
    elseif ($Name -match '^(\d{4}\.\d{2}\.\d{2}_)(.+)$') { $prefix = $Matches[1]; $rest = $Matches[2]; $kind = 'Date' }
    $extension = ''
    $dot = $rest.LastIndexOf('.')
    if ($dot -gt 0) { $extension = $rest.Substring($dot); $rest = $rest.Substring(0, $dot) }
    return [pscustomobject]@{ Prefix = $prefix; Kind = $kind; Base = $rest; Extension = $extension }
}

function Get-EasternTime {
    <# .SYNOPSIS Current America/New_York time plus its UTC offset text (e.g. -05:00). #>
    [CmdletBinding()]
    param()
    $utc = [DateTime]::UtcNow
    $tz = $null
    foreach ($id in @('America/New_York', 'Eastern Standard Time')) {
        try { $tz = [System.TimeZoneInfo]::FindSystemTimeZoneById($id); break } catch { $tz = $null }
    }
    if ($null -eq $tz) {
        $local = Get-Date
        return [pscustomobject]@{ Time = $local; Offset = $local.ToString('zzz'); Zone = 'local time' }
    }
    $offset = $tz.GetUtcOffset($utc)
    $sign = if ($offset -lt [TimeSpan]::Zero) { '-' } else { '+' }
    $text = '{0}{1:00}:{2:00}' -f $sign, [Math]::Abs($offset.Hours), [Math]::Abs($offset.Minutes)
    return [pscustomobject]@{ Time = [System.TimeZoneInfo]::ConvertTimeFromUtc($utc, $tz); Offset = $text; Zone = 'America/New_York' }
}

function Test-GitWorkTree {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$RepoRoot)
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return $false }
    if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot '.git'))) { return $false }
    $result = & git -C $RepoRoot rev-parse --is-inside-work-tree 2>$null
    return ($LASTEXITCODE -eq 0 -and "$result".Trim() -eq 'true')
}

function Get-RepoFileList {
    <#
    .SYNOPSIS
        Lists committable files (full paths). Uses git (tracked + untracked, not ignored) when the
        repository is initialized; otherwise walks the tree and skips private/local-only paths.
    #>
    [CmdletBinding()]
    param([string]$RepoRoot = (Get-RepoRoot), [string[]]$Extension)
    $results = New-Object System.Collections.Generic.List[string]
    if (Test-GitWorkTree -RepoRoot $RepoRoot) {
        $lines = & git -C $RepoRoot -c core.quotepath=false ls-files --cached --others --exclude-standard 2>$null
        foreach ($line in $lines) {
            if ([string]::IsNullOrWhiteSpace($line)) { continue }
            $full = Join-Path $RepoRoot ($line -replace '/', [System.IO.Path]::DirectorySeparatorChar)
            if (Test-Path -LiteralPath $full -PathType Leaf) { $results.Add($full) }
        }
    }
    else {
        $stack = New-Object System.Collections.Stack
        $stack.Push((Get-Item -LiteralPath $RepoRoot))
        while ($stack.Count -gt 0) {
            $dir = $stack.Pop()
            foreach ($child in @(Get-ChildItem -LiteralPath $dir.FullName -Force -ErrorAction SilentlyContinue)) {
                $rel = Get-RelativeRepoPath -FullPath $child.FullName -RepoRoot $RepoRoot
                if ($child.PSIsContainer) {
                    if (-not (Test-PrivatePath -RelativePath ($rel + '/'))) { $stack.Push($child) }
                }
                elseif (-not (Test-PrivatePath -RelativePath $rel)) {
                    $results.Add($child.FullName)
                }
            }
        }
    }
    if ($Extension) {
        $wanted = @($Extension | ForEach-Object { $_.ToLowerInvariant() })
        return @($results | Where-Object { $wanted -contains [System.IO.Path]::GetExtension($_).ToLowerInvariant() } | Sort-Object)
    }
    return @($results | Sort-Object)
}

function Get-ArchiveDestination {
    <# .SYNOPSIS Computes the archive-mirror path for a file or folder (does not copy anything). #>
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$FullPath, [Parameter(Mandatory)][string]$RepoRoot)
    $item = Get-Item -LiteralPath $FullPath -Force -ErrorAction Stop
    $rel = Get-RelativeRepoPath -FullPath $item.FullName -RepoRoot $RepoRoot
    if ([string]::IsNullOrEmpty($rel)) { throw 'Refusing to archive the repository root itself.' }
    if ($rel -match '^(archive|\.git)(/|$)') { throw "Refusing to archive '$rel' (inside archive/ or .git/)." }

    $stamp = $item.LastWriteTime
    if ($item.PSIsContainer) {
        $newest = Get-ChildItem -LiteralPath $item.FullName -Recurse -File -Force -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($null -ne $newest) { $stamp = $newest.LastWriteTime }
    }

    $name = $item.Name
    $parts = Split-PrefixedName -Name $name
    if ($parts.Kind -eq 'None') { $name = '{0}_{1}' -f $stamp.ToString('yyyy.MM.dd'), $name }

    $parent = ($rel -replace '/[^/]+$', '')
    if ($parent -eq $rel) { $parent = '' }
    $archiveRoot = Join-Path $RepoRoot 'archive'
    $directory = if ($parent) { Join-Path $archiveRoot ($parent -replace '/', [System.IO.Path]::DirectorySeparatorChar) } else { $archiveRoot }
    return [pscustomobject]@{
        Source      = $item.FullName
        Relative    = $rel
        Directory   = $directory
        Name        = $name
        Path        = (Join-Path $directory $name)
        Timestamp   = $stamp
        IsContainer = [bool]$item.PSIsContainer
    }
}

function Resolve-ArchiveCollision {
    <# .SYNOPSIS Returns the final archive path, or Skip=$true when an identical copy already exists. #>
    [CmdletBinding()]
    param([Parameter(Mandatory)]$Destination)
    $hashOf = { param($p) (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash }
    if (-not (Test-Path -LiteralPath $Destination.Path)) { return [pscustomobject]@{ Path = $Destination.Path; Skip = $false } }
    $sourceHash = $null
    if (-not $Destination.IsContainer) {
        $sourceHash = & $hashOf $Destination.Source
        if ((& $hashOf $Destination.Path) -eq $sourceHash) { return [pscustomobject]@{ Path = $Destination.Path; Skip = $true } }
    }
    $parts = if ($Destination.IsContainer) { [pscustomobject]@{ Prefix = ''; Base = $Destination.Name; Extension = '' } } else { Split-PrefixedName -Name $Destination.Name }
    $suffix = $Destination.Timestamp.ToString('HHmmss')
    $counter = 1
    while ($true) {
        $tail = if ($counter -eq 1) { "__$suffix" } else { "__$suffix-$counter" }
        $candidate = Join-Path $Destination.Directory ($parts.Prefix + $parts.Base + $tail + $parts.Extension)
        if (-not (Test-Path -LiteralPath $candidate)) { return [pscustomobject]@{ Path = $candidate; Skip = $false } }
        if (-not $Destination.IsContainer -and (& $hashOf $candidate) -eq $sourceHash) {
            return [pscustomobject]@{ Path = $candidate; Skip = $true }
        }
        $counter++
    }
}

function Get-ArchiveIndexPath {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$RepoRoot)
    return (Join-Path (Join-Path $RepoRoot 'archive') '_index.tsv')
}

function Test-ArchivedInChangeSet {
    <# .SYNOPSIS True when the archive index already holds a copy of this source made during the given change set. #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][string]$Relative,
        [Parameter(Mandatory)][string]$ChangeSet
    )
    $index = Get-ArchiveIndexPath -RepoRoot $RepoRoot
    if (-not (Test-Path -LiteralPath $index)) { return $false }
    foreach ($line in [System.IO.File]::ReadAllLines($index, [System.Text.Encoding]::UTF8)) {
        $cols = $line -split "`t"
        if ($cols.Count -ge 4 -and $cols[1] -eq $ChangeSet -and $cols[2] -eq $Relative) { return $true }
    }
    return $false
}

function Add-ArchiveIndexEntry {
    <# .SYNOPSIS Appends one row to archive/_index.tsv (ArchivedAt, ChangeSet, Source, Archive, Sha256). #>
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][string]$ChangeSet,
        [Parameter(Mandatory)][string]$Relative,
        [Parameter(Mandatory)][string]$ArchiveRelative,
        [string]$Sha256 = ''
    )
    $index = Get-ArchiveIndexPath -RepoRoot $RepoRoot
    if (-not (Test-Path -LiteralPath $index)) {
        Write-TextFile -Path $index -Content ("ArchivedAt`tChangeSet`tSource`tArchive`tSha256`n")
    }
    $now = Get-EasternTime
    $stamp = '{0} {1}' -f $now.Time.ToString('yyyy-MM-dd HH:mm:ss'), $now.Offset
    $row = @($stamp, $ChangeSet, $Relative, $ArchiveRelative, $Sha256) -join "`t"
    [System.IO.File]::AppendAllText($index, $row + "`n", $script:Utf8NoBom)
}

function Save-ProjectArchiveCopy {
    <#
    .SYNOPSIS
        Copies files or folders, unmodified, into the archive mirror (archive/<same relative path>).
    .DESCRIPTION
        Each copy is recorded in archive/_index.tsv. A source already archived during the same
        change set (default: the current VERSION) is skipped, so only the state from before the
        change set is kept.
    .OUTPUTS
        One object per input: Source, Archive, Action.
    #>
    [CmdletBinding(SupportsShouldProcess)]
    param(
        [Parameter(Mandatory, ValueFromPipeline)][string[]]$Path,
        [string]$RepoRoot = (Get-RepoRoot),
        [string]$ChangeSet
    )
    begin {
        if (-not $ChangeSet) { $ChangeSet = Get-ProjectVersion -RepoRoot $RepoRoot }
    }
    process {
        foreach ($p in $Path) {
            $full = Resolve-FullPath -Path $p
            Assert-InsideRepo -FullPath $full -RepoRoot $RepoRoot
            if (-not (Test-Path -LiteralPath $full)) {
                Write-Warning "Not found, skipped: $p"
                continue
            }
            $destination = Get-ArchiveDestination -FullPath $full -RepoRoot $RepoRoot
            if (Test-ArchivedInChangeSet -RepoRoot $RepoRoot -Relative $destination.Relative -ChangeSet $ChangeSet) {
                [pscustomobject]@{ Source = $destination.Relative; Archive = '-'; Action = "Skipped (already archived in change set $ChangeSet)" }
                continue
            }
            $resolved = Resolve-ArchiveCollision -Destination $destination
            Assert-InsideRepo -FullPath ([System.IO.Path]::GetFullPath($resolved.Path)) -RepoRoot $RepoRoot
            $archiveRel = Get-RelativeRepoPath -FullPath ([System.IO.Path]::GetFullPath($resolved.Path)) -RepoRoot $RepoRoot
            if ($resolved.Skip) {
                [pscustomobject]@{ Source = $destination.Relative; Archive = $archiveRel; Action = 'Skipped (identical copy already archived)' }
                continue
            }
            if ($PSCmdlet.ShouldProcess($destination.Relative, "Archive to $archiveRel")) {
                New-Item -ItemType Directory -Path $destination.Directory -Force | Out-Null
                $hash = ''
                if ($destination.IsContainer) {
                    Copy-Item -LiteralPath $destination.Source -Destination $resolved.Path -Recurse -Force
                }
                else {
                    Copy-Item -LiteralPath $destination.Source -Destination $resolved.Path -Force
                    $hash = (Get-FileHash -LiteralPath $resolved.Path -Algorithm SHA256).Hash
                }
                Add-ArchiveIndexEntry -RepoRoot $RepoRoot -ChangeSet $ChangeSet -Relative $destination.Relative -ArchiveRelative $archiveRel -Sha256 $hash
                [pscustomobject]@{ Source = $destination.Relative; Archive = $archiveRel; Action = 'Archived' }
            }
            else {
                [pscustomobject]@{ Source = $destination.Relative; Archive = $archiveRel; Action = 'WhatIf' }
            }
        }
    }
}

Export-ModuleMember -Function @(
    'Get-RepoRoot', 'Read-TextFile', 'Test-Utf8Bom', 'Write-TextFile', 'Resolve-FullPath', 'Assert-InsideRepo',
    'Get-RelativeRepoPath', 'Test-PrivatePath', 'Get-ProjectVersion', 'ConvertTo-VersionObject', 'Step-SemVer',
    'Split-PrefixedName', 'Get-EasternTime', 'Test-GitWorkTree', 'Get-RepoFileList', 'Get-ArchiveDestination',
    'Resolve-ArchiveCollision', 'Get-ArchiveIndexPath', 'Test-ArchivedInChangeSet', 'Add-ArchiveIndexEntry',
    'Save-ProjectArchiveCopy'
)
