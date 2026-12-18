param(
    [string]$ArchivePath = ".\roblox-in-this-town-main(1).zip",
    [string]$Destination = ".\.opencode\skills\roblox-in-this-town"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path ".").Path
$archive = Join-Path $repoRoot $ArchivePath
$destinationPath = Join-Path $repoRoot $Destination

if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
    throw "Archive not found: $archive. Put roblox-in-this-town-main(1).zip in the repository root, then run this script again."
}
if (Test-Path -LiteralPath $destinationPath) {
    throw "Destination already exists: $destinationPath. Move it aside first; this script will not overwrite an existing skill."
}

$temp = Join-Path ([System.IO.Path]::GetTempPath()) ("roblox-town-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $temp | Out-Null

try {
    Expand-Archive -LiteralPath $archive -DestinationPath $temp
    $source = Join-Path $temp "roblox-in-this-town-main"
    if (-not (Test-Path (Join-Path $source "SKILL.md"))) {
        throw "The ZIP does not contain the expected roblox-in-this-town-main/SKILL.md."
    }
    New-Item -ItemType Directory -Path (Split-Path $destinationPath -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $source -Destination $destinationPath -Recurse

    $skillFile = Join-Path $destinationPath "SKILL.md"
    $skill = Get-Content -LiteralPath $skillFile -Raw
    $skill = $skill.Replace("with Claude driving Roblox Studio over MCP", "with OpenCode driving Roblox Studio over MCP")
    $skill = $skill.Replace("connected to Claude", "connected to OpenCode")
    $skill = $skill.Replace("connected to Claude Code", "connected to OpenCode")
    $skill = $skill.Replace("Claude Code", "OpenCode")
    $skill = $skill.Replace("Claude", "OpenCode")
    $skill = $skill.Replace("~/.claude/skills/roblox-in-this-town/", ".opencode/skills/roblox-in-this-town/")
    Set-Content -LiteralPath $skillFile -Value $skill -Encoding UTF8

    Write-Host "Installed skill at: $destinationPath"
    Write-Host "Reference files were preserved. The production toolkit still needs to be built and tested."
}
finally {
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
