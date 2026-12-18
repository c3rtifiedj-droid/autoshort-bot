# Roblox In This Town — OpenCode integration

## What the supplied archive contains

The roblox-in-this-town archive is a skill guide and reference library, not a ready-to-run renderer. It does not include a finished Studio controller, place builder, character system, render loop, voice pipeline, or video assembler. The skill expects the agent to build and test those tools in this repository.

The original instructions target Claude Code. This repository uses OpenCode, so Claude-specific installation paths and wording must be adapted. Preserve the production guidance and reference documents.

## Current assumptions

- Roblox Studio is installed and its MCP server is already connected to OpenCode (user-confirmed).
- The Windows self-hosted GitHub Actions runner is intended to execute local generation jobs.
- FFmpeg is not installed yet; it must be installed and verified before final MP4 assembly.
- Python 3.10+ is needed by the source skill setup.
- Studio must remain visible and unminimized while frame capture is running.
- The first production-toolkit build is a one-time setup, not each video's generation.
- Do not publish, upload assets to Roblox, or enable live YouTube publishing without explicit approval.

## Install the supplied skill

1. Place roblox-in-this-town-main(2).zip (or the earlier roblox-in-this-town-main(1).zip) in the repository root. The installer detects either filename automatically.
2. From PowerShell in the repository root, run: .\\scripts\\install-roblox-town-skill.ps1
3. The script extracts the skill into .opencode/skills/roblox-in-this-town and adjusts only the known install path. It deliberately preserves Claude-specific API/tool references rather than blindly renaming them; those must be mapped to the actual OpenCode MCP tools during toolkit setup. Reference documents are preserved.
4. Restart/reload OpenCode or start a fresh session, then confirm it discovers the skill.

## Build order after installation

1. Inspect the skill setup workflow and this repository's existing TOOLS.md, if present.
2. Inventory OpenCode MCP tools and confirm which Roblox Studio operations are exposed. Do not assume Claude tool names map one-to-one.
3. Build a small Studio MCP smoke test that creates, reads, and removes a harmless test object in a disposable place. Do not modify the user's real place without approval.
4. Build reusable modules: Studio bridge, Luau modules, scene/plan format, place builder, cast/face system, camera/stills, deterministic frame renderer, voice/word timing, FFmpeg assembly, and quality report.
5. Verify a two-sentence test story end-to-end in a disposable place. Validate frame capture, audio sync, portrait dimensions, and resumability.
6. Save a concise TOOLS.md with commands, dependencies, paths, measured render speed, reusable sets, and cast.
7. Only after the toolkit passes, connect it to the second-channel workflow with its own title history, publish ledger, and daily cap.

## Important boundaries

- Keep the main-channel stick-figure workflow separate.
- The Roblox workflow belongs to the second channel and remains 30 minutes behind the main channel.
- Intended second-channel schedule: 9:30 AM, 12:30 PM, and 9:30 PM America/New_York.
- Keep publishing disabled during development. A successful local render is not permission to upload.
- Never commit credentials, refresh tokens, cookies, or private MCP configuration.
- Keep the existing bot and Blender prototype as fallbacks; do not delete or replace them.
