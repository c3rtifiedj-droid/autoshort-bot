#!/usr/bin/env python3
"""Run the existing story pipeline behind fail-closed publishing safeguards."""
from pathlib import Path

from publish_guard import PublishGuard


def main() -> None:
    guard = PublishGuard()
    # Check pause/cap/pending status before spending time or provider quota on a render.
    guard.ensure_can_start()

    import bot  # Imports the existing generator and YouTube uploader.

    original_upload = bot.upload_to_youtube
    original_run = bot.run

    def guarded_upload(plan: dict) -> str:
        guard.reserve(
            plan.get("title", ""),
            bot.FINAL,
            bot.THUMB_PATH,
        )
        try:
            video_id = original_upload(plan)
        except Exception:
            # Keep the reservation. The request may have reached YouTube even if the
            # runner did not receive its response; the next run must not risk a duplicate.
            bot.log("Upload result is uncertain; reservation retained for manual review.")
            raise
        guard.mark_published(video_id)
        return video_id

    def keep_clipper_separate(command: list[str]) -> None:
        if len(command) > 1 and Path(str(command[1])).name == "clipper_bot.py":
            bot.log("Automatic clipping skipped; Shorts remain on the separate manual workflow.")
            return
        original_run(command)

    bot.upload_to_youtube = guarded_upload
    bot.run = keep_clipper_separate
    bot.main()


if __name__ == "__main__":
    main()
