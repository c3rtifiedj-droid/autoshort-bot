[CmdletBinding()]
param([string]$ArchivePath = ".\Kaz-Studio-Free.zip")
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path ".").Path
$archive = Join-Path $repoRoot $ArchivePath
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw "Archive not found: $archive. Put Kaz-Studio-Free.zip in the repository root." }
$skillDestination = Join-Path $repoRoot ".opencode\skills\stick-figure"
$kitDestination = Join-Path $repoRoot ".opencode\kit"
if (Test-Path -LiteralPath $skillDestination) { throw "Skill destination already exists: $skillDestination. Nothing was overwritten." }
if (Test-Path -LiteralPath $kitDestination) { throw "Kit destination already exists: $kitDestination. Nothing was overwritten." }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("kaz-studio-" + [guid]::NewGuid().ToString("N"))
$outer = Join-Path $temp "outer"; $inner = Join-Path $temp "plugin"
New-Item -ItemType Directory -Path $outer, $inner -Force | Out-Null
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $outer
    $plugin = Join-Path $outer "Kaz-Studio-Free\Kaz-Studio-Free.plugin"
    if (-not (Test-Path -LiteralPath $plugin -PathType Leaf)) { throw "The ZIP does not contain Kaz-Studio-Free/Kaz-Studio-Free.plugin." }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($plugin, $inner)
    $sourceSkill = Join-Path $inner "skills\stick-figure"; $sourceKit = Join-Path $inner "kit"
    if (-not (Test-Path (Join-Path $sourceSkill "SKILL.md")) -or -not (Test-Path (Join-Path $sourceSkill "engine\make.sh")) -or -not (Test-Path (Join-Path $sourceKit "setup.sh"))) {
        throw "The plugin is missing required stick-figure engine or shared kit files."
    }
    New-Item -ItemType Directory -Path (Split-Path $skillDestination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $sourceSkill -Destination $skillDestination -Recurse
    Copy-Item -LiteralPath $sourceKit -Destination $kitDestination -Recurse
    $skillFile = Join-Path $skillDestination "SKILL.md"
    $skill = Get-Content -LiteralPath $skillFile -Raw
    $firstUse = @'
## First use (OpenCode on Windows)

From the repository root, run the Windows setup script:

powershell -ExecutionPolicy Bypass -File .\scripts\setup-stick-figure.ps1 -Voice

The script installs the JavaScript renderer dependencies, Chromium, and the free Kokoro voice and word-timing models (about 1 GB, once). It expects Node.js 18+, Python 3.10+, and FFmpeg to be installed first. The shared kit is stored at .opencode\kit; this skill's engine is at .opencode\skills\stick-figure\engine.

To render the included example after setup:

Copy-Item -Recurse .\.opencode\skills\stick-figure\engine\template .\work\stick-figure-smoke

powershell -ExecutionPolicy Bypass -File .\scripts\render-stick-figure.ps1 -ProjectPath .\work\stick-figure-smoke

Use the same render script for generated projects. Keep the original engine/make.sh for Unix environments; the repository's PowerShell wrapper provides the Windows path.

'@
    $skill = [regex]::Replace($skill, '(?s)## First use.*?(?=## How it fits together)', $firstUse)
    Set-Content -LiteralPath $skillFile -Value $skill -Encoding UTF8
    Write-Host "Installed OpenCode skill: $skillDestination"
    Write-Host "Installed shared renderer kit: $kitDestination"
    Write-Host "No video was rendered or published."
}
finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Recurse -Force } }
