import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class StoryPreviewTests(unittest.TestCase):
    def test_story_preview_has_four_narrated_scenes_and_never_publishes(self):
        source=(ROOT/"scripts/render_story_preview.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        values={}
        for node in tree.body:
            if isinstance(node,ast.Assign):
                for target in node.targets:
                    if isinstance(target,ast.Name) and target.id in {"SCENES","NARRATION"}:
                        values[target.id]=ast.literal_eval(node.value)
        self.assertEqual(len(values["SCENES"]),4)
        self.assertEqual(len(values["NARRATION"]),4)
        self.assertTrue(all(scene.get("caption") for scene in values["SCENES"]))
        self.assertIn("build_full_video_3d(audios, SCENES, FINAL)",source)
        self.assertNotIn("upload_to_youtube",source)
        self.assertNotIn("safe_runner",source)

if __name__=="__main__":
    unittest.main()
