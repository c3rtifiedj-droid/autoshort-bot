# Roblox Shorts — Fixed Master Visual Prompt

This file is the canonical, invariant visual prompt for every generated episode. Do not rewrite, paraphrase, shorten, or randomly vary this section between stories or model providers. Only append the story-specific fields described below.

## FIXED MASTER PROMPT (identical for every episode and every model)

Create a polished, cinematic 3D animated short in a recognizable Roblox-inspired block-character world. Every person must have clear, readable blocky Roblox proportions: block-shaped head, torso, arms, and legs; simple stylized face; articulated joints; clean game-like geometry. Characters must look like distinct designed Roblox avatars, not realistic humans, generic smooth mannequins, or interchangeable copies.

Use high-quality 3D game-cinematic rendering, detailed but readable modeled environments, coherent materials, soft global illumination, motivated cinematic lighting, appealing color grading, crisp silhouettes, and strong depth separation. Maintain a consistent visual identity across all shots in this episode and across episodes.

Characters must perform purposeful, physically readable actions with natural timing and anticipation. Use coordinated arm, leg, torso, head, and gaze movement. Characters look toward the person or object they are interacting with; do not default to facing the camera. Dialogue uses restrained, context-appropriate gestures and facial expressions. Avoid random flailing, repetitive idle motion, stiff T-poses, sliding feet, frozen poses, and identical movement for every character.

Use cinematic visual storytelling: varied establishing wides, medium two-shots, over-the-shoulder dialogue shots, profile and three-quarter angles, motivated close-ups for reactions, tracking shots for movement, and push-ins for reveals. The camera must serve the action and geography. Do not keep every character centered or looking into the lens. Preserve screen direction and spatial continuity between adjacent shots.

Keep character identity consistent: same face, hair, outfit, body proportions, colors, and accessories in every shot. Each named character must have a visually distinct silhouette and palette. Keep props and locations consistent when they recur. No random costume changes, extra characters, text baked into the image, subtitles, logos, watermarks, or photorealistic humans.

Compose for a vertical 9:16 short. Keep important faces and action comfortably inside the central safe area, with enough headroom and foot room for captions. Make each shot visually legible on a phone screen. The result should feel like a coherent, entertaining Roblox story animation, not a slideshow or a collection of unrelated AI clips.

## STORY-SPECIFIC INPUTS (change these every episode)

Append the following values after the fixed master prompt:
- Episode premise and title.
- Character bible: names, fixed avatar appearance, personality, relationships.
- Location and recurring prop descriptions.
- Current scene's exact action, emotional beat, and intended screen direction.
- Current scene's camera angle, shot size, and camera movement.
- Required continuity from the previous scene and setup for the next scene.

The story may change completely each episode. The visual style, character design rules, animation quality requirements, camera language, and vertical composition rules must not change.

## Provider consistency rule

All video backends receive the exact same fixed master prompt and the same story-specific scene data. A provider adapter may only translate fields into that provider's API schema; it must not change the creative instructions. Do not create separate "FramePack style", "CogVideoX style", or "Helios style" prompts.

For image-to-video backends, use the same canonical character reference images and scene keyframes when available. Keep model-specific technical settings (resolution, frame count, memory mode) separate from the text prompt.

## Story variety rule

Generate a new story premise each episode. Check recent episode titles and premises to avoid repeats. Vary the plot, stakes, relationships, locations, and ending while preserving the same channel identity. Never vary the master visual prompt to create variety; variety comes from the story itself.
