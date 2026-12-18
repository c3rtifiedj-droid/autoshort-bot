# Install the local video prerequisites

The Roblox video workflow needs Node.js and FFmpeg. Both are free.

## One-time Windows setup

1. Open PowerShell in the repository folder.
2. Run:

   `powershell -ExecutionPolicy Bypass -File .\scripts\install-video-prerequisites.ps1`

3. Let Windows Package Manager install Node.js LTS and FFmpeg.
4. Close PowerShell completely, open a new window, and verify:

   ```powershell
   node --version
   npm --version
   ffmpeg -version
   ```

If `winget` is not recognized, install or update **App Installer** from the Microsoft Store, then rerun the script.

## Important

- The script installs prerequisites only. It does not generate videos, upload anything, or enable YouTube publishing.
- If the self-hosted GitHub Actions runner runs as a Windows service, restart that service after installation so it receives the updated PATH.
- OpenCode and the video skills are separate setup steps; this script does not install them.
- Do not paste passwords, API keys, or refresh tokens into chat.
