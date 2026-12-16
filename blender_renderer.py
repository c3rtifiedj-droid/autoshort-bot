#!/usr/bin/env python3
"""Orchestrate Blender 3D scene renders and mux the existing voiceovers."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path


def _run(command: list[str]) -> None:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(
            f"3D render command failed ({' '.join(command[:5])}): "
            f"{result.stderr[-1600:]}"
        )


def _duration(audio: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        capture_output=True, text=True, check=True,
    )
    return max(2.0, float(result.stdout.strip()) + 0.12)


def build_full_video_3d(backgrounds: list[Path], audios: list[Path],
                        scenes: list[dict], final_path: Path = Path("final.mp4")) -> None:
    blender = os.getenv("BLENDER_BIN") or shutil.which("blender")
    if not blender:
        raise RuntimeError(
            "RENDER_ENGINE=blender3d was selected, but Blender is not installed. "
            "Install Blender or set RENDER_ENGINE=2d to use the existing renderer."
        )
    if not backgrounds or len(backgrounds) != len(audios) or len(audios) != len(scenes):
        raise ValueError("3D renderer requires matching non-empty background, audio, and scene lists.")

    work = Path("work")
    work.mkdir(exist_ok=True)
    script = Path(__file__).with_name("blender_scene.py").resolve()
    clips: list[Path] = []

    for index, (background, audio, metadata) in enumerate(zip(backgrounds, audios, scenes)):
        duration = _duration(Path(audio))
        raw_video = (work / f"blender_scene_{index:03d}.mp4").resolve()
        clip = (work / f"scene_{index:03d}.mp4").resolve()
        scene_json = json.dumps(metadata, ensure_ascii=False, separators=(",", ":"))
        print(f"[3d] Rendering scene {index + 1}/{len(scenes)} with Blender...", flush=True)
        _run([
            blender, "--background", "--factory-startup", "--python", str(script),
            "--", "--background", str(Path(background).resolve()),
            "--output", str(raw_video), "--duration", f"{duration:.3f}",
            "--scene-json", scene_json,
        ])
        _run([
            "ffmpeg", "-y", "-i", str(raw_video), "-i", str(Path(audio).resolve()),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(clip),
        ])
        raw_video.unlink(missing_ok=True)
        clips.append(clip)

    concat_file = (work / "concat_3d.txt").resolve()
    concat_file.write_text(
        "".join(f"file '{clip.as_posix()}'\n" for clip in clips), encoding="utf-8"
    )
    _run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", "-movflags", "+faststart", str(final_path.resolve()),
    ])
    print(f"[3d] Finished 3D story video: {final_path}", flush=True)
