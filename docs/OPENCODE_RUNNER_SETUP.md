# OpenCode self-hosted runner setup

The Windows Actions runner needs its own OpenCode CLI, provider authentication, and MCP configuration. Having the OpenCode desktop app connected to MCP does not automatically make those settings available to the runner process.

## CLI installation

The diagnostics workflow installs the official Windows x64 standalone CLI into the current Windows user's .opencode/bin directory, adds it to that user's PATH, and verifies the CLI version. It does not change credentials or MCP settings.

If the GitHub Actions runner is running as a Windows service, it must run under the same Windows account that owns the OpenCode CLI and configuration. Restart the runner after any PATH or account-configuration changes.

## Provider authentication and MCP

OpenCode stores provider authentication and MCP configuration separately from the desktop application's general availability. The diagnostics now run these read-only commands under the runner account:

    opencode auth list
    opencode mcp list

The workflow deliberately hides their output so it cannot expose local configuration or account details. These commands only enumerate saved provider-auth and MCP configuration; they do not log in, change accounts, call a model, or prove that a model request or Roblox Studio operation works.

Official CLI reference: https://opencode.ai/docs/cli/providers/

If either listing shows no configured entry, the runner account still needs the relevant provider login or MCP server configuration. Do not paste credentials, tokens, cookies, or private configuration into chat or commit them to GitHub. Configure them locally under the Windows account that runs Actions.

## Video prerequisites

The runner diagnostics have confirmed Python 3.15.2, Node.js v26.15.1, and FFmpeg 9.1 are present on the runner. The stick-figure setup still needs its Node packages, Playwright Chromium, Python voice dependencies, and model files before its sample render can run.

The merged scripts/install-video-prerequisites.ps1 installs Node.js LTS and FFmpeg when they are missing. Verify with:

    node --version
    npm --version
    ffmpeg -version

## Safety and next verification

The diagnostics do not run either video skill, change the publishing pause, upload anything, or publish. A successful CLI/MCP listing is only a configuration check. The next real gates are:

1. A local stick-figure sample render.
2. A harmless Roblox Studio MCP smoke test in a disposable place.
3. A two-sentence Roblox scene render and MP4 assembly test.

Keep publishing paused until both local render smoke tests pass and publishing is separately authorized.
