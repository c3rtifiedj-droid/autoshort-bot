import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from publish_guard import PublishGuard, PublishGuardError


class PublishGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.temp.name) / "ledger.json"
        self.env = patch.dict(os.environ, {
            "PUBLISH_TIMEZONE": "America/New_York",
            "MAX_DAILY_POSTS": "99",
            "POSTING_PAUSED": "",
            "GITHUB_ACTIONS": "",
        })
        self.env.start()
        self.guard = PublishGuard(self.ledger)

    def tearDown(self):
        self.env.stop()
        self.temp.cleanup()

    def test_daily_limit_is_never_configurable_above_three(self):
        self.assertEqual(self.guard._max_daily_posts(), 3)

    def test_paused_publishing_is_blocked(self):
        with patch.dict(os.environ, {"POSTING_PAUSED": "true"}):
            with self.assertRaises(PublishGuardError):
                self.guard.ensure_can_start()

    def test_unresolved_reservation_blocks_next_run(self):
        data = self.guard._load()
        data["pending"] = {"title": "Uncertain upload"}
        self.guard._save(data)
        with self.assertRaises(PublishGuardError):
            self.guard.ensure_can_start()

    def test_daily_cap_blocks_fourth_success(self):
        data = self.guard._load()
        data["days"][self.guard._today()] = {
            "published": [{}, {}, {}]
        }
        self.guard._save(data)
        with self.assertRaises(PublishGuardError):
            self.guard.ensure_can_start()

    def test_mark_published_moves_reservation_into_daily_history(self):
        data = self.guard._load()
        data["pending"] = {
            "date": self.guard._today(),
            "title": "Test story",
            "title_key": "test story",
            "video_sha256": "abc",
            "status": "uploading",
        }
        self.guard._save(data)
        self.guard.mark_published("youtube123")
        saved = json.loads(self.ledger.read_text(encoding="utf-8"))
        self.assertIsNone(saved["pending"])
        self.assertEqual(len(saved["days"][self.guard._today()]["published"]), 1)
        self.assertEqual(saved["published_history"][0]["video_id"], "youtube123")


if __name__ == "__main__":
    unittest.main()


class SafeRunnerPreviewTests(unittest.TestCase):
    def test_paused_run_renders_without_uploading_or_running_clipper(self):
        from safe_runner import run_pipeline

        class FakeBot:
            FINAL = Path("final.mp4")
            THUMB_PATH = Path("thumbnail.jpg")

            def __init__(self):
                self.upload_called = False
                self.commands = []
                self.logs = []

            def upload_to_youtube(self, plan):
                self.upload_called = True
                return "unexpected"

            def run(self, command):
                self.commands.append(command)

            def log(self, message):
                self.logs.append(message)

            def main(self):
                self.upload_to_youtube({"title": "Preview story"})
                self.run(["python", "clipper_bot.py", "final.mp4"])
                self.run(["ffmpeg", "-version"])

        class GuardMustNotRun:
            def ensure_can_start(self):
                raise AssertionError("Paused preview must not enter publishing guard.")

        with patch.dict(os.environ, {"POSTING_PAUSED": "true"}):
            bot = FakeBot()
            run_pipeline(bot, GuardMustNotRun())

        self.assertFalse(bot.upload_called)
        self.assertEqual(bot.commands, [["ffmpeg", "-version"]])
        self.assertTrue(any("review artifact" in item for item in bot.logs))

    def test_unpaused_run_uses_publish_guard(self):
        from safe_runner import run_pipeline

        class FakeBot:
            FINAL = Path("final.mp4")
            THUMB_PATH = Path("thumbnail.jpg")

            def __init__(self):
                self.commands = []

            def upload_to_youtube(self, plan):
                return "video123"

            def run(self, command):
                self.commands.append(command)

            def log(self, message):
                pass

            def main(self):
                self.upload_to_youtube({"title": "Test story"})

        class Guard:
            def __init__(self):
                self.events = []

            def ensure_can_start(self):
                self.events.append("check")

            def reserve(self, title, video, thumb):
                self.events.append(("reserve", title))

            def mark_published(self, video_id):
                self.events.append(("published", video_id))

        with patch.dict(os.environ, {"POSTING_PAUSED": "false"}):
            bot = FakeBot()
            guard = Guard()
            run_pipeline(bot, guard)

        self.assertEqual(guard.events, [
            "check", ("reserve", "Test story"), ("published", "video123")
        ])
