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
NUM_SCENES = 20
ZOOM_AMOUNT = 0.14

HORDE_URL = "https://" + "stablehorde.net" + "/api/v2"
HORDE_HEADERS = {
    "apikey": os.getenv("HORDE_API_KEY", "0000000000"),
    "Client-Agent": "whatif-longform-bot:1.0:anonymous",
}
IMAGE_STYLE = (
    "minimalist low-poly 3D toon-shaded animation still, pitch-black spherical stickman head and black stick limbs "
    "with a crisp white sticker outline around the character, simple white dot eyes and white cartoon mouth, "
    "wearing a teal cylindrical hoodie, clean low-poly 3D geometric room or park background with soft shadows, "
    "Unity 3D indie animation aesthetic, 16:9 widescreen"
)
NEGATIVE_PROMPT = (
    "photorealistic, detailed human skin, anime, 2D flat sketch, complex textures, blurry, "
    "watermark, text, letters, words, speech bubble, logo, signature"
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
        else (
            "Pick a gripping, high-CTR 'What If You Were Born With...' or superpower-with-a-catch story topic "
            "(for example: 'What If You Were Born With Infinite Luck?', 'What If You Could Hear Everyone's Thoughts?', "
            "'What If You Never Felt Physical Pain?', 'What If You Could Pause Time For 10 Seconds A Day?', "
            "'What If Every Lie You Told Came True?')."
        )
    )

    prompt = f"""
You write viral, emotionally gripping animated 'What If' life-story scripts for YouTube
(in the exact narrative style of 'What If You Were Born With Infinite Adrenaline?').
{topic_line}{avoid_block}

Return ONLY valid JSON with these exact keys:
{{
  "title": "Catchy 'What If You ...?' title with one capitalized hook word (max 58 chars)",
  "description": "3-paragraph YouTube description summarizing the story, the emotional twist, and asking a question at the end",
  "pinned_comment": "A thoughtful, personal question asking viewers what they would do in the protagonist's shoes",
  "tags": ["12 relevant tags without #"],
  "script_sentences": ["exactly {NUM_SCENES} narrative story segments"],
  "image_prompts": ["exactly {NUM_SCENES} low-poly 3D stick-character scene prompts matching segments 1 to {NUM_SCENES}"],
  "speech_bubbles": ["2 to 4 word character dialogue quote per scene, or '' if silent"]
}}

STORYTELLING & VISUAL RULES:
- "script_sentences" MUST be a JSON array of {NUM_SCENES} SEPARATE strings (each 50-70 words,
  totaling 1,050-1,350 words across all {NUM_SCENES} segments so the video runs 7 to 9.5 minutes).
- Write in vivid, punchy, present-tense 2nd person ("you"). Use short rhythmic sentences, real-feeling
  dialogue, and specific ages/milestones (birth, childhood, teenage years, adulthood).
- Include a recurring symbolic object (like a jar filling with coins or a notebook), two grounded
  supporting characters with names (e.g., Mom and a partner/friend), a real-world science/psychology
  fact in the middle, and an emotional twist at the end.
- Plain spoken English only in script_sentences: no emojis, no stage directions, no chapter headers, no hashtags.
- Each image_prompts item: 25-35 words describing a minimalist low-poly 3D scene featuring our
  black-headed stick character with a crisp white sticker outline and teal hoodie (plus supporting
  characters in purple or black outfits) acting out the scene in a clean low-poly 3D room or park.
  Never include text or speech bubbles inside image_prompts.
- "speech_bubbles": JSON array of {NUM_SCENES} short punchy 2-to-4 word quotes matching each scene
  (e.g., "Front row. I promise.", "Not even close.", or "" if silent).
""".strip()

    fallback_models = [
        GEMINI_MODEL,
        "gemini-3.5-flash",
        "gemini-3.1-flash-lite-preview",
        "gemini-3-flash-preview",
    ]
    last_err = None
    for attempt in range(8):
        model_name = fallback_models[attempt % len(fallback_models)]
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.95,
                ),
            )
            raw = re.sub(r"^```(?:json)?|```$", "", (resp.text or "").strip(), flags=re.MULTILINE).strip()
            data = json.loads(raw)

            sentences = [str(s).strip() for s in data.get("script_sentences", []) if str(s).strip()]
            prompts = [str(p).strip() for p in data.get("image_prompts", []) if str(p).strip()]
            bubbles = [str(b).strip() for b in data.get("speech_bubbles", [""] * NUM_SCENES)]
            if len(sentences) != NUM_SCENES or len(prompts) != NUM_SCENES:
                raise ValueError(f"Expected {NUM_SCENES} segments/prompts, got {len(sentences)}/{len(prompts)}.")

            data["script_sentences"] = sentences
            data["image_prompts"] = prompts
            data["speech_bubbles"] = (bubbles + [""] * NUM_SCENES)[:NUM_SCENES]
            data["title"] = str(data["title"]).strip()[:75]
            data["pinned_comment"] = str(data.get("pinned_comment", "Would you want this power?")).strip()
            data["tags"] = [str(t).lstrip("#").strip() for t in data.get("tags", []) if str(t).strip()]
            data["description"] = str(data.get("description", "")).strip()
            return data
        except Exception as e:
            last_err = e
            log(f"{model_name} attempt {attempt + 1}/8 issue ({e}), retrying in 10s...")
            time.sleep(10)

    raise RuntimeError(f"Failed to generate story plan: {last_err}")



def _pollinations_generate_once(prompt: str, out_path: Path) -> None:
    from io import BytesIO
    from PIL import Image, ImageOps

    full_prompt = f"{prompt}, {IMAGE_STYLE}"
    encoded = requests.utils.quote(full_prompt)
    seed = random.randint(1, 999_999_999)
    base = "https://" + "image.pollinations.ai" + "/prompt/"
    url = f"{base}{encoded}?width=1280&height=768&seed={seed}&nologo=true&enhance=false"
    r = requests.get(url, timeout=90)
    r.raise_for_status()
    if len(r.content) < 5000:
        raise RuntimeError("Pollinations returned an empty or invalid image.")

    img = Image.open(BytesIO(r.content)).convert("RGB")
    w, h = img.size
    # Trim bottom 8% to remove any corner watermark, then fit cleanly to 16:9 (1920x1080)
    img = img.crop((0, 0, w, int(h * 0.92)))
    img = ImageOps.fit(img, (1920, 1080), method=Image.Resampling.LANCZOS)
    img.save(out_path, format="JPEG", quality=92)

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

def render_video(images: list[Path], durations: list[float], audio: Path, words=None) -> None:
    xfade_dur = 0.45
    clip_paths = []
    for i, (img, dur) in enumerate(zip(images, durations)):
        adj_dur = dur + (xfade_dur if i < len(images) - 1 else 0.0)
        frames = max(int(math.ceil(adj_dur * FPS)), FPS)
        clip = WORK / f"clip_{i}.mp4"
        if i % 3 == 0:
            vf = (
                f"scale=2496:1404:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2496:1404,setsar=1,"
                f"zoompan=z='1+0.20*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        elif i % 3 == 1:
            vf = (
                f"scale=2496:1404:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2496:1404,setsar=1,"
                f"zoompan=z='1.18':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        else:
            vf = (
                f"scale=2496:1404:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2496:1404,setsar=1,"
                f"zoompan=z='1.18':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        log(f"Rendering scene {i + 1}/{len(images)} ({dur:.1f}s)...")
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(img),
                "-vf",
                vf,
                "-frames:v",
                str(frames),
                "-r",
                str(FPS),
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-an",
                str(clip),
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
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[bgv]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            str(bg_merged),
        ]
    )

    log("Combining scenes, subtitles, and audio...")
    if BG_MUSIC.exists():
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(bg_merged),
                "-i",
                str(audio),
                "-stream_loop",
                "-1",
                "-i",
                str(BG_MUSIC),
                "-filter_complex",
                "[0:v]ass=captions.ass[v];[2:a]volume=0.14[bg];[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(FINAL),
            ],
            cwd=WORK,
        )
    else:
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(bg_merged),
                "-i",
                str(audio),
                "-vf",
                "ass=captions.ass",
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "20",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(FINAL),
            ],
            cwd=WORK,
        )
    log(f"Exported {FINAL}")

def render_video(images: list[Path], durations: list[float], audio: Path, words=None) -> None:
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
                f"zoompan=z='1+0.12*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        elif i % 3 == 1:
            vf = (
                f"scale=2304:1296:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2304:1296,setsar=1,"
                f"zoompan=z='1.12':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
        else:
            vf = (
                f"scale=2304:1296:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=2304:1296,setsar=1,"
                f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'"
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

    log("Combining scenes, subtitles, and audio...")
    if BG_MUSIC.exists():
        run(
            [
                "ffmpeg", "-y",
                "-i", str(bg_merged),
                "-i", str(audio),
                "-stream_loop", "-1", "-i", str(BG_MUSIC),
                "-filter_complex",
                "[0:v]ass=captions.ass[v];"
                "[2:a]volume=0.14[bg];[1:a][bg]amix=inputs=2:duration=first:dropout_transition=2[a]",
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
                "-i", str(audio),
                "-vf", "ass=captions.ass",
                "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(FINAL),
            ],
            cwd=WORK,
        )
    log(f"Exported {FINAL}")


def generate_thumbnail(plan: dict, fallback_img: Path) -> Path:
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    thumb_path = WORK / "thumbnail.jpg"
    raw_bg = WORK / "thumb_raw.jpg"

    thumb_prompt = (
        f"Extreme close-up 2D vector cartoon reaction scene on the right side of the frame illustrating: "
        f"{plan['image_prompts'][0]}. Wide shocked eyes, dramatic lighting, vivid saturated colors, "
        f"clean uncluttered background on the left third of the image, bold black outlines, no text"
    )
    try:
        _pollinations_generate_once(thumb_prompt, raw_bg)
        bg = Image.open(raw_bg).convert("RGB")
    except Exception:
        bg = Image.open(fallback_img).convert("RGB")

    bg = ImageOps.fit(bg, (1280, 720), method=Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(bg, "RGBA")

    # Left-side vignette for crisp text readability
    for x in range(680):
        alpha = int(225 * (1 - x / 680))
        draw.line([(x, 0), (x, 720)], fill=(12, 14, 22, alpha))

    # Thin outer comic frame
    draw.rectangle([8, 8, 1271, 711], outline=(255, 215, 0, 220), width=8)

    font_big = None
    font_tag = None
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(fp).exists():
            font_big = ImageFont.truetype(fp, 96)
            font_tag = ImageFont.truetype(fp, 44)
            break
    if font_big is None:
        font_big = ImageFont.load_default()
        font_tag = font_big

    # Top "WHAT IF?!" pill badge
    draw.rounded_rectangle([55, 65, 365, 138], radius=16, fill=(225, 35, 45, 255), outline=(0, 0, 0, 255), width=5)
    draw.text((82, 76), "WHAT IF?!", font=font_tag, fill=(255, 255, 255, 255))

    # Extract 2-3 punchy keywords (skip "What If") so thumbnail complements rather than repeats title
    clean_words = [
        w for w in plan["title"].upper().replace("?", "").split()
        if w not in ("WHAT", "IF", "THE", "A", "AN", "TO", "FOR", "IN")
    ][:4]

    lines, cur = [], []
    for w in clean_words:
        cur.append(w)
        if len(" ".join(cur)) > 10:
            if len(cur) > 1:
                cur.pop()
                lines.append(" ".join(cur))
                cur = [w]
            else:
                lines.append(" ".join(cur))
                cur = []
    if cur:
        lines.append(" ".join(cur))
    lines = lines[:3]

    y = 185
    for idx, line in enumerate(lines):
        color = (255, 225, 35, 255) if idx % 2 == 1 else (255, 255, 255, 255)
        draw.text(
            (55, y),
            line,
            font=font_big,
            fill=color,
            stroke_width=9,
            stroke_fill=(0, 0, 0, 255),
        )
        y += 120

    bg.save(thumb_path, format="JPEG", quality=93)
    log(f"Generated thumbnail: {thumb_path}")
    return thumb_path
   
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
        thumb_file = generate_thumbnail(plan, WORK / "img_0.jpg")
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(str(thumb_file), mimetype="image/jpeg"),
        ).execute()
        log("Uploaded custom thumbnail.")
    except Exception as e:
        log(f"Could not upload thumbnail (skipping): {e}")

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
    stamp_speech_bubbles(images, plan["speech_bubbles"])
    audio, words, duration = generate_voice_and_subs(plan["script_sentences"])
    durations = scene_durations(plan["script_sentences"], words, duration)
    render_video(images, durations, audio, words)

    if os.getenv("SKIP_UPLOAD") != "1":
        upload_to_youtube(plan)
        save_history(plan["title"])
        log("Saved topic to history.txt")

        if Path("clipper_bot.py").exists():
            log("Auto-clipping full video into 3 Shorts...")
            run([sys.executable, "clipper_bot.py", str(FINAL)])

if __name__ == "__main__":
    main()
