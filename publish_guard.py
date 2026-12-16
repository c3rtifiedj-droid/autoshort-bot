#!/usr/bin/env python3
"""Fail-closed publishing safeguards for the What If video bot.

The ledger is committed before a YouTube upload starts. If a runner disappears
while an upload is in flight, the next run stops on the unresolved reservation
instead of risking a duplicate public upload.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


class PublishGuardError(RuntimeError):
    """Raised when publishing should stop safely."""


class PublishGuard:
    def __init__(self, ledger_path: str | Path | None = None) -> None:
        self.timezone_name = os.getenv("PUBLISH_TIMEZONE", "America/New_York")
        self.timezone = ZoneInfo(self.timezone_name)
        self.ledger_path = Path(
            ledger_path or os.getenv("PUBLISH_LEDGER_PATH", "state/publish_ledger.json")
        )
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)

    def _now(self) -> datetime:
        return datetime.now(self.timezone)

    def _today(self) -> str:
        return self._now().date().isoformat()

    def _max_daily_posts(self) -> int:
        # Never allow an environment setting to raise the agreed hard cap.
        try:
            requested = int(os.getenv("MAX_DAILY_POSTS", "3"))
        except ValueError:
            requested = 3
        return max(1, min(3, requested))

    def _load(self) -> dict[str, Any]:
        if not self.ledger_path.exists():
            return {
                "version": 1,
                "timezone": self.timezone_name,
                "days": {},
                "published_history": [],
                "pending": None,
            }
        try:
            data = json.loads(self.ledger_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PublishGuardError(
                f"Publish ledger cannot be read safely ({exc}); refusing to publish."
            ) from exc
        if not isinstance(data, dict) or data.get("version") != 1:
            raise PublishGuardError("Publish ledger has an unknown format; refusing to publish.")
        data.setdefault("days", {})
        data.setdefault("published_history", [])
        data.setdefault("pending", None)
        return data

    def _save(self, data: dict[str, Any]) -> None:
        data["timezone"] = self.timezone_name
        fd, temp_name = tempfile.mkstemp(
            prefix="publish-ledger-", suffix=".json", dir=str(self.ledger_path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
            os.replace(temp_name, self.ledger_path)
        finally:
            if os.path.exists(temp_name):
                os.unlink(temp_name)

    def _git_persist_reservation(self) -> None:
        if os.getenv("GITHUB_ACTIONS", "").lower() != "true":
            return
        branch = os.getenv("PUBLISH_LEDGER_BRANCH", "main")
        current_branch = subprocess.run(
            ["git", "branch", "--show-current"], check=True,
            capture_output=True, text=True,
        ).stdout.strip()
        if current_branch != branch:
            raise PublishGuardError(
                f"Ledger persistence must run from the {branch!r} branch, not "
                f"{current_branch!r}; refusing to publish."
            )
        relative_path = self.ledger_path.resolve().relative_to(Path.cwd().resolve())
        commands = [
            ["git", "config", "user.name", "github-actions[bot]"],
            ["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"],
            ["git", "add", str(relative_path)],
        ]
        for command in commands:
            subprocess.run(command, check=True, capture_output=True, text=True)
        staged = subprocess.run(
            ["git", "diff", "--cached", "--quiet"], capture_output=True, text=True
        )
        if staged.returncode == 0:
            return
        if staged.returncode != 1:
            raise PublishGuardError("Could not inspect staged ledger changes; refusing to upload.")
        subprocess.run(
            ["git", "commit", "-m", "Reserve YouTube upload slot"],
            check=True, capture_output=True, text=True,
        )
        # If this push fails, the upload must not start.
        subprocess.run(
            ["git", "push", "origin", f"HEAD:{branch}"],
            check=True, capture_output=True, text=True,
        )

    def ensure_can_start(self) -> None:
        paused = os.getenv("POSTING_PAUSED", "").strip().lower()
        if paused in {"1", "true", "yes", "on"}:
            raise PublishGuardError("Publishing is paused by POSTING_PAUSED.")
        data = self._load()
        if data.get("pending"):
            pending = data["pending"]
            raise PublishGuardError(
                "An earlier upload has an unresolved reservation "
                f"({pending.get('title', 'unknown title')}). Check YouTube Studio and resolve "
                "state/publish_ledger.json before another upload; automatic retry is blocked "
                "to prevent duplicates."
            )
        day = data["days"].get(self._today(), {})
        count = len(day.get("published", []))
        limit = self._max_daily_posts()
        if count >= limit:
            raise PublishGuardError(
                f"Daily upload cap reached: {count}/{limit} successful stories "
                f"for {self._today()} ({self.timezone_name})."
            )

    @staticmethod
    def _normalise_title(title: str) -> str:
        return re.sub(r"\s+", " ", title.casefold()).strip()

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def validate_media(video_path: str | Path, thumbnail_path: str | Path) -> dict[str, Any]:
        video = Path(video_path)
        thumbnail = Path(thumbnail_path)
        if not video.is_file() or video.stat().st_size < 1_000_000:
            raise PublishGuardError("Rendered video is missing or unexpectedly small.")
        if not thumbnail.is_file() or thumbnail.stat().st_size < 5_000:
            raise PublishGuardError("Thumbnail is missing or unexpectedly small.")

        probe = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries",
                "format=duration:stream=codec_type,width,height",
                "-of", "json", str(video),
            ],
            capture_output=True, text=True,
        )
        if probe.returncode != 0:
            raise PublishGuardError(f"ffprobe could not validate the rendered video: {probe.stderr[-500:]}")
        try:
            metadata = json.loads(probe.stdout)
            streams = metadata.get("streams", [])
            duration = float(metadata.get("format", {}).get("duration", 0))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise PublishGuardError("Video metadata is invalid; refusing to upload.") from exc

        video_streams = [s for s in streams if s.get("codec_type") == "video"]
        audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
        if not video_streams or not audio_streams:
            raise PublishGuardError("Rendered file must contain both video and audio.")
        width = int(video_streams[0].get("width", 0))
        height = int(video_streams[0].get("height", 0))
        if width < 640 or height < 360:
            raise PublishGuardError(f"Video resolution is too low ({width}x{height}).")
        if duration < 15 or duration > 1800:
            raise PublishGuardError(f"Video duration is outside the allowed range ({duration:.1f}s).")
        return {
            "duration_seconds": round(duration, 2),
            "width": width,
            "height": height,
            "video_sha256": PublishGuard._sha256(video),
        }

    def reserve(
        self, title: str, video_path: str | Path, thumbnail_path: str | Path
    ) -> dict[str, Any]:
        self.ensure_can_start()
        title = str(title).strip()
        if not title:
            raise PublishGuardError("Story title is empty; refusing to upload.")
        media = self.validate_media(video_path, thumbnail_path)
        title_key = self._normalise_title(title)
        data = self._load()

        for record in data.get("published_history", []):
            if record.get("title_key") == title_key:
                raise PublishGuardError(f"Duplicate story title detected: {title}")
            if record.get("video_sha256") == media["video_sha256"]:
                raise PublishGuardError("This exact video file has already been published.")

        pending = {
            "date": self._today(),
            "slot": os.getenv("SCHEDULE_SLOT", "manual"),
            "title": title,
            "title_key": title_key,
            "video_sha256": media["video_sha256"],
            "reserved_at": self._now().isoformat(),
            "media": {k: v for k, v in media.items() if k != "video_sha256"},
            "status": "uploading",
        }
        data["pending"] = pending
        self._save(data)
        self._git_persist_reservation()
        return pending

    def mark_published(self, video_id: str) -> None:
        if not video_id:
            raise PublishGuardError("YouTube returned no video ID; reservation remains pending.")
        data = self._load()
        pending = data.get("pending")
        if not pending:
            raise PublishGuardError("No upload reservation exists; refusing to record success.")
        record = {
            **pending,
            "video_id": str(video_id),
            "published_at": self._now().isoformat(),
            "status": "published",
        }
        day = data["days"].setdefault(pending["date"], {"published": []})
        day.setdefault("published", []).append(record)
        history = data.setdefault("published_history", [])
        history.append(record)
        data["published_history"] = history[-1000:]
        data["pending"] = None
        self._save(data)
        self._git_persist_reservation()


def main() -> None:
    """Small CLI for safely resolving an interrupted upload after checking YouTube Studio."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--confirm-published", metavar="VIDEO_ID")
    group.add_argument("--confirm-not-published", action="store_true")
    args = parser.parse_args()

    guard = PublishGuard()
    data = guard._load()
    pending = data.get("pending")
    if not pending:
        raise SystemExit("There is no pending upload to resolve.")
    if args.confirm_published:
        guard.mark_published(args.confirm_published)
        print("Pending reservation marked as published and persisted.")
    else:
        data["pending"] = None
        guard._save(data)
        print("Pending reservation cleared. Use this only after verifying no video was published.")


if __name__ == "__main__":
    main()
