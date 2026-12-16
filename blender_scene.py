#!/usr/bin/env python3
"""Blender background script: render one expressive, blocky 3D story shot."""
import argparse
import json
import math
import os

import bpy
from mathutils import Vector


def args_after_separator():
    import sys
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--background", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--duration", type=float, default=3.5)
    parser.add_argument("--scene-json", default="{}")
    return parser.parse_args(values)


def material(name, color, metallic=0.0, roughness=0.75, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def cube(name, location, scale, mat, bevel=0.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Soft block edges", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")
    return obj


def look_at(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_background(path):
    image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    mat = bpy.data.materials.new("Painted environment")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image
    links.new(tex.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs[0], out.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 3.2, 4.0), rotation=(math.radians(90), 0, 0))
    plane = bpy.context.object
    plane.name = "Environment backdrop"
    plane.scale = (8.3, 4.7, 1)
    plane.data.materials.append(mat)


def add_character(name, x, outfit, accent, pose, duration, is_secondary=False):
    skin = material(name + " skin", (0.78, 0.57, 0.40))
    clothes = material(name + " outfit", outfit)
    trim = material(name + " accent", accent, metallic=0.12)
    dark = material(name + " shoes", (0.035, 0.045, 0.065))
    white = material(name + " eyes", (0.96, 0.98, 1.0), emission=0.08)
    root = bpy.data.objects.new(name + " motion root", None)
    bpy.context.collection.objects.link(root)
    root.location = (x, -0.2, 0)
    root.empty_display_type = "PLAIN_AXES"

    parts = []
    parts.append(cube(name+" torso", (x, 0, 1.45), (0.92, 0.48, 1.05), clothes, 0.1))
    parts.append(cube(name+" jacket panel", (x, -0.255, 1.45), (0.14, 0.035, 0.82), trim, 0.025))
    parts.append(cube(name+" head", (x, -0.015, 2.42), (0.82, 0.62, 0.78), skin, 0.11))
    # Hair cap and simple expressive face, all facing the camera at negative Y.
    parts.append(cube(name+" hair", (x, -0.02, 2.81), (0.86, 0.65, 0.19), dark, 0.06))
    for eye_dx in (-0.17, 0.17):
        parts.append(cube(name+" eye", (x+eye_dx, -0.337, 2.48), (0.075, 0.035, 0.09), white, 0.025))
    mouth = cube(name+" mouth", (x, -0.345, 2.27), (0.16, 0.035, 0.045), dark, 0.015)
    parts.append(mouth)

    limbs = []
    for side in (-1, 1):
        arm = cube(name+" arm", (x+side*0.62, -0.01, 1.52), (0.28, 0.36, 0.92), clothes, 0.08)
        arm.rotation_euler[1] = side * -0.10
        hand = cube(name+" hand", (x+side*0.64, -0.03, 1.03), (0.26, 0.31, 0.25), skin, 0.08)
        leg = cube(name+" leg", (x+side*0.24, 0, 0.58), (0.34, 0.4, 0.82), dark, 0.07)
        shoe = cube(name+" shoe", (x+side*0.24, -0.12, 0.13), (0.48, 0.58, 0.22), trim, 0.06)
        limbs.extend([(arm, side), (hand, side), (leg, side), (shoe, side)])
        parts.extend([arm, hand, leg, shoe])

    for obj in parts:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()

    start = 1
    end = max(2, int(duration * 24))
    root.keyframe_insert(data_path="location", frame=start)
    root.location.x = x + (0.45 if pose in ("walking", "running") else 0.08)
    root.location.z = 0.08 if pose in ("shocked", "power_up") else 0
    root.keyframe_insert(data_path="location", frame=end)
    root.location = (x, -0.2, 0)
    root.keyframe_insert(data_path="location", frame=max(2, end//2))

    for arm, side in limbs:
        if "arm" not in arm.name:
            continue
        arm.rotation_mode = "XYZ"
        arm.rotation_euler[1] = side * (-0.95 if pose in ("shocked", "power_up") else (0.85 if pose == "talking" and side == 1 else 0.12))
        arm.keyframe_insert(data_path="rotation_euler", frame=1)
        arm.rotation_euler[1] += 0.22 * side
        arm.keyframe_insert(data_path="rotation_euler", frame=end)
    if pose in ("shocked", "power_up"):
        mouth.scale.z = 2.5
    if pose == "sitting":
        for obj in parts:
            if "leg" in obj.name:
                obj.rotation_euler[1] = 0.45
    return root


def main():
    cfg = args_after_separator()
    meta = json.loads(cfg.scene_json)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    add_background(cfg.background)

    floor_mat = material("Stage floor", (0.045, 0.06, 0.09))
    cube("Stage floor", (0, 0.6, -0.12), (18, 12, 0.2), floor_mat, 0.02)

    pose = str(meta.get("pose", "talking"))
    x_pos = {"left": -2.3, "center": 0.0, "right": 2.3}.get(meta.get("x_pos"), 0.0)
    hero = add_character("Hero", x_pos, (0.12, 0.43, 0.82), (0.95, 0.62, 0.12), pose, cfg.duration)
    if meta.get("other_character") in ("friend", "bully", "boss"):
        kind = meta["other_character"]
        outfit = (0.12, 0.62, 0.52) if kind == "friend" else ((0.72, 0.12, 0.16) if kind == "bully" else (0.16, 0.18, 0.24))
        add_character(kind.title(), 2.5 if x_pos < 0.5 else -2.5, outfit, (0.95, 0.78, 0.22), meta.get("other_pose", "idle"), cfg.duration, True)

    # Atmospheric lighting and a subtle moving camera.
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.color = (0.025, 0.035, 0.06)
    bpy.ops.object.light_add(type="AREA", location=(-4, -5, 8))
    key = bpy.context.object
    key.data.energy = 1450
    key.data.shape = "DISK"
    key.data.size = 7
    look_at(key, (0, 0, 1.5))
    bpy.ops.object.light_add(type="AREA", location=(4, 1, 5))
    rim = bpy.context.object
    rim.data.energy = 950
    rim.data.color = (0.22, 0.48, 1.0)
    rim.data.size = 5
    look_at(rim, (0, 0, 1.6))

    bpy.ops.object.camera_add(location=(0, -15.5, 5.1))
    camera = bpy.context.object
    look_at(camera, (0, 0, 1.65))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 10.6
    bpy.context.scene.camera = camera
    camera.location.x = -0.25
    camera.keyframe_insert(data_path="location", frame=1)
    camera.location.x = 0.25
    camera.keyframe_insert(data_path="location", frame=max(2, int(cfg.duration*24)))

    caption = str(meta.get("caption", "")).strip()[:48]
    if caption:
        text_mat = material("Caption glow", (1.0, 0.78, 0.08), emission=1.2)
        bpy.ops.object.text_add(location=(-4.5, -1.6, 0.55), rotation=(math.radians(90), 0, 0))
        label = bpy.context.object
        label.name = "Scene caption"
        label.data.body = caption.upper()
        label.data.align_x = "CENTER"
        label.data.size = 0.52
        label.data.extrude = 0.006
        label.data.materials.append(text_mat)

    if meta.get("fx") in ("energy_aura", "sparks"):
        glow = material("Power glow", (0.15, 0.65, 1.0), emission=3.0)
        for i in range(10):
            angle = math.tau * i / 10
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.07,
                location=(x_pos+math.cos(angle)*1.2, -0.5, 1.8+math.sin(angle)*1.2))
            bpy.context.object.data.materials.append(glow)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT" if bpy.app.version >= (4, 2, 0) else "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.fps = 24
    scene.frame_start = 1
    scene.frame_end = max(48, int(cfg.duration * scene.render.fps))
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = os.path.splitext(os.path.abspath(cfg.output))[0]
    scene.render.use_file_extension = True
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, min(8, os.cpu_count() or 2))
    bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    main()
