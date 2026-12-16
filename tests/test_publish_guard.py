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
