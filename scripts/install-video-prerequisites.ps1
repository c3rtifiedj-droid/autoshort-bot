$ErrorActionPreference = "Stop"

# Installs the free Windows prerequisites used by the local video pipeline.
# Run from PowerShell. This does not start rendering or enable publishing.

$winget = Get-Command winget -ErrorAction SilentlyContinue
if (-not $winget) {
    throw "Windows Package Manager (winget) was not found. Install/update 'App Installer' from Microsoft Store, then rerun this script."
}

Write-Host "Installing Node.js LTS..."
& winget install --id OpenJS.NodeJS.LTS --exact --accept-package-agreements --accept-source-agreements
if ($LASTEXITCODE -ne 0) {
    throw "Node.js installation failed (winget exit code $LASTEXITCODE)."
}

Write-Host "Installing FFmpeg..."
& winget install --id Gyan.FFmpeg --exact --accept-package-agreements --accept-source-agreements
if ($LASTEXITCODE -ne 0) {
    throw "FFmpeg installation failed (winget exit code $LASTEXITCODE)."
}

Write-Host ""
Write-Host "Install commands completed. Close ALL PowerShell windows and open a new one."
Write-Host "Then verify with:"
Write-Host "  node --version"
Write-Host "  npm --version"
Write-Host "  ffmpeg -version"
Write-Host ""
Write-Host "If GitHub Actions uses the self-hosted runner as a Windows service, restart that runner service so it picks up the updated PATH."
Write-Host "This script does not install OpenCode or skills and does not enable video publishing."
