#Requires -Version 5.1
<#
.SYNOPSIS
    Re-versions a version- or date-prefixed file: archives it, renames it to the current prefix
    and updates every reference to the old file name.

.DESCRIPTION
    Owner rule: the prefix shows the project version (vX.Y.Z_) or date (yyyy.mm.dd_) under which
    a file was last modified. Run this BEFORE editing a prefixed file in a newer version.

    Steps for each file:
      1. Archive the unmodified file (it keeps its old prefixed name in the archive mirror).
      2. Rename it (git mv when the repository is initialized and the file is tracked).
      3. Archive, then update, every committable text file that mentions the old file name
         (CHANGELOG.md is never rewritten - it is a historical log).

.PARAMETER Path
    One or more prefixed files inside the repository.

.PARAMETER Version
    Target version (default: the VERSION file).

.PARAMETER UseDatePrefix
    Use today's date (America/New_York) as yyyy.mm.dd_ instead of vX.Y.Z_.

.PARAMETER AddPrefix
    Allow adding a prefix to a file that has none (first-time versioning). Never use this on
    fixed-name files such as README.md, AGENTS.md or workflow files.

.PARAMETER NoReferenceUpdate
    Rename only; do not rewrite references.

.EXAMPLE
    pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path docs/vX.Y.Z_Document.md -WhatIf

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory, ValueFromPipeline, Position = 0)]
    [string[]]$Path,
    [string]$Version,
    [switch]$UseDatePrefix,
    [switch]$AddPrefix,
    [switch]$NoReferenceUpdate
)
begin {
    Set-StrictMode -Version 3.0
    $ErrorActionPreference = 'Stop'
    Import-Module (Join-Path $PSScriptRoot 'ProjectTools.psm1') -Force
    $root = Get-RepoRoot -StartPath $PSScriptRoot
    $targetVersion = if ($Version) { $Version.Trim().TrimStart('v') } else { Get-ProjectVersion -RepoRoot $root }
    [void](ConvertTo-VersionObject -Version $targetVersion)
    $textExtensions = @('.md', '.html', '.htm', '.yml', '.yaml', '.json', '.ps1', '.psm1', '.psd1', '.py', '.txt', '.css', '.js', '.ts', '.xml', '.code-workspace')
    $isGit = Test-GitWorkTree -RepoRoot $root
    $summary = New-Object System.Collections.Generic.List[object]
}
process {
    foreach ($p in $Path) {
        $full = Resolve-FullPath -Path $p
        Assert-InsideRepo -FullPath $full -RepoRoot $root
        if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { throw "File not found: $p" }
        $item = Get-Item -LiteralPath $full
        $rel = Get-RelativeRepoPath -FullPath $item.FullName -RepoRoot $root
        if (Test-PrivatePath -RelativePath $rel) { throw "'$rel' is a private/local-only path; re-versioning is for committed files." }

        $parts = Split-PrefixedName -Name $item.Name
        if ($parts.Kind -eq 'None' -and -not $AddPrefix) {
            throw "'$($item.Name)' has no vX.Y.Z_ or yyyy.mm.dd_ prefix. Fixed-name files are not re-versioned (archive them with Save-ArchiveCopy.ps1). Use -AddPrefix only for first-time versioning of a document."
        }
        if ($parts.Kind -eq 'Version' -and -not $UseDatePrefix) {
            $existing = ConvertTo-VersionObject -Version ($parts.Prefix.TrimStart('v').TrimEnd('_'))
            if ($existing -gt (ConvertTo-VersionObject -Version $targetVersion)) {
                throw "'$($item.Name)' already carries a newer prefix than $targetVersion."
            }
        }
        $newPrefix = if ($UseDatePrefix) { (Get-EasternTime).Time.ToString('yyyy.MM.dd') + '_' } else { "v${targetVersion}_" }
        $newName = $newPrefix + $parts.Base + $parts.Extension
        if ($newName -ceq $item.Name) {
            Write-Host "Already current (edit in place): $rel"
            continue
        }
        $newFull = Join-Path $item.DirectoryName $newName
        if (Test-Path -LiteralPath $newFull) { throw "Target already exists: $newName" }
        $newRel = Get-RelativeRepoPath -FullPath $newFull -RepoRoot $root

        # 1. Archive the unmodified file.
        Save-ProjectArchiveCopy -Path $item.FullName -RepoRoot $root -WhatIf:$WhatIfPreference | Out-Null

        # 2. Find references before renaming.
        $references = @()
        if (-not $NoReferenceUpdate) {
            $references = @(Get-RepoFileList -RepoRoot $root -Extension $textExtensions | Where-Object {
                    $_ -ne $item.FullName -and
                    (Get-RelativeRepoPath -FullPath $_ -RepoRoot $root) -ne 'CHANGELOG.md' -and
                    (Select-String -LiteralPath $_ -SimpleMatch -Pattern $item.Name -Quiet)
                })
        }

        # 3. Rename.
        if ($PSCmdlet.ShouldProcess($rel, "Rename to $newRel")) {
            $tracked = $false
            if ($isGit) {
                & git -C $root ls-files --error-unmatch -- $rel 2>$null | Out-Null
                $tracked = ($LASTEXITCODE -eq 0)
            }
            if ($tracked) {
                & git -C $root mv -- $rel $newRel
                if ($LASTEXITCODE -ne 0) { throw "git mv failed for $rel" }
            }
            else {
                Rename-Item -LiteralPath $item.FullName -NewName $newName
            }
        }

        # 4. Archive and update each referencing file.
        foreach ($ref in $references) {
            $refRel = Get-RelativeRepoPath -FullPath $ref -RepoRoot $root
            Save-ProjectArchiveCopy -Path $ref -RepoRoot $root -WhatIf:$WhatIfPreference | Out-Null
            if ($PSCmdlet.ShouldProcess($refRel, "Replace '$($item.Name)' with '$newName'")) {
                $bom = Test-Utf8Bom -Path $ref
                $content = Read-TextFile -Path $ref
                Write-TextFile -Path $ref -Content $content.Replace($item.Name, $newName) -Bom:$bom
            }
            $summary.Add([pscustomobject]@{ File = $refRel; Change = "reference updated -> $newName" })
        }
        $summary.Add([pscustomobject]@{ File = $rel; Change = "renamed -> $newRel" })
    }
}
end {
    if ($summary.Count -gt 0) { $summary | Format-Table -AutoSize | Out-String -Width 220 | Write-Host }
    Write-Host 'Remember: log the rename in CHANGELOG.md and run Test-RepoHygiene.ps1.'
}
