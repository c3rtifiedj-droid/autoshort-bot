#!/usr/bin/env python3
"""Render a preview-only vertical Roblox-inspired story; never uploads or publishes."""
from __future__ import annotations
import asyncio
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import edge_tts
from blender_renderer import build_full_video_3d

VOICE = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")
OUT = Path("artifacts/roblox-shorts-prototype.mp4")
NARRATION = [
    "The school bell rang twice.",
    "But every locker showed my name.",
    "Maya pointed behind me.",
    "A tiny robot stepped out.",
    "It whispered, you are late.",
]
SCENES = [
    {
        "bg_prompt": "detailed Roblox school hallway with blue lockers and ceiling lights",
        "pose": "shocked", "expression": "shocked", "x_pos": "center",
        "facing": "left", "camera_angle": "three_quarter", "camera": "closeup",
        "camera_move": "push_in", "caption": "THE BELL RANG TWICE",
    },
    {
        "bg_prompt": "detailed Roblox school hallway with blue lockers and ceiling lights",
        "pose": "pointing", "expression": "scared", "x_pos": "left",
        "facing": "right", "camera_angle": "over_shoulder", "camera": "wide",
        "camera_move": "pull_back", "other_character": "friend",
        "other_pose": "shocked", "other_expression": "shocked",
        "other_facing": "left", "caption": "EVERY LOCKER HAD MY NAME",
    },
    {
        "bg_prompt": "detailed Roblox school hallway with blue lockers and ceiling lights",
        "pose": "walking", "expression": "determined", "x_pos": "center",
        "facing": "right", "camera_angle": "side", "camera": "medium",
        "camera_move": "track", "caption": "MAYA POINTED BEHIND ME",
    },
    {
        "bg_prompt": "Roblox school music room with stage, speakers, keyboard and tiny friendly robot",
        "pose": "reaching", "expression": "surprised", "x_pos": "left",
        "facing": "right", "camera_angle": "three_quarter", "camera": "wide",
        "camera_move": "orbit", "other_character": "friend",
        "other_pose": "shocked", "other_expression": "shocked",
        "other_facing": "left", "caption": "A ROBOT STEPPED OUT",
    },
    {
        "bg_prompt": "Roblox school music room with stage, speakers, keyboard and tiny friendly robot",
        "pose": "talking", "expression": "shocked", "x_pos": "center",
        "facing": "left", "camera_angle": "over_shoulder", "camera": "closeup",
        "camera_move": "push_in", "other_character": "robot",
        "other_pose": "talking", "other_expression": "shocked",
        "other_facing": "right", "caption": "YOU ARE LATE",
    },
]

async def make_voice(text: str, path: Path) -> None:
    await edge_tts.Communicate(text, VOICE, rate="-3%").save(str(path))

def probe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())

def main() -> None:
    audio_dir = Path("work/preview_audio")
    audio_dir.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    audios = []
    for index, line in enumerate(NARRATION):
        path = audio_dir / f"line_{index:02d}.mp3"
        asyncio.run(make_voice(line, path))
        audios.append(path)
    build_full_video_3d(audios, SCENES, OUT)
    duration = probe_duration(OUT)
    if not 10.0 <= duration <= 15.0:
        raise RuntimeError(f"Preview must be 10-15 seconds; rendered {duration:.2f}s.")
    print(f"[preview] PASS: {OUT} ({duration:.2f}s, 1080x1920, preview-only)", flush=True)

if __name__ == "__main__":
    main()
