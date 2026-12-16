# Blender 3D story renderer

This repository now has an **opt-in procedural 3D renderer** built with Blender. It creates blocky, game-inspired characters, simple expressive faces, a lit 3D stage, camera movement, scene captions, and basic power-effect particles. Existing generated scene backgrounds are used as environment backdrops, and existing voiceovers are muxed onto the rendered shots.

## Status

This is the first rendering backend milestone, not a completed conversion or a verified production render. The GitHub pull request checks Python syntax and unit tests, but they do not install Blender or render a full 48-shot episode. A real Blender smoke test and a short sample video review are required before enabling it for automatic uploads.

The existing 2D renderer remains the default. No AI video API is called by this backend. Blender is an open-source local renderer; hosted AI video services may have limited free quotas, changing availability, or paid usage.

## Try a local preview

Install Blender 4.x and FFmpeg, then set `RENDER_ENGINE=blender3d` before running `python bot.py`.

To keep using the original renderer, set `RENDER_ENGINE=2d`.

The current story pipeline still generates its story plan, background images, and voiceovers as before. `blender_renderer.py` invokes Blender once per shot and uses FFmpeg to combine each shot with its voiceover, then joins the clips into `final.mp4`.

## Before production

- Render a single short test scene and inspect character placement, captions, lighting, and camera motion.
- Measure runtime and disk usage for a complete episode; 48 separate Blender renders may be slow on a hosted CI runner.
- Verify the Blender version available on the target runner and install it explicitly.
- Review every output before allowing automatic public uploads.
- Keep `POSTING_PAUSED=true` until the new renderer has passed a real render test.
