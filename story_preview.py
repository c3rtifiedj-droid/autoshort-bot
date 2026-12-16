#!/usr/bin/env python3
"""Render a deterministic, narrated 12-second 3D story preview without publishing."""
from __future__ import annotations
import asyncio
import subprocess
from pathlib import Path
import edge_tts
from blender_renderer import build_full_video_3d

ROOT=Path(__file__).resolve().parent
WORK=ROOT/"story-preview-work"
WORK.mkdir(exist_ok=True)
VOICE="en-US-AndrewNeural"
LINES=[
    ("I practiced alone after every school day.", {"bg_prompt":"school hallway with lockers","pose":"walking","expression":"determined","x_pos":"left","camera":"wide","caption":"ONE SONG. ZERO LISTENERS."}),
    ("Then Maya heard my melody and stopped.", {"bg_prompt":"music room with keyboard and speakers","pose":"talking","expression":"surprised","other_character":"friend","other_pose":"idle","other_expression":"surprised","x_pos":"left","camera":"medium","caption":"THEN MAYA STOPPED"}),
    ("That song is amazing. Can we play?", {"bg_prompt":"music room with keyboard and speakers","pose":"shocked","expression":"shocked","other_character":"friend","other_pose":"talking","other_expression":"happy","x_pos":"left","camera":"closeup","caption":"CAN YOU TEACH ME?"}),
    ("By sunset, our duet filled the hall.", {"bg_prompt":"music room with keyboard and speakers","pose":"happy","expression":"happy","other_character":"friend","other_pose":"talking","other_expression":"happy","x_pos":"center","camera":"medium","caption":"TWO FRIENDS. ONE SONG."}),
]

async def make_voice(text: str, destination: Path) -> None:
    last=None
    for voice in (VOICE,"en-US-JennyNeural"):
        try:
            await edge_tts.Communicate(text,voice=voice).save(str(destination))
            if destination.is_file() and destination.stat().st_size>0:
                return
        except Exception as exc:
            last=exc
    raise RuntimeError(f"Could not synthesize preview narration: {last}")

async def main() -> None:
    audios=[]
    scenes=[]
    for index,(line,metadata) in enumerate(LINES):
        raw=WORK/f"voice_{index:02d}_raw.mp3"
        fixed=WORK/f"voice_{index:02d}.mp3"
        await make_voice(line,raw)
        # Give each beat an exact three-second narration bed so the finished story
        # stays within the requested 10–15 second window.
        subprocess.run(["ffmpeg","-y","-i",str(raw),"-af","apad","-t","3.0","-c:a","libmp3lame","-q:a","4",str(fixed)],check=True,capture_output=True)
        audios.append(fixed)
        scenes.append(metadata)
    output=ROOT/"story-preview.mp4"
    build_full_video_3d(audios,scenes,output)
    print(f"STORY_PREVIEW_READY={output}")
    print("STORY_SCENES=4")
    print("STORY_TARGET_SECONDS=12")

if __name__=="__main__":
    asyncio.run(main())
