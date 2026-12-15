# ============================================================================
#  Merge-Inbox.ps1   -   administrator / scheduled-task script
#
#  Merges every receipt file in the central Inbox\ folder into the CSV
#  database (Data\Submissions.csv, SubmissionExceptions.csv, EmployeeStatus.csv).
#  It is IDEMPOTENT: a receipt that is already in Submissions.csv is skipped,
#  so it is always safe to run again.
#
#  Use it when:
#    * config writeMode is "InboxOnly" (employees can only drop files; a service
#      account merges them - the recommended hardened setup), or
#    * a launcher could not get the CSV lock and left the receipt in the Inbox.
#
#  Examples:
#    .\Merge-Inbox.ps1
#    .\Merge-Inbox.ps1 -WhatIf          (report only)
#    schtasks /create /tn "HAS Competency Merge" /sc minute /mo 15 /tr "powershell -NoProfile -ExecutionPolicy Bypass -File \"<share>\Merge-Inbox.ps1\""
# ============================================================================
[CmdletBinding()]
param([switch]$WhatIf)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $Root 'Sidecar.Common.ps1')
$Cfg = Read-SidecarConfig -Root $Root
$inbox = Join-SidecarPath $Root @('Inbox')

$files = @(Get-ChildItem -LiteralPath $inbox -Filter '*.json' -File -Recurse -ErrorAction SilentlyContinue)
Write-Host ("Merge-Inbox: {0} receipt file(s) found in {1}" -f $files.Count, $inbox)
$saved = 0; $dup = 0; $fail = 0
foreach ($f in $files) {
    try {
        $r = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
        if ((Get-RV $r 'schema' 0) -ne 1 -or -not (Get-RV $r 'receiptId')) { throw 'not a valid receipt' }
        if ($WhatIf) { Write-Host ("  would merge {0}" -f $f.Name); continue }
        if (-not (Get-RV $r 'launcher.receivedUtc')) {
            $r | Add-Member -NotePropertyName launcher -NotePropertyValue ([pscustomobject]@{ hostname = 'inbox-merge'; version = $script:SidecarVersion; receivedUtc = (Get-UtcStamp); writeMode = 'InboxOnly' }) -Force
        }
        $st = Add-ReceiptToCentral -Root $Root -Cfg $Cfg -R $r
        if ($st -eq 'saved') { $saved++ } else { $dup++ }
        Write-SidecarLog -Message ("merge-inbox " + $r.receiptId + " -> $st") -Root $Root -Sam ([string](Get-RV $r 'user.sam'))
    } catch {
        $fail++
        Write-Host ("  FAILED {0}: {1}" -f $f.Name, $_.Exception.Message) -ForegroundColor Red
        Write-SidecarLog -Level ERROR -Message ("merge-inbox failed for " + $f.Name + ": " + $_.Exception.Message) -Root $Root
    }
}
Write-Host ("Merge-Inbox done: {0} merged, {1} already present, {2} failed" -f $saved, $dup, $fail)
