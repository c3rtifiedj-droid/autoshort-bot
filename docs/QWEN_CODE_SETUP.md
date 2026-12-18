# Qwen Code integration (Windows)

This is an optional Qwen Code path. It does not replace or remove OpenCode. The existing OpenCode skill folders, renderer kit, workflows, publishing guard, and Blender fallback remain intact.

## 1. Install Qwen Code

Node.js 22+ is required for the npm install. The repository Windows setup has been tested against Node.js 26.

Recommended Windows installer (PowerShell):

    irm https://qwen-code-assets.oss-cn-hangzhou.aliyuncs.com/installation/install-qwen-standalone.ps1 | iex

Or use npm:

    npm install -g @qwen-code/qwen-code@latest

Close and reopen PowerShell, then verify:

    qwen --version

Start Qwen Code with the repository as the working directory:

    cd "$env:USERPROFILE\Documents\autoshort-bot"
    qwen

On first launch, Qwen Code asks you to configure a model provider. Do not assume the agent software includes unlimited free model inference. Qwen account OAuth requires a Qwen Plus/Pro subscription; QwenCloud and standard API-key options can incur charges. A local model endpoint can avoid per-token API charges, but requires a compatible local runtime/model and sufficient PC hardware. Do not enter payment details or API keys unless you have checked the plan and received approval from the account owner.

Official references:
- https://qwenlm.github.io/qwen-code-docs/en/users/quickstart/
- https://qwenlm.github.io/qwen-code-docs/en/users/configuration/auth/

## 2. Install both skills for Qwen Code

The installer looks for these archives in the repository root or Downloads folder:
- Kaz-Studio-Free.zip
- roblox-in-this-town-main(2).zip

Then run:

    powershell -ExecutionPolicy Bypass -File .\scripts\install-qwen-skills.ps1

The installer uses the existing Windows OpenCode installers, then copies the skills into .agents\skills, which Qwen Code discovers automatically. The original .opencode skill folders and .opencode\kit remain in place for OpenCode.

The stick-figure skill uses the repository Windows setup and render wrappers. Its free local voice setup additionally needs Python 3.10+, Playwright Chromium, and roughly 1 GB of voice/alignment models:

    powershell -ExecutionPolicy Bypass -File .\scripts\setup-stick-figure.ps1 -Voice

This setup installs dependencies and models; it does not render or publish a video.

## 3. Verify skill discovery

From the repository root, start qwen, then run:

    /skills

Confirm both stick-figure and roblox-in-this-town appear. If they do not, run qwen --debug and inspect skill-loading errors.

## 4. Roblox Studio MCP is a separate setup

The Roblox Studio MCP connection currently belongs to OpenCode. Installing Qwen Code does not automatically transfer that connection.

Qwen Code reads MCP servers from mcpServers in %USERPROFILE%\.qwen\settings.json (or project .qwen\settings.json). The equivalent server entry must be recreated using the exact transport, command, arguments, environment-variable names, and endpoint used by the existing Roblox MCP server.

Do not copy the entire OpenCode config over Qwen settings, and do not put tokens, API keys, cookies, or private values in this repository. Keep the OpenCode configuration untouched. Use environment-variable references for any secrets. Once configured, run:

    qwen
    /mcp

Confirm the Roblox server is connected and exposes the required Studio tools. If the server is a local stdio process, use its actual executable and arguments from the existing configuration; do not guess them.

Official MCP guide:
- https://qwenlm.github.io/qwen-code-docs/en/users/features/mcp/

## 5. Roblox production work is still required

The supplied roblox-in-this-town archive is a skill guide/reference library, not a complete video-production engine. Qwen Code must first inspect the actual Studio MCP tools, then build and test the reusable Studio bridge, scene/place builder, cast/face system, camera/stills, deterministic frame capture, voice/word timing, and FFmpeg assembly.

First test only in a disposable Roblox place. Do not modify the user real place or upload assets without permission. Studio must remain visible during any workflow that depends on desktop capture.

## 6. Acceptance tests before changing automation

Keep OpenCode as the backup until Qwen Code passes all of these:
1. Both skills are discovered and invoked correctly.
2. Stick-figure: generate a fresh short story/project and render a valid MP4 with audio locally.
3. Roblox: create a disposable test scene, capture portrait frames, add synchronized audio, and assemble a valid MP4 locally.
4. Verify output quality, duration, audio sync, resumability, and repeat prevention.
5. Verify the existing GitHub daily schedule, per-channel history/ledgers, retry behavior, and publish guard remain unchanged.

Keep publishing paused throughout testing. Do not enable uploads or publish any videos as part of these tests. The intended production target remains exactly three successful videos per channel per day, six total; failed attempts are retried rather than counted, and no extra buffer videos are created.
