# OpenCode self-hosted runner setup

The diagnostics in PR #8 confirmed that the Windows runner account could not find the OpenCode CLI. Having the OpenCode desktop app connected to MCP does not by itself put the standalone CLI on the runner's PATH.

## Install the CLI

From the repository root, open PowerShell and run:

\`\`\`powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-opencode-cli.ps1
\`\`\`

The script downloads the official Windows x64 standalone CLI into \`%USERPROFILE%\.opencode\bin\`, adds that directory to the current user's PATH, and verifies \`opencode --version\`. It does not change OpenCode credentials or MCP settings.

Then close and reopen PowerShell and verify:

\`\`\`powershell
opencode --version
\`\`\`

If the GitHub Actions runner is running as a Windows service, restart that runner service so it picks up the updated user PATH. The runner must run under the same Windows account that received the CLI installation.

## Other required tools

The merged \`scripts/install-video-prerequisites.ps1\` installs Node.js LTS and FFmpeg. Run it separately, then reopen PowerShell and verify:

\`\`\`powershell
node --version
npm --version
ffmpeg -version
\`\`\`

The Roblox skill is already visible to the runner. The stick-figure skill still needs to be installed from the supplied Kaz Studio archive using the merged installer.

## Safety

These setup steps do not run either video skill, change the publishing pause, or upload anything. Keep publishing paused until both local render smoke tests pass and publishing is separately authorized.
