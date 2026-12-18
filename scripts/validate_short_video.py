"""Dependency-free validation for finished vertical short-video metadata."""
from __future__ import annotations

import math
from typing import Any

MIN_SHORT_SECONDS = 9.0
MAX_SHORT_SECONDS = 15.0


def validate_short_video_metadata(probe: dict[str, Any]) -> list[str]:
    """Return validation errors for ffprobe-style JSON; an empty list means valid."""
    if not isinstance(probe, dict):
        return ["Probe result must be an object."]
    streams = probe.get("streams")
    if not isinstance(streams, list):
        return ["Probe result is missing its streams list."]
    videos = [s for s in streams if isinstance(s, dict) and s.get("codec_type") == "video"]
    if not videos:
        return ["No video stream found; output is not a playable video."]
    audios = [s for s in streams if isinstance(s, dict) and s.get("codec_type") == "audio"]
    errors = []
    if not audios:
        errors.append("No audio stream found; finished short must include narration or audio.")
    video = videos[0]
    try:
        width, height = int(video["width"]), int(video["height"])
    except (KeyError, TypeError, ValueError):
        return errors + ["Video stream is missing valid width and height."]
    if width <= 0 or height <= 0:
        errors.append("Video dimensions must be positive.")
    elif width >= height:
        errors.append("Final output must be portrait (height greater than width).")
    fmt = probe.get("format")
    if not isinstance(fmt, dict):
        errors.append("Probe result is missing format metadata.")
    else:
        try:
            duration = float(fmt["duration"])
        except (KeyError, TypeError, ValueError):
            errors.append("Video duration is missing or invalid.")
        else:
            if not math.isfinite(duration):
                errors.append("Video duration must be a finite number.")
            elif not MIN_SHORT_SECONDS <= duration <= MAX_SHORT_SECONDS:
                errors.append(f"Duration must be {MIN_SHORT_SECONDS:g}-{MAX_SHORT_SECONDS:g} seconds; got {duration:g}.")
    return errors


def require_valid_short_video_metadata(probe: dict[str, Any]) -> None:
    """Raise a readable error if the final video fails any acceptance check."""
    errors = validate_short_video_metadata(probe)
    if errors:
        raise ValueError("Short-video validation failed: " + " ".join(errors))
