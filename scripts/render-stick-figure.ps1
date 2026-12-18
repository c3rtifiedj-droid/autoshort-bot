[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$ProjectPath,
    [string]$Voice = "keep",
    [switch]$AudioOnly,
    [string]$Stills
)
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$kit = Join-Path $repoRoot ".opencode\kit"
$engine = Join-Path $repoRoot ".opencode\skills\stick-figure\engine"
$python = Join-Path $kit ".venv\Scripts\python.exe"
$project = (Resolve-Path $ProjectPath).Path
foreach ($required in @($python, (Join-Path $kit "node_modules\playwright"), (Join-Path $engine "tools\render.js"))) {
    if (-not (Test-Path $required)) { throw "Missing dependency or file: $required. Run scripts\setup-stick-figure.ps1 -Voice." }
}
foreach ($tool in @("node", "ffmpeg")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool is missing from PATH." }
}
$env:NODE_PATH = Join-Path $kit "node_modules"
Push-Location $project
try {
    New-Item -ItemType Directory -Path "audio" -Force | Out-Null
    if ($Stills) {
        & node (Join-Path $engine "tools\render.js") stills $Stills
        if ($LASTEXITCODE -ne 0) { throw "Stills render failed." }
        Write-Host "Stills saved under $project\stills"
        return
    }
    $voicePath = $null
    if ($Voice -eq "keep") {
        if (Test-Path "audio\vo.wav") { $voicePath = "audio\vo.wav" }
        elseif (Test-Path "audio\vo_kokoro.wav") { Copy-Item "audio\vo_kokoro.wav" "audio\vo.wav"; $voicePath = "audio\vo.wav" }
        else {
            & $python (Join-Path $engine "tools\tts_kokoro.py")
            if ($LASTEXITCODE -ne 0) { throw "Kokoro voice generation failed." }
            Copy-Item "audio\vo_kokoro.wav" "audio\vo.wav" -Force; $voicePath = "audio\vo.wav"
        }
    } elseif ($Voice -eq "kokoro") {
        & $python (Join-Path $engine "tools\tts_kokoro.py")
        if ($LASTEXITCODE -ne 0) { throw "Kokoro voice generation failed." }
        Copy-Item "audio\vo_kokoro.wav" "audio\vo.wav" -Force; $voicePath = "audio\vo.wav"
    } elseif ($Voice -eq "elevenlabs") {
        if (-not $env:ELEVENLABS_API_KEY) { throw "ELEVENLABS_API_KEY is not set." }
        & $python (Join-Path $engine "tools\tts_elevenlabs.py") "audio\vo_el.mp3"
        if ($LASTEXITCODE -ne 0) { throw "ElevenLabs voice generation failed." }
        & ffmpeg -v error -y -i "audio\vo_el.mp3" -ac 1 -ar 44100 "audio\vo.wav"
        if ($LASTEXITCODE -ne 0) { throw "Voice conversion failed." }
        $voicePath = "audio\vo.wav"
    } else {
        if (-not (Test-Path $Voice -PathType Leaf)) { throw "Voice file not found: $Voice" }
        & ffmpeg -v error -y -i $Voice -ac 1 -ar 44100 "audio\vo.wav"
        if ($LASTEXITCODE -ne 0) { throw "Voice conversion failed." }
        $voicePath = "audio\vo.wav"
    }
    & ffmpeg -v error -y -i $voicePath -af "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse" "audio\vo_trim.wav"
    if ($LASTEXITCODE -ne 0) { throw "Voice trimming failed." }
    Move-Item "audio\vo_trim.wav" "audio\vo.wav" -Force
    Write-Host "Aligning words..."
    & $python (Join-Path $engine "tools\align.py") "audio/vo.wav"
    if ($LASTEXITCODE -ne 0) { throw "Word alignment failed." }
    Write-Host "Mixing music and sound effects..."
    & $python "audio.py"
    if ($LASTEXITCODE -ne 0) { throw "Audio mix failed." }
    if (-not $AudioOnly -or -not (Test-Path "silent.mp4")) {
        Write-Host "Rendering video frames..."
        & node (Join-Path $engine "tools\render.js") video "silent.mp4"
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path "silent.mp4")) { throw "Video render failed." }
    }
    $name = Split-Path $project -Leaf; $partial = "$name.part.mp4"
    & ffmpeg -v error -y -i "silent.mp4" -i "audio\mix.wav" -map 0:v -map 1:a -c:v copy -af "alimiter=limit=0.8:attack=2:release=60,loudnorm=I=-14:TP=-1.5:LRA=9" -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart $partial
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $partial)) { throw "Final MP4 mux failed." }
    Move-Item $partial "$name.mp4" -Force
    Write-Host "Finished: $project\$name.mp4"
}
finally { Pop-Location }
