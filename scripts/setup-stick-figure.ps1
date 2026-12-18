[CmdletBinding()]
param([switch]$Voice)
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$kit = Join-Path $repoRoot ".opencode\kit"
$skill = Join-Path $repoRoot ".opencode\skills\stick-figure"
if (-not (Test-Path (Join-Path $kit "package.json")) -or -not (Test-Path (Join-Path $skill "engine\tools\render.js"))) {
    throw "The skill is not installed. Run scripts\install-stick-figure-skill.ps1 first."
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js is missing. Run scripts\install-video-prerequisites.ps1, then open a new PowerShell window." }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw "FFmpeg is missing. Run scripts\install-video-prerequisites.ps1, then open a new PowerShell window." }
$pythonCommand = Get-Command py -ErrorAction SilentlyContinue
if ($pythonCommand) {
    & py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
    if ($LASTEXITCODE -ne 0) { throw "Python 3.10 or newer is required." }
    $python = "py"; $pythonArgs = @("-3")
} else {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw "Python 3.10+ is required." }
    & python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
    if ($LASTEXITCODE -ne 0) { throw "Python 3.10 or newer is required." }
    $python = "python"; $pythonArgs = @()
}
Write-Host "Installing Node packages..."
Push-Location $kit
try {
    & npm install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw "npm install failed." }
    & npx playwright install chromium
    if ($LASTEXITCODE -ne 0) { throw "Playwright Chromium installation failed." }
}
finally { Pop-Location }
if ($Voice) {
    $venv = Join-Path $kit ".venv"; $venvPython = Join-Path $venv "Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        & $python @pythonArgs -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw "Python virtual environment creation failed." }
    }
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed." }
    & $venvPython -m pip install numpy scipy soundfile kokoro-onnx sherpa-onnx
    if ($LASTEXITCODE -ne 0) { throw "Voice package installation failed." }
    $models = Join-Path $kit "models"; New-Item -ItemType Directory -Path $models -Force | Out-Null
    $downloads = @(
        @{ Name = "kokoro-v1.0.onnx"; Url = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx" },
        @{ Name = "voices-v1.0.bin"; Url = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin" }
    )
    foreach ($item in $downloads) {
        $target = Join-Path $models $item.Name
        if (-not (Test-Path $target)) { Write-Host "Downloading $($item.Name)..."; Invoke-WebRequest -Uri $item.Url -OutFile $target }
    }
    $parakeet = Get-ChildItem -Path $models -Directory -Filter "sherpa-onnx-nemo-parakeet*" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $parakeet) {
        $archive = Join-Path $models "parakeet.tar.bz2"
        Write-Host "Downloading word-timing model (about 1 GB total model storage)..."
        Invoke-WebRequest -Uri "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2" -OutFile $archive
        & tar -xjf $archive -C $models
        if ($LASTEXITCODE -ne 0) { throw "Could not extract the word-timing model." }
        Remove-Item $archive -Force
    }
}
Write-Host "Stick-figure dependencies are ready. Voice models installed: $([bool]$Voice)"
Write-Host "No video was rendered or published."
