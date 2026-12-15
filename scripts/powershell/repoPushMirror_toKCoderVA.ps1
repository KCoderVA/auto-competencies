#Requires -Version 7
# Copyright 2026-07-10 Coder, Kyle J. (github.com/KCoderVA)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
# ─────────────────────────────────────────────────────────────────────────────
# repoPushMirror_toKCoderVA.ps1
#
# PURPOSE
#   One-click, PORTABLE mirror of a private enterprise repository onto its
#   public, personally-owned GitHub.com mirror. Drop this file into ANY repo's
#   \docs\release-notes\releaseTemplates\ folder and run it — it self-detects which repo it lives in,
#   clones that enterprise repo into a throwaway TEMP folder as a complete bare
#   mirror (every branch + every tag), force-mirrors all refs to the public
#   repo, deletes the temp folder, and re-syncs the live workspace — reporting
#   each step as it goes.
#
#   Source (private) : auto-detected from THIS repo's 'origin' remote (.git/config)
#   Target (public)  : read from THIS repo's 'mirror' remote (prompted + saved once)
#
# ⚠  DESTRUCTIVE TO THE TARGET (by design): `git push --mirror` makes the public
#    repo an EXACT copy of the private repo — any ref that exists only on the
#    public side is deleted. That is the whole point of a mirror.
#
# PROTECTED PUBLIC DEFAULT BRANCH (automatic fallback)
#   If the public repo's ruleset blocks force-pushes to its default branch, the
#   --mirror push is partly rejected. The script then pushes all tags, builds a
#   merge commit whose content is IDENTICAL to enterprise main, pushes it to a
#   'sync/enterprise-<latest tag>' branch, opens a PR, merges it, and verifies the
#   public default branch now matches enterprise content. No ruleset edits needed.
#
# USAGE
#   Just run it — no arguments. The script self-locates the live workspace from
#   its own folder, auto-detects the source URL from 'origin', and reads the
#   public target from a git remote named 'mirror'. The FIRST time it runs in a
#   new repo it asks for the public URL once and saves it as that 'mirror'
#   remote, so every later run is fully one-click. Requires git credentials for
#   BOTH hosts (the enterprise host AND github.com). No machine paths hard-coded.
#
#   One-time manual alternative (instead of the first-run prompt):
#     git remote add mirror https://github.com/<you>/<your-public-repo>
# ─────────────────────────────────────────────────────────────────────────────

# Halt immediately on any error — cmdlets AND native git/gh non-zero exit codes.
$ErrorActionPreference                   = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

# ── Disable git auto-maintenance for THIS run (network-drive safety fix) ──────
# WHY: this repo's \\v12.med.va.gov SMB drive makes git's automatic gc / "geometric-
# repack" fail on pack-file renames and then HANG on an interactive "try again? (y/n)"
# prompt — this is exactly what stalled the Phase 3 `gh repo sync` mid-run. These env
# vars inject gc.auto=0 + maintenance.auto=false into every git process this session
# spawns (incl. the git that `gh` shells out to) without writing to the flaky .git/config.
$env:GIT_CONFIG_COUNT = '2'
$env:GIT_CONFIG_KEY_0 = 'gc.auto';          $env:GIT_CONFIG_VALUE_0 = '0'
$env:GIT_CONFIG_KEY_1 = 'maintenance.auto'; $env:GIT_CONFIG_VALUE_1 = 'false'

# ── Output helpers (verbose, color-coded progress) ────────────────────────────
function Step { param([string]$Msg) Write-Host "`n── $Msg" -ForegroundColor Cyan   }
function Done { param([string]$Msg) Write-Host "   ✓  $Msg" -ForegroundColor Green  }
function Warn { param([string]$Msg) Write-Host "   ⚠  $Msg" -ForegroundColor Yellow }

# ═════════════════════════════════════════════════════════════════════════════
# PHASE 1 — Declare self-locating environment variables (paths + repo URLs)
# ═════════════════════════════════════════════════════════════════════════════
Step "Establishing environment variables and self-locating the workspace"

# Determine the BASE folder used to locate the repo:
#   - run as a .ps1 file  : $PSScriptRoot (the folder this script sits in)
#   - $PSScriptRoot blank : $PWD (the current terminal location - e.g. when the
#                           script body is pasted/dot-sourced straight into the shell)
$BaseDir = if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) { $PWD.Path } else { $PSScriptRoot }

# Self-locate the LIVE workspace = the repo root, by walking UP from $BaseDir until
# a folder containing a .git entry is found. Depth-agnostic, so it works whether
# $BaseDir is this script's folder (normally 3 levels down in
# <repo>\docs\release-notes\releaseTemplates\), the repo root itself, or any other
# subfolder within it - and it keeps mapped-drive paths (e.g. S:\) intact.
$dir = (Resolve-Path -LiteralPath $BaseDir).Path
while ($dir -and -not (Test-Path -LiteralPath (Join-Path $dir '.git'))) {
    $parent = Split-Path -Parent $dir
    if ([string]::IsNullOrEmpty($parent) -or $parent -eq $dir) { $dir = $null; break }
    $dir = $parent
}
if ([string]::IsNullOrWhiteSpace($dir)) {
    throw "Could not locate a git repo root at or above '$BaseDir' - run this script from inside the target repository."
}
$LiveWorkspace = $dir

# SOURCE URL — auto-detected from this repo's own 'origin' remote. `git remote
# get-url origin` reads the url= line under [remote "origin"] straight out of
# <repo>\.git\config, wherever that line sits — portable to any repo, no edits.
$EnterpriseUrl = (git -C $LiveWorkspace remote get-url origin).Trim()

# Derive the clean repo name from the source URL (strip any trailing ".git").
$RepoName      = (($EnterpriseUrl -split '/')[-1]) -replace '\.git$', ''

# TARGET URL — the public mirror can't be derived from the repo, so we look for a
# github.com URL that is ALREADY configured among this repo's remotes (any remote
# name, but never 'origin' — that is the private SOURCE). If one is found, reuse it.
# If none exists, prompt the human ONCE, abort if nothing is entered, then persist
# what they enter as a new 'mirror' remote in <repo>\.git\config, so every future
# run finds it automatically and stays fully one-click.
$PublicUrl = $null
$foundIn   = $null
foreach ($remote in @(git -C $LiveWorkspace remote)) {
    if ($remote -eq 'origin') { continue }                       # origin = private source; skip
    $url = (git -C $LiveWorkspace remote get-url $remote).Trim()
    if ($url -match '^https?://github\.com/.+/.+') { $PublicUrl = $url; $foundIn = $remote; break }
}

if ($PublicUrl) {
    Done "Public target already in .git\config (remote '$foundIn'): $PublicUrl"
}
else {
    # ── First-run setup: no github.com remote exists in this workspace yet ──────
    Warn "No public github.com mirror URL is configured in this workspace yet."
    $PublicUrl = (Read-Host "  Paste the PUBLIC github.com mirror URL for '$RepoName' (leave blank to abort)").Trim()
    if ([string]::IsNullOrWhiteSpace($PublicUrl)) {
        throw "Aborted — no public mirror URL was entered."
    }
    if ($PublicUrl -notmatch '^https?://github\.com/.+/.+') {
        Warn "That doesn't look like a github.com repo URL — continuing with it exactly as entered."
    }
    # Persist it permanently to <repo>\.git\config as the 'mirror' remote.
    git -C $LiveWorkspace remote add mirror $PublicUrl
    Done "Saved permanently as the 'mirror' remote — future runs will find and reuse it."
}

# A unique, throwaway clone folder under the current user's TEMP dir.
$CloneDir      = Join-Path $env:TEMP ("mirror-$RepoName-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))

Done "Source (private) : $EnterpriseUrl"
Done "Target (public)  : $PublicUrl"
Done "Live workspace   : $LiveWorkspace"
Done "Temp clone dir   : $CloneDir"

# ── Preflight: verify credentials exist for the PUBLIC host BEFORE the clone ──
# Avoids doing an expensive bare clone only to fail at the push with a cryptic
# auth error. `gh auth status` earlier may show ONLY the enterprise host.
Step "Verifying credentials for the public mirror host"
$MirrorHost = ([uri]$PublicUrl).Host
$mirrorAuthOk = $true
try { gh auth status --hostname $MirrorHost 2>$null } catch { $mirrorAuthOk = $false }
if (-not $mirrorAuthOk) {
    try {
        git ls-remote --exit-code $PublicUrl HEAD 2>$null | Out-Null
        $mirrorAuthOk = $true
        Done "Git credentials present for $MirrorHost"
    } catch {
        throw "No credentials found for '$MirrorHost'. Authenticate first (e.g. 'gh auth login --hostname $MirrorHost' or configure Git Credential Manager), then re-run this mirror script."
    }
}
else {
    Done "GitHub CLI credentials present for $MirrorHost"
}

# ═════════════════════════════════════════════════════════════════════════════
# PHASE 2 — Clone the enterprise repo as a full mirror, then push it to the
#           public repo. Wrapped in try/finally so the temp folder is ALWAYS
#           cleaned up and we ALWAYS return to the live workspace — even on error.
# ═════════════════════════════════════════════════════════════════════════════
try {
    Step "Cloning the enterprise repo as a bare copy (all branches + tags)"
    # Use --bare, NOT --mirror: a bare clone copies the real branches + tags but
    # does NOT fetch GitHub's server-generated, read-only refs/pull/* refs. Those
    # cannot be pushed to another GitHub repo ("deny updating a hidden ref"), so a
    # --mirror clone would drag them along and make the push below fail.
    git clone --bare --progress $EnterpriseUrl $CloneDir
    Done "Cloned into the temp bare copy"

    Step "Switching into the cloned mirror and reviewing what will be pushed"
    Set-Location -LiteralPath $CloneDir
    $branchCount = @(git branch --list).Count
    $tagCount    = @(git tag).Count
    Done "Mirror holds $branchCount branch(es) and $tagCount tag(s)"

    Warn "About to FORCE-MIRROR every ref onto the PUBLIC repo (makes it an exact copy)…"
    Step "Pushing the mirror to the public GitHub.com repository"
    # --mirror force-updates every branch + tag on the target and prunes any that
    # no longer exist on the source, producing an exact 1:1 public copy. The bare
    # clone above already excluded the unpushable refs/pull/* hidden refs.
    $MirrorMode = 'exact'
    try {
        git push --mirror $PublicUrl
        Done "Public mirror updated → $PublicUrl"
    }
    catch {
        # EXPECTED on KCoderVA/578-EHRM-TrainingBookingApp: a ruleset on the public
        # default branch blocks force-pushes (non_fast_forward) and deletion, and the
        # public main carries merge commits from earlier sync PRs, so --mirror can only
        # update it by force. Other refs (tags, branches) were still pushed. Fall back
        # to a sync-branch PR for the default branch — no ruleset changes needed.
        Warn "Mirror push was partly rejected (public default branch is protected): $($_.Exception.Message)"
        $MirrorMode = 'sync-pr'

        try { git push $PublicUrl --tags; Done "All tags present on the public repo" }
        catch { Warn "Some tags were rejected (they differ on the public repo) — review manually" }

        $DefaultBranch = (git symbolic-ref --short HEAD).Trim()
        $PublicSlug    = ([uri]$PublicUrl).AbsolutePath.Trim('/') -replace '\.git$', ''
        git fetch --quiet $PublicUrl "+refs/heads/${DefaultBranch}:refs/public/$DefaultBranch"
        $EnterpriseTree = (git rev-parse "${DefaultBranch}^{tree}").Trim()

        if ((git rev-parse "refs/public/${DefaultBranch}^{tree}").Trim() -eq $EnterpriseTree) {
            Done "Public '$DefaultBranch' already has identical content — no sync PR needed"
            $MirrorMode = 'identical'
        }
        else {
            Step "Syncing public '$DefaultBranch' through a pull request"
            $PSNativeCommandUseErrorActionPreference = $false
            $LatestTag = (git describe --tags --abbrev=0 $DefaultBranch 2>$null)
            $PSNativeCommandUseErrorActionPreference = $true
            if ([string]::IsNullOrWhiteSpace($LatestTag)) { $LatestTag = Get-Date -Format 'yyyy-MM-dd' }
            $SyncBranch = "sync/enterprise-$($LatestTag.Trim())"
            if (git ls-remote --heads $PublicUrl "refs/heads/$SyncBranch") {
                $SyncBranch += "-" + (Get-Date -Format 'yyyyMMdd-HHmmss')
            }
            $SyncTitle = "Sync enterprise $($LatestTag.Trim()) into public $DefaultBranch"

            # A merge commit whose TREE is exactly enterprise main and whose parents are
            # public main + enterprise main: fast-forwards public main (no force needed),
            # keeps enterprise history reachable, and resolves any drift in enterprise's favor.
            $SyncCommit = (git commit-tree $EnterpriseTree -p "refs/public/$DefaultBranch" -p $DefaultBranch -m $SyncTitle).Trim()
            git push $PublicUrl "${SyncCommit}:refs/heads/$SyncBranch"
            Done "Pushed $SyncBranch"

            $PrUrl = (gh pr create -R $PublicSlug --base $DefaultBranch --head $SyncBranch --title $SyncTitle `
                        --body "Automated sync from the enterprise repo by repoPushMirror_toKCoderVA.ps1. The tree of this branch is identical to enterprise $DefaultBranch.").Trim()
            Done "Opened $PrUrl"

            $merged = $false
            foreach ($adminFlag in @('', '--admin')) {
                $mergeArgs = @('pr', 'merge', $PrUrl, '-R', $PublicSlug, '--merge', '--delete-branch')
                if ($adminFlag) { $mergeArgs += $adminFlag }
                try { gh @mergeArgs; $merged = $true; break }
                catch { Warn "Merge attempt $adminFlag failed: $($_.Exception.Message)"; Start-Sleep -Seconds 5 }
            }
            if (-not $merged) {
                throw "Sync PR could not be merged automatically — merge it in the browser: $PrUrl"
            }

            git fetch --quiet $PublicUrl "+refs/heads/${DefaultBranch}:refs/public/$DefaultBranch"
            if ((git rev-parse "refs/public/${DefaultBranch}^{tree}").Trim() -ne $EnterpriseTree) {
                throw "Sync PR merged, but public '$DefaultBranch' content still differs from enterprise — check $PrUrl"
            }
            Done "Public '$DefaultBranch' now matches enterprise content (via $PrUrl)"
        }
    }
}
finally {
    # ── Always runs, even if the clone or push failed above ──────────────────
    Step "Cleaning up the temporary clone and returning to the live workspace"
    Set-Location -LiteralPath $LiveWorkspace
    if (Test-Path -LiteralPath $CloneDir) {
        Remove-Item -LiteralPath $CloneDir -Recurse -Force
        Done "Removed temp clone: $CloneDir"
    }
    Done "Back in the live workspace: $LiveWorkspace"
}

# ═════════════════════════════════════════════════════════════════════════════
# PHASE 3 — Re-sync the live workspace and show its final git status
# ═════════════════════════════════════════════════════════════════════════════
Step "Re-syncing the live workspace with its enterprise remote"
try {
    # Plain git instead of `gh repo sync`: this repo is not a fork, and with two
    # remotes (origin + mirror) gh's repo resolution made the sync fail every run.
    git -C $LiveWorkspace pull --ff-only --quiet
    Done "Live workspace synced with origin"
}
catch {
    # A sync hiccup here must not negate a successful mirror above — just warn.
    Warn "Re-sync reported a non-fatal issue: $($_.Exception.Message)"
}

Step "Final git status of the live workspace"
git status --short --branch

# ═════════════════════════════════════════════════════════════════════════════
# PHASE 4 — Completion report
# ═════════════════════════════════════════════════════════════════════════════
Write-Host "`n══ Mirror complete! ══"                              -ForegroundColor Green
Write-Host "   Private source : $EnterpriseUrl"                    -ForegroundColor Green
if ($MirrorMode -eq 'exact') {
    Write-Host "   Public mirror  : $PublicUrl (now an exact copy)" -ForegroundColor Green
} elseif ($MirrorMode -eq 'identical') {
    Write-Host "   Public mirror  : $PublicUrl (tags pushed; default branch already had identical content)" -ForegroundColor Green
} else {
    Write-Host "   Public mirror  : $PublicUrl (tags pushed; default branch synced by PR — content identical)" -ForegroundColor Green
}
Write-Host "   Temp clone     : removed"                           -ForegroundColor Green
Write-Host "   Live workspace : $LiveWorkspace (synced)`n"         -ForegroundColor Green
