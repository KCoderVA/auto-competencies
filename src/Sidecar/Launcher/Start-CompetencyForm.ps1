# ============================================================================
#  Start-CompetencyForm.ps1   -   HAS Competency Sidecar launcher / watcher
#
#  What it does, in order:
#    1. Works out WHO the user is (Windows sign-in; AD lookup for name/email).
#    2. Looks that user up in the central database (Data\Submissions.csv) and
#       decides whether today's session is a new INITIAL assessment or an
#       ANNUAL re-assessment (and which annual cycle, when it is next due...).
#    3. Builds a fresh temporary session folder on the LOCAL machine containing
#       the interactive HTML page + session.js (identity, history, live catalog).
#    4. Opens the page in Microsoft Edge.
#    5. WATCHES the user's Downloads folder for the receipt file the page
#       creates when the user clicks REVIEW SUBMISSION, and writes it into the
#       central database (CSV files + raw receipt archive), then tells the page
#       "saved" through ack.js.
#
#  Normal use: employees double-click the shortcut (HAS Competency Form.lnk).
#  Developer switches:
#    -TestUser "sam|email|Display Name"  pretend to be another user (no AD needed)
#    -NoBrowser     create the session but do not open Edge (prints the path)
#    -ProcessOnce   process receipts found right now, then exit
#    -WatchSeconds  override the watch time (testing)
#    -SelfTest      check access to everything and exit
#
#  ASCII only; works in Windows PowerShell 5.1 and PowerShell 7.
# ============================================================================
[CmdletBinding()]
param(
    [string]$TestUser = '',
    [switch]$NoBrowser,
    [switch]$ProcessOnce,
    [switch]$SelfTest,
    [int]$WatchSeconds = 0,
    [string]$DownloadFolder = '',
    [string]$LocalRoot = ''
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
. (Join-Path $Root 'Sidecar.Common.ps1')

function Say { param([string]$Text, [string]$Color = 'Gray') try { Write-Host $Text -ForegroundColor $Color } catch { Write-Host $Text } }

try { $Host.UI.RawUI.WindowTitle = 'HAS Competency Form - launcher (keep open until your record shows as saved)' } catch { }

# ---------------------------------------------------------------- config
try { $Cfg = Read-SidecarConfig -Root $Root }
catch { Say ('ERROR: ' + $_.Exception.Message) 'Red'; Write-SidecarLog -Level ERROR -Message $_.Exception.Message; exit 2 }
if (-not $LocalRoot) { $LocalRoot = Get-LocalDataRoot }
$writeMode = [string](Get-CfgValue $Cfg 'writeMode' 'Direct')
$pollMs = [int](Get-CfgValue $Cfg 'watch.pollMs' 1500)
$maxMin = [int](Get-CfgValue $Cfg 'watch.maxMinutes' 120)
$idleMin = [int](Get-CfgValue $Cfg 'watch.idleMinutesAfterReceipt' 15)
$deleteLocal = (Get-CfgValue $Cfg 'deleteLocalReceiptAfterSave' $true) -eq $true
$requireMatch = (Get-CfgValue $Cfg 'requireIdentityMatch' $true) -eq $true
$identity = Get-SidecarIdentity -Cfg $Cfg -TestUser $TestUser
$sam = [string]$identity.sam
$dataDir = Join-SidecarPath $Root @('Data')
$inboxDir = Join-SidecarPath $Root @('Inbox')

# ---------------------------------------------------------------- self test
if ($SelfTest) {
    $ok = $true
    function Chk { param([string]$Name, [bool]$Pass, [string]$Detail = '') $s = if ($Pass) { 'PASS' } else { 'FAIL' }; $c = if ($Pass) { 'Green' } else { 'Red' }; Say ('[{0}] {1} {2}' -f $s, $Name, $Detail) $c; if (-not $Pass) { $script:ok = $false } }
    Say ('Sidecar self-test  (launcher {0}, PowerShell {1}, language mode {2})' -f $script:SidecarVersion, $PSVersionTable.PSVersion, $ExecutionContext.SessionState.LanguageMode) 'Cyan'
    Chk 'Config file readable' ($null -ne $Cfg) ("writeMode=$writeMode")
    Chk 'HTML page present' (Test-Path -LiteralPath (Join-SidecarPath $Root @([string](Get-CfgValue $Cfg 'htmlFile' 'HAS_Competency_Form.html')))) ''
    Chk 'Catalog json present' (Test-Path -LiteralPath (Join-SidecarPath $Root @('Config', 'catalog.json'))) '(optional - the page has a built-in catalog)'
    Chk 'Data folder writable' (Test-FolderWritable $dataDir) $dataDir
    Chk 'Inbox folder writable' (Test-FolderWritable $inboxDir) $inboxDir
    Chk 'Logs folder writable' (Test-FolderWritable (Join-SidecarPath $Root @('Logs'))) ''
    Chk 'Local work folder writable' ((New-Item -ItemType Directory -Path $LocalRoot -Force -ErrorAction SilentlyContinue) -ne $null -and (Test-FolderWritable $LocalRoot)) $LocalRoot
    Chk 'Identity resolved' ([bool]$sam) ("sam=$sam email=$($identity.email) name=$($identity.name)")
    $dl = @(Get-DownloadCandidates -Cfg $Cfg -Override $DownloadFolder)
    Chk 'Downloads folder found' ($dl.Count -gt 0) ($dl -join ' ; ')
    $edge = $null; try { $edge = Get-Command msedge.exe -ErrorAction Stop } catch { }
    Chk 'Microsoft Edge found' ($null -ne $edge) '(falls back to the default browser if missing)'
    Chk 'PowerShell full language mode' ($ExecutionContext.SessionState.LanguageMode -eq 'FullLanguage') ('mode = ' + $ExecutionContext.SessionState.LanguageMode + ' (ConstrainedLanguage still works for this launcher)')
    try { $h = Get-UserHistory -Root $Root -Cfg $Cfg -Sam $sam -LocalRoot $LocalRoot; Chk 'Central history readable' $h.CentralOk ("{0} earlier form(s) for {1}" -f @($h.Forms).Count, $sam) } catch { Chk 'Central history readable' $false $_.Exception.Message }
    if ($ok) { Say 'ALL CHECKS PASSED' 'Green'; exit 0 } else { Say 'SOME CHECKS FAILED - see above' 'Yellow'; exit 1 }
}

Say ''
Say ('  HAS Competency Form  -  launcher {0}' -f $script:SidecarVersion) 'Cyan'
Say ('  User: {0}  ({1})' -f $identity.name, $identity.email)
if ($TestUser) { Say '  *** TEST USER MODE ***' 'Yellow' }
Write-SidecarLog -Message ("launcher start; writeMode=$writeMode test=" + [bool]$TestUser) -Root $Root -Sam $sam

# ---------------------------------------------------------------- upload anything stranded in the local outbox
function Invoke-OutboxSweep {
    $outbox = Join-SidecarPath $LocalRoot @('Outbox')
    if (-not (Test-Path -LiteralPath $outbox)) { return }
    foreach ($f in @(Get-ChildItem -LiteralPath $outbox -Filter '*.json' -File -ErrorAction SilentlyContinue)) {
        try {
            $r = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
            $st = Save-Receipt -R $r -Quiet
            if ($st -in @('saved', 'duplicate', 'queued')) {
                Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue
                Write-SidecarLog -Message ("outbox receipt uploaded: " + $r.receiptId + " -> $st") -Root $Root -Sam $sam
                Say ("  Uploaded a record that was waiting on this computer: " + $r.receiptId) 'Green'
            }
        } catch { Write-SidecarLog -Level WARN -Message ("outbox sweep failed for " + $f.Name + ": " + $_.Exception.Message) -Root $Root -Sam $sam }
    }
}

# ---------------------------------------------------------------- core: save one receipt
function Save-Receipt {
    param($R, [switch]$Quiet)
    $rid = [string]$R.receiptId
    # 1) raw copy in the central Inbox (create-only is enough for this step)
    $inboxFile = Join-Path $inboxDir ('{0}_{1}.json' -f $sam, $rid)
    $central = Test-Path -LiteralPath $inboxDir
    if ($central) {
        try {
            if (-not (Test-Path -LiteralPath $inboxFile)) { ($R | ConvertTo-Json -Depth 12) | Set-Content -LiteralPath $inboxFile -Encoding UTF8 -ErrorAction Stop }
        } catch { $central = $false; Write-SidecarLog -Level WARN -Message ("Inbox write failed: " + $_.Exception.Message) -Root $Root -Sam $sam }
    }
    if (-not $central) { return 'queued-local' }
    # 2) merge into the central CSV files
    if ($writeMode -ieq 'InboxOnly') { return 'queued' }
    try { return (Add-ReceiptToCentral -Root $Root -Cfg $Cfg -R $R) }
    catch {
        Write-SidecarLog -Level WARN -Message ("CSV merge failed (receipt kept in Inbox): " + $_.Exception.Message) -Root $Root -Sam $sam
        return 'queued'
    }
}

function Write-Ack {
    param([string]$SessionDir, [hashtable]$Acks)
    $o = [ordered]@{ updated = (Get-UtcStamp); receipts = $Acks }
    $js = 'window.HAS_ACK = ' + ($o | ConvertTo-Json -Depth 8 -Compress) + ';'
    $tmp = Join-Path $SessionDir 'ack.tmp'
    Set-Content -LiteralPath $tmp -Value $js -Encoding UTF8
    Move-Item -LiteralPath $tmp -Destination (Join-Path $SessionDir 'ack.js') -Force
}

# ---------------------------------------------------------------- history + decision
$hist = Get-UserHistory -Root $Root -Cfg $Cfg -Sam $sam -LocalRoot $LocalRoot
$decision = New-Decision -Forms $hist.Forms -Cfg $Cfg
$summary = ConvertTo-HistorySummary -Forms $hist.Forms -Decision $decision
if ($hist.CentralOk) { Say ('  Central database: reachable. Earlier submissions found: {0}' -f @($hist.Forms).Count) }
else { Say '  Central database: NOT reachable - working offline (your record will upload next time).' 'Yellow' }
Say ('  This session will be an  {0}{1}  assessment.' -f $decision.type, $(if ($decision.type -eq 'Annual') { " (annual cycle $($decision.annualCycle))" } else { '' })) 'Cyan'
Write-SidecarLog -Message ("decision: type=$($decision.type) cycle=$($decision.annualCycle) prior=" + @($hist.Forms).Count + " centralOk=" + $hist.CentralOk) -Root $Root -Sam $sam

Invoke-OutboxSweep

# ---------------------------------------------------------------- session folder
$stamp = '{0}-{1:00000}' -f (Get-Date -Format 'yyyyMMdd-HHmmss'), (Get-Random -Maximum 99999)
$sessionsRoot = Join-SidecarPath $LocalRoot @('Sessions')
$sessionDir = Join-Path $sessionsRoot $stamp
New-Item -ItemType Directory -Path $sessionDir -Force | Out-Null
$keepDays = [int](Get-CfgValue $Cfg 'sessionRetentionDays' 3)
try { Get-ChildItem -LiteralPath $sessionsRoot -Directory -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-$keepDays) } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue } catch { }

$htmlSrc = Join-SidecarPath $Root @([string](Get-CfgValue $Cfg 'htmlFile' 'HAS_Competency_Form.html'))
if (-not (Test-Path -LiteralPath $htmlSrc)) { Say ("ERROR: page not found: $htmlSrc") 'Red'; exit 3 }
$htmlLocal = Join-Path $sessionDir 'HAS_Competency_Form.html'
Copy-Item -LiteralPath $htmlSrc -Destination $htmlLocal -Force

$sess = [ordered]@{
    v = 1; launchId = $stamp; launcherVersion = $script:SidecarVersion; generated = (Get-UtcStamp)
    user = [ordered]@{ sam = $sam; domain = [string]$identity.domain; upn = [string]$identity.upn; email = [string]$identity.email; name = [string]$identity.name; title = [string]$identity.title }
    history = $summary
    decision = $decision
    mode = [ordered]@{ write = $writeMode; testUser = [bool]$TestUser; centralOk = [bool]$hist.CentralOk }
}
$js = 'window.HAS_SESSION = ' + ($sess | ConvertTo-Json -Depth 12 -Compress) + ';' + "`r`n"
$catPath = Join-SidecarPath $Root @('Config', 'catalog.json')
if (Test-Path -LiteralPath $catPath) {
    try {
        $raw = (Get-Content -LiteralPath $catPath -Raw -Encoding UTF8)
        [void]($raw | ConvertFrom-Json)       # validate it parses
        $js += 'window.HAS_SESSION.catalog = ' + $raw.Trim() + ';' + "`r`n"
    } catch { Write-SidecarLog -Level WARN -Message ("catalog.json is not valid JSON; the page will use its built-in catalog: " + $_.Exception.Message) -Root $Root -Sam $sam }
}
Set-Content -LiteralPath (Join-Path $sessionDir 'session.js') -Value $js -Encoding UTF8
$acks = @{}
Write-Ack -SessionDir $sessionDir -Acks $acks
Say ('  Session folder: ' + $sessionDir)

# ---------------------------------------------------------------- open the page
$pageUri = 'file:///' + (($htmlLocal -replace '\\', '/') -replace ' ', '%20' -replace '#', '%23')
if ($NoBrowser) { Say '  (NoBrowser) page not opened. URI:' 'Yellow'; Say ('  ' + $pageUri) }
else {
    $opened = $false
    if ([string](Get-CfgValue $Cfg 'browser' 'msedge') -ieq 'msedge') {
        try { Start-Process -FilePath 'msedge.exe' -ArgumentList $pageUri -ErrorAction Stop; $opened = $true } catch { Write-SidecarLog -Level WARN -Message ("msedge launch failed: " + $_.Exception.Message) -Root $Root -Sam $sam }
    }
    if (-not $opened) { try { Start-Process -FilePath $htmlLocal -ErrorAction Stop; $opened = $true } catch { Say ('Could not open a browser automatically. Open this file yourself: ' + $htmlLocal) 'Red' } }
}

# ---------------------------------------------------------------- watch the Downloads folder
$dlDirs = @(Get-DownloadCandidates -Cfg $Cfg -Override $DownloadFolder)
Say ''
Say '  Watching for your submission... (leave this window open, minimized is fine)' 'Green'
Say ('  Downloads folder(s) watched: ' + ($dlDirs -join ' ; '))
Write-SidecarLog -Message ("watching: " + ($dlDirs -join ' ; ')) -Root $Root -Sam $sam

$started = Get-Date
$maxEnd = if ($WatchSeconds -gt 0) { $started.AddSeconds($WatchSeconds) } else { $started.AddMinutes($maxMin) }
$handled = @{}
$lastReceipt = $null
$nextSweep = (Get-Date).AddSeconds(90)
$loops = 0

while ($true) {
    $loops++
    $now = Get-Date
    if ($now -gt $maxEnd) { Write-SidecarLog -Message 'watch window ended' -Root $Root -Sam $sam; break }
    if ($lastReceipt -and (($now - $lastReceipt).TotalMinutes -gt $idleMin)) { Write-SidecarLog -Message 'idle after receipt - exiting' -Root $Root -Sam $sam; break }
    if ($now -gt $nextSweep) { Invoke-OutboxSweep; $nextSweep = (Get-Date).AddSeconds(90) }

    foreach ($dir in $dlDirs) {
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -Filter 'HAS-CC-RECEIPT_*.json' -File -ErrorAction SilentlyContinue)) {
            $key = '{0}|{1}|{2}' -f $f.FullName, $f.Length, $f.LastWriteTimeUtc.Ticks
            if ($handled.ContainsKey($key)) { continue }
            if (((Get-Date) - $f.LastWriteTime).TotalMilliseconds -lt 600) { continue }      # still being written
            $handled[$key] = $true
            $rid = ''
            try {
                if ($f.Length -gt 2MB) { throw 'receipt file is larger than 2 MB' }
                $r = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
                $rid = [string](Get-RV $r 'receiptId')
                if ((Get-RV $r 'schema' 0) -ne 1 -or $rid -notmatch '^CC-\d{8}-\d{4}-[0-9A-Fa-f]{6}-R\d+$') { throw 'not a valid HAS competency receipt' }
                if ($requireMatch -and ([string](Get-RV $r 'user.sam')) -ine $sam) { throw ("receipt belongs to a different user (" + (Get-RV $r 'user.sam') + ")") }
                if ($hist.Known.ContainsKey($rid)) {
                    $acks[$rid] = [ordered]@{ status = 'duplicate'; at = (Get-UtcStamp); message = 'This receipt was already recorded earlier.' }
                } else {
                    # stamp trusted fields (never taken from the page)
                    $launcher = [ordered]@{ hostname = $(if ($env:COMPUTERNAME) { $env:COMPUTERNAME } else { 'unknown' }); version = $script:SidecarVersion; receivedUtc = (Get-UtcStamp); writeMode = $writeMode }
                    $r | Add-Member -NotePropertyName launcher -NotePropertyValue ([pscustomobject]$launcher) -Force
                    $st = Save-Receipt -R $r
                    if ($st -eq 'queued-local') {
                        $outbox = Join-SidecarPath $LocalRoot @('Outbox'); New-Item -ItemType Directory -Path $outbox -Force | Out-Null
                        ($r | ConvertTo-Json -Depth 12) | Set-Content -LiteralPath (Join-Path $outbox ($rid + '.json')) -Encoding UTF8
                    }
                    $msg = switch ($st) {
                        'saved'        { 'Your submission was written to the central database.' }
                        'duplicate'    { 'This receipt was already in the central database.' }
                        'queued'       { 'Your submission reached the central Inbox and will appear in the database after the next merge.' }
                        'queued-local' { 'The central folder could not be reached. Your submission is stored on this computer and uploads automatically next time the launcher runs on the network.' }
                        default        { $st }
                    }
                    $acks[$rid] = [ordered]@{ status = $st; at = (Get-UtcStamp); message = $msg; type = [string](Get-RV $r 'assessment.type'); cycle = [int](Get-RV $r 'assessment.cycle' 0); nextDue = '' }
                    if ($st -eq 'saved' -or $st -eq 'duplicate') {
                        try { $acks[$rid].nextDue = (Get-Date -Date ([datetime][string](Get-RV $r 'createdUtc')).AddDays([int](Get-CfgValue $Cfg 'annual.intervalDays' 365)) -Format "yyyy-MM-dd'T'HH:mm:ss'Z'") } catch { }
                    }
                    $hist.Known[$rid] = $true
                    Write-SidecarLog -Message ("receipt $rid -> $st") -Root $Root -Sam $sam
                    Say ("  [{0}] receipt {1}: {2}" -f (Get-Date -Format 'HH:mm:ss'), $rid, $st) 'Green'
                }
                $lastReceipt = Get-Date
                if ($deleteLocal -and $acks[$rid].status -in @('saved', 'duplicate', 'queued', 'queued-local')) { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue }
            } catch {
                $m = $_.Exception.Message
                Write-SidecarLog -Level ERROR -Message ("receipt " + $f.Name + " rejected: " + $m) -Root $Root -Sam $sam
                Say ("  Receipt " + $f.Name + " rejected: " + $m) 'Red'
                if ($rid) { $acks[$rid] = [ordered]@{ status = 'rejected'; at = (Get-UtcStamp); message = $m } }
            }
            Write-Ack -SessionDir $sessionDir -Acks $acks
        }
    }
    if ($ProcessOnce) { if ($loops -ge 2) { break } }
    Start-Sleep -Milliseconds $pollMs
}
Say ''
Say '  Launcher finished. You can close this window.' 'Cyan'
Write-SidecarLog -Message 'launcher exit' -Root $Root -Sam $sam
exit 0
