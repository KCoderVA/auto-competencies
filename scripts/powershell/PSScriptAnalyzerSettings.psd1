# PSScriptAnalyzer settings for scripts/powershell (used by VS Code and the Validate workflow).
# Write-Host is intentional: these are interactive console tools that print human-readable
# summaries; machine-readable output uses objects / Write-Output.
# Last updated in project version 0.1.1 (2026-12-10)
@{
    Severity     = @('Error', 'Warning')
    ExcludeRules = @('PSAvoidUsingWriteHost')
}
