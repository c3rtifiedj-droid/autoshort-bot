#!/usr/bin/env python3
"""Run the story pipeline with fail-closed publishing and preview-only mode."""
import os
from pathlib import Path

from publish_guard import PublishGuard


def run_pipeline(bot, guard: PublishGuard) -> None:
    """Render previews while paused; reserve and guard only when publishing is enabled."""
    original_upload = bot.upload_to_youtube
    original_run = bot.run

    def keep_clipper_separate(command: list[str]) -> None:
        if len(command) > 1 and Path(str(command[1])).name == "clipper_bot.py":
            bot.log("Automatic clipping skipped; Shorts remain on the separate preview workflow.")
            return
        original_run(command)

    bot.run = keep_clipper_separate

    paused = os.getenv("POSTING_PAUSED", "true").strip().lower() in {
        "1", "true", "yes", "on"
    }
    if paused:
        # A paused scheduled run may still create a review artifact. It must never
        # reserve a publishing slot, request YouTube credentials, or upload.
        def preview_only_upload(plan: dict) -> str:
            bot.log("Publishing is paused; keeping the rendered video as a review artifact.")
            return ""
        bot.upload_to_youtube = preview_only_upload
        bot.main()
        return

    guard.ensure_can_start()

    def guarded_upload(plan: dict) -> str:
        guard.reserve(plan.get("title", ""), bot.FINAL, bot.THUMB_PATH)
        try:
            video_id = original_upload(plan)
        except Exception:
            # The request may have reached YouTube even if the runner lost its response.
            bot.log("Upload result is uncertain; reservation retained for manual review.")
            raise
        guard.mark_published(video_id)
        return video_id

    bot.upload_to_youtube = guarded_upload
    bot.main()


def main() -> None:
    import bot  # Import only after workflow environment is configured.
    run_pipeline(bot, PublishGuard())


if __name__ == "__main__":
    main()
