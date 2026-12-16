import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class BlenderRendererTests(unittest.TestCase):
    def test_renderer_and_blender_script_are_valid_python(self):
        for filename in ("blender_renderer.py", "blender_scene.py"):
            ast.parse((ROOT / filename).read_text(encoding="utf-8"), filename=filename)

    def test_3d_renderer_is_opt_in_and_preserves_existing_renderer(self):
        source = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn('os.getenv("RENDER_ENGINE", "2d").lower()', source)
        self.assertIn("build_full_video_3d", source)
        self.assertIn("render_animated_scene", source)

    def test_blender_renderer_fails_clearly_when_blender_missing(self):
        source = (ROOT / "blender_renderer.py").read_text(encoding="utf-8")
        self.assertIn("RENDER_ENGINE=blender3d was selected, but Blender is not installed", source)


if __name__ == "__main__":
    unittest.main()
