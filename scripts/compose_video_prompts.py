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


def compose_episode_scene_prompts(
    episode: dict[str, Any],
) -> list[str]:
    """Return one prompt per scene, all sharing the same invariant master prefix."""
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
