# ============================================================================
#  Sidecar.Common.ps1  -  shared helpers for the HAS Competency Sidecar
#  Dot-sourced by Start-CompetencyForm.ps1 and Merge-Inbox.ps1.
#
#  * ASCII only (Windows PowerShell 5.1 reads BOM-less scripts as ANSI).
#  * Works in Windows PowerShell 5.1 and PowerShell 7.
#  * Prefers cmdlets over .NET method calls so it keeps working if PowerShell
#    runs in Constrained Language Mode (the places that need .NET are wrapped
#    in try/catch and degrade gracefully).
# ============================================================================

$script:SidecarVersion = '1.0.0'

$script:SubmissionColumns = @(
    'ReceiptId','FormId','ReceiptSeq','ReceivedUtc','SelfAssessedUtc','LaunchId',
    'SamAccountName','Domain','Upn','Email','DisplayName','Hostname',
    'AssessmentType','AnnualCycle','RelatedInitialFormId','TypeAuto','TypeOverridden',
    'PositionTitle','ServiceSection','RoleTracks','ClassName','ClassStartDate','ClassEndDate',
    'TrainerName','TrainerEmail','SupervisorName','SupervisorEmail',
    'TotalAssessed','CompetentCount','NATCount','SkippedCount','PercentCompetent',
    'ResultsEncoded','ResultsString','SystemsStatus','TopicsStatus','NATItemCodes',
    'Comments','RemedialFormats','Attested','CatalogVersion','CatalogSource',
    'HtmlVersion','LauncherVersion','WriteMode')

$script:ExceptionColumns = @('ReceiptId','FormId','SamAccountName','AssessmentType','ResultIndex','ItemCode','Result','System','Topic','Step','Skill')

$script:StatusColumns = @(
    'SamAccountName','Email','DisplayName','PositionTitle','RoleTracks','TrainerEmail','SupervisorEmail',
    'InitialFormId','InitialDate','LatestFormId','LatestType','LatestDate','SubmissionCount','AnnualCount',
    'LatestNATCount','NextDueDate','UpdatedUtc')
foreach ($n in 1..10) {
    $nn = '{0:00}' -f $n
    $script:StatusColumns += @("Recert${nn}Due", "Recert${nn}EmpDate", "Recert${nn}SupDate")
}

# ----------------------------------------------------------------------------
#  Paths / config / logging
# ----------------------------------------------------------------------------
function Join-SidecarPath {
    param([string]$Base, [string[]]$Parts)
    $r = $Base
    foreach ($x in $Parts) { if ($x) { $r = Join-Path $r $x } }
    return $r
}

function Get-LocalDataRoot {
    # per-user local working folder (sessions, outbox, local log)
    $base = $env:LOCALAPPDATA
    if (-not $base) { $base = Join-Path $HOME '.local/share' }
    return (Join-Path $base 'HAS_Competency')
}

function Get-CfgValue {
    param($Obj, [string]$Path, $Default = $null)
    $cur = $Obj
    foreach ($seg in ($Path -split '\.')) {
        if ($null -eq $cur) { return $Default }
        $prop = $cur.PSObject.Properties[$seg]
        if ($null -eq $prop) { return $Default }
        $cur = $prop.Value
    }
    if ($null -eq $cur -or ($cur -is [string] -and $cur -eq '')) { return $Default }
    return $cur
}

function Read-SidecarConfig {
    param([string]$Root)
    $p = Join-SidecarPath $Root @('Config','sidecar.config.json')
    if (-not (Test-Path -LiteralPath $p)) { throw "Config file not found: $p  (run Setup-Sidecar.ps1 first)" }
    return (Get-Content -LiteralPath $p -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Get-UtcStamp {
    return (Get-Date -Date ((Get-Date).ToUniversalTime()) -Format "yyyy-MM-dd'T'HH:mm:ss'Z'")
}

function Write-SidecarLog {
    param([string]$Level = 'INFO', [string]$Message, [string]$Root = '', [string]$Sam = '')
    $line = '{0} [{1}] sam={2} host={3} {4}' -f (Get-UtcStamp), $Level, $Sam, $(if ($env:COMPUTERNAME) { $env:COMPUTERNAME } else { 'unknown' }), $Message
    $targets = @()
    if ($Root) { $targets += (Join-SidecarPath $Root @('Logs', ('Launcher_{0}.log' -f (Get-Date -Format 'yyyyMM')))) }
    $targets += (Join-SidecarPath (Get-LocalDataRoot) @('Logs', ('Launcher_{0}.log' -f (Get-Date -Format 'yyyyMM'))))
    foreach ($t in $targets) {
        for ($i = 0; $i -lt 3; $i++) {
            try {
                $dir = Split-Path -Parent $t
                if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force -ErrorAction Stop | Out-Null }
                Add-Content -LiteralPath $t -Value $line -Encoding UTF8 -ErrorAction Stop
                break
            } catch { Start-Sleep -Milliseconds (Get-Random -Minimum 80 -Maximum 250) }
        }
    }
}

function Test-FolderWritable {
    param([string]$Dir)
    try {
        if (-not (Test-Path -LiteralPath $Dir)) { return $false }
        $f = Join-Path $Dir ('.write-test-{0}.tmp' -f (Get-Random -Maximum 999999))
        Set-Content -LiteralPath $f -Value 'x' -ErrorAction Stop
        Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
        return $true
    } catch { return $false }
}

# ----------------------------------------------------------------------------
#  CSV helpers (manual quoting so appends never depend on column order of the cmdlets)
# ----------------------------------------------------------------------------
function Protect-CsvCell {
    # blocks spreadsheet formula injection (=, +, -, @ at the start of a text value)
    param($Value)
    if ($null -eq $Value) { return '' }
    $s = [string]$Value
    $s = $s -replace '[\x00-\x08\x0B\x0C\x0E-\x1F]', ''
    if ($s.Length -gt 0 -and ($s[0] -eq '=' -or $s[0] -eq '+' -or $s[0] -eq '@' -or ($s[0] -eq '-' -and $s.Length -gt 1 -and $s -notmatch '^-\d'))) { $s = "'" + $s }
    return $s
}

function ConvertTo-CsvField {
    param($Value)
    if ($null -eq $Value) { return '' }
    $s = [string]$Value
    if ($s -match '[",\r\n]') { return ('"' + ($s -replace '"', '""') + '"') }
    return $s
}

function ConvertTo-CsvLine {
    param([object[]]$Values)
    return (($Values | ForEach-Object { ConvertTo-CsvField $_ }) -join ',')
}

function Initialize-CsvFile {
    param([string]$Path, [string[]]$Columns)
    if (-not (Test-Path -LiteralPath $Path)) {
        Set-Content -LiteralPath $Path -Value (ConvertTo-CsvLine $Columns) -Encoding UTF8
    }
}

function Test-CsvHeader {
    param([string]$Path, [string[]]$Columns)
    $first = Get-Content -LiteralPath $Path -TotalCount 1 -Encoding UTF8
    if ($first) { $first = $first.TrimStart([char]0xFEFF) }
    return ($first -eq (ConvertTo-CsvLine $Columns))
}

# ----------------------------------------------------------------------------
#  Cross-machine lock (directory creation is atomic on SMB shares)
# ----------------------------------------------------------------------------
function Enter-CentralLock {
    param([string]$DataDir, [int]$TimeoutSeconds = 60)
    $lock = Join-Path $DataDir '.lock'
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            New-Item -ItemType Directory -Path $lock -ErrorAction Stop | Out-Null
            try { Set-Content -LiteralPath (Join-Path $lock 'owner.txt') -Value ('{0}@{1} {2}' -f $env:USERNAME, $env:COMPUTERNAME, (Get-UtcStamp)) -ErrorAction SilentlyContinue } catch { }
            return $true
        } catch {
            try {
                $age = (Get-Date) - (Get-Item -LiteralPath $lock -ErrorAction Stop).CreationTime
                if ($age.TotalSeconds -gt 120) { Remove-Item -LiteralPath $lock -Recurse -Force -ErrorAction SilentlyContinue }
            } catch { }
            Start-Sleep -Milliseconds (Get-Random -Minimum 150 -Maximum 700)
        }
    }
    return $false
}

function Exit-CentralLock {
    param([string]$DataDir)
    Remove-Item -LiteralPath (Join-Path $DataDir '.lock') -Recurse -Force -ErrorAction SilentlyContinue
}

# ----------------------------------------------------------------------------
#  Receipt -> central CSV files
# ----------------------------------------------------------------------------
function Get-RV {
    # safe nested read from a receipt object: Get-RV $r 'user.sam'
    param($Obj, [string]$Path, $Default = '')
    $cur = $Obj
    foreach ($seg in ($Path -split '\.')) {
        if ($null -eq $cur) { return $Default }
        $prop = $cur.PSObject.Properties[$seg]
        if ($null -eq $prop) { return $Default }
        $cur = $prop.Value
    }
    if ($null -eq $cur) { return $Default }
    return $cur
}

function Get-DateOnly {
    param([string]$Iso)
    if (-not $Iso) { return '' }
    try { return (Get-Date -Date ([datetime]$Iso) -Format 'yyyy-MM-dd') } catch { return '' }
}

function ConvertTo-SubmissionRowValues {
    param($R)
    $roles = @(Get-RV $R 'profile.roles' @()) -join ';'
    $rem = @(Get-RV $R 'remedial' @()) -join ';'
    $nat = (@(Get-RV $R 'exceptions' @()) | Where-Object { $_.result -eq 'N' } | ForEach-Object { $_.code }) -join ';'
    $pct = Get-RV $R 'results.percentCompetent' 0
    return @(
        (Get-RV $R 'receiptId'), (Get-RV $R 'formId'), (Get-RV $R 'receiptSeq' 1),
        (Get-RV $R 'launcher.receivedUtc'), (Get-RV $R 'createdUtc'), (Get-RV $R 'launchId'),
        (Protect-CsvCell (Get-RV $R 'user.sam')), (Protect-CsvCell (Get-RV $R 'user.domain')), (Protect-CsvCell (Get-RV $R 'user.upn')),
        (Protect-CsvCell (Get-RV $R 'user.email')), (Protect-CsvCell (Get-RV $R 'user.name')), (Protect-CsvCell (Get-RV $R 'launcher.hostname')),
        (Get-RV $R 'assessment.type'), (Get-RV $R 'assessment.cycle' 0), (Get-RV $R 'assessment.relatedInitialFormId'),
        (Get-RV $R 'assessment.typeAuto'), (Get-RV $R 'assessment.typeOverridden' $false),
        (Protect-CsvCell (Get-RV $R 'profile.title')), (Protect-CsvCell (Get-RV $R 'profile.service')), $roles,
        (Protect-CsvCell (Get-RV $R 'profile.className')), (Get-RV $R 'profile.classStart'), (Get-RV $R 'profile.classEnd'),
        (Protect-CsvCell (Get-RV $R 'profile.trainer.name')), (Protect-CsvCell (Get-RV $R 'profile.trainer.email')),
        (Protect-CsvCell (Get-RV $R 'profile.supervisor.name')), (Protect-CsvCell (Get-RV $R 'profile.supervisor.email')),
        (Get-RV $R 'results.totals.assessed' 0), (Get-RV $R 'results.totals.competent' 0), (Get-RV $R 'results.totals.nat' 0), (Get-RV $R 'results.totals.skipped' 0),
        ('{0:0.0000}' -f [double]$pct),
        (Get-RV $R 'results.rle'), (Get-RV $R 'results.string'), (Get-RV $R 'results.systems'), (Get-RV $R 'results.topics'), $nat,
        (Protect-CsvCell (Get-RV $R 'comments')), $rem, (Get-RV $R 'attested' $false),
        (Get-RV $R 'catalog.version'), (Get-RV $R 'catalog.source'),
        (Get-RV $R 'htmlVersion'), (Get-RV $R 'launcher.version'), (Get-RV $R 'launcher.writeMode'))
}

function Update-EmployeeStatus {
    param([string]$DataDir, $R, [int]$IntervalDays = 365)
    $path = Join-Path $DataDir 'EmployeeStatus.csv'
    Initialize-CsvFile -Path $path -Columns $script:StatusColumns
    $rows = @()
    $existing = @(Import-Csv -LiteralPath $path -Encoding UTF8)
    foreach ($e in $existing) { $rows += ($e | Select-Object -Property $script:StatusColumns) }
    $sam = [string](Get-RV $R 'user.sam')
    $row = $rows | Where-Object { $_.SamAccountName -ieq $sam } | Select-Object -First 1
    if (-not $row) {
        $h = [ordered]@{}
        foreach ($c in $script:StatusColumns) { $h[$c] = '' }
        $h['SamAccountName'] = $sam; $h['SubmissionCount'] = 0; $h['AnnualCount'] = 0
        $row = [pscustomobject]$h
        $rows += $row
    }
    $type = [string](Get-RV $R 'assessment.type')
    $date = Get-DateOnly ([string](Get-RV $R 'createdUtc'))
    $formId = [string](Get-RV $R 'formId')
    $isNewForm = ($row.LatestFormId -ne $formId)
    $row.Email = Get-RV $R 'user.email'; $row.DisplayName = Get-RV $R 'user.name'
    if ($isNewForm) {
        $row.SubmissionCount = [int]$row.SubmissionCount + 1
        if ($type -eq 'Annual') { $row.AnnualCount = [int]$row.AnnualCount + 1 }
    }
    if (-not $row.LatestDate -or $date -ge $row.LatestDate) {
        $row.LatestFormId = $formId; $row.LatestType = $type; $row.LatestDate = $date
        $row.LatestNATCount = Get-RV $R 'results.totals.nat' 0
        $row.PositionTitle = Get-RV $R 'profile.title'
        $row.RoleTracks = (@(Get-RV $R 'profile.roles' @()) -join ';')
        $row.TrainerEmail = Get-RV $R 'profile.trainer.email'; $row.SupervisorEmail = Get-RV $R 'profile.supervisor.email'
        if ($date) { $row.NextDueDate = Get-DateOnly ((Get-Date -Date ([datetime]$date)).AddDays($IntervalDays).ToString('s')) }
    }
    if ($type -eq 'Initial' -and (-not $row.InitialDate -or $date -le $row.InitialDate)) {
        $row.InitialFormId = $formId; $row.InitialDate = $date
    }
    if ($row.InitialDate) {
        foreach ($n in 1..10) {
            $nn = '{0:00}' -f $n
            $row."Recert${nn}Due" = Get-DateOnly ((Get-Date -Date ([datetime]$row.InitialDate)).AddYears($n).ToString('s'))
        }
    }
    if ($type -eq 'Annual') {
        $cyc = [int](Get-RV $R 'assessment.cycle' 0)
        if ($cyc -ge 1 -and $cyc -le 10) { $row."Recert$('{0:00}' -f $cyc)EmpDate" = $date }
    }
    $row.UpdatedUtc = Get-UtcStamp
    $tmp = $path + '.tmp'
    if ($PSVersionTable.PSVersion.Major -ge 7) { $rows | Select-Object -Property $script:StatusColumns | Export-Csv -LiteralPath $tmp -Encoding UTF8 }
    else { $rows | Select-Object -Property $script:StatusColumns | Export-Csv -LiteralPath $tmp -NoTypeInformation -Encoding UTF8 }
    Move-Item -LiteralPath $tmp -Destination $path -Force
}

function Add-ReceiptToCentral {
    <#  Idempotent: returns 'saved', 'duplicate' or throws.  Caller handles the lock-timeout case.  #>
    param([string]$Root, $Cfg, $R)
    $dataDir = Join-SidecarPath $Root @('Data')
    $subPath = Join-Path $dataDir 'Submissions.csv'
    $exPath = Join-Path $dataDir 'SubmissionExceptions.csv'
    $timeout = [int](Get-CfgValue $Cfg 'lockTimeoutSeconds' 60)
    if (-not (Enter-CentralLock -DataDir $dataDir -TimeoutSeconds $timeout)) { throw 'LOCKTIMEOUT: could not get the central write lock' }
    try {
        Initialize-CsvFile -Path $subPath -Columns $script:SubmissionColumns
        Initialize-CsvFile -Path $exPath -Columns $script:ExceptionColumns
        if (-not (Test-CsvHeader -Path $subPath -Columns $script:SubmissionColumns)) { throw 'SCHEMA: Submissions.csv header does not match this launcher version' }
        $rid = [string](Get-RV $R 'receiptId')
        if (Select-String -LiteralPath $subPath -SimpleMatch -Pattern $rid -Quiet) { return 'duplicate' }
        Add-Content -LiteralPath $subPath -Value (ConvertTo-CsvLine (ConvertTo-SubmissionRowValues $R)) -Encoding UTF8
        $sam = Protect-CsvCell (Get-RV $R 'user.sam'); $type = Get-RV $R 'assessment.type'
        $lines = @()
        foreach ($x in @(Get-RV $R 'exceptions' @())) {
            $lines += (ConvertTo-CsvLine @($rid, (Get-RV $R 'formId'), $sam, $type, $x.ri, $x.code, $x.result, (Protect-CsvCell $x.system), (Protect-CsvCell $x.topic), $x.step, (Protect-CsvCell $x.text)))
        }
        if ($lines.Count -gt 0) { Add-Content -LiteralPath $exPath -Value $lines -Encoding UTF8 }
        Update-EmployeeStatus -DataDir $dataDir -R $R -IntervalDays ([int](Get-CfgValue $Cfg 'annual.intervalDays' 365))
        return 'saved'
    } finally {
        Exit-CentralLock -DataDir $dataDir
    }
}

# ----------------------------------------------------------------------------
#  Identity
# ----------------------------------------------------------------------------
function ConvertTo-TitleName {
    param([string]$Text)
    $parts = @($Text -split '[._\-]+' | Where-Object { $_ })
    if ($parts.Count -lt 2) { return '' }
    return (($parts | ForEach-Object { $_.Substring(0, 1).ToUpper() + $_.Substring(1).ToLower() }) -join ' ')
}

function Get-SidecarIdentity {
    param($Cfg, [string]$TestUser = '')
    if ($TestUser) {
        $p = $TestUser -split '\|'
        $sam = $p[0]
        $email = if ($p.Count -gt 1 -and $p[1]) { $p[1] } else { "$sam@example.test" }
        $name = if ($p.Count -gt 2 -and $p[2]) { $p[2] } else { $sam }
        return [ordered]@{ sam = $sam; domain = 'TESTDOM'; upn = $email; email = $email; name = $name; title = ''; test = $true }
    }
    $sam = if ($env:USERNAME) { $env:USERNAME } else { $env:USER }
    $dom = if ($env:USERDOMAIN) { $env:USERDOMAIN } else { '' }
    $upn = ''
    try {
        $w = & whoami /upn 2>$null
        if ($LASTEXITCODE -eq 0 -and $w) { $upn = (@($w)[0]).ToString().Trim() }
    } catch { }
    $email = $upn; $name = ''; $title = ''
    if ((Get-CfgValue $Cfg 'adLookup' $true) -eq $true) {
        try {
            $s = [adsisearcher]"(&(objectCategory=person)(objectClass=user)(sAMAccountName=$sam))"
            [void]$s.PropertiesToLoad.AddRange(@('displayname', 'mail', 'title'))
            $r = $s.FindOne()
            if ($r) {
                if ($r.Properties['displayname'].Count -gt 0) { $name = [string]$r.Properties['displayname'][0] }
                if ($r.Properties['mail'].Count -gt 0) { $email = [string]$r.Properties['mail'][0] }
                if ($r.Properties['title'].Count -gt 0) { $title = [string]$r.Properties['title'][0] }
            }
        } catch { }
    }
    if (-not $name -and $email) { $name = ConvertTo-TitleName ($email -split '@')[0] }
    if (-not $name) { $name = $sam }
    return [ordered]@{ sam = $sam; domain = $dom; upn = $upn; email = $email; name = $name; title = $title; test = $false }
}

# ----------------------------------------------------------------------------
#  History + Initial/Annual decision
# ----------------------------------------------------------------------------
function ConvertTo-HistoryRowFromReceipt {
    param($R)
    $h = [ordered]@{}
    foreach ($c in $script:SubmissionColumns) { $h[$c] = '' }
    $vals = ConvertTo-SubmissionRowValues $R
    for ($i = 0; $i -lt $script:SubmissionColumns.Count; $i++) { $h[$script:SubmissionColumns[$i]] = $vals[$i] }
    return [pscustomobject]$h
}

function Get-UserHistory {
    param([string]$Root, $Cfg, [string]$Sam, [string]$LocalRoot)
    $rows = @(); $centralOk = $true
    $csv = Join-SidecarPath $Root @('Data', 'Submissions.csv')
    if (Test-Path -LiteralPath $csv) {
        try { $rows = @(Import-Csv -LiteralPath $csv -Encoding UTF8 | Where-Object { $_.SamAccountName -ieq $Sam }) }
        catch { $centralOk = $false; Write-SidecarLog -Level WARN -Message ("Could not read Submissions.csv: " + $_.Exception.Message) -Root $Root -Sam $Sam }
    } elseif (-not (Test-Path -LiteralPath (Join-SidecarPath $Root @('Data')))) { $centralOk = $false }
    # receipts waiting in this user's local outbox (central was unreachable) count as history too
    $outbox = Join-SidecarPath $LocalRoot @('Outbox')
    if (Test-Path -LiteralPath $outbox) {
        foreach ($f in @(Get-ChildItem -LiteralPath $outbox -Filter '*.json' -File -ErrorAction SilentlyContinue)) {
            try {
                $r = Get-Content -LiteralPath $f.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
                if ((Get-RV $r 'user.sam') -ieq $Sam -and -not ($rows | Where-Object { $_.ReceiptId -eq $r.receiptId })) { $rows += (ConvertTo-HistoryRowFromReceipt $r) }
            } catch { }
        }
    }
    $known = @{}; foreach ($r in $rows) { $known[[string]$r.ReceiptId] = $true }
    # latest receipt per form
    $forms = @()
    foreach ($g in @($rows | Group-Object -Property FormId)) {
        $forms += ($g.Group | Sort-Object -Property { [int]$_.ReceiptSeq } -Descending | Select-Object -First 1)
    }
    $forms = @($forms | Sort-Object -Property SelfAssessedUtc)
    return [pscustomobject]@{ Forms = $forms; Known = $known; CentralOk = $centralOk }
}

function New-Decision {
    param($Forms, $Cfg)
    $interval = [int](Get-CfgValue $Cfg 'annual.intervalDays' 365)
    $window = [int](Get-CfgValue $Cfg 'annual.dueWindowDays' 60)
    $maxC = [int](Get-CfgValue $Cfg 'annual.maxCycles' 10)
    $d = [ordered]@{ type = 'Initial'; annualCycle = 0; initialFormId = ''; initialDate = ''; lastDate = ''; daysSince = 0; nextDue = ''; dueStatus = 'none'; maxCyclesReached = $false; maxCycles = $maxC; reason = 'no-history' }
    $forms = @($Forms)
    if ($forms.Count -eq 0) { return $d }
    $init = $forms | Where-Object { $_.AssessmentType -eq 'Initial' } | Select-Object -First 1
    $first = $forms | Select-Object -First 1
    $last = $forms | Select-Object -Last 1
    $annualCount = @($forms | Where-Object { $_.AssessmentType -eq 'Annual' }).Count
    $d.type = 'Annual'; $d.reason = 'has-history'
    $d.annualCycle = $annualCount + 1
    $d.maxCyclesReached = ($d.annualCycle -gt $maxC)
    if ($init) { $d.initialFormId = [string]$init.FormId; $d.initialDate = [string]$init.SelfAssessedUtc }
    else { $d.initialFormId = [string]$first.FormId; $d.initialDate = [string]$first.SelfAssessedUtc }
    $d.lastDate = [string]$last.SelfAssessedUtc
    try {
        $ld = ([datetime]$last.SelfAssessedUtc)
        $d.daysSince = [int]((Get-Date) - $ld).Days
        $due = $ld.AddDays($interval)
        $d.nextDue = (Get-Date -Date $due -Format "yyyy-MM-dd'T'HH:mm:ss'Z'")
        $until = ($due - (Get-Date)).TotalDays
        $d.dueStatus = if ($until -lt 0) { 'overdue' } elseif ($until -le $window) { 'due' } else { 'early' }
    } catch { }
    return $d
}

function ConvertTo-HistorySummary {
    param($Forms, $Decision)
    $forms = @($Forms)
    $o = [ordered]@{ count = $forms.Count; last = $null; all = @() }
    $all = @()
    foreach ($f in $forms) { $all += [ordered]@{ formId = [string]$f.FormId; type = [string]$f.AssessmentType; cycle = [int]($f.AnnualCycle -as [int]); date = [string]$f.SelfAssessedUtc; nat = [int]($f.NATCount -as [int]); total = [int]($f.TotalAssessed -as [int]) } }
    $o.all = @($all)
    if ($forms.Count -gt 0) {
        $l = $forms | Select-Object -Last 1
        $o.last = [ordered]@{
            formId = [string]$l.FormId; type = [string]$l.AssessmentType; cycle = [int]($l.AnnualCycle -as [int]); date = [string]$l.SelfAssessedUtc
            roles = @(([string]$l.RoleTracks) -split ';' | Where-Object { $_ })
            title = [string]$l.PositionTitle; service = [string]$l.ServiceSection
            trainerName = [string]$l.TrainerName; trainerEmail = [string]$l.TrainerEmail
            supervisorName = [string]$l.SupervisorName; supervisorEmail = [string]$l.SupervisorEmail
            res = [string]$l.ResultsString; nat = [int]($l.NATCount -as [int]); total = [int]($l.TotalAssessed -as [int])
        }
    }
    return $o
}

# ----------------------------------------------------------------------------
#  Browser / download-folder discovery (Windows)
# ----------------------------------------------------------------------------
function Get-DownloadCandidates {
    param($Cfg, [string]$Override = '')
    $c = @()
    if ($Override) { $c += $Override }
    $cfgDir = [string](Get-CfgValue $Cfg 'downloadFolder' '')
    if ($cfgDir) { $c += $cfgDir }
    if ($env:LOCALAPPDATA) {
        $pref = Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\User Data\Default\Preferences'
        if (Test-Path -LiteralPath $pref) {
            try {
                $j = Get-Content -LiteralPath $pref -Raw -Encoding UTF8 | ConvertFrom-Json
                $d = Get-RV $j 'download.default_directory'
                if ($d) { $c += [string]$d }
            } catch { }
        }
    }
    try {
        $v = (Get-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders' -ErrorAction Stop).'{374DE290-123F-4565-9164-39C4925E467B}'
        if ($v) { $c += ([string]$v -replace '%USERPROFILE%', $env:USERPROFILE) }
    } catch { }
    if ($env:USERPROFILE) { $c += (Join-Path $env:USERPROFILE 'Downloads') }
    else { $c += (Join-Path $HOME 'Downloads') }
    $seen = @{}; $out = @()
    foreach ($d in $c) { if ($d -and (Test-Path -LiteralPath $d) -and -not $seen.ContainsKey($d.ToLower())) { $seen[$d.ToLower()] = $true; $out += $d } }
    return $out
}
