#!/usr/bin/env python3
"""Render a deterministic, narrated 12-second multi-scene Blender story preview.

This is a preview-only path: it never imports bot.py or calls the YouTube uploader.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys

import edge_tts
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from blender_renderer import build_full_video_3d
OUT = ROOT / "preview"
WORK = OUT / "story-work"
FINAL = OUT / "short-story-preview.mp4"
SCENES = [
    {
        "bg_prompt": "school hallway with blue lockers",
        "pose": "walking", "expression": "focused", "facing": "right", "camera_angle": "over_shoulder",
        "other_character": "friend", "other_pose": "idle", "other_expression": "curious", "other_facing": "left", "camera": "wide",
        "caption": "MAYA FOUND A GLOWING KEY",
        "prop": "glowing_key",
    },
    {
        "bg_prompt": "school hallway with blue lockers",
        "pose": "talking", "expression": "surprised", "facing": "right", "camera_angle": "three_quarter",
        "other_character": "friend", "other_pose": "talking", "other_expression": "excited", "other_facing": "left", "camera": "medium",
        "caption": "LEO KNEW WHAT IT OPENED",
    },
    {
        "bg_prompt": "music room with keyboard and speakers",
        "pose": "shocked", "expression": "shocked", "facing": "right", "camera_angle": "side",
        "other_character": "friend", "other_pose": "walking", "other_expression": "curious", "other_facing": "left", "camera": "closeup",
        "caption": "A TINY ROBOT PLAYED ONE NOTE",
        "fx": "sparks",
    },
    {
        "bg_prompt": "music room with keyboard and speakers",
        "pose": "power_up", "expression": "happy", "facing": "left", "camera_angle": "three_quarter",
        "other_character": "friend", "other_pose": "happy", "other_expression": "happy", "other_facing": "right", "camera": "medium",
        "caption": "THE MUSIC ROOM LIT UP",
        "fx": "energy_aura",
    },
]
NARRATION = [
    "Maya spotted a glowing key by her locker.",
    "Leo knew the locked music room.",
    "A tiny robot played one impossible note.",
    "The room burst into color around them.",
]


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


async def generate_neural_voice(text: str, output: Path) -> None:
    voice = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
    rate = os.getenv("TTS_RATE", "-4%")
    pitch = os.getenv("TTS_PITCH", "+0Hz")
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(output))


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ], text=True)
    return float(raw.strip())


def main() -> None:
    blender = shutil.which("blender") or __import__("os").environ.get("BLENDER_BIN")
    if not blender:
        raise RuntimeError("Blender is required for this 3D story preview.")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"{tool} is required for the story preview.")

    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    audios: list[Path] = []
    for index, line in enumerate(NARRATION):
        raw = WORK / f"narration-{index}.mp3"
        padded = WORK / f"scene-audio-{index}.wav"
        asyncio.run(generate_neural_voice(line, raw))
        speech_duration = probe_duration(raw)
        if speech_duration > 2.95:
            raise RuntimeError(
                f"Narration {index + 1} is too long ({speech_duration:.2f}s); "
                "shorten the line before padding."
            )
        run([
            "ffmpeg", "-y", "-i", str(raw), "-af", "apad", "-t", "3.0",
            "-ar", "24000", "-ac", "1", str(padded),
        ])
        audios.append(padded)

    build_full_video_3d(audios, SCENES, FINAL)
    duration = probe_duration(FINAL)
    if not 10.0 <= duration <= 15.0:
        raise RuntimeError(f"Story duration must be 10–15 seconds; got {duration:.2f}s.")
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
        "-of", "json", str(FINAL),
    ], text=True)).get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = any(s.get("codec_type") == "audio" for s in streams)
    if not video or video.get("width", 0) < 640 or video.get("height", 0) < 360 or not audio:
        raise RuntimeError(f"Final story is missing a valid video/audio stream: {streams}")
    print(
        f"STORY PREVIEW PASSED: {duration:.2f}s, "
        f"{video['width']}x{video['height']}, 4 scenes, narration and audio."
    )


if __name__ == "__main__":
    main()
