import unittest

from scripts.compose_video_prompts import (
    compose_episode_scene_prompts,
    compose_legacy_episode_scene_prompts,
    compose_three_beat_microstory_prompts,
    load_master_prompt,
)


class MasterPromptTests(unittest.TestCase):
    def test_master_prompt_is_stable_across_different_stories(self):
        first = {
            "title": "The Missing Trophy",
            "premise": "A student discovers the school trophy vanished.",
            "character_bible": "Maya: purple hoodie; Leo: green jacket.",
            "scenes": [{
                "location": "School hallway with blue lockers",
                "action": "Maya notices the empty trophy case and calls Leo over.",
                "emotional_beat": "Confusion turning to suspicion",
                "camera": "Medium over-the-shoulder push-in",
                "continuity": "Maya enters from frame left; Leo stands by the lockers.",
            }],
        }
        second = {
            "title": "The Last Train",
            "premise": "Two friends try to stop a train leaving without its passengers.",
            "character_bible": "Nia: orange cap; Ben: blue varsity jacket.",
            "scenes": [{
                "location": "Underground station platform",
                "action": "Nia spots the closing doors and waves Ben toward the emergency stop.",
                "emotional_beat": "Urgency and teamwork",
                "camera": "Wide side tracking shot",
                "continuity": "Nia is near the platform sign; Ben approaches from frame right.",
            }],
        }
        a = compose_episode_scene_prompts(first)[0]
        b = compose_episode_scene_prompts(second)[0]
        master = load_master_prompt()
        self.assertTrue(a.startswith(master))
        self.assertTrue(b.startswith(master))
        self.assertEqual(a[:len(master)], b[:len(master)])
        self.assertNotEqual(a, b)
        self.assertIn("The Missing Trophy", a)
        self.assertIn("The Last Train", b)

    def test_legacy_bot_schema_is_adapted_and_keeps_direction(self):
        episode = {
            "title": "The Lost Badge",
            "premise": "A student searches for a badge before the school assembly.",
            "character_bible": "Ari wears a red cap; Jo wears a green jacket.",
            "scenes": [{
                "narration": "Ari spots the badge beneath a bench and points toward it.",
                "caption": "THERE IT IS",
                "bg_prompt": "Detailed school hallway with lockers and a wooden bench",
                "pose": "pointing",
                "expression": "shocked",
                "x_pos": "left",
                "facing": "right",
                "camera_angle": "over_shoulder",
                "camera": "closeup",
                "camera_move": "push_in",
                "other_character": "friend",
                "other_pose": "running",
            }],
        }
        prompt = compose_legacy_episode_scene_prompts(episode)[0]
        self.assertIn("Detailed school hallway", prompt)
        self.assertIn("Ari spots the badge", prompt)
        self.assertIn("over shoulder", prompt)
        self.assertIn("facing: right", prompt)
        self.assertIn("friend character performs running", prompt)

    def test_legacy_schema_rejects_missing_required_story_data(self):
        with self.assertRaises(ValueError):
            compose_legacy_episode_scene_prompts({"title": "X", "scenes": [{}]})

    def test_missing_explicit_scene_fields_are_rejected(self):
        bad = {"title": "X", "premise": "Y", "character_bible": "Z", "scenes": [{}]}
        with self.assertRaises(ValueError):
            compose_episode_scene_prompts(bad)


    def test_three_beat_microstory_is_bounded_and_keeps_master_prefix(self):
        story = {
            "title": "The Vanishing Lunch",
            "premise": "A student follows a trail of floating crumbs to find a missing lunchbox.",
            "character_bible": "Kai: yellow hoodie and square glasses; Pip: tiny blue bird.",
            "scenes": [
                {"location": "School cafeteria", "action": "Kai sees crumbs floating above an empty lunch table.", "emotional_beat": "Surprise", "camera": "Tight push-in", "continuity": "Kai is centered."},
                {"location": "School cafeteria", "action": "Kai follows the crumbs as Pip peeks from behind a lunch tray.", "emotional_beat": "Curiosity", "camera": "Low tracking shot", "continuity": "Keep Kai and Pip close together in the center."},
                {"location": "School cafeteria", "action": "Pip drops the lunchbox from a shelf and Kai catches it.", "emotional_beat": "Relief and delight", "camera": "Close-up reveal", "continuity": "Same designs and central framing."},
            ],
        }
        prompts = compose_three_beat_microstory_prompts(story)
        master = load_master_prompt()
        self.assertEqual(len(prompts), 3)
        self.assertTrue(all(prompt.startswith(master) for prompt in prompts))
        self.assertIn("Surprise", prompts[0])
        self.assertIn("Curiosity", prompts[1])
        self.assertIn("Relief and delight", prompts[2])
        self.assertIn("VERTICAL CROP SAFETY", prompts[0])
        self.assertIn("narrow central crop", prompts[2])

    def test_three_beat_microstory_rejects_full_episode_scene_count(self):
        story = {
            "title": "Too Long", "premise": "A test", "character_bible": "A character",
            "scenes": [{}] * 48,
        }
        with self.assertRaisesRegex(ValueError, "exactly 3 beats"):
            compose_three_beat_microstory_prompts(story)


    def test_three_beat_microstory_rejects_location_changes(self):
        story = {
            "title": "Location Jump", "premise": "A short test",
            "character_bible": "Kai wears a yellow hoodie.",
            "scenes": [
                {"location": "School cafeteria", "action": "Kai finds a clue.", "emotional_beat": "Surprise", "camera": "Close-up", "continuity": "Centered."},
                {"location": "School cafeteria", "action": "Kai follows it.", "emotional_beat": "Curiosity", "camera": "Tracking", "continuity": "Centered."},
                {"location": "School roof", "action": "Kai finds the answer.", "emotional_beat": "Relief", "camera": "Close-up", "continuity": "Centered."},
            ],
        }
        with self.assertRaisesRegex(ValueError, "one consistent location"):
            compose_three_beat_microstory_prompts(story)


if __name__ == "__main__":
    unittest.main()
