import unittest

from scripts.compose_video_prompts import compose_episode_scene_prompts, load_master_prompt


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

    def test_missing_scene_fields_are_rejected(self):
        bad = {"title": "X", "premise": "Y", "character_bible": "Z", "scenes": [{}]}
        with self.assertRaises(ValueError):
            compose_episode_scene_prompts(bad)


if __name__ == "__main__":
    unittest.main()
