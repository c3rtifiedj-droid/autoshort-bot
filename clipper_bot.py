#!/usr/bin/env python3
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from google import genai
from google.auth.transport.requests import Request
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
try:
    NUM_CLIPS = max(1, min(5, int(os.getenv("NUM_CLIPS", "3"))))
except ValueError:
    NUM_CLIPS = 3
WIDTH, HEIGHT, FPS = 1080, 1920, 30

GOOGLE_BASE = "https://" + "www." + "googleapis" + ".com"
YT_SCOPES = [
    GOOGLE_BASE + "/auth/youtube.upload",
    GOOGLE_BASE + "/auth/youtube.force-ssl",
]

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work_clips"

def log(msg: str) -> None:
    print(f"[clipper] {msg}", flush=True)

def run(cmd: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stderr[-4000:], file=sys.stderr)
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])} ...")

def download_source(source: str) -> Path:
    local = Path(source)
    if local.exists():
        return local.resolve()
    out_mp4 = WORK / "source.mp4"
    log(f"Downloading source video: {source}")
    run([
        "yt-dlp",
        "-f", "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b",
        "--merge-output-format", "mp4",
        "-o", str(out_mp4),
        source,
    ])
    return out_mp4

def find_viral_clips(video_path: Path, num_clips: int) -> list[dict]:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    log("Uploading video to Gemini to find the best viral moments...")
    uploaded = client.files.upload(file=str(video_path))
    while uploaded.state.name == "PROCESSING":
        time.sleep(5)
        uploaded = client.files.get(name=uploaded.name)
    if uploaded.state.name != "ACTIVE":
        raise RuntimeError(f"Gemini file processing failed: {uploaded.state.name}")

    prompt = f"""
Watch and listen to this entire video carefully. Find the {num_clips} most viral, funny, shocking,
or high-retention moments that would perform best as standalone YouTube Shorts.

Return ONLY valid JSON (no markdown) as a list of {num_clips} objects:
[
  {{
    "start_sec": 45.0,
    "end_sec": 88.0,
    "title": "Catchy curiosity-gap Shorts title with #Shorts (max 70 chars)",
    "hook_banner": "SHORT 3-5 WORD TOP HOOK BANNER IN ALL CAPS",
    "description": "2 sentence engaging description ending with a call to subscribe",
    "tags": ["10 relevant tags without #"]
  }}
]

Rules:
- Each clip MUST be between 28 and 55 seconds long (end_sec - start_sec).
- Start right on a strong hook sentence or exciting action; end on a punchy payoff or cliffhanger.
- Do NOT overlap clips.
""".strip()

    try:
        resp = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[uploaded, prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.7,
            ),
        )
    finally:
        client.files.delete(name=uploaded.name)

    raw = re.sub(r"^```(?:json)?|```$", "", (resp.text or "").strip(), flags=re.MULTILINE).strip()
    clips = json.loads(raw)
    if not isinstance(clips, list) or not clips:
        raise ValueError("Gemini returned no valid clip timestamps.")
    return clips[:num_clips]

def probe_duration(video_path: Path) -> float:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video_path),
    ], text=True)
    return float(raw.strip())


def validate_clips(clips: list[dict], source_duration: float) -> list[dict]:
    validated = []
    previous_end = -1.0
    for index, clip in enumerate(clips, start=1):
        if not isinstance(clip, dict):
            raise ValueError(f"Gemini clip {index} is not an object.")
        try:
            start = float(clip["start_sec"])
            end = float(clip["end_sec"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Gemini clip {index} has invalid timestamps.") from exc
        duration = end - start
        if start < 0 or end <= start or end > source_duration + 0.1:
            raise ValueError(f"Gemini clip {index} is outside the source video's duration.")
        if not 28.0 <= duration <= 55.0:
            raise ValueError(f"Gemini clip {index} must be 28–55 seconds; got {duration:.1f}.")
        if start < previous_end:
            raise ValueError(f"Gemini clip {index} overlaps the previous clip.")
        clip["start_sec"] = start
        clip["end_sec"] = end
        previous_end = end
        validated.append(clip)
    if not validated:
        raise ValueError("Gemini did not return any valid clips.")
    return validated


def render_vertical_clip(source_mp4: Path, clip: dict, index: int) -> Path:
    start = float(clip["start_sec"])
    end = float(clip["end_sec"])
    dur = end - start
    if not 28.0 <= dur <= 55.0:
        raise ValueError(f"Clip duration must be 28–55 seconds; got {dur:.1f}.")
    out_clip = WORK / f"short_{index + 1}.mp4"

    # Blurred background fill + sharp centered video + bold top hook text.
    hook = re.sub(r"[^A-Za-z0-9 ?!'-]", "", str(clip.get("hook_banner", "WATCH TILL THE END")).upper())[:32].replace(chr(39), "")
    vf = (
        f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={WIDTH}:{HEIGHT},boxblur=25:5[bg];"
        f"[0:v]scale={WIDTH}:-2:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,"
        f"drawtext=text='{hook}':fontcolor=yellow:fontsize=56:borderw=5:bordercolor=black:"
        f"x=(w-text_w)/2:y=190,format=yuv420p"
    )

    log(f"Cutting & framing clip {index + 1} ({start:.1f}s -> {end:.1f}s)...")
    run([
        "ffmpeg", "-y", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}",
        "-i", str(source_mp4), "-filter_complex", vf,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        str(out_clip),
    ])
    probe = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
        "-of", "json", str(out_clip),
    ], text=True)
    streams = json.loads(probe).get("streams", [])
    video = next((item for item in streams if item.get("codec_type") == "video"), None)
    if not video or video.get("width") != WIDTH or video.get("height") != HEIGHT:
        raise RuntimeError(f"Rendered Short has invalid vertical dimensions: {streams}")
    if not any(item.get("codec_type") == "audio" for item in streams):
        raise RuntimeError("Rendered Short is missing its audio stream.")
    return out_clip


def upload_short(video_file: Path, clip: dict) -> str:
    refresh_token = os.getenv("YT_SHORTS_REFRESH_TOKEN") or os.environ["YT_REFRESH_TOKEN"]
    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://" + "oauth2." + "googleapis" + ".com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=YT_SCOPES,
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    tags = ["Shorts"] + [str(t).lstrip("#").strip() for t in clip.get("tags", []) if str(t).strip()][:12]
    title = str(clip.get("title", "Crazy Moment #Shorts")).strip()[:90]
    if "#shorts" not in title.lower():
        title = f"{title[:80]} #Shorts"

    body = {
        "snippet": {
            "title": title,
            "description": f"{clip.get('description', '')}\n\n#Shorts " + " ".join(f"#{t}" for t in tags[1:6]),
            "tags": tags,
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": os.getenv("YT_PRIVACY", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_file), chunksize=1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()

    vid_id = resp["id"]
    log(f"Uploaded Short ID: {vid_id}")
    return vid_id

def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    source = (sys.argv[1] if len(sys.argv) > 1 else os.getenv("VIDEO_SOURCE", "")).strip()
    if not source:
        raise ValueError("Provide a YouTube URL or local video path via workflow input.")

    mp4 = download_source(source)
    clips = find_viral_clips(mp4, NUM_CLIPS)
    clips = validate_clips(clips, probe_duration(mp4))
    for idx, clip in enumerate(clips):
        short_mp4 = render_vertical_clip(mp4, clip, idx)
        if os.getenv("SKIP_UPLOAD", "1") != "1":
            if os.getenv("POSTING_PAUSED", "true").strip().lower() in {"1", "true", "yes", "on"}:
                raise RuntimeError("Short uploads are paused by POSTING_PAUSED.")
            upload_short(short_mp4, clip)

if __name__ == "__main__":
    main()
