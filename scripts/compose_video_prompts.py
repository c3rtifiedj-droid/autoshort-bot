"""Canonical shared prompt composer for all local video backends.

The fixed visual prompt is loaded from prompts/roblox_master_prompt.md. Backend
adapters should pass the returned prompt unchanged and only map API parameters.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MASTER_PROMPT_PATH = ROOT / "prompts" / "roblox_master_prompt.md"


def load_master_prompt() -> str:
    text = MASTER_PROMPT_PATH.read_text(encoding="utf-8").strip()
    marker = "## STORY-SPECIFIC INPUTS"
    if marker not in text or "FIXED MASTER PROMPT" not in text:
        raise ValueError("Canonical master prompt is missing required sections.")
    return text.split(marker, 1)[0].strip()


def compose_scene_prompt(
    *,
    episode_title: str,
    premise: str,
    character_bible: str,
    location: str,
    scene_action: str,
    emotional_beat: str,
    camera: str,
    continuity: str,
) -> str:
    """Compose one scene prompt without changing the invariant visual style."""
    values = {
        "episode_title": episode_title,
        "premise": premise,
        "character_bible": character_bible,
        "location": location,
        "scene_action": scene_action,
        "emotional_beat": emotional_beat,
        "camera": camera,
        "continuity": continuity,
    }
    missing = [key for key, value in values.items() if not str(value).strip()]
    if missing:
        raise ValueError("Missing scene prompt fields: " + ", ".join(missing))

    story_block = f"""\n\n## THIS EPISODE — STORY DATA
Episode title: {episode_title}
Premise: {premise}

## CHARACTER BIBLE — KEEP IDENTICAL THROUGHOUT THE EPISODE
{character_bible}

## LOCATION AND PROPS
{location}

## THIS SCENE'S ACTION
{scene_action}

## EMOTIONAL BEAT
{emotional_beat}

## CAMERA DIRECTION
{camera}

## CONTINUITY
{continuity}

Follow the fixed master prompt above exactly. Animate only the described scene action.
Do not invent new character designs, costumes, props, plot events, or camera behavior.
"""
    return load_master_prompt() + story_block


def compose_episode_scene_prompts(episode: dict[str, Any]) -> list[str]:
    """Compose prompts from the canonical, explicit scene schema."""
    scenes = episode.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Episode must contain a non-empty scenes list.")
    shared = {
        "episode_title": episode.get("title", ""),
        "premise": episode.get("premise", ""),
        "character_bible": episode.get("character_bible", ""),
    }
    prompts = []
    for number, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {number} must be an object.")
        prompts.append(compose_scene_prompt(
            **shared,
            location=scene.get("location", ""),
            scene_action=scene.get("action", ""),
            emotional_beat=scene.get("emotional_beat", ""),
            camera=scene.get("camera", ""),
            continuity=scene.get("continuity", ""),
        ))
    return prompts


def compose_legacy_episode_scene_prompts(episode: dict[str, Any]) -> list[str]:
    """Adapt the bot's existing shot-list schema without dropping its direction."""
    scenes = episode.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Episode must contain a non-empty scenes list.")

    title = str(episode.get("title", "")).strip()
    premise = str(episode.get("premise", "")).strip()
    bible = str(episode.get("character_bible", "")).strip()
    if not title or not premise or not bible:
        raise ValueError("Episode title, premise, and character_bible are required.")

    prompts = []
    previous = "Opening shot; establish the location and character positions."
    for number, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {number} must be an object.")
        narration = str(scene.get("narration", "")).strip()
        bg = str(scene.get("bg_prompt", "")).strip()
        if not narration or not bg:
            raise ValueError(f"Scene {number} requires narration and bg_prompt.")

        pose = str(scene.get("pose", "talking")).replace("_", " ")
        expression = str(scene.get("expression", "talking")).replace("_", " ")
        other = str(scene.get("other_character", "none")).replace("_", " ")
        other_pose = str(scene.get("other_pose", "idle")).replace("_", " ")
        action = f"Main character: {narration} Perform a {pose} action. "
        if other.lower() != "none":
            action += f"{other} character performs {other_pose}. "
        camera_size = str(scene.get("camera", "medium")).replace("_", " ")
        camera_angle = str(scene.get("camera_angle", "three_quarter")).replace("_", " ")
        camera_move = str(scene.get("camera_move", "track")).replace("_", " ")
        camera = (
            f"{camera_size} shot, {camera_angle} angle, "
            f"{camera_move} camera movement."
        )
        continuity = (
            f"Shot {number} of {len(scenes)}. Main character screen position: "
            f"{scene.get('x_pos', 'center')}; facing: {scene.get('facing', 'three_quarter')}; "
            f"other character: {other}. Previous shot context: {previous}"
        )
        prompts.append(compose_scene_prompt(
            episode_title=title,
            premise=premise,
            character_bible=bible,
            location=bg,
            scene_action=action,
            emotional_beat=f"Main character expression: {expression}.",
            camera=camera,
            continuity=continuity,
        ))
        previous = (
            f"Continue from shot {number}: retain the same character designs, "
            f"props, location geography, and screen direction unless the next shot "
            f"explicitly changes them."
        )
    return prompts


def compose_three_beat_microstory_prompts(story: dict[str, Any]) -> list[str]:
    """Build the bounded three-prompt acceptance sample, never the 48-shot episode."""
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 3:
        actual = len(scenes) if isinstance(scenes, list) else "not a list"
        raise ValueError(f"Microstory must contain exactly 3 beats; got {actual}.")
    locations = [str(scene.get("location", "")).strip() for scene in scenes if isinstance(scene, dict)]
    if len(locations) != 3 or any(not location for location in locations):
        raise ValueError("Every microstory beat must specify its location.")
    if len({location.casefold() for location in locations}) != 1:
        raise ValueError("Microstory beats must stay in one consistent location.")

    prompts = compose_episode_scene_prompts(story)
    master = load_master_prompt()
    crop_guidance = (
        "\\n\\nVERTICAL CROP SAFETY: The source video is landscape and will be center-cropped "
        "to 9:16. Keep every important character, face, and story prop tightly grouped "
        "inside the exact center of the frame; do not place story-critical action near "
        "the left or right edges. Compose for the narrow central crop, not the full landscape frame."
    )
    prompts = [prompt + crop_guidance for prompt in prompts]
    if any(not prompt.startswith(master) for prompt in prompts):
        raise ValueError("Every microstory beat must retain the canonical master prompt.")
    return prompts
