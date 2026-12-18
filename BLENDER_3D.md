# Fully 3D Blender story renderer

The blender3d engine builds characters, sets, props, lighting, effects, and camera in Blender. It does not place 2D generated backgrounds behind 3D characters. Story background descriptions are interpreted to choose and dress a fully modeled 3D set, such as school lockers, diner counters, park trees, or city streets.

## Rendering mode

Set RENDER_ENGINE=blender3d to use Blender. If Blender, FFmpeg, or FFprobe is unavailable, the run stops with an error; it never silently falls back to 2D. The legacy renderer is a separate explicit mode (RENDER_ENGINE=2d).

Blender 4.x and FFmpeg/FFprobe are required. Blender is open-source and runs locally or on a configured runner. This backend does not call a hosted AI video API, so it does not depend on paid AI-video credits.

## Current milestone and limitations

This is a procedural 3D foundation, not a finished cinematic animation system. The Shorts prototype now composes shots natively in 9:16 at 1080x1920, uses portrait-aware camera framing, supports push-in/pull-back/tracking/orbit camera moves, and adds head-turn acting plus talking/pointing/reaching/waving gestures. The characters are still custom block avatars rather than imported Roblox assets; the next quality gate is a real Blender render review for framing, rig behavior, and motion before merging.

A passing Python test does not prove Blender's bpy runtime works. A real vertical single-shot smoke render and a short sample review are required before production. Final output is rejected unless FFprobe confirms 1080x1920 video and both audio/video streams.

## Safe preview

Use a test copy of the story assets and run only the render function. Do not run the YouTube upload pipeline for a preview. Keep POSTING_PAUSED=true until the output has been reviewed.

The 48-shot episode may take substantial time because this milestone launches Blender once per shot. Measure runtime and disk use before enabling scheduled rendering.


## Visual polish milestone

The next iteration adds scene-level facial expressions and eyebrow shapes, repeated alternating
walk/run cycles, eased keyframe interpolation, a gentle camera dolly/zoom, and a camera-parented
caption panel in the lower safe area. Bedroom/home sets are also modeled procedurally.
These are still procedural block-world animations rather than motion-captured performances;
review a fresh cloud render before using the renderer for full episodes.


## End-to-end short-story preview

Run the manual **Blender 3D short story preview** workflow to render a narrated four-scene story (target 10–15 seconds) through the same `build_full_video_3d` pipeline used by production rendering. It uses Edge TTS neural narration and procedural Blender sets, then verifies duration plus video/audio streams and uploads `blender-3d-short-story-preview`.

The preview script is deliberately separate from `bot.py`: it never calls the YouTube uploader, thumbnail uploader, or publishing pipeline. It is safe to run while `POSTING_PAUSED=true`. Review the full MP4 before considering production use.


## Production integration and audio

The production workflow now selects Blender 3D by default. The old 2D renderer is retained only as an explicit legacy mode. The Blender character rig uses shoulder and hip pivots, front/back limb rotation, per-role visual identities, and scene-level facing/camera-angle metadata. Story plans are rejected if they are incomplete or repeat narration instead of being padded with duplicate shots.

Narration uses the configurable Edge TTS voice setting (`TTS_VOICE`, default `en-US-ChristopherNeural`) and a slightly slower default rate (`TTS_RATE=-4%`). The final video mixes a repository soundtrack at a low level beneath narration. Set `BACKGROUND_MUSIC` to choose a specific soundtrack; if no usable soundtrack exists, the renderer keeps narration-only audio.

These improvements are still procedural animation, not motion capture or hosted text-to-video generation. The separate 10–15 second preview must be visually and audibly reviewed before production is considered ready.
