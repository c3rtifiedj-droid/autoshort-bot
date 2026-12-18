[CmdletBinding()]
param(
    [string]$RobloxArchive = ".\roblox-in-this-town-main(2).zip",
    [string]$KazArchive = ".\Kaz-Studio-Free.zip"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Push-Location $repoRoot
try {
    $robloxPath = Join-Path $repoRoot $RobloxArchive
    $kazPath = Join-Path $repoRoot $KazArchive
    foreach ($archive in @($robloxPath, $kazPath)) {
        if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
            throw "Required skill archive not found: $archive"
        }
    }

    $agentsSkills = Join-Path $repoRoot ".agents\skills"
    $qwenStick = Join-Path $agentsSkills "stick-figure"
    $qwenRoblox = Join-Path $agentsSkills "roblox-in-this-town"
    if ((Test-Path $qwenStick) -or (Test-Path $qwenRoblox)) {
        throw "A Qwen skill destination already exists under .agents\skills. Nothing was overwritten."
    }

    Write-Host "Installing the existing Windows stick-figure engine..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\install-stick-figure-skill.ps1" -ArchivePath $KazArchive
    if ($LASTEXITCODE -ne 0) { throw "Stick-figure skill installation failed." }

    Write-Host "Installing the Roblox In This Town reference skill..."
    & powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\install-roblox-town-skill.ps1" -ArchivePath $RobloxArchive
    if ($LASTEXITCODE -ne 0) { throw "Roblox skill installation failed." }

    New-Item -ItemType Directory -Path $agentsSkills -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $repoRoot ".opencode\skills\stick-figure") -Destination $qwenStick -Recurse
    Copy-Item -LiteralPath (Join-Path $repoRoot ".opencode\skills\roblox-in-this-town") -Destination $qwenRoblox -Recurse

    $stickSkillFile = Join-Path $qwenStick "SKILL.md"
    $stickSkill = Get-Content -LiteralPath $stickSkillFile -Raw
    $qwenFirstUse = @'
## First use (Qwen Code on Windows)

From the repository root, run the Windows setup script:

powershell -ExecutionPolicy Bypass -File .\scripts\setup-stick-figure.ps1 -Voice

The script installs the JavaScript renderer dependencies, Chromium, and the free Kokoro voice and word-timing models (about 1 GB, once). It expects Node.js 22+, Python 3.10+, and FFmpeg to be installed first. The shared kit is stored at .opencode\kit; the skill is available to Qwen Code at .agents\skills\stick-figure.

To render the included example after setup:

New-Item -ItemType Directory -Force .\work | Out-Null
Copy-Item -Recurse .\.agents\skills\stick-figure\engine\template .\work\stick-figure-smoke
powershell -ExecutionPolicy Bypass -File .\scripts\render-stick-figure.ps1 -ProjectPath .\work\stick-figure-smoke

Use the same render script for generated projects. Keep the original engine/make.sh for Unix environments; the repository's PowerShell wrapper provides the Windows path.

'@
    $stickSkill = [regex]::Replace($stickSkill, '(?s)## First use.*?(?=## How it fits together)', $qwenFirstUse)
    Set-Content -LiteralPath $stickSkillFile -Value $stickSkill -Encoding UTF8

    Write-Host ""
    Write-Host "Qwen Code skills installed:"
    Write-Host "  $qwenStick"
    Write-Host "  $qwenRoblox"
    Write-Host "The original .opencode skills and renderer kit were preserved for OpenCode."
    Write-Host "No video was rendered, uploaded, or published."
}
finally {
    Pop-Location
}
