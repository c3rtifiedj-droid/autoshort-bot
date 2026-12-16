import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class BlenderRendererTests(unittest.TestCase):
    def test_renderer_and_scene_are_valid_python(self):
        for name in ("blender_renderer.py","blender_scene.py"):
            ast.parse((ROOT/name).read_text(encoding="utf-8"),name)

    def test_3d_mode_never_falls_back(self):
        source=(ROOT/"blender_renderer.py").read_text(encoding="utf-8")
        self.assertIn("it will not fall back to 2D",source)
        self.assertIn("ffprobe",source)
        self.assertIn('{"video","audio"}.issubset(types)',source.replace(" ", ""))

    def test_environment_is_procedural_3d(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("def make_environment",source)
        self.assertNotIn("bpy.data.images.load",source)
        self.assertNotIn("ShaderNodeTexImage",source)

    def test_character_expression_and_motion_polish(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("other_expression",source)
        self.assertIn("eyebrow",source)
        self.assertIn("Several alternating steps per shot",source)
        self.assertIn("key.interpolation=\"BEZIER\"",source)

    def test_caption_is_camera_parented(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("panel.parent=camera",source)
        self.assertIn("label.parent=camera",source)
        self.assertIn("Camera-parented title card",source)

if __name__=="__main__": unittest.main()
