# OpenCode self-hosted runner setup

The earlier diagnostics found that the Windows runner account could not find the OpenCode CLI. Having the OpenCode desktop app connected to MCP does not by itself put the standalone CLI on the runner's PATH. The diagnostics workflow now runs on pushes to this setup branch, so it can report runner readiness without merging the PR.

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

The diagnostics checks both skills in the runner account and repository workspace. A skill visible in the OpenCode desktop session is not automatically available to the separate Actions runner. The stick-figure skill still needs to be installed from the supplied Kaz Studio archive using the merged installer if the runner check reports it missing. Python 3.10+ is also required by the stick-figure voice/render setup and is now included in the diagnostics.

## Safety

These setup steps do not run either video skill, change the publishing pause, or upload anything. The diagnostics only inspect installed tools and skill files. Keep publishing paused until both local render smoke tests pass and publishing is separately authorized.
