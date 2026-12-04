#!/usr/bin/env python3
"""
bot.py - Fully automated "What If" YouTube Short generator (1080x1920, ~45s).

Pipeline:
  1. Gemini (google-genai)   -> title, description, tags, 5-sentence script, 5 image prompts
  2. AI Horde (anonymous)    -> 5 vertical images
  3. edge-tts                -> voiceover MP3 + word-level SRT (and a styled ASS copy for burn-in)
  4. ffmpeg                  -> zoom-in clips, synced to narration, burned-in captions -> final.mp4
  5. YouTube Data API v3     -> upload

Env vars:
  GEMINI_API_KEY                                  (required)
  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (required unless SKIP_UPLOAD=1)
Optional env vars:
  GEMINI_MODEL (default gemini-3.5-flash-lite), YT_PRIVACY (public|unlisted|private, default public),
  HORDE_CONCURRENCY (default 2), SKIP_UPLOAD=1 (just render final.mp4)

Usage:
  python bot.py                              # Gemini picks the topic
  python bot.py "What if the Moon vanished"  # you pick the topic
"""

import asyncio
import base64
import json
import math
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import edge_tts
import requests
from google import genai
from google.auth.transport.requests import Request
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
VOICE = "en-US-AndrewNeural"

WIDTH, HEIGHT, FPS = 1080, 1920, 30
NUM_SCENES = 5
ZOOM_AMOUNT = 0.18  # total zoom-in over each clip (1.0 -> 1.18)

HORDE_URL = "https://stablehorde.net/api/v2"
HORDE_HEADERS = {
    "apikey": "0000000000",  # anonymous key
    "Client-Agent": "whatif-shorts-bot:1.0:anonymous",
}
HORDE_CONCURRENCY = int(os.getenv("HORDE_CONCURRENCY", "2"))
IMAGE_STYLE = (
    "cinematic, ultra detailed, dramatic lighting, vertical composition, "
    "photorealistic, 8k, sharp focus"
)
NEGATIVE_PROMPT = "text, letters, watermark, logo, signature, blurry, deformed, low quality, extra limbs"

YT_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
FINAL = ROOT / "final.mp4"


def log(msg: str) -> None:
    print(f"[bot] {msg}", flush=True)


def run(cmd: list[str], cwd: Path | None = None) -> None:
    """Run a subprocess, surfacing stderr if it fails."""
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stderr[-4000:], file=sys.stderr)
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])} ...")


# ----------------------------------------------------------------------------
# 1. Gemini: content plan
# ----------------------------------------------------------------------------
def generate_content_plan(topic: str | None) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    topic_line = (
        f'The topic is: "{topic}".'
        if topic
        else "Pick a fresh, surprising, highly clickable 'What If' topic (science, space, history, nature, or tech)."
    )

    prompt = f"""
You write viral YouTube Shorts for a 'What If' channel. {topic_line}

Return ONLY a JSON object (no markdown) with exactly these keys:
{{
  "title": "Catchy 'What If ...?' title, max 90 characters",
  "description": "2-3 sentence YouTube description that ends with a call to subscribe",
  "tags": ["10 to 15 relevant tags without the # symbol"],
  "script_sentences": ["exactly 5 narration sentences"],
  "image_prompts": ["exactly 5 detailed image prompts, one per sentence, in the same order"]
}}

Rules:
- The 5 sentences together should be 105-120 words (about 45 seconds spoken). Sentence 1 must be a
  strong hook; sentence 5 must be a punchy, memorable ending.
- Plain spoken English only: no emojis, no stage directions, no hashtags, no parentheses.
- Each image prompt: 25-45 words, vividly describing one cinematic, vertical (9:16) scene that matches
  its sentence. Describe subject, setting, lighting, mood, camera angle. Never include text, words,
  captions, or logos in the image. No real people or celebrities.
""".strip()

           resp = None
    for attempt in range(5):
        try:
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=1.0,
                ),
            )
            break
        except Exception as e:
            if attempt == 4:
                raise
            log(f"Gemini busy ({e}), retrying in 15s...")
            time.sleep(15)


    raw = (resp.text or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    data = json.loads(raw)

    sentences = [str(s).strip() for s in data.get("script_sentences", [])]
    prompts = [str(p).strip() for p in data.get("image_prompts", [])]
    if len(sentences) != NUM_SCENES or len(prompts) != NUM_SCENES:
        raise ValueError(
            f"Gemini returned {len(sentences)} sentences / {len(prompts)} prompts; expected {NUM_SCENES}."
        )

    data["script_sentences"] = sentences
    data["image_prompts"] = prompts
    data["title"] = str(data["title"]).strip()[:95]
    data["tags"] = [str(t).lstrip("#").strip() for t in data.get("tags", []) if str(t).strip()]
    data["description"] = str(data.get("description", "")).strip()
    return data


# ----------------------------------------------------------------------------
# 2. AI Horde: images
# ----------------------------------------------------------------------------
def _horde_generate_once(prompt: str, out_path: Path) -> None:
    payload = {
        "prompt": f"{prompt}, {IMAGE_STYLE} ### {NEGATIVE_PROMPT}",
        "params": {
            "sampler_name": "k_euler_a",
            "cfg_scale": 7,
            "width": 576,   # multiples of 64, 9:16; upscaled by ffmpeg later
            "height": 1024,
            "steps": 28,
            "karras": True,
            "n": 1,
        },
        "nsfw": False,
        "censor_nsfw": True,
        "r2": True,
    }

    request_id = None
    for attempt in range(1, 7):
        r = requests.post(f"{HORDE_URL}/generate/async", json=payload, headers=HORDE_HEADERS, timeout=60)
        if r.status_code == 202:
            request_id = r.json()["id"]
            break
        log(f"  Horde submit returned {r.status_code}: {r.text[:200]} (retry {attempt}/6)")
        time.sleep(10 * attempt)
    if not request_id:
        raise RuntimeError("Could not submit job to AI Horde.")

    deadline = time.time() + 15 * 60
    while time.time() < deadline:
        time.sleep(6)
        try:
            chk = requests.get(f"{HORDE_URL}/generate/check/{request_id}", headers=HORDE_HEADERS, timeout=30).json()
        except (requests.RequestException, ValueError):
            continue
        if chk.get("faulted"):
            raise RuntimeError("AI Horde job faulted.")
        if chk.get("done"):
            break
    else:
        requests.delete(f"{HORDE_URL}/generate/status/{request_id}", headers=HORDE_HEADERS, timeout=30)
        raise TimeoutError("AI Horde job timed out.")

    status = requests.get(f"{HORDE_URL}/generate/status/{request_id}", headers=HORDE_HEADERS, timeout=60).json()
    gens = status.get("generations") or []
    if not gens:
        raise RuntimeError("AI Horde returned no generations.")
    img = gens[0]["img"]
    if img.startswith("http"):
        data = requests.get(img, timeout=120).content
    else:
        data = base64.b64decode(img)
    out_path.write_bytes(data)


def generate_image(index: int, prompt: str) -> Path:
    out = WORK / f"img_{index}.webp"
    for attempt in range(1, 4):
        try:
            log(f"Image {index + 1}/{NUM_SCENES}: requesting (attempt {attempt})...")
            _horde_generate_once(prompt, out)
            log(f"Image {index + 1}/{NUM_SCENES}: done.")
            return out
        except Exception as e:  # noqa: BLE001
            log(f"Image {index + 1}: failed ({e})")
            time.sleep(10)
    raise RuntimeError(f"Image {index + 1} failed after 3 attempts.")


def generate_images(prompts: list[str]) -> list[Path]:
    with ThreadPoolExecutor(max_workers=HORDE_CONCURRENCY) as pool:
        return list(pool.map(lambda ip: generate_image(*ip), enumerate(prompts)))


# ----------------------------------------------------------------------------
# 3. edge-tts: voiceover + subtitles
# ----------------------------------------------------------------------------
async def _tts(text: str, mp3_path: Path) -> list[tuple[str, float, float]]:
    try:
        comm = edge_tts.Communicate(text, VOICE, boundary="WordBoundary")
    except TypeError:  # older edge-tts: word boundaries are the default
        comm = edge_tts.Communicate(text, VOICE)

    words: list[tuple[str, float, float]] = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7  # 100-ns ticks -> seconds
                end = start + chunk["duration"] / 1e7
                words.append((chunk["text"], start, end))
    return words


def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return float(out)


def _group_words(words: list[tuple[str, float, float]], max_words: int = 3):
    """Group words into short caption chunks (break early at punctuation)."""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.,!?;:]$", w[0]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)

    captions = []
    for i, g in enumerate(groups):
        start = g[0][1]
        # extend to the next caption's start so there's no flicker between lines
        end = groups[i + 1][0][1] if i + 1 < len(groups) else g[-1][2]
        text = " ".join(x[0] for x in g).upper()
        captions.append((start, max(end, start + 0.2), text))
    return captions


def _srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def write_subtitles(captions, srt_path: Path, ass_path: Path) -> None:
    # Standard word-level SRT
    with open(srt_path, "w", encoding="utf-8") as f:
        for i, (s, e, text) in enumerate(captions, 1):
            f.write(f"{i}\n{_srt_time(s)} --> {_srt_time(e)}\n{text}\n\n")

    # Styled ASS used for burn-in: bold, centered, alternating yellow / white
    # (ASS colours are BGR: yellow = 00FFFF, white = FFFFFF)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,96,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,2,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        for i, (s, e, text) in enumerate(captions):
            color = "&H00FFFF&" if i % 2 == 0 else "&HFFFFFF&"
            f.write(f"Dialogue: 0,{_ass_time(s)},{_ass_time(e)},Default,,0,0,0,,{{\\c{color}}}{text}\n")


def generate_voice_and_subs(sentences: list[str]):
    text = " ".join(sentences)
    mp3 = WORK / "voice.mp3"
    words = asyncio.run(_tts(text, mp3))
    duration = probe_duration(mp3)
    captions = _group_words(words)
    write_subtitles(captions, WORK / "captions.srt", WORK / "captions.ass")
    log(f"Voiceover: {duration:.1f}s, {len(words)} word timings.")
    return mp3, words, duration


# ----------------------------------------------------------------------------
# 4. ffmpeg: render
# ----------------------------------------------------------------------------
def scene_durations(sentences: list[str], words, total: float) -> list[float]:
    """Time each image to its sentence using word timings; fall back to an even split."""
    counts = [len(s.split()) for s in sentences]
    if len(words) == sum(counts):
        starts, idx = [], 0
        for c in counts:
            starts.append(words[idx][1])
            idx += c
        starts[0] = 0.0
        bounds = starts + [total]
        return [max(bounds[i + 1] - bounds[i], 1.0) for i in range(len(counts))]
    log("Word count mismatch with TTS timings - splitting scenes evenly.")
    return [total / len(sentences)] * len(sentences)


def render_video(images: list[Path], durations: list[float], audio: Path) -> None:
    clip_names = []
    for i, (img, dur) in enumerate(zip(images, durations)):
        frames = max(int(math.ceil(dur * FPS)), FPS)
        clip = f"clip_{i}.mp4"
        vf = (
            f"scale=2160:3840:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop=2160:3840,setsar=1,"
            f"zoompan=z='1+{ZOOM_AMOUNT}*on/{frames}'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
        )
        log(f"Rendering zoom clip {i + 1}/{len(images)} ({dur:.1f}s)...")
        run(
            [
                "ffmpeg", "-y", "-i", str(img), "-vf", vf,
                "-frames:v", str(frames), "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-an", clip,
            ],
            cwd=WORK,
        )
        clip_names.append(clip)

    (WORK / "list.txt").write_text("".join(f"file '{c}'\n" for c in clip_names))

    log("Combining clips + audio + burning captions...")
    run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", "list.txt",
            "-i", str(audio),
            "-vf", "ass=captions.ass",  # relative path (cwd=WORK) avoids filter escaping issues
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart",
            str(FINAL),
        ],
        cwd=WORK,
    )
    log(f"Exported {FINAL}")


# ----------------------------------------------------------------------------
# 5. YouTube upload
# ----------------------------------------------------------------------------
def upload_to_youtube(plan: dict) -> str:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=YT_SCOPES,
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    # YouTube limits: title 100 chars, tags ~500 chars total
    tags, total = ["Shorts", "WhatIf"], 12
    for t in plan["tags"]:
        if total + len(t) + 1 > 450:
            break
        tags.append(t)
        total += len(t) + 1

    description = f"{plan['description']}\n\n#Shorts #WhatIf " + " ".join(
        "#" + re.sub(r"\W+", "", t) for t in plan["tags"][:3] if re.sub(r"\W+", "", t)
    )

    body = {
        "snippet": {
            "title": plan["title"][:100],
            "description": description[:4900],
            "tags": tags,
            "categoryId": "27",  # Education
        },
        "status": {
            "privacyStatus": os.getenv("YT_PRIVACY", "public"),
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(FINAL), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    log("Uploading to YouTube...")
    response = None
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                log(f"  upload {int(status.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504):
                log("  transient error, retrying in 5s...")
                time.sleep(5)
                continue
            raise
    video_id = response["id"]
    log(f"Uploaded: https://youtube.com/shorts/{video_id}")
    return video_id


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main() -> None:
    if "GEMINI_API_KEY" not in os.environ:
        sys.exit("Set GEMINI_API_KEY first.")
    skip_upload = os.getenv("SKIP_UPLOAD") == "1"
    if not skip_upload:
        missing = [k for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN") if k not in os.environ]
        if missing:
            sys.exit(f"Missing env vars: {', '.join(missing)} (or set SKIP_UPLOAD=1)")

    WORK.mkdir(exist_ok=True)
    topic = " ".join(sys.argv[1:]).strip() or None

    log("Generating script and image prompts with Gemini...")
    plan = generate_content_plan(topic)
    (WORK / "plan.json").write_text(json.dumps(plan, indent=2))
    log(f"Title: {plan['title']}")

    log("Generating voiceover and subtitles...")
    audio, words, duration = generate_voice_and_subs(plan["script_sentences"])
    if duration > 58:
        log("WARNING: narration is over 58s; consider re-running for a tighter script.")

    log("Generating images via AI Horde (this can take a few minutes)...")
    images = generate_images(plan["image_prompts"])

    durations = scene_durations(plan["script_sentences"], words, duration)
    render_video(images, durations, audio)

    if skip_upload:
        log("SKIP_UPLOAD=1 set; not uploading.")
    else:
        upload_to_youtube(plan)


if __name__ == "__main__":
    main()
