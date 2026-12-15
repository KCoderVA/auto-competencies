@echo off
REM ---------------------------------------------------------------------------
REM  HAS Competency Form - double-click launcher (backup to the .lnk shortcut)
REM  Runs Start-CompetencyForm.ps1 from the same folder. Any extra arguments
REM  are passed through, e.g.:  Start-CompetencyForm.cmd -SelfTest
REM ---------------------------------------------------------------------------
setlocal
set "HERE=%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File "%HERE%Start-CompetencyForm.ps1" %*
if errorlevel 1 (
  echo.
  echo The launcher reported a problem. Details are in the Logs folder next to this file.
  echo If PowerShell is blocked on this computer, contact the developer.
  pause
)
endlocal
