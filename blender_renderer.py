#!/usr/bin/env python3
"""Render fully 3D story shots with Blender and mux existing voiceovers."""
from __future__ import annotations
import json, os, random, shutil, subprocess
from pathlib import Path

def _run(command: list[str]) -> None:
    # Stream Blender/FFmpeg output directly to Actions so long renders show
    # genuine progress instead of appearing frozen until the process exits.
    print(f"[3d] Running: {' '.join(command[:4])} ...", flush=True)
    subprocess.run(command, check=True)

def _duration(audio: Path) -> float:
    result=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(audio)],capture_output=True,text=True,check=True)
    return max(2.0,float(result.stdout.strip())+.12)

def _require_file(path: Path,label: str) -> None:
    if not path.is_file() or path.stat().st_size==0: raise FileNotFoundError(f"{label} is missing or empty: {path}")

def build_full_video_3d(audios: list[Path],scenes: list[dict],final_path: Path=Path("final.mp4")) -> None:
    blender=os.getenv("BLENDER_BIN") or shutil.which("blender"); ffmpeg=shutil.which("ffmpeg"); ffprobe=shutil.which("ffprobe")
    if not blender: raise RuntimeError("3D mode requires Blender; it will not fall back to 2D.")
    if not ffmpeg or not ffprobe: raise RuntimeError("3D mode requires both FFmpeg and FFprobe.")
    if not audios or len(audios)!=len(scenes): raise ValueError("3D renderer requires matching non-empty audio and scene lists.")
    work=Path("work"); work.mkdir(exist_ok=True); script=Path(__file__).with_name("blender_scene.py").resolve(); clips=[]
    for i,(audio_value,metadata) in enumerate(zip(audios,scenes)):
        audio=Path(audio_value).resolve(); _require_file(audio,"Voiceover"); duration=_duration(audio)
        raw=(work/f"blender_scene_{i:03d}.mp4").resolve(); clip=(work/f"scene_{i:03d}.mp4").resolve()
        raw.unlink(missing_ok=True); clip.unlink(missing_ok=True)
        print(f"[3d] Rendering fully 3D scene {i+1}/{len(scenes)}...",flush=True)
        _run([blender,"--background","--factory-startup","--python",str(script),"--","--output",str(raw),"--duration",f"{duration:.3f}","--scene-json",json.dumps(metadata,ensure_ascii=False,separators=(",",":"))])
        _require_file(raw,"Blender render")
        _run([ffmpeg,"-y","-i",str(raw),"-i",str(audio),"-map","0:v:0","-map","1:a:0","-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1","-r","24","-af","apad","-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(clip)])
        _require_file(clip,"Muxed scene"); raw.unlink(missing_ok=True); clips.append(clip)
    concat=(work/"concat_3d.txt").resolve(); concat.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips),encoding="utf-8")
    final=final_path.resolve(); final.parent.mkdir(parents=True,exist_ok=True)
    music_override=os.getenv("BACKGROUND_MUSIC","").strip()
    music_candidates=[Path(music_override)] if music_override else [
        Path(__file__).with_name(name) for name in
        ("bg_music.mp3.mp3","bg_music2.mp3.mp3","bg_music3.mp3.mp3","bg_music4.mp3.mp3")
    ]
    available_music=[candidate.resolve() for candidate in music_candidates if candidate.is_file() and candidate.stat().st_size>10000]
    music=available_music[0] if music_override and available_music else (random.choice(available_music) if available_music else None)
    if music:
        print(f"[3d] Mixing background music: {music.name}",flush=True)
        _run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat),
              "-stream_loop","-1","-i",str(music),
              "-filter_complex","[1:a]volume=0.14[music];[0:a][music]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[audio]",
              "-map","0:v:0","-map","[audio]","-c:v","libx264","-preset","veryfast","-crf","20",
              "-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-shortest","-movflags","+faststart",str(final)])
    else:
        print("[3d] No background music asset found; keeping narration-only audio.",flush=True)
        _run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat),"-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",str(final)])
    _require_file(final,"Final 3D video")
    probe=subprocess.run(["ffprobe","-v","error","-show_entries","stream=codec_type,width,height","-of","json",str(final)],capture_output=True,text=True,check=True)
    streams=json.loads(probe.stdout).get("streams",[])
    types={s.get("codec_type") for s in streams}
    video=next((s for s in streams if s.get("codec_type")=="video"),{})
    if not {"video","audio"}.issubset(types): raise RuntimeError("Final 3D video is missing an audio or video stream.")
    if (video.get("width"),video.get("height"))!=(1080,1920):
        raise RuntimeError(f"Final Shorts video must be 1080x1920; got {video.get('width')}x{video.get('height')}.")
    print(f"[3d] Finished vertical 1080x1920 story video: {final}",flush=True)
