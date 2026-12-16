import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class StoryPreviewTests(unittest.TestCase):
    def test_story_preview_is_four_scenes_and_safe(self):
        source=(ROOT/"story_preview.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        lines=next(node.value for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="LINES" for t in node.targets))
        story=ast.literal_eval(lines)
        self.assertEqual(len(story),4)
        self.assertTrue(all(len(line.split()) <= 10 for line,_ in story))
        self.assertTrue(all(meta.get("caption") for _,meta in story))
        self.assertIn("build_full_video_3d(audios,scenes,output)",source)
        self.assertNotIn("upload_to_youtube",source)
        self.assertNotIn("safe_runner",source)

if __name__=="__main__":
    unittest.main()
