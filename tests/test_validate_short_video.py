import unittest

from scripts.validate_short_video import (
    require_valid_short_video_metadata,
    validate_short_video_metadata,
)


class ShortVideoValidationTests(unittest.TestCase):
    def valid_probe(self):
        return {
            "streams": [
                {"codec_type": "video", "width": 1080, "height": 1920},
                {"codec_type": "audio"},
            ],
            "format": {"duration": "12.5"},
        }

    def test_accepts_valid_portrait_short_with_audio(self):
        self.assertEqual(validate_short_video_metadata(self.valid_probe()), [])
        require_valid_short_video_metadata(self.valid_probe())

    def test_rejects_missing_video_stream(self):
        probe = self.valid_probe()
        probe["streams"] = [{"codec_type": "audio"}]
        self.assertIn("No video stream", " ".join(validate_short_video_metadata(probe)))

    def test_rejects_missing_audio_stream(self):
        probe = self.valid_probe()
        probe["streams"] = probe["streams"][:1]
        self.assertIn("No audio stream", " ".join(validate_short_video_metadata(probe)))

    def test_rejects_landscape_output(self):
        probe = self.valid_probe()
        probe["streams"][0].update(width=1920, height=1080)
        self.assertIn("portrait", " ".join(validate_short_video_metadata(probe)))

    def test_rejects_duration_outside_target(self):
        probe = self.valid_probe()
        probe["format"]["duration"] = "18"
        self.assertIn("9-15 seconds", " ".join(validate_short_video_metadata(probe)))

    def test_rejects_non_finite_duration(self):
        for duration in ("nan", "inf", "-inf"):
            with self.subTest(duration=duration):
                probe = self.valid_probe()
                probe["format"]["duration"] = duration
                self.assertIn("finite number", " ".join(validate_short_video_metadata(probe)))

    def test_rejects_missing_dimensions(self):
        probe = self.valid_probe()
        probe["streams"][0].pop("width")
        self.assertIn("width and height", " ".join(validate_short_video_metadata(probe)))

    def test_raise_helper_includes_failure_reason(self):
        with self.assertRaisesRegex(ValueError, "validation failed"):
            require_valid_short_video_metadata({"streams": [], "format": {"duration": "12"}})


if __name__ == "__main__":
    unittest.main()
