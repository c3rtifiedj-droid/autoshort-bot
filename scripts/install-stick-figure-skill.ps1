[CmdletBinding()]
param([string]$ArchivePath = ".\\Kaz-Studio-Free.zip")
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path ".").Path
if ([System.IO.Path]::IsPathRooted($ArchivePath)) { $archive = $ArchivePath } else { $archive = Join-Path $repoRoot $ArchivePath }
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw "Archive not found: $archive" }
$skillDestination = Join-Path $repoRoot ".opencode\\skills\\stick-figure"
$kitDestination = Join-Path $repoRoot ".opencode\\kit"
if (Test-Path -LiteralPath $skillDestination) { throw "Skill destination already exists: $skillDestination. Nothing was overwritten." }
if (Test-Path -LiteralPath $kitDestination) { throw "Kit destination already exists: $kitDestination. Nothing was overwritten." }
Add-Type -AssemblyName System.IO.Compression.FileSystem
$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("kaz-studio-" + [guid]::NewGuid().ToString("N"))
$outer = Join-Path $temp "outer"; $inner = Join-Path $temp "plugin"
New-Item -ItemType Directory -Path $outer, $inner -Force | Out-Null
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $outer
    $plugin = Join-Path $outer "Kaz-Studio-Free\\Kaz-Studio-Free.plugin"
    if (-not (Test-Path -LiteralPath $plugin -PathType Leaf)) { throw "The ZIP does not contain Kaz-Studio-Free/Kaz-Studio-Free.plugin." }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($plugin, $inner)
    $sourceSkill = Join-Path $inner "skills\\stick-figure"; $sourceKit = Join-Path $inner "kit"
    if (-not (Test-Path (Join-Path $sourceSkill "SKILL.md")) -or -not (Test-Path (Join-Path $sourceSkill "engine\\make.sh")) -or -not (Test-Path (Join-Path $sourceKit "setup.sh"))) { throw "The plugin is missing required skill or kit files." }
    New-Item -ItemType Directory -Path (Split-Path $skillDestination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $sourceSkill -Destination $skillDestination -Recurse
    Copy-Item -LiteralPath $sourceKit -Destination $kitDestination -Recurse
    Write-Host "Installed stick-figure skill and shared kit. No video was rendered or published."
}
finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Recurse -Force } }
