"""Regression tests for the scheduled preview workflow's safety boundary."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "main.yml"


class ScheduledWorkflowSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = WORKFLOW.read_text(encoding="utf-8")

    def test_scheduled_job_is_hard_paused(self):
        self.assertIn('POSTING_PAUSED: "true"', self.source)

    def test_scheduled_job_uses_preview_safe_runner(self):
        self.assertIn("run: python safe_runner.py", self.source)
        self.assertIn("RENDER_ENGINE: blender3d", self.source)

    def test_paused_job_does_not_receive_upload_or_unused_provider_secrets(self):
        for secret in (
            "YT_CLIENT_ID",
            "YT_CLIENT_SECRET",
            "YT_REFRESH_TOKEN",
            "CF_ACCOUNT_ID",
            "CF_API_TOKEN",
            "HF_TOKEN",
        ):
            with self.subTest(secret=secret):
                self.assertNotIn(f"secrets.{secret}", self.source)


if __name__ == "__main__":
    unittest.main()
