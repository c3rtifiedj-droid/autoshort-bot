#!/usr/bin/env python3
import asyncio
import base64
import json
import math
import os
import random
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

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
VOICE = "en-US-AndrewNeural"

WIDTH, HEIGHT, FPS = 1920, 1080, 30
NUM_SCENES = 28
ZOOM_AMOUNT = 0.14

HORDE_URL = "https://" + "stablehorde.net" + "/api/v2"
HORDE_HEADERS = {
    "apikey": os.getenv("HORDE_API_KEY", "0000000000"),
    "Client-Agent": "whatif-longform-bot:1.0:anonymous",
}
IMAGE_STYLE = (
    "2D flat cartoon stickman animation style, clean thick black ink outlines, "
    "minimalist hand-drawn white stick figure character with expressive face, "
    "simple colorful flat-shaded background, YouTube explainer animation frame, "
    "16:9 widescreen, crisp vector art"
)
NEGATIVE_PROMPT = (
    "photorealistic, 3d render, realistic human, anime, blurry, watermark, text, "
    "letters, words, speech bubble, logo, signature, messy sketch"
)

GOOGLE_BASE = "https://" + "www." + "googleapis" + ".com"
YT_SCOPES = [
    GOOGLE_BASE + "/auth/youtube.upload",
    GOOGLE_BASE + "/auth/youtube.force-ssl",
]

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
FINAL = ROOT / "final.mp4"
HISTORY_FILE = ROOT / "history.txt"
BG_TRACKS = list(ROOT.glob("bg_*.mp3"))
BG_MUSIC = random.choice(BG_TRACKS) if BG_TRACKS else ROOT / "bg_music.mp3"

def log(msg: str) -> None:
    print(f"[bot] {msg}", flush=True)

def run(cmd: list[str], cwd: Path | None = None) -> None:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stderr[-4000:], file=sys.stderr)
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])} ...")

def load_history() -> list[str]:
    if HISTORY_FILE.exists():
        return [
            line.strip()
            for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    return []

def save_history(title: str) -> None:
    past = load_history()
    past.append(title)
    HISTORY_FILE.write_text("\n".join(past[-200:]) + "\n", encoding="utf-8")

def generate_content_plan(topic: str | None) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    past_topics = load_history()
    avoid_block = ""
    if past_topics and not topic:
        recent = ", ".join(past_topics[-40:])
        avoid_block = (
            f"\nIMPORTANT: Do NOT repeat or closely resemble any of these past video titles: {recent}"
        )

    topic_line = (
        f'The topic is: "{topic}".'
        if topic
        else "Pick a fresh, surprising, highly clickable 'What If' topic (science, space, history, nature, or tech)."
    )

    prompt = f"""
You write deep-dive, documentary-style full-length YouTube videos for a 'What If' channel. {topic_line}{avoid_block}

Return ONLY a JSON object (no markdown) with exactly these keys:
{{
  "title": "Catchy 'What If ...?' title, max 90 characters",
  "description": "3-4 sentence YouTube description summarizing the episode and ending with a call to subscribe",
  "pinned_comment": "A short, engaging question for the comments section to spark debate",
  "tags": ["10 to 15 relevant tags without the # symbol"],
  "script_sentences": ["exactly {NUM_SCENES} detailed multi-sentence narration segments"],
  "image_prompts": ["exactly {NUM_SCENES} detailed widescreen image prompts, one per segment, in the same order"]
}}

Rules:
- Total word count across all {NUM_SCENES} narration segments MUST be between 950 and 1,450 words
  (about 6.5 to 9.5 minutes spoken at normal narration speed).
- Structure the story like a mini-documentary:
  * Segments 1-3: Dramatic hook and premise setup.
  * Segments 4-10: Immediate physical, scientific, or historical chain reaction (first hours & days).
  * Segments 11-20: Medium-term global impact on nature, cities, technology, and humanity (months & years).
  * Segments 21-{NUM_SCENES}: Long-term aftermath, surprising twists, and a memorable final takeaway.
- Plain spoken English only: no emojis, no stage directions, no chapter headers, no hashtags, no parentheses.
- Each image prompt: 25-40 words describing a funny, expressive 2D cartoon stickman explainer scene
  that visually acts out the narration segment. Feature a simple white stickman character reacting to or
  demonstrating the scenario against a clean, colorful 2D cartoon background. Never include text, speech
  bubbles, captions, or numbers in the image.
""".strip()


    resp = None
    fallback_models = [
        GEMINI_MODEL,
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite-preview",
        "gemini-3-flash-preview",
    ]
    for attempt in range(8):
        model_name = fallback_models[attempt % len(fallback_models)]
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=1.0,
                ),
            )
            break
        except Exception as e:
            if attempt == 7:
                raise
            log(f"{model_name} busy ({e}), trying next model in 10s...")
            time.sleep(10)

    raw = (resp.text or "").strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    data = json.loads(raw)

    sentences = [str(s).strip() for s in data.get("script_sentences", [])]
    prompts = [str(p).strip() for p in data.get("image_prompts", [])]
    if len(sentences) != NUM_SCENES or len(prompts) != NUM_SCENES:
        raise ValueError(
            f"Gemini returned {len(sentences)} segments / {len(prompts)} prompts; expected {NUM_SCENES}."
        )

    data["script_sentences"] = sentences
    data["image_prompts"] = prompts
    data["title"] = str(data["title"]).strip()[:95]
    data["pinned_comment"] = str(
        data.get("pinned_comment", "What would you do in this scenario?")
    ).strip()
    data["tags"] = [str(t).lstrip("#").strip() for t in data.get("tags", []) if str(t).strip()]
    data["description"] = str(data.get("description", "")).strip()
    return data

def _pollinations_generate_once(prompt: str, out_path: Path) -> None:
    full_prompt = f"{prompt}, {IMAGE_STYLE}"
    encoded = requests.utils.quote(full_prompt)
    seed = random.randint(1, 999_999_999)
    base = "https://" + "image.pollinations.ai" + "/prompt/"
    url = f"{base}{encoded}?width=1920&height=1080&seed={seed}&nologo=true&model=flux"
    r = requests.get(url, timeout=90)
    r.raise_for_status()
    if len(r.content) < 5000:
        raise RuntimeError("Pollinations returned an empty or invalid image.")
    out_path.write_bytes(r.content)

def _horde_generate_once(prompt: str, out_path: Path) -> None:
    payload = {
        "prompt": f"{prompt}, {IMAGE_STYLE} ### {NEGATIVE_PROMPT}",
        "params": {
            "sampler_name": "k_euler_a",
            "cfg_scale": 7,
            "width": 640,
            "height": 384,
            "steps": 20,
            "karras": True,
            "n": 1,
        },
        "nsfw": False,
        "censor_nsfw": True,
        "r2": True,
    }

    request_id = None
    for attempt in range(1, 7):
        r = requests.post(
            f"{HORDE_URL}/generate/async",
            json=payload,
            headers=HORDE_HEADERS,
            timeout=60,
        )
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
            chk = requests.get(
                f"{HORDE_URL}/generate/check/{request_id}",
                headers=HORDE_HEADERS,
                timeout=30,
            ).json()
        except (requests.RequestException, ValueError):
            continue
        if chk.get("faulted"):
            raise RuntimeError("AI Horde job faulted.")
        if chk.get("done"):
            break
    else:
        requests.delete(
            f"{HORDE_URL}/generate/status/{request_id}",
            headers=HORDE_HEADERS,
            timeout=30,
        )
        raise TimeoutError("AI Horde job timed out.")

    status = requests.get(
        f"{HORDE_URL}/generate/status/{request_id}",
        headers=HORDE_HEADERS,
        timeout=60,
    ).json()
    gens = status.get("generations") or []
    if not gens:
        raise RuntimeError("AI Horde returned no generations.")
    img = gens[0]["img"]
    data = requests.get(img, timeout=120).content if img.startswith("http") else base64.b64decode(img)
    out_path.write_bytes(data)

def generate_image(index: int, prompt: str) -> Path:
    out = WORK / f"img_{index}.jpg"
    for attempt in range(1, 3):
        try:
            log(f"Image {index + 1}/{NUM_SCENES}: requesting Pollinations (attempt {attempt})...")
            _pollinations_generate_once(prompt, out)
            log(f"Image {index + 1}/{NUM_SCENES}: done.")
            return out
        except Exception as e:
            log(f"Image {index + 1} Pollinations failed ({e}), retrying...")
            time.sleep(4)

    log(f"Image {index + 1}/{NUM_SCENES}: falling back to AI Horde...")
    _horde_generate_once(prompt, out)
    log(f"Image {index + 1}/{NUM_SCENES}: done via AI Horde.")
    return out

def generate_images(prompts: list[str]) -> list[Path]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda ip: generate_image(*ip), enumerate(prompts)))
async def _tts(text: str, mp3_path: Path) -> list[tuple[str, float, float]]:
    try:
        comm = edge_tts.Communicate(text, VOICE, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, VOICE)

    words: list[tuple[str, float, float]] = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                end = start + chunk["duration"] / 1e7
                words.append((chunk["text"], start, end))
    return words

def probe_duration(path: Path) -> float:
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return float(out)

def _group_words(words: list[tuple[str, float, float]], max_words: int = 5):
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
        end = groups[i + 1][0][1] if i + 1 < len(groups) else g[-1][2]
        text = " ".join(x[0] for x in g).upper()
        captions.append((start, max(end, start + 0.2), text))
    return captions

def _ass_time(t: float) -> str:
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"

def write_subtitles(captions, ass_path: Path) -> None:
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {WIDTH}
PlayResY: {HEIGHT}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,80,80,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(header)
        for i, (s, e, text) in enumerate(captions):
            color = "&H00FFFF&" if i % 2 == 0 else "&HFFFFFF&"
            pop = r"{\fscx85\fscy85\t(0,70,\fscx105\fscy105)\t(70,140,\fscx100\fscy100)"
            f.write(
                f"Dialogue: 0,{_ass_time(s)},{_ass_time(e)},Default,,0,0,0,,{pop}\\c{color}}}{text}\n"
            )

def generate_voice_and_subs(sentences: list[str]):
    text = " ".join(sentences)
    mp3 = WORK / "voice.mp3"
    words = asyncio.run(_tts(text, mp3))
    duration = probe_duration(mp3)
    captions = _group_words(words)
    write_subtitles(captions, WORK / "captions.ass")
    log(f"Voiceover: {duration:.1f}s ({duration / 60:.1f} mins), {len(words)} word timings.")
    return mp3, words, duration

def scene_durations(sentences: list[str], words, total: float) -> list[float]:
    counts = [len(s.split()) for s in sentences]
    if len(words) == sum(counts):
        starts, idx = [], 0
        for c in counts:
            starts.append(words[idx][1])
            idx += c
        starts[0] = 0.0
        bounds = starts + [total]
        return [max(bounds[i + 1] - bounds[i], 1.0) for i in range(len(counts))]
    return [total / len(sentences)] * len(sentences)

def _draw_stickman_overlay(frame_idx: int, fps: int, is_speaking: bool):
    from PIL import Image, ImageDraw

    w, h = 420, 480
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    t = frame_idx / fps
    bob = int(math.sin(t * 7.0) * 6) if is_speaking else int(math.sin(t * 2.0) * 2)
    cx = w // 2
    head_y = 125 + bob
    head_r = 58

    draw.ellipse([cx - 140, 40, cx + 140, 460], fill=(15, 18, 25, 135))

    ink = (255, 255, 255, 255)
    outline = (0, 0, 0, 255)
    lw = 10

    def thick_line(p1, p2):
        draw.line([p1, p2], fill=outline, width=lw + 6)
        draw.line([p1, p2], fill=ink, width=lw)

    neck = (cx, head_y + head_r)
    hip = (cx, head_y + head_r + 135)
    thick_line(neck, hip)

    wave_l = math.sin(t * 8.0) * 32 if is_speaking else math.sin(t * 2.0) * 6
    wave_r = math.cos(t * 6.5) * 38 if is_speaking else -math.sin(t * 2.0) * 6
    shoulder = (cx, neck[1] + 28)
    elbow_l = (cx - 55, shoulder[1] + 35 - int(wave_l * 0.4))
    hand_l = (cx - 95, shoulder[1] - 10 - int(wave_l))
    elbow_r = (cx + 55, shoulder[1] + 35 - int(wave_r * 0.4))
    hand_r = (cx + 95, shoulder[1] - 15 - int(wave_r))
    thick_line(shoulder, elbow_l)
    thick_line(elbow_l, hand_l)
    thick_line(shoulder, elbow_r)
    thick_line(elbow_r, hand_r)

    thick_line(hip, (cx - 42, hip[1] + 105))
    thick_line(hip, (cx + 42, hip[1] + 105))

    draw.ellipse(
        [cx - head_r - 4, head_y - head_r - 4, cx + head_r + 4, head_y + head_r + 4],
        fill=ink,
        outline=outline,
        width=6,
    )

    blink = (t % 3.2) < 0.14
    eye_y = head_y - 12
    if blink:
        draw.line([(cx - 28, eye_y), (cx - 10, eye_y)], fill=outline, width=5)
        draw.line([(cx + 10, eye_y), (cx + 28, eye_y)], fill=outline, width=5)
    else:
        draw.ellipse([cx - 26, eye_y - 8, cx - 12, eye_y + 8], fill=outline)
        draw.ellipse([cx + 12, eye_y - 8, cx + 26, eye_y + 8], fill=outline)

    mouth_y = head_y + 22
    if is_speaking:
        open_h = int(6 + abs(math.sin(t * 18.0)) * 14)
        draw.ellipse([cx - 18, mouth_y - open_h, cx + 18, mouth_y + open_h], fill=outline)
    else:
        draw.arc([cx - 20, mouth_y - 8, cx + 20, mouth_y + 12], start=15, end=165, fill=outline, width=5)

    return img
    
def render_video(images: list[Path], durations: list[float], audio: Path, words=None) -> None:
    total_dur = sum(durations)
    speak_spans = [(w[1], w[2]) for w in (words or [])]

    def _is_speaking(sec: float) -> bool:
        for s, e in speak_spans:
            if s - 0.04 <= sec <= e + 0.04:
                return True
        return not speak_spans

    host_dir = WORK / "host_frames"
    host_dir.mkdir(exist_ok=True)
    host_fps = 15
    host_total = int(math.ceil(total_dur * host_fps))
    log(f"Animating {host_total} stickman character frames...")
    for f_idx in range(host_total):
        sec = f_idx / host_fps
        frame_img = _draw_stickman_overlay(f_idx, host_fps, _is_speaking(sec))
        frame_img.save(host_dir / f"h_{f_idx:05d}.png")

    xfade_dur = 0.45
    clip_paths = []
    for i, (img, dur) in enumerate(zip(images, durations)):
        adj_dur = dur + (xfade_dur if i < len(images) - 1 else 0.0)
        frames = max(int(math.ceil(adj_dur * FPS)), FPS)
        clip = WORK / f"clip_{i}.mp4"
        if i % 3 == 0:
            vf = (
                f"scale=2304:1296:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2304:1296,setsar=1,"
                f"zoompan=z='1+0.10*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        elif i % 3 == 1:
            vf = (
                f"scale=2304:1296:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2304:1296,setsar=1,"
                f"zoompan=z='1.10':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        else:
            vf = (
                f"scale=2304:1296:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2304:1296,setsar=1,"
                f"zoompan=z='1.10':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        log(f"Rendering scene {i + 1}/{len(images)} ({dur:.1f}s)...")
        run(
            [
                "ffmpeg", "-y", "-i", str(img), "-vf", vf,
                "-frames:v", str(frames), "-r", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an", str(clip),
            ]
        )
        clip_paths.append((clip, adj_dur))

    transitions = ["wipeleft", "slideright", "fade", "smoothup", "slideleft"]
    inputs = []
    for c, _ in clip_paths:
        inputs.extend(["-i", str(c)])

    filter_parts = []
    cur_label = "[0:v]"
    offset = 0.0
    for idx in range(1, len(clip_paths)):
        offset += clip_paths[idx - 1][1] - xfade_dur
        tr = transitions[(idx - 1) % len(transitions)]
        out_label = f"[v{idx}]" if idx < len(clip_paths) - 1 else "[bgv]"
        filter_parts.append(
            f"{cur_label}[{idx}:v]xfade=transition={tr}:duration={xfade_dur}:offset={offset:.3f}{out_label}"
        )
        cur_label = out_label

    bg_merged = WORK / "bg_merged.mp4"
    log("Applying animated scene transitions...")
    run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(filter_parts),
            "-map", "[bgv]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            str(bg_merged),
        ]
    )

    log("Compositing animated stickman host, subtitles, and audio...")
    if BG_MUSIC.exists():
        run(
            [
                "ffmpeg", "-y",
                "-i", str(bg_merged),
                "-framerate", str(host_fps), "-i", str(host_dir / "h_%05d.png"),
                "-i", str(audio),
                "-stream_loop", "-1", "-i", str(BG_MUSIC),
                "-filter_complex",
                "[0:v][1:v]overlay=x=40:y=H-h-30:shortest=1[ov];"
                "[ov]ass=captions.ass[v];"
                "[3:a]volume=0.14[bg];[2:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(FINAL),
            ],
            cwd=WORK,
        )
    else:
        run(
            [
                "ffmpeg", "-y",
                "-i", str(bg_merged),
                "-framerate", str(host_fps), "-i", str(host_dir / "h_%05d.png"),
                "-i", str(audio),
                "-filter_complex",
                "[0:v][1:v]overlay=x=40:y=H-h-30:shortest=1[ov];"
                "[ov]ass=captions.ass[v]",
                "-map", "[v]", "-map", "2:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(FINAL),
            ],
            cwd=WORK,
        )
    log(f"Exported {FINAL}")

    
def upload_to_youtube(plan: dict) -> str:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://" + "oauth2." + "googleapis" + ".com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=YT_SCOPES,
    )
    creds.refresh(Request())
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    tags, total = ["WhatIf", "Science", "Documentary"], 28
    for t in plan["tags"]:
        if total + len(t) + 1 > 450:
            break
        tags.append(t)
        total += len(t) + 1

    description = f"{plan['description']}\n\n#WhatIf " + " ".join(f"#{t}" for t in tags[:6])
    privacy = os.getenv("YT_PRIVACY", "public")

    body = {
        "snippet": {
            "title": plan["title"],
            "description": description[:4900],
            "tags": tags,
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(FINAL), chunksize=1024 * 1024, resumable=True, mimetype="video/mp4")
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()

    video_id = resp["id"]
    log(f"Uploaded video ID: {video_id}")

    try:
        youtube.commentThreads().insert(
            part="snippet",
            body={
                "snippet": {
                    "videoId": video_id,
                    "topLevelComment": {
                        "snippet": {"textOriginal": plan["pinned_comment"]}
                    },
                }
            },
        ).execute()
        log(f"Posted engagement comment: {plan['pinned_comment']}")
    except HttpError as e:
        log(f"Could not post comment (skipping): {e}")

    return video_id

def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    topic = sys.argv[1] if len(sys.argv) > 1 else None

    log("Generating script and image prompts with Gemini...")
    plan = generate_content_plan(topic)
    log(f"Title: {plan['title']}")

    images = generate_images(plan["image_prompts"])
    audio, words, duration = generate_voice_and_subs(plan["script_sentences"])
    durations = scene_durations(plan["script_sentences"], words, duration)
    render_video(images, durations, audio, words)


    if os.getenv("SKIP_UPLOAD") != "1":
        upload_to_youtube(plan)
        save_history(plan["title"])
        log("Saved topic to history.txt")

if __name__ == "__main__":
    main()

