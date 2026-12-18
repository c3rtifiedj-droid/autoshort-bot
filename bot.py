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
from scripts.compose_video_prompts import compose_legacy_episode_scene_prompts

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
VOICE = os.getenv("TTS_VOICE", "en-US-ChristopherNeural")

WIDTH, HEIGHT, FPS = 1080, 1920, 24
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
    "stylized 3D block-world game environment, chunky modeled props, tactile materials, cinematic game lighting, "
    "modern indie YouTube storytime animation style, dramatic moody lighting, empty floor and stage space in the foreground, "
    "no people, no characters, no text, no watermark, 9:16 vertical composition"
)

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def log(msg: str) -> None:
    print(f"[bot] {msg}", flush=True)

def run(cmd: list[str]) -> None:
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd[:4])} ...\n{res.stderr[-500:]}")

# ---------------------------------------------------------------------------
# 1. Story & Shot List Generation (Gemini with 503 Retry & Fallback)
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
    story_formats = [
        "a mystery where a small clue exposes a much bigger secret",
        "a high-pressure rescue where every choice costs something",
        "a clever underdog competition with a surprising rule change",
        "a friendship conflict caused by a believable misunderstanding",
        "a contained survival challenge with a strange but consistent rule",
        "a funny plan that spirals into a heartfelt consequence",
        "a heist or retrieval mission with a clever non-violent twist",
        "a time-loop puzzle where the hero learns from each failed attempt",
        "a creature or robot encounter that changes the hero's priorities",
        "a public embarrassment that turns into an unexpected act of courage",
    ]
    story_format = random.choice(story_formats)
    prompt = f"""
You are the showrunner and animation director for a cinematic 3D block-world 'What If' YouTube channel with expressive Roblox-inspired characters and fully modeled environments.
Create an original, fast-paced, emotionally gripping 2nd-person ('you') story. Use this narrative format: {story_format}. The premise may be strange, funny, mysterious, emotional, or adventurous; it does not need to involve a superpower.

Do NOT repeat any of these past topics:
{avoid}

Story & pacing rules:
1. Hook immediately with a specific visual problem, surprising event, or urgent question.
2. Establish what the hero wants, what blocks them, and the simple rule that drives the premise.
3. Build cause and effect across the episode: each action must change the situation and force a new choice.
4. Escalate naturally toward one clear climax, then deliver a satisfying payoff or clever twist.
5. Give the hero a believable emotional change; do not force a bully, superpower, fight, or showdown into every story.
6. Mix punchy narration with short, character-specific dialogue and occasional humor.
7. Break the story into EXACTLY {NUM_SCENES} distinct fast-paced shots (12-18 words per shot). Never repeat or pad a scene.
8. Give every scene a clear action that changes the situation; avoid static talking poses and generic filler.
9. Vary camera angle, shot size, and camera movement: push-ins for reveals, tracking for movement, over-shoulder for dialogue, and close-ups for reactions. Characters should look at who/what they interact with, not the camera by default.
10. Give the hero, friend, and rival distinct clothing, hair, colors, and accessories; maintain continuity.
11. Use specific physical actions (grab, turn, duck, point, sprint, open, stumble, wave, reach) and meaningful reactions. Choose a matching animated gesture for dialogue and reactions.
12. Include short quoted character dialogue naturally inside narration; do not make every line sound like a narrator explaining events.

Return ONLY valid JSON with this exact schema:
{{
  "title": "What If You ... in Real Life?",
  "premise": "One clear sentence explaining the central situation, rule, goal, and stakes.",
  "character_bible": "A compact, specific visual identity and personality description for every named character. Include distinct block-avatar face, hair, outfit, color palette, accessories, role, and relationships. Keep these designs unchanged in every scene.",
  "thumbnail_text": "3 TO 4 WORD ALL-CAPS HOOK (e.g. WOKE UP WITH HAKI.)",
  "thumbnail_scene": "Vivid 1-sentence description of the most dramatic climax frame for the thumbnail art (no text in art)",
  "description": "2-3 sentence engaging YouTube description + hashtags",
  "pinned_comment": "A fun question asking viewers how they would use this power",
  "scenes": [
    {{
      "narration": "12-18 word spoken line for this 3-4 second shot.",
      "caption": "SHORT 4-6 WORD PUNCHY SUBTITLE",
      "bg_prompt": "Describe a fully modeled 3D environment and its physical props (e.g. neon diner interior with booths and counters, rainy city street with buildings, detailed school hallway with lockers). No flat illustration or image backdrop.",
      "pose": "walking | running | talking | shocked | punching | sitting | power_up | pointing | reaching | waving",
      "expression": "happy | angry | shocked | determined | scared | talking",
      "x_pos": "left | center | right",
      "facing": "camera | left | right | away | three_quarter",
      "camera_angle": "front | three_quarter | side | over_shoulder",
      "camera": "wide | medium | closeup",
      "camera_move": "push_in | pull_back | track | orbit",
      "other_character": "none | friend | bully | boss | robot",
      "other_pose": "idle | laughing | walking | running | shocked | knocked_back | talking | pointing | waving",
      "other_expression": "happy | angry | shocked | determined | scared | talking",
      "fx": "none | rain | energy_aura | speed_lines | sparks"
    }}
  ]
}}
"""
    resp = None
    for model_name in [GEMINI_MODEL, "gemini-2.5-flash-lite", "gemini-3.5-flash-lite"]:
        for attempt in range(1, 4):
            try:
                log(f"Requesting story plan from {model_name} (attempt {attempt})...")
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config={"response_mime_type": "application/json"},
                )
                break
            except Exception as e:
                log(f"Gemini {model_name} attempt {attempt} failed ({e})")
                time.sleep(6 * attempt)
        if resp is not None:
            break
    if resp is None:
        raise RuntimeError("All Gemini models temporarily unavailable after retries.")

    try:
        data = json.loads(resp.text)
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Gemini returned invalid story JSON; refusing to render a corrupted plan.") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Gemini story plan must be a JSON object.")
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != NUM_SCENES:
        actual = len(scenes) if isinstance(scenes, list) else "not a list"
        raise RuntimeError(
            f"Gemini must return exactly {NUM_SCENES} scenes; got {actual}. "
            "Refusing to duplicate the last scene or silently pad the story."
        )
    required = ("narration", "caption", "bg_prompt", "pose")
    seen_lines = set()
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise RuntimeError(f"Scene {index} is not a JSON object.")
        missing = [key for key in required if not str(scene.get(key, "")).strip()]
        if missing:
            raise RuntimeError(f"Scene {index} is missing required fields: {', '.join(missing)}.")
        line = re.sub(r"\\s+", " ", str(scene["narration"]).casefold()).strip()
        if line in seen_lines:
            raise RuntimeError(f"Scene {index} repeats an earlier narration line.")
        seen_lines.add(line)
        if scene.get("facing") not in {"camera","left","right","away","three_quarter"}:
            scene["facing"] = "three_quarter"
        if scene.get("camera_angle") not in {"front","three_quarter","side","over_shoulder"}:
            scene["camera_angle"] = "three_quarter"
    for key in ("title", "premise", "character_bible", "description", "thumbnail_text"):
        if not str(data.get(key, "")).strip():
            raise RuntimeError(f"Gemini story plan is missing {key!r}.")
    data["scenes"] = scenes
    try:
        # Prepare a provider-neutral prompt for every shot. The production
        # renderer does not consume these yet; no AI video backend is active.
        data["scene_prompts"] = compose_legacy_episode_scene_prompts(data)
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"Could not compose canonical scene prompts: {exc}") from exc
    return data

# ---------------------------------------------------------------------------
# 2. Free Multi-Provider Background Generator (Cloudflare -> HF -> Pollinations)
# ---------------------------------------------------------------------------
def _save_16x9(raw_bytes: bytes, out_path: Path) -> None:
    tmp = out_path.with_suffix(".raw")
    tmp.write_bytes(raw_bytes)
    try:
        with Image.open(tmp) as im:
            im = im.convert("RGB").resize((1380, 776), Image.Resampling.LANCZOS)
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
    payload = {"prompt": f"{prompt}, {IMAGE_STYLE}", "steps": 4}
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
        "router." + "huggingface.co",
        "/together/models/black-forest-labs/FLUX.1-schnell",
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
        "image." + "pollinations.ai",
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
                log(f"BG {index + 1}/{NUM_SCENES}: requesting Hugging Face FLUX (attempt {attempt})...")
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

    fallback = Image.new("RGB", (1380, 776), (26, 32, 44))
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
        comm = edge_tts.Communicate(text, VOICE, rate=os.getenv("TTS_RATE", "-4%"), pitch=os.getenv("TTS_PITCH", "+0Hz"))
        await comm.save(str(mp3))
        paths.append(mp3)
    return paths

def generate_voiceovers(scenes: list[dict]) -> list[Path]:
    return asyncio.run(_tts_async(scenes))
# ---------------------------------------------------------------------------
# 4. 24 FPS Multi-Character Animated Puppet + Lip-Sync + FX Renderer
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

def _draw_tapered_limb(
    draw: ImageDraw.ImageDraw,
    p1: tuple[int, int],
    p2: tuple[int, int],
    w1: int,
    w2: int,
    color: tuple[int, int, int],
) -> None:
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    poly = [
        (x1 + nx * w1 * 0.5, y1 + ny * w1 * 0.5),
        (x1 - nx * w1 * 0.5, y1 - ny * w1 * 0.5),
        (x2 - nx * w2 * 0.5, y2 - ny * w2 * 0.5),
        (x2 + nx * w2 * 0.5, y2 + ny * w2 * 0.5),
    ]
    draw.polygon(poly, fill=color)
    draw.ellipse([x2 - w2 * 0.5, y2 - w2 * 0.5, x2 + w2 * 0.5, y2 + w2 * 0.5], fill=color)

def draw_stick_character(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    scale: float,
    t: float,
    mouth_open: float,
    pose: str = "talking",
    facing: int = 1,
    hoodie_color=(225, 222, 214),
    accent_color=(180, 176, 168),
    is_bully: bool = False,
) -> None:
    s = scale * (1.12 if is_bully else 1.0)
    f = 1 if facing >= 0 else -1
    bob = int(math.sin(t * 7.0) * 4 * s)
    lean = int(10 * s * f) if pose in ("running", "punching") else 0

    draw.ellipse([cx - int(44 * s), cy + int(56 * s), cx + int(44 * s), cy + int(74 * s)], fill=(12, 14, 20))

    head_r = int((41 if is_bully else 38) * s)
    hx = cx + lean
    hy = cy - int(118 * s) + bob
    hip_y = cy - int(16 * s) + bob

    speed = 14.0 if pose == "running" else 8.5
    stride = math.sin(t * speed) * (36 if pose == "running" else 24) * s if pose in ("walking", "running") else 0
    if pose == "sitting":
        knee = (cx + int(32 * s * f), hip_y + int(4 * s))
        foot = (cx + int(36 * s * f), cy + int(58 * s))
        _draw_tapered_limb(draw, (cx, hip_y), knee, int(11 * s), int(8 * s), (15, 15, 18))
        _draw_tapered_limb(draw, knee, foot, int(8 * s), int(7 * s), (15, 15, 18))
    elif pose == "knocked_back":
        _draw_tapered_limb(draw, (cx, hip_y), (cx + int(48 * s * f), cy + int(22 * s)), int(11 * s), int(8 * s), (15, 15, 18))
        _draw_tapered_limb(draw, (cx, hip_y), (cx + int(36 * s * f), cy + int(44 * s)), int(11 * s), int(8 * s), (15, 15, 18))
    else:
        for side in (-1, 1):
            st = stride * side
            knee_x = cx + int((st * 0.55) + 6 * s * f)
            knee_y = hip_y + int(40 * s - abs(st) * 0.25)
            foot_x = cx + int(st)
            foot_y = cy + int(64 * s - max(0.0, st * f) * 0.2)
            _draw_tapered_limb(draw, (cx + int(6 * s * side), hip_y), (knee_x, knee_y), int(11 * s), int(8 * s), (15, 15, 18))
            _draw_tapered_limb(draw, (knee_x, knee_y), (foot_x, foot_y), int(8 * s), int(7 * s), (15, 15, 18))
            sx0 = min(foot_x - int(8 * s * f), foot_x + int(16 * s * f))
            sx1 = max(foot_x - int(8 * s * f), foot_x + int(16 * s * f))
            draw.rounded_rectangle(
                [sx0, foot_y - int(4 * s), sx1, foot_y + int(7 * s)],
                radius=max(2, int(4 * s)),
                fill=hoodie_color,
                outline=(15, 15, 18),
                width=max(1, int(2 * s)),
            )

    bx0 = hx - int(8 * s * f)
    by0 = hy + int(40 * s)
    bx1 = bx0 - int(18 * s * f)
    by1 = by0 + int(34 * s)
    _draw_tapered_limb(draw, (bx0, by0), (bx1, by1), int(15 * s), int(12 * s), accent_color)
    draw.ellipse([bx1 - int(6 * s), by1 - int(6 * s), bx1 + int(6 * s), by1 + int(6 * s)], fill=(15, 15, 18))

    hood_x0 = hx - int(44 * s) if f > 0 else hx + int(6 * s)
    hood_x1 = hx - int(6 * s) if f > 0 else hx + int(44 * s)
    draw.ellipse([hood_x0, hy - int(6 * s), hood_x1, hy + int(36 * s)], fill=accent_color, outline=(28, 28, 34), width=max(2, int(3 * s)))

    w_top = int((26 if is_bully else 22) * s)
    w_bot = int((31 if is_bully else 27) * s)
    torso = [(hx - w_top, hy + int(28 * s)), (hx + w_top, hy + int(28 * s)), (hx + w_bot, hip_y), (hx - w_bot, hip_y)]
    draw.polygon(torso, fill=hoodie_color, outline=(28, 28, 34))
    draw.rounded_rectangle(
        [hx - int(16 * s), hip_y - int(26 * s), hx + int(16 * s), hip_y - int(4 * s)],
        radius=max(2, int(5 * s)),
        outline=accent_color,
        width=max(2, int(2 * s)),
    )
    draw.line([(hx + int(4 * s * f), hy + int(32 * s)), (hx + int(4 * s * f), hy + int(54 * s))], fill=(245, 245, 245), width=max(2, int(2.5 * s)))
    draw.line([(hx + int(11 * s * f), hy + int(32 * s)), (hx + int(12 * s * f), hy + int(50 * s))], fill=(245, 245, 245), width=max(2, int(2.5 * s)))

    draw.ellipse([hx - head_r, hy - head_r, hx + head_r, hy + head_r], fill=(15, 15, 18))
    if is_bully:
        spikes = [
            (hx - int(22 * s), hy - head_r + int(6 * s)),
            (hx - int(14 * s), hy - head_r - int(18 * s)),
            (hx, hy - head_r + int(2 * s)),
            (hx + int(12 * s), hy - head_r - int(20 * s)),
            (hx + int(22 * s), hy - head_r + int(8 * s)),
        ]
        draw.polygon(spikes, fill=(15, 15, 18))
    else:
        draw.arc(
            [hx - int(8 * s), hy - head_r - int(22 * s), hx + int(24 * s), hy - head_r + int(10 * s)],
            start=170,
            end=330,
            fill=(15, 15, 18),
            width=max(3, int(7 * s)),
        )

    blink = (t % 3.1) < 0.12
    eye_y = hy - int(4 * s)
    ex1 = hx + int(2 * s * f)
    ex2 = hx + int(20 * s * f)
    eye_color = (255, 70, 70) if pose in ("power_up", "punching") else (255, 255, 255)
    if blink:
        draw.line([(ex1 - int(5 * s), eye_y), (ex1 + int(5 * s), eye_y)], fill=eye_color, width=max(2, int(3 * s)))
        draw.line([(ex2 - int(5 * s), eye_y), (ex2 + int(5 * s), eye_y)], fill=eye_color, width=max(2, int(3 * s)))
    else:
        er = max(2, int(5.5 * s))
        draw.ellipse([ex1 - er, eye_y - er, ex1 + er, eye_y + er], fill=eye_color)
        draw.ellipse([ex2 - er, eye_y - er, ex2 + er, eye_y + er], fill=eye_color)

    brow_tilt = int(5 * s * f) if pose in ("shocked", "punching", "power_up") or is_bully else 0
    draw.line([(ex1 - int(6 * s), eye_y - int(11 * s) - brow_tilt), (ex1 + int(6 * s), eye_y - int(11 * s) + brow_tilt)], fill=(255, 255, 255), width=max(2, int(3 * s)))
    draw.line([(ex2 - int(6 * s), eye_y - int(11 * s) + brow_tilt), (ex2 + int(6 * s), eye_y - int(11 * s) - brow_tilt)], fill=(255, 255, 255), width=max(2, int(3 * s)))

    my = hy + int(15 * s)
    mx = hx + int(10 * s * f)
    if mouth_open > 0.22:
        mh = max(3, int(9 * s * mouth_open))
        draw.ellipse([mx - int(6 * s), my - mh, mx + int(6 * s), my + mh], fill=(255, 255, 255))
    else:
        draw.line([(mx - int(6 * s), my), (mx + int(6 * s), my)], fill=(255, 255, 255), width=max(2, int(3 * s)))

    sh_x, sh_y = hx + int(6 * s * f), hy + int(42 * s)
    if pose == "punching":
        punch_ext = int((0.5 + 0.5 * math.sin(t * 15.0)) * 58 * s)
        hand_x, hand_y = sh_x + int((36 * s + punch_ext) * f), sh_y - int(4 * s)
    elif pose in ("shocked", "power_up"):
        hand_x, hand_y = sh_x + int(30 * s * f), sh_y - int(34 * s)
    else:
        arm_swing = math.sin(t * 7.5) * 18 * s
        hand_x = sh_x + int((28 * s + arm_swing) * f)
        hand_y = sh_y + int(30 * s - abs(arm_swing) * 0.4)

    _draw_tapered_limb(draw, (sh_x, sh_y), (hand_x, hand_y), int(16 * s), int(12 * s), hoodie_color)
    fist_color = (40, 40, 50) if pose == "punching" else (15, 15, 18)
    draw.ellipse([hand_x - int(7 * s), hand_y - int(7 * s), hand_x + int(7 * s), hand_y + int(7 * s)], fill=fist_color)

def _draw_scene_fx(draw: ImageDraw.ImageDraw, fx: str, t: float, hero_x: int, hero_y: int) -> None:
    if fx == "rain":
        for i in range(45):
            rx = ((i * 97 + int(t * 420)) % (WIDTH + 100)) - 50
            ry = ((i * 53 + int(t * 950)) % (HEIGHT + 100)) - 50
            draw.line([(rx, ry), (rx - 14, ry + 34)], fill=(170, 210, 255), width=2)
    elif fx in ("energy_aura", "sparks"):
        for i in range(14):
            ang = t * 4.5 + i * (math.tau / 14)
            rad = 95 + math.sin(t * 9 + i) * 28
            px = hero_x + int(math.cos(ang) * rad)
            py = hero_y - 90 + int(math.sin(ang) * rad * 1.1)
            r = 5 if i % 2 == 0 else 3
            color = (255, 75, 75) if fx == "energy_aura" else (255, 220, 60)
            draw.ellipse([px - r, py - r, px + r, py + r], fill=color)
    elif fx == "speed_lines":
        for i in range(18):
            ly = (i * 43 + int(t * 120)) % HEIGHT
            lx = (int(t * 1800) + i * 210) % WIDTH
            draw.line([(lx, ly), (lx + 180, ly)], fill=(240, 245, 255), width=3)
def render_animated_scene(bg_path: Path, mp3_path: Path, scene_meta: dict, clip_out: Path) -> None:
    wav_path = mp3_path.with_suffix(".wav")
    run(["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "24000", "-ac", "1", str(wav_path)])

    levels = _wav_lip_sync_levels(wav_path, fps=FPS)
    total_frames = max(FPS * 2, len(levels))

    base_bg = Image.open(bg_path).convert("RGB").resize((1380, 776), Image.Resampling.LANCZOS)
    pose = scene_meta.get("pose", "talking")
    x_pos = scene_meta.get("x_pos", "left")
    camera = scene_meta.get("camera", "wide")
    other_char = scene_meta.get("other_character", "none")
    other_pose = scene_meta.get("other_pose", "idle")
    fx = scene_meta.get("fx", "none")
    caption = (scene_meta.get("caption") or "").upper().strip()

    has_other = other_char in ("friend", "bully", "boss")
    base_x = 410 if has_other else {"left": 380, "center": 640, "right": 900}.get(x_pos, 460)
    other_x = 870
    facing = 1 if (has_other or x_pos != "right") else -1

    scale = 2.05 if camera == "closeup" else (1.55 if camera == "medium" else 1.32)
    cy = 760 if camera == "closeup" else (630 if camera == "medium" else 565)

    cap_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)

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
        shake_x = int(math.sin(t * 55) * 6) if pose in ("punching", "power_up") else 0
        pan_x = max(0, min(100, int(prog * 70) + shake_x))
        pan_y = int(prog * 32)
        frame = base_bg.crop((pan_x, pan_y, pan_x + WIDTH, pan_y + HEIGHT)).copy()
        draw = ImageDraw.Draw(frame)

        walk_offset = int((prog - 0.5) * (160 if pose == "running" else 90)) if pose in ("walking", "running") else 0
        hero_x = base_x + walk_offset
        mouth = levels[f] if f < len(levels) else 0.0

        if has_other:
            co_colors = {
                "friend": ((72, 169, 166), (48, 125, 122), False),
                "bully": ((205, 65, 65), (150, 42, 42), True),
                "boss": ((45, 48, 62), (28, 30, 40), True),
            }[other_char]
            co_mouth = 0.0 if mouth > 0.25 else (0.45 if other_pose == "talking" and int(t * 6) % 2 == 0 else 0.0)
            draw_stick_character(
                draw,
                other_x,
                cy,
                scale,
                t + 0.7,
                co_mouth,
                pose=other_pose,
                facing=-1,
                hoodie_color=co_colors[0],
                accent_color=co_colors[1],
                is_bully=co_colors[2],
            )

        draw_stick_character(draw, hero_x, cy, scale, t, mouth, pose=pose, facing=facing)
        _draw_scene_fx(draw, fx, t, hero_x, cy)

        if caption:
            bbox = draw.textbbox((0, 0), caption, font=cap_font)
            tw = bbox[2] - bbox[0]
            tx = (WIDTH - tw) // 2
            draw.text((tx, HEIGHT - 68), caption, font=cap_font, fill=(255, 224, 30), stroke_width=4, stroke_fill=(0, 0, 0))

        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"FFmpeg failed encoding {clip_out}")

def build_full_video(bgs: list[Path], audios: list[Path], scenes: list[dict]) -> None:
    if os.getenv("RENDER_ENGINE", "blender3d").lower() == "blender3d":
        from blender_renderer import build_full_video_3d
        build_full_video_3d(audios, scenes, FINAL)
        return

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
def make_thumbnail(hook_text: str, scene_desc: str, out_path: Path) -> None:
    thumb_prompt = (
        f"Viral YouTube thumbnail, cinematic 3D block-world game scene, {scene_desc}, dramatic high-contrast 3D lighting, "
        "expressive blocky game-avatar hero on the right side with glowing eyes and crackling crimson and electric gold energy aura, "
        "intense action composition, dark moody vignette on the left third for bold text, vibrant saturated colors, "
        "no text, no letters, no watermarks, 16:9 widescreen"
    )
    raw_bg = WORK / "thumb_bg.jpg"
    if os.getenv("RENDER_ENGINE", "blender3d").lower() == "blender3d":
        # Reuse an actual rendered 3D frame; no generated 2D scenery is needed.
        run(["ffmpeg", "-y", "-ss", "00:00:05", "-i", str(FINAL), "-frames:v", "1", str(raw_bg)])
        img = Image.open(raw_bg).convert("RGBA").resize((1280, 720), Image.Resampling.LANCZOS)
    else:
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
    for x in range(740):
        alpha = int(175 * (1 - x / 740))
        gdraw.line([(x, 0), (x, 720)], fill=(6, 6, 14, alpha))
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
    font_size = 142 if max(len(line) for line in lines) <= 12 else 114
    font = ImageFont.truetype(font_path, font_size)

    y = 185 if len(lines) == 2 else 255
    for idx, line in enumerate(lines):
        fill_color = (255, 255, 255, 255) if idx == 0 else (255, 214, 10, 255)
        draw.text((64, y + 12), line, font=font, fill=(0, 0, 0, 255))
        draw.text((54, y), line, font=font, fill=fill_color, stroke_width=11, stroke_fill=(0, 0, 0, 255))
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
    # Direct execution of bot.py must remain safe even outside safe_runner.py.
    # The safe default is paused; the scheduled workflow also hard-locks this env var.
    if os.getenv("POSTING_PAUSED", "true").strip().lower() in {"1", "true", "yes", "on"}:
        raise RuntimeError("Publishing is paused by POSTING_PAUSED; refusing YouTube upload.")
    yt = get_youtube_service()
    body = {
        "snippet": {
            "title": plan["title"][:100],
            "description": plan.get("description", ""),
            "tags": ["WhatIf", "3D Animation", "Roblox Style", "Storytime", "Block World"],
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
    log("Generating 48-scene fully 3D block-world story plan with Gemini...")
    plan = generate_plan(past)
    log(f"Title: {plan['title']} | Thumbnail Hook: {plan.get('thumbnail_text')}")

    # Blender builds the sets itself, so skip unused 2D scene-image generation.
    if os.getenv("RENDER_ENGINE", "blender3d").lower() == "blender3d":
        bgs = []
    else:
        bgs = generate_all_backgrounds(plan["scenes"])
    audios = generate_voiceovers(plan["scenes"])
    build_full_video(bgs, audios, plan["scenes"])
    make_thumbnail(plan.get("thumbnail_text", plan["title"]), plan.get("thumbnail_scene", plan["title"]), THUMB_PATH)

    upload_to_youtube(plan)
    save_history(plan["title"])
    log("Saved topic to history.txt")

    if Path("clipper_bot.py").exists():
        log("Auto-clipping full video into 3 Shorts...")
        run([sys.executable, "clipper_bot.py", str(FINAL)])

if __name__ == "__main__":
    main()
