"""Regression tests for the story planner's fixed prompt instructions."""
import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
BOT = ROOT / "bot.py"


class StoryPromptConsistencyTests(unittest.TestCase):
    def test_story_planner_does_not_randomly_swap_prompt_formats(self):
        tree = ast.parse(BOT.read_text(encoding="utf-8"))
        planner = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "generate_plan"
        )
        calls = [
            node for node in ast.walk(planner)
            if isinstance(node, ast.Call)
        ]
        random_choice_calls = [
            node for node in calls
            if isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "random"
            and node.func.attr == "choice"
        ]
        self.assertEqual(
            random_choice_calls,
            [],
            "Story prompt instructions must stay fixed between runs.",
        )
        source = ast.get_source_segment(BOT.read_text(encoding="utf-8"), planner)
        self.assertIn("Choose a fresh premise and narrative structure naturally", source)
        self.assertNotIn("story_formats", source)
        self.assertNotIn("story_format =", source)


if __name__ == "__main__":
    unittest.main()
