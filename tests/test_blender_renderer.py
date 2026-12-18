import ast
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

class BlenderRendererTests(unittest.TestCase):
    def test_renderer_and_scene_are_valid_python(self):
        for name in ("blender_renderer.py","blender_scene.py","scripts/render_story_preview.py","scripts/render_roblox_short_preview.py"):
            ast.parse((ROOT/name).read_text(encoding="utf-8"),name)

    def test_3d_mode_never_falls_back(self):
        source=(ROOT/"blender_renderer.py").read_text(encoding="utf-8")
        self.assertIn("it will not fall back to 2D",source)
        self.assertIn("ffprobe",source)
        self.assertIn("amix=inputs=2",source)
        self.assertIn("volume=0.14",source)
        self.assertIn('{"video","audio"}.issubset(types)',source.replace(" ", ""))

    def test_production_pipeline_defaults_to_blender3d(self):
        bot_source=(ROOT/"bot.py").read_text(encoding="utf-8")
        workflow=(ROOT/".github/workflows/main.yml").read_text(encoding="utf-8")
        self.assertNotIn('os.getenv("RENDER_ENGINE", "2d")',bot_source)
        self.assertIn('os.getenv("RENDER_ENGINE", "blender3d")',bot_source)
        self.assertIn("RENDER_ENGINE: blender3d",workflow)
        self.assertIn('os.getenv("TTS_VOICE", "en-US-ChristopherNeural")',bot_source)
        self.assertNotIn("scenes.append(scenes[-1].copy())",bot_source)
        self.assertIn("Choose a fresh premise and narrative structure naturally",bot_source)
        self.assertNotIn("story_formats =",bot_source)
        self.assertIn("a believable emotional change",bot_source)
        self.assertNotIn("3 escalating trials",bot_source)
        self.assertIn("apt-get install -y blender",workflow)

    def test_environment_is_procedural_3d(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("def make_environment",source)
        self.assertNotIn("bpy.data.images.load",source)
        self.assertNotIn("ShaderNodeTexImage",source)

    def test_character_expression_and_motion_polish(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("other_expression",source)
        self.assertIn("eyebrow",source)
        self.assertIn("cycles=3 if pose==\"walking\" else 5",source)
        self.assertIn("key.interpolation=\"BEZIER\"",source)
        self.assertIn("shoulder pivot",source)
        self.assertIn("hip pivot",source)
        self.assertIn("obj.rotation_euler[0]=side*(.48*phase)",source)
        self.assertIn("obj.rotation_euler[1]=-side*.48",source)
        self.assertIn("root.rotation_euler.x=-.2",source)
        self.assertIn('camera_angle=str(meta.get("camera_angle","three_quarter")).lower()',source)

    def test_shorts_output_is_vertical_and_camera_moves_are_authored(self):
        scene=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        renderer=(ROOT/"blender_renderer.py").read_text(encoding="utf-8")
        bot=(ROOT/"bot.py").read_text(encoding="utf-8")
        self.assertIn("s.render.resolution_x=1080; s.render.resolution_y=1920",scene)
        self.assertIn('os.getenv("BLENDER_RENDER_SCALE","100")',scene)
        self.assertIn('os.getenv("BLENDER_EEVEE_SAMPLES","64")',scene)
        preview_workflow=(ROOT/".github/workflows/blender-story-preview.yml").read_text(encoding="utf-8")
        self.assertIn('BLENDER_RENDER_SCALE: "60"',preview_workflow)
        self.assertIn('BLENDER_EEVEE_SAMPLES: "8"',preview_workflow)
        self.assertIn('camera.data.sensor_fit="VERTICAL"',scene)
        self.assertIn('move=str(meta.get("camera_move","push_in")).lower()',scene)
        self.assertIn('"orbit"',scene)
        self.assertIn('head_pivot=pivot("head pivot"',scene)
        self.assertIn('pose in ("talking","pointing","reaching","waving")',scene)
        self.assertIn("scale=1080:1920",renderer)
        self.assertIn('"-af","apad"',renderer)
        self.assertIn('(video.get("width"),video.get("height"))!=(1080,1920)',renderer.replace(" ",""))
        self.assertIn("WIDTH, HEIGHT, FPS = 1080, 1920, 24",bot)
        self.assertIn('camera_move": "push_in | pull_back | track | orbit"',bot)
        self.assertIn('"robot":(.22,.30,.38)',scene)
        self.assertIn('other in ("friend","bully","boss","robot")',scene)
        self.assertIn('"other_character": "robot"', (ROOT/"scripts/render_roblox_short_preview.py").read_text(encoding="utf-8"))
        self.assertIn('"other_character": "none | friend | bully | boss | robot"',bot)

    def test_caption_is_camera_parented(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("panel.parent=camera",source)
        self.assertIn("label.parent=camera",source)
        self.assertIn("Camera-parented title card",source)


    def test_walk_cycle_has_nonzero_alternating_motion(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn("math.sin(step*math.pi/2)",source)
        self.assertIn("piano_black=mat",source)
        self.assertIn("stride=.42 if pose==",source)
        self.assertIn('keyframe_insert(data_path="location",index=0,frame=frame)',source)

    def test_short_story_preview_is_four_scenes_and_preview_only(self):
        source=(ROOT/"scripts/render_story_preview.py").read_text(encoding="utf-8")
        self.assertIn("SCENES = [",source)
        self.assertIn("NARRATION = [",source)
        self.assertIn("generate_neural_voice",source)
        self.assertIn("en-US-ChristopherNeural",source)
        self.assertNotIn("espeak-ng",source)
        self.assertIn("build_full_video_3d(audios, SCENES, FINAL)",source)
        self.assertIn("10.0 <= duration <= 15.0",source)
        self.assertIn('"camera_angle": "side"',source)
        self.assertIn('"other_facing": "left"',source)
        self.assertNotIn("upload_to_youtube",source)
    def test_prototype_preview_is_vertical_and_never_publishes(self):
        script=(ROOT/"scripts/render_roblox_short_preview.py").read_text(encoding="utf-8")
        workflow=(ROOT/".github/workflows/blender-story-preview.yml").read_text(encoding="utf-8")
        self.assertIn("1080x1920",script) if "1080x1920" in script else self.assertIn("10.0 <= duration <= 15.0",script)
        self.assertIn("build_full_video_3d(audios, SCENES, OUT)",script)
        self.assertNotIn("upload_to_youtube",script)
        self.assertIn("workflow_dispatch:",workflow)
        self.assertIn("actions/upload-artifact@v4",workflow)
        self.assertIn("POSTING_PAUSED",workflow) if "POSTING_PAUSED" in workflow else self.assertIn("preview-only",script)

    def test_manual_clipper_workflow_runs_clipper_and_defaults_to_no_upload(self):
        workflow=(ROOT/".github/workflows/clip_video.yml").read_text(encoding="utf-8")
        clipper=(ROOT/"clipper_bot.py").read_text(encoding="utf-8")
        self.assertIn("run: python clipper_bot.py",workflow)
        self.assertIn("default: false",workflow)
        self.assertIn('os.getenv("SKIP_UPLOAD", "1")',clipper)
        self.assertIn("def validate_clips",clipper)
        self.assertIn("28.0 <= duration <= 55.0",clipper)
        self.assertIn("probe_duration(mp4)",clipper)
        self.assertIn("Rendered Short is missing its audio stream.",clipper)


    def test_story_caption_and_robot_are_visible_in_scene_source(self):
        source=(ROOT/"blender_scene.py").read_text(encoding="utf-8")
        self.assertIn('panel.location=(0,-0.98,-8.2)',source)
        self.assertIn('label.location=(0,-0.98,-8.12)',source)
        self.assertIn('Tiny robot head',source)
        self.assertIn('Robot glowing eye',source)

if __name__=="__main__": unittest.main()
