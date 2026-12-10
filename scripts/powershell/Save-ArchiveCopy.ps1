#Requires -Version 5.1
<#
.SYNOPSIS
    Copies files or folders, unmodified, into the local-only archive mirror before they change.

.DESCRIPTION
    Owner rule: before modifying, renaming, moving or deleting any pre-existing file, keep an
    unmodified copy in archive/ using the same relative folder structure.

    Naming (Project Conventions section 5, docs/project/vX.Y.Z_ProjectConventions.md):
      - names that already carry a vX.Y.Z_ or yyyy.mm.dd_ prefix are kept as-is;
      - unprefixed names get a yyyy.mm.dd_ prefix from the file's last-modified date;
      - identical copies (SHA-256) are skipped; different copies get a __HHmmss suffix.

.PARAMETER Path
    One or more files or folders inside the repository.

.EXAMPLE
    pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path README.md, docs/vX.Y.Z_Document.md

.EXAMPLE
    pwsh scripts/powershell/Save-ArchiveCopy.ps1 -Path src/html -WhatIf

.NOTES
    Project: auto-competencies | Last updated in project version 0.1.1 (2026-12-10)
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory, ValueFromPipeline, Position = 0)]
    [string[]]$Path
)
begin {
    Set-StrictMode -Version 3.0
    $ErrorActionPreference = 'Stop'
    Import-Module (Join-Path $PSScriptRoot 'ProjectTools.psm1') -Force
    $root = Get-RepoRoot -StartPath $PSScriptRoot
    $results = New-Object System.Collections.Generic.List[object]
}
process {
    foreach ($item in (Save-ProjectArchiveCopy -Path $Path -RepoRoot $root -WhatIf:$WhatIfPreference)) {
        $results.Add($item)
    }
}
end {
    if ($results.Count -gt 0) {
        $results | Format-Table -AutoSize | Out-String -Width 220 | Write-Host
    }
    else {
        Write-Host 'Nothing archived.'
    }
}
