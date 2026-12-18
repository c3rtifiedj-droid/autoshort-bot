param(
    [string]$ArchivePath = "",
    [string]$Destination = ".\.opencode\skills\roblox-in-this-town"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path ".").Path
if ([string]::IsNullOrWhiteSpace($ArchivePath)) {
    $candidates = @(
        "roblox-in-this-town-main(2).zip",
        "roblox-in-this-town-main(1).zip",
        "roblox-in-this-town.zip"
    )
    $archive = $candidates |
        ForEach-Object { Join-Path $repoRoot $_ } |
        Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
        Select-Object -First 1
    if (-not $archive) {
        throw "Skill ZIP not found. Put roblox-in-this-town-main(2).zip or roblox-in-this-town-main(1).zip in the repository root, or pass -ArchivePath."
    }
} else {
    $archive = Join-Path $repoRoot $ArchivePath
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
        throw "Archive not found: $archive."
    }
}
$destinationPath = Join-Path $repoRoot $Destination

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
    # Only rewrite the known skill-install path. Keep Claude-specific API/tool
    # references intact so they can be deliberately mapped to OpenCode MCP tools.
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
