#!/usr/bin/env python3
import asyncio
import base64
import json
import math
import os
import random
import re
import struct
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlunsplit

import edge_tts
import requests
from google import genai
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
VOICE = "en-US-AndrewNeural"

WIDTH, HEIGHT, FPS = 1280, 720, 24
NUM_SCENES = 48

CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
CF_API_TOKEN = os.getenv("CF_API_TOKEN", "").strip()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()

WORK = Path("work")
WORK.mkdir(exist_ok=True)
HISTORY_FILE = Path("history.txt")
FINAL = Path("final.mp4")
THUMB_PATH = WORK / "thumbnail.jpg"

IMAGE_STYLE = (
    "flat 2D vector cartoon background art, minimalist geometric shapes, clean solid colors with subtle cel shading, "
    "modern indie YouTube storytime animation style, dramatic moody lighting, empty floor and stage space in the foreground, "
    "no people, no characters, no text, no watermark, 16:9 widescreen"
)

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def log(msg: str) -> None:
    print(f"[bot] {msg}", flush=True)


def run(cmd: list[str]) -> None:
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])} ...\n{res.stderr[-500:]}")


# ---------------------------------------------------------------------------
# 1. Story & Shot List Generation (Gemini)
# ---------------------------------------------------------------------------
def load_history() -> list[str]:
    if not HISTORY_FILE.exists():
        return []
    return [line.strip() for line in HISTORY_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_history(title: str) -> None:
    existing = load_history()
    existing.append(title)
    HISTORY_FILE.write_text("\n".join(existing[-200:]) + "\n", encoding="utf-8")


def generate_plan(past_topics: list[str]) -> dict:
    avoid = "\n".join(f"- {t}" for t in past_topics[-40:]) or "- None yet"
    prompt = f"""
You are the writer and animation director for a viral 2D stickman 'What If' YouTube channel (like OTHERWISE).
Create an original, gripping 2nd-person ('you') story where an ordinary teenager suddenly wakes up with an impossible power or ability in real life.

Do NOT repeat any of these past topics:
{avoid}

Story structure rules:
1. Hook immediately in Scene 1 with a vivid, relatable struggle (working at your family's struggling diner/shop, getting humiliated at school, hiding a secret debt).
2. Trigger the power through a sudden high-stakes near-miss or crisis.
3. Show 3 escalating trials: testing the power in secret, a public rematch against a bully/rival, and a high-stakes final showdown.
4. Mix tight narration with short, punchy spoken dialogue.
5. Break the story into EXACTLY {NUM_SCENES} fast-paced shots (each narration line should be 12-18 words so every shot lasts ~3-4 seconds).

Return ONLY valid JSON with this exact schema:
{{
  "title": "What If You ... in Real Life?",
  "thumbnail_text": "3 TO 4 WORD ALL-CAPS HOOK (e.g. WOKE UP WITH HAKI.)",
  "description": "2-3 sentence engaging YouTube description + hashtags",
  "pinned_comment": "A fun question asking viewers how they would use this power",
  "scenes": [
    {{
      "narration": "12-18 word spoken line for this 3-4 second shot.",
      "bg_prompt": "Flat 2D vector background description ONLY (location, lighting, props). NO people or characters.",
      "pose": "walking | running | talking | shocked | punching | sitting",
      "x_pos": "left | center | right",
      "camera": "wide | closeup"
    }}
  ]
}}
"""
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    data = json.loads(resp.text)
    scenes = data.get("scenes", [])[:NUM_SCENES]
    if not scenes:
        raise RuntimeError("Gemini returned an empty scenes list.")
    while len(scenes) < NUM_SCENES:
        scenes.append(scenes[-1].copy())
    data["scenes"] = scenes
    return data


# ---------------------------------------------------------------------------
# 2. Free Multi-Provider Background Generator (Cloudflare -> HF -> Pollinations)
# ---------------------------------------------------------------------------
def _save_16x9(raw_bytes: bytes, out_path: Path) -> None:
    tmp = out_path.with_suffix(".raw")
    tmp.write_bytes(raw_bytes)
    try:
        with Image.open(tmp) as im:
            im = im.convert("RGB").resize((1360, 765), Image.Resampling.LANCZOS)
            im.save(out_path, format="JPEG", quality=92)
    finally:
        tmp.unlink(missing_ok=True)


def _cloudflare_generate_once(prompt: str, out_path: Path) -> None:
        url = urlunsplit((
        "https",
        "api." + "cloudflare.com",
        f"/client/v4/accounts/{CF_ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell",
        "",
        "",
    ))
    headers = {"Authorization": f"Bearer {CF_API_TOKEN}", "Content-Type": "application/json"}
    payload = {"prompt": f"{prompt}, {IMAGE_STYLE}", "num_steps": 4}
    r = requests.post(url, headers=headers, json=payload, timeout=90)
    if r.status_code != 200:
        raise RuntimeError(f"Cloudflare returned {r.status_code}: {r.text[:150]}")
    body = r.json()
    b64 = body.get("result", {}).get("image")
    if not b64:
        raise RuntimeError(f"Cloudflare missing image payload: {str(body)[:150]}")
    _save_16x9(base64.b64decode(b64), out_path)


def _huggingface_generate_once(prompt: str, out_path: Path) -> None:
    url = urlunsplit((
        "https",
        "router.huggingface.co",
        "/hf-inference/models/stabilityai/stable-diffusion-xl-base-1.0",
        "",
        "",
    ))
    headers = {"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"}
    payload = {"inputs": f"{prompt}, {IMAGE_STYLE}"}
    r = requests.post(url, headers=headers, json=payload, timeout=90)
    if r.status_code != 200:
        raise RuntimeError(f"Hugging Face returned {r.status_code}: {r.text[:150]}")
    _save_16x9(r.content, out_path)


def _pollinations_generate_once(prompt: str, out_path: Path) -> None:
    seed = random.randint(1, 999_999_999)
    full_prompt = quote(f"{prompt}, {IMAGE_STYLE}")
    url = urlunsplit((
        "https",
        "image.pollinations.ai",
        f"/prompt/{full_prompt}",
        f"width=1280&height=720&seed={seed}&nologo=true&enhance=false",
        "",
    ))
    r = requests.get(url, timeout=90)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.reason}")
    _save_16x9(r.content, out_path)


def generate_background(index: int, prompt: str) -> Path:
    out = WORK / f"bg_{index}.jpg"

    if CF_ACCOUNT_ID and CF_API_TOKEN:
        for attempt in range(1, 3):
            try:
                log(f"BG {index + 1}/{NUM_SCENES}: requesting Cloudflare FLUX (attempt {attempt})...")
                _cloudflare_generate_once(prompt, out)
                return out
            except Exception as e:
                log(f"BG {index + 1}: Cloudflare error ({e})")
                time.sleep(3)

    if HF_TOKEN:
        for attempt in range(1, 3):
            try:
                log(f"BG {index + 1}/{NUM_SCENES}: requesting Hugging Face SDXL (attempt {attempt})...")
                _huggingface_generate_once(prompt, out)
                return out
            except Exception as e:
                log(f"BG {index + 1}: Hugging Face error ({e})")
                time.sleep(4)

    for attempt in range(1, 3):
        try:
            log(f"BG {index + 1}/{NUM_SCENES}: requesting Pollinations (attempt {attempt})...")
            _pollinations_generate_once(prompt, out)
            return out
        except Exception as e:
            log(f"BG {index + 1}: Pollinations error ({e})")
            if "402" in str(e):
                break
            time.sleep(4)

    fallback = Image.new("RGB", (1360, 765), (26, 32, 44))
    fallback.save(out, quality=90)
    return out


def generate_all_backgrounds(scenes: list[dict]) -> list[Path]:
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(generate_background, i, s.get("bg_prompt", "minimalist dark room")) for i, s in enumerate(scenes)]
        return [f.result() for f in futures]


# ---------------------------------------------------------------------------
# 3. Voiceover Synthesis (Edge-TTS)
# ---------------------------------------------------------------------------
async def _tts_async(scenes: list[dict]) -> list[Path]:
    paths = []
    for i, s in enumerate(scenes):
        mp3 = WORK / f"voice_{i}.mp3"
        text = (s.get("narration") or "...").strip()
        comm = edge_tts.Communicate(text, VOICE, rate="+6%")
        await comm.save(str(mp3))
        paths.append(mp3)
    return paths


def generate_voiceovers(scenes: list[dict]) -> list[Path]:
    return asyncio.run(_tts_async(scenes))
# ---------------------------------------------------------------------------
# 4. 24 FPS Animated 2D Stickman Puppet + Lip-Sync Renderer
# ---------------------------------------------------------------------------
def _wav_lip_sync_levels(wav_path: Path, fps: int = 24) -> list[float]:
    with wave.open(str(wav_path), "rb") as wf:
        rate = wf.getframerate()
        width = wf.getsampwidth()
        channels = wf.getnchannels()
        step = max(1, rate // fps)
        levels = []
        while True:
            raw = wf.readframes(step)
            if not raw:
                break
            if width == 2:
                samples = struct.unpack(f"<{len(raw) // 2}h", raw)
                if channels > 1:
                    samples = samples[::channels]
                rms = math.sqrt(sum(s * s for s in samples) / max(1, len(samples)))
                levels.append(min(1.0, rms / 4200.0))
            else:
                levels.append(0.3)
    return levels or [0.0]


def draw_stick_character(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    scale: float,
    t: float,
    mouth_open: float,
    pose: str = "talking",
    hoodie_color=(225, 222, 214),
) -> None:
    s = scale
    bob = int(math.sin(t * 6.5) * 4 * s)
    head_r = int(38 * s)
    hx, hy = cx, cy - int(115 * s) + bob
    hip_y = cy - int(15 * s) + bob

    # Animated legs
    speed = 13.0 if pose == "running" else 8.5
    stride = math.sin(t * speed) * (34 if pose == "running" else 24) * s if pose in ("walking", "running") else 0
    if pose == "sitting":
        draw.line(
            [(cx - int(6 * s), hip_y), (cx + int(34 * s), hip_y + int(6 * s)), (cx + int(38 * s), cy + int(58 * s))],
            fill=(15, 15, 18),
            width=max(3, int(9 * s)),
        )
    else:
        draw.line([(cx - int(8 * s), hip_y), (cx - int(14 * s + stride), cy + int(65 * s))], fill=(15, 15, 18), width=max(3, int(9 * s)))
        draw.line([(cx + int(8 * s), hip_y), (cx + int(14 * s - stride), cy + int(65 * s))], fill=(15, 15, 18), width=max(3, int(9 * s)))

    # Boxy minimalist hoodie + hood
    draw.ellipse([hx - int(44 * s), hy - int(8 * s), hx - int(6 * s), hy + int(34 * s)], fill=hoodie_color, outline=(40, 40, 45), width=max(2, int(3 * s)))
    torso = [
        (hx - int(22 * s), hy + int(28 * s)),
        (hx + int(22 * s), hy + int(28 * s)),
        (hx + int(28 * s), hip_y),
        (hx - int(28 * s), hip_y),
    ]
    draw.polygon(torso, fill=hoodie_color, outline=(40, 40, 45))

    # Pitch-black spherical head + single curved hair curl
    draw.ellipse([hx - head_r, hy - head_r, hx + head_r, hy + head_r], fill=(15, 15, 18))
    draw.arc(
        [hx - int(8 * s), hy - head_r - int(22 * s), hx + int(24 * s), hy - head_r + int(10 * s)],
        start=170,
        end=330,
        fill=(15, 15, 18),
        width=max(3, int(7 * s)),
    )

    # White dot eyes + auto-blink every ~3.2s
    blink = (t % 3.2) < 0.12
    eye_y = hy - int(4 * s)
    if blink:
        draw.line([(hx - int(4 * s), eye_y), (hx + int(6 * s), eye_y)], fill=(255, 255, 255), width=max(2, int(3 * s)))
        draw.line([(hx + int(14 * s), eye_y), (hx + int(24 * s), eye_y)], fill=(255, 255, 255), width=max(2, int(3 * s)))
    else:
        er = max(2, int(5.5 * s))
        draw.ellipse([hx - er, eye_y - er, hx + er, eye_y + er], fill=(255, 255, 255))
        draw.ellipse([hx + int(18 * s) - er, eye_y - er, hx + int(18 * s) + er, eye_y + er], fill=(255, 255, 255))

    brow_tilt = int(4 * s) if pose in ("shocked", "punching") else 0
    draw.line([(hx - int(6 * s), eye_y - int(11 * s) - brow_tilt), (hx + int(6 * s), eye_y - int(11 * s) + brow_tilt)], fill=(255, 255, 255), width=max(2, int(3 * s)))
    draw.line([(hx + int(12 * s), eye_y - int(11 * s) + brow_tilt), (hx + int(24 * s), eye_y - int(11 * s) - brow_tilt)], fill=(255, 255, 255), width=max(2, int(3 * s)))

    # Audio-reactive lip-sync mouth
    my = hy + int(15 * s)
    if mouth_open > 0.22:
        mh = max(3, int(9 * s * mouth_open))
        draw.ellipse([hx + int(4 * s), my - mh, hx + int(16 * s), my + mh], fill=(255, 255, 255))
    else:
        draw.line([(hx + int(4 * s), my), (hx + int(15 * s), my)], fill=(255, 255, 255), width=max(2, int(3 * s)))

    # Animated arm & hand
    sh_x, sh_y = hx + int(6 * s), hy + int(42 * s)
    if pose == "punching":
        punch_ext = int((0.5 + 0.5 * math.sin(t * 14.0)) * 55 * s)
        hand_x, hand_y = sh_x + int(35 * s) + punch_ext, sh_y - int(4 * s)
    elif pose == "shocked":
        hand_x, hand_y = sh_x + int(28 * s), sh_y - int(36 * s)
    else:
        arm_swing = math.sin(t * 7.5) * 18 * s
        hand_x = sh_x + int(32 * s + arm_swing)
        hand_y = sh_y + int(32 * s - abs(arm_swing) * 0.4)

    draw.line([(sh_x, sh_y), (hand_x, hand_y)], fill=hoodie_color, width=max(4, int(14 * s)))
    draw.ellipse([hand_x - int(6 * s), hand_y - int(6 * s), hand_x + int(6 * s), hand_y + int(6 * s)], fill=(15, 15, 18))


def render_animated_scene(bg_path: Path, mp3_path: Path, scene_meta: dict, clip_out: Path) -> None:
    wav_path = mp3_path.with_suffix(".wav")
    run(["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "24000", "-ac", "1", str(wav_path)])

    levels = _wav_lip_sync_levels(wav_path, fps=FPS)
    total_frames = max(FPS * 2, len(levels))

    base_bg = Image.open(bg_path).convert("RGB").resize((1360, 765), Image.Resampling.LANCZOS)
    pose = scene_meta.get("pose", "talking")
    x_pos = scene_meta.get("x_pos", "center")
    camera = scene_meta.get("camera", "wide")

    base_x = {"left": 390, "center": 640, "right": 890}.get(x_pos, 640)
    scale = 2.15 if camera == "closeup" else 1.35
    cy = 760 if camera == "closeup" else 565

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{WIDTH}x{HEIGHT}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", str(wav_path),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        str(clip_out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for f in range(total_frames):
        t = f / FPS
        prog = f / max(1, total_frames - 1)
        pan_x = int(prog * 50)
        pan_y = int(prog * 25)
        frame = base_bg.crop((pan_x, pan_y, pan_x + WIDTH, pan_y + HEIGHT)).copy()
        draw = ImageDraw.Draw(frame)

        walk_offset = int((prog - 0.5) * (140 if pose == "running" else 80)) if pose in ("walking", "running") else 0
        mouth = levels[f] if f < len(levels) else 0.0
        draw_stick_character(draw, base_x + walk_offset, cy, scale, t, mouth, pose=pose)

        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg failed encoding {clip_out}")


def build_full_video(bgs: list[Path], audios: list[Path], scenes: list[dict]) -> None:
    clips = []
    for i, scene in enumerate(scenes):
        log(f"Animating scene {i + 1}/{NUM_SCENES} ({scene.get('pose', 'talking')}, {scene.get('camera', 'wide')})...")
        clip_out = WORK / f"scene_{i}.mp4"
        render_animated_scene(bgs[i], audios[i], scene, clip_out)
        clips.append(clip_out)

    concat_list = WORK / "concat.txt"
    concat_list.write_text("\n".join(f"file '{c.resolve()}'" for c in clips) + "\n", encoding="utf-8")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(FINAL)])
    log(f"Rendered final video: {FINAL}")


# ---------------------------------------------------------------------------
# 5. Viral OTHERWISE-Style Thumbnail Generator
# ---------------------------------------------------------------------------
def make_thumbnail(hook_text: str, out_path: Path) -> None:
    thumb_prompt = (
        "YouTube thumbnail art, dramatic dark anime lighting, close-up bust shot on the far right side of the frame "
        "of a pitch-black spherical stickman character with a single curved black hair strand on top, intense narrowed "
        "white anime eyes with glowing crimson red aura, wearing a grey hoodie, swirling red and dark violet energy wisps, "
        "dark shadowy silhouettes in the lower left background, empty dark space on the left side for text, "
        "high contrast 2D anime illustration, no text, no letters, 16:9 widescreen"
    )
    raw_bg = WORK / "thumb_bg.jpg"
    try:
        if CF_ACCOUNT_ID and CF_API_TOKEN:
            _cloudflare_generate_once(thumb_prompt, raw_bg)
        elif HF_TOKEN:
            _huggingface_generate_once(thumb_prompt, raw_bg)
        else:
            _pollinations_generate_once(thumb_prompt, raw_bg)
        img = Image.open(raw_bg).convert("RGBA").resize((1280, 720), Image.Resampling.LANCZOS)
    except Exception:
        img = Image.open(WORK / "bg_0.jpg").convert("RGBA").resize((1280, 720), Image.Resampling.LANCZOS)

    grad = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for x in range(720):
        alpha = int(155 * (1 - x / 720))
        gdraw.line([(x, 0), (x, 720)], fill=(5, 5, 12, alpha))
    img = Image.alpha_composite(img, grad)

    draw = ImageDraw.Draw(img)
    clean_hook = re.sub(r"[^A-Za-z0-9!?.' ]+", "", hook_text).upper().strip()
    words = clean_hook.split()[:5] or ["WHAT", "IF?"]
    if len(words) <= 2:
        lines = [" ".join(words)]
    else:
        mid = len(words) // 2
        lines = [" ".join(words[:mid]), " ".join(words[mid:])]

    bebas = Path("/usr/share/fonts/truetype/bebas-neue/BebasNeue-Regular.ttf")
    font_path = str(bebas) if bebas.exists() else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font_size = 132 if max(len(line) for line in lines) <= 12 else 108
    font = ImageFont.truetype(font_path, font_size)

    y = 195 if len(lines) == 2 else 260
    for idx, line in enumerate(lines):
        fill_color = (255, 255, 255, 255) if idx == 0 else (255, 214, 10, 255)
        draw.text((66, y + 10), line, font=font, fill=(0, 0, 0, 255))
        draw.text((58, y), line, font=font, fill=fill_color, stroke_width=10, stroke_fill=(0, 0, 0, 255))
        y += font_size + 14

    img.convert("RGB").save(out_path, quality=95)
    log(f"Generated thumbnail: {out_path}")


# ---------------------------------------------------------------------------
# 6. YouTube Upload + Pinned Comment
# ---------------------------------------------------------------------------
def get_youtube_service():
    token_uri = urlunsplit(("https", "oauth2." + "googleapis.com", "/token", "", ""))
    scope_uri = urlunsplit(("https", "www." + "googleapis.com", "/auth/youtube.force-ssl", "", ""))
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri=token_uri,
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=[scope_uri],
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def upload_to_youtube(plan: dict) -> str:
    yt = get_youtube_service()
    body = {
        "snippet": {
            "title": plan["title"][:100],
            "description": plan.get("description", ""),
            "tags": ["WhatIf", "Animation", "Anime", "Storytime", "Stickman"],
            "categoryId": "24",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(FINAL), chunksize=-1, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    video_id = resp["id"]
    log(f"Uploaded video ID: {video_id}")

    make_thumbnail(plan.get("thumbnail_text", plan["title"]), THUMB_PATH)
    yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(THUMB_PATH), mimetype="image/jpeg")).execute()
    log("Uploaded custom thumbnail.")

    comment_text = plan.get("pinned_comment", "").strip()
    if comment_text:
        try:
            yt.commentThreads().insert(
                part="snippet",
                body={
                    "snippet": {
                        "videoId": video_id,
                        "topLevelComment": {"snippet": {"textOriginal": comment_text}},
                    }
                },
            ).execute()
            log(f"Posted engagement comment: {comment_text}")
        except Exception as e:
            log(f"Comment skipped: {e}")

    return video_id


def main() -> None:
    past = load_history()
    log("Generating 48-scene animated story plan with Gemini...")
    plan = generate_plan(past)
    log(f"Title: {plan['title']} | Thumbnail Hook: {plan.get('thumbnail_text')}")

    bgs = generate_all_backgrounds(plan["scenes"])
    audios = generate_voiceovers(plan["scenes"])
    build_full_video(bgs, audios, plan["scenes"])

    upload_to_youtube(plan)
    save_history(plan["title"])
    log("Saved topic to history.txt")

    if Path("clipper_bot.py").exists():
        log("Auto-clipping full video into 3 Shorts...")
        run([sys.executable, "clipper_bot.py", str(FINAL)])


if __name__ == "__main__":
    main()
