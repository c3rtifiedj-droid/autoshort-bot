# OpenCode stick-figure video setup (Windows)

This installs the **stick-figure** skill from the uploaded Kaz Studio Free plugin and adapts its build commands for the Windows self-hosted runner. It does not install the whole plugin or enable publishing.

## What was inspected

The uploaded archive contains:
- skills/stick-figure/SKILL.md and its complete browser-canvas renderer/template.
- kit/setup.sh, Node package metadata, fonts and shared tools.
- Kokoro voice generation and Parakeet word alignment scripts.
- Demo clips and other unrelated styles.

The supplied skill's original make.sh and kit/setup.sh assume a Unix environment and use .venv/bin/python. The Windows wrappers in this branch use the Windows virtual-environment path and preserve the original renderer code.

## Install

1. Put Kaz-Studio-Free.zip in the repository root.
2. Install Node.js and FFmpeg once:
   powershell -ExecutionPolicy Bypass -File .\scripts\install-video-prerequisites.ps1
3. Close and reopen PowerShell.
4. From the repository root, install the skill:
   powershell -ExecutionPolicy Bypass -File .\scripts\install-stick-figure-skill.ps1
5. Install renderer and voice dependencies:
   powershell -ExecutionPolicy Bypass -File .\scripts\setup-stick-figure.ps1 -Voice

The voice setup downloads roughly 1 GB of model files on first use. Python 3.10+ is required. The install scripts do not publish or upload anything.

## Smoke test

After setup, copy the included example and render it:

    New-Item -ItemType Directory -Force .\work | Out-Null
    Copy-Item -Recurse .\.opencode\skills\stick-figure\engine\template .\work\stick-figure-smoke
    powershell -ExecutionPolicy Bypass -File .\scripts\render-stick-figure.ps1 -ProjectPath .\work\stick-figure-smoke

The output is work\stick-figure-smoke\stick-figure-smoke.mp4. This is a renderer smoke test using the supplied sample, not a newly authored channel video.

For a new project, OpenCode should use the stick-figure skill, create a fresh project by copying engine\template, write the story and shots, inspect stills, and render with render-stick-figure.ps1. Keep the user's story approval step. Keep the main channel separate from the Roblox Shorts channel.

## Known boundaries

- This PR only prepares the skill and Windows rendering path; it does not install software on the user's PC.
- Roblox Studio MCP is not needed for this 2D stick-figure engine.
- The runner's OpenCode CLI still must be made available to its Windows account before GitHub can invoke the skill unattended.
- Keep the existing publishing guard and scheduled publisher unchanged. No upload/publish step is added here.
