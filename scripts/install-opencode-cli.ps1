$ErrorActionPreference = "Stop"

# Installs the official standalone OpenCode CLI for the current Windows user.
# This is separate from the OpenCode desktop app. It does not change credentials,
# MCP settings, project files, video workflows, or publishing controls.

$installDir = Join-Path $env:USERPROFILE ".opencode\bin"
$tempDir = Join-Path $env:TEMP ("opencode-cli-" + [guid]::NewGuid().ToString("N"))
$zipPath = Join-Path $tempDir "opencode-windows-x64.zip"
$downloadUrl = "https://opencode.ai/update/api/latest/cli/opencode/opencode-windows-x64.zip"

# Reuse a working installation. The runner workspace is ephemeral, but the
# current Windows user's CLI directory persists between jobs.
$existingBinary = Join-Path $installDir "opencode.exe"
if (Test-Path -LiteralPath $existingBinary -PathType Leaf) {
    $env:Path = "$installDir;$env:Path"
    & $existingBinary --version
    if ($LASTEXITCODE -eq 0) {
        Write-Host "A working OpenCode CLI is already installed; skipping the download."
        return
    }
}

try {
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    Write-Host "Downloading the official OpenCode Windows x64 CLI..."
    Invoke-WebRequest -Uri $downloadUrl -OutFile $zipPath
    Expand-Archive -LiteralPath $zipPath -DestinationPath (Join-Path $tempDir "extracted") -Force

    $binary = Get-ChildItem -Path (Join-Path $tempDir "extracted") -Filter "opencode.exe" -File -Recurse |
        Select-Object -First 1
    if (-not $binary) {
        throw "The official archive did not contain opencode.exe. No files were installed."
    }

    New-Item -ItemType Directory -Path $installDir -Force | Out-Null
    Copy-Item -LiteralPath $binary.FullName -Destination (Join-Path $installDir "opencode.exe") -Force

    $userPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $pathEntries = @($userPath -split ";" | Where-Object { $_ })
    if ($installDir -notin $pathEntries) {
        $newPath = (@($pathEntries) + $installDir) -join ";"
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
    }

    $env:Path = "$installDir;$env:Path"
    & (Join-Path $installDir "opencode.exe") --version
    if ($LASTEXITCODE -ne 0) {
        throw "OpenCode CLI was copied, but its version check failed."
    }

    Write-Host ""
    Write-Host "OpenCode CLI installed for the current Windows user."
    Write-Host "Close and reopen PowerShell, then run: opencode --version"
    Write-Host "If GitHub Actions uses a Windows runner service, restart that service so it reads the updated user PATH."
    Write-Host "This script does not install Node.js or FFmpeg and does not start video generation or publishing."
}
finally {
    if (Test-Path -LiteralPath $tempDir) {
        Remove-Item -LiteralPath $tempDir -Recurse -Force
    }
}
