[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$opencodePath = Join-Path $env:USERPROFILE ".opencode/bin/opencode.exe"
if (-not (Test-Path -LiteralPath $opencodePath -PathType Leaf)) {
    $command = Get-Command opencode -ErrorAction SilentlyContinue
    if ($command) { $opencodePath = $command.Source }
    else { throw "OpenCode CLI executable was not found for the runner account." }
}

function Invoke-SafeListing {
    param(
        [Parameter(Mandatory = $true)][string]$Label,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )

    try {
        $output = @(& $opencodePath @Arguments 2>&1)
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) {
            if (($output | Out-String).Trim().Length -gt 0) {
                Write-Host ($Label + ": command succeeded; details intentionally hidden.")
                Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ("- " + $Label + ": command succeeded; details hidden.")
            } else {
                Write-Host ($Label + ": command succeeded; no entries were reported.")
                Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ("- " + $Label + ": command succeeded; no entries reported.")
            }
        } else {
            Write-Warning ($Label + ": command returned exit code " + $exitCode + ". No command output was printed.")
            Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ("- " + $Label + ": check returned exit code " + $exitCode + ".")
        }
    } catch {
        Write-Warning ($Label + ": check could not run. Details hidden to avoid exposing local configuration.")
        Add-Content -Path $env:GITHUB_STEP_SUMMARY -Value ("- " + $Label + ": check could not run.")
    }
}

# Read-only checks. Never print credentials, server URLs, arguments, or env vars.
Invoke-SafeListing -Label "OpenCode provider-auth listing" -Arguments @("auth", "list")
Invoke-SafeListing -Label "OpenCode MCP configuration listing" -Arguments @("mcp", "list")

Write-Host "No credentials or MCP configuration were changed."
