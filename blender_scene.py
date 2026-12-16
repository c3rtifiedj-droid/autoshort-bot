#!/usr/bin/env python3
"""Procedural, fully 3D block-world story shot renderer for Blender."""
import argparse, json, math, os, sys
import bpy
from mathutils import Vector

def args_after_separator():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True)
    p.add_argument("--duration", type=float, default=3.5)
    p.add_argument("--scene-json", default="{}")
    return p.parse_args(values)

def mat(name, color, metallic=0.0, roughness=0.72, emission=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    b=m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*color,1); b.inputs["Metallic"].default_value=metallic; b.inputs["Roughness"].default_value=roughness
    if emission:
        key="Emission Color" if "Emission Color" in b.inputs else "Emission"
        if key in b.inputs: b.inputs[key].default_value=(*color,1)
        if "Emission Strength" in b.inputs: b.inputs["Emission Strength"].default_value=emission
    return m

def cube(name, loc, size, material, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o=bpy.context.object; o.name=name; o.dimensions=size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True); o.data.materials.append(material)
    if bevel:
        mod=o.modifiers.new("Rounded block edges","BEVEL"); mod.width=bevel; mod.segments=2
        o.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return o

def sphere(name, loc, scale, material):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=loc)
    o=bpy.context.object; o.name=name; o.scale=scale; o.data.materials.append(material); return o

def look_at(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()

def make_environment(prompt):
    """Create a modeled set from scene text; deliberately no image textures or backdrop planes."""
    p=str(prompt).lower()
    floor=mat("Environment ground",(0.075,0.10,0.15)); wall=mat("Environment walls",(0.12,0.17,0.25))
    trim=mat("Environment trim",(0.95,0.55,0.12),0.15); glass=mat("Blue glass",(0.08,0.38,0.55),0.25,0.2)
    green=mat("Foliage",(0.08,0.34,0.18)); concrete=mat("Concrete",(0.22,0.25,0.30)); wood=mat("Warm wood",(0.34,0.17,0.075))
    cube("Ground platform",(0,1,-0.18),(24,22,0.35),floor)
    if any(k in p for k in ("diner","restaurant","cafe","shop","store")):
        cube("Rear interior wall",(0,4.2,3),(18,.35,6),wall)
        for x in (-6,0,6):
            cube("Shop window",(x,3.98,3.1),(3.3,.06,2.5),glass)
            cube("Window sill",(x,3.88,1.78),(3.5,.22,.12),trim)
        for x in (-4.8,0,4.8): cube("Ceiling light",(x,.4,5.65),(2,1,.08),trim)
        for x in (-3.3,0,3.3):
            cube("Diner counter",(x,.6,1),(2.7,.9,1.8),wood); cube("Countertop",(x,.55,1.95),(2.85,1,.15),trim)
            for dx in (-.7,.7):
                cube("Stool seat",(x+dx,-.8,.72),(.65,.65,.16),trim); cube("Stool stem",(x+dx,-.8,.36),(.12,.12,.6),concrete)
    elif any(k in p for k in ("school","classroom","hallway","locker")):
        cube("School rear wall",(0,4.3,3.2),(20,.4,6.4),wall)
        for x in range(-8,9,2):
            cube("Locker",(x,3.98,1.55),(1.65,.18,2.8),glass,.07)
            cube("Locker handle",(x+.55,3.84,1.55),(.07,.08,.35),trim,.02)
        for x in (-5,0,5): cube("Ceiling light",(x,0,5.8),(2.4,1,.08),trim)
    elif any(k in p for k in ("park","forest","garden","field")):
        grass=mat("Grass",(0.055,.25,.12)); cube("Grass field",(0,2,-.02),(24,22,.18),grass)
        cube("Walking path",(0,-.5,.08),(4.2,18,.12),concrete)
        for x in (-8,-5,5,8):
            for y in (1,6):
                cube("Tree trunk",(x,y,1.3),(.55,.55,2.6),wood); sphere("Tree canopy",(x,y,3.2),(1.45,1.35,1.4),green)
    else:
        cube("City block left",(-8,4.5,3.2),(5,2.2,6.4),wall); cube("City block right",(8,5,4),(5,2.2,8),concrete)
        for x in (-8,8):
            for z in (2.2,4.2,6.2): cube("Building window",(x,3.34,z),(.8,.08,1),glass,.02)
        road=mat("Road asphalt",(.055,.06,.075)); cube("Street road",(0,1.2,.015),(24,18,.12),road,.01)
        for x in (-5,0,5): cube("Road marking",(x,-1.5,.09),(.16,2,.025),trim,.005)
    for x in (-10,10): cube("Side boundary",(x,.5,.65),(.22,18,1.3),concrete)
    return trim

def character(name,x,outfit_rgb,accent_rgb,pose,duration):
    skin=mat(name+" skin",(.72,.49,.34)); clothes=mat(name+" outfit",outfit_rgb); accent=mat(name+" accent",accent_rgb,.12)
    dark=mat(name+" dark",(.025,.035,.055)); eyes=mat(name+" eyes",(.95,.98,1),emission=.08)
    root=bpy.data.objects.new(name+" root",None); bpy.context.collection.objects.link(root); root.location=(x,-.35,0)
    def attach(o):
        o.parent=root; o.matrix_parent_inverse=root.matrix_world.inverted(); return o
    attach(cube(name+" torso",(x,0,1.48),(.92,.52,1),clothes,.09))
    attach(cube(name+" belt",(x,-.28,1.08),(.78,.06,.12),accent,.025))
    attach(cube(name+" head",(x,-.04,2.42),(.84,.66,.78),skin,.10))
    attach(cube(name+" hair",(x,-.04,2.82),(.88,.68,.2),dark,.05))
    for ex in (-.18,.18): attach(cube(name+" eye",(x+ex,-.385,2.48),(.085,.045,.1),eyes,.02))
    mouth=attach(cube(name+" mouth",(x,-.39,2.25),(.17,.045,.055),dark,.015))
    arms=[]; legs=[]
    for side in (-1,1):
        arm=cube(name+" arm",(x+side*.63,-.02,1.52),(.29,.4,.88),clothes,.07); attach(arm); arms.append((arm,side))
        attach(cube(name+" hand",(x+side*.64,-.06,1.02),(.28,.34,.25),skin,.06))
        leg=cube(name+" leg",(x+side*.24,0,.57),(.36,.42,.78),dark,.06); attach(leg); legs.append((leg,side))
        attach(cube(name+" shoe",(x+side*.24,-.14,.12),(.5,.6,.22),accent,.05))
    end=max(2,int(duration*24))
    for obj,side in arms:
        obj.rotation_mode="XYZ"; obj.rotation_euler[1]=side*(.95 if pose in ("shocked","power_up") else .12)
        if pose=="punching" and side==1: obj.rotation_euler[1]=-1.25
        obj.keyframe_insert(data_path="rotation_euler",frame=1); obj.rotation_euler[1]+=.3*side
        obj.keyframe_insert(data_path="rotation_euler",frame=end)
    for obj,side in legs:
        obj.rotation_mode="XYZ"; obj.rotation_euler[1]=.5 if pose=="sitting" else 0
        obj.keyframe_insert(data_path="rotation_euler",frame=1)
        obj.rotation_euler[1]=.65*side if pose in ("walking","running") else (-.18*side if pose=="punching" else (.5 if pose=="sitting" else 0))
        obj.keyframe_insert(data_path="rotation_euler",frame=max(2,end//2))
        obj.rotation_euler[1]=-.65*side if pose in ("walking","running") else (.5 if pose=="sitting" else 0)
        obj.keyframe_insert(data_path="rotation_euler",frame=end)
    if pose in ("walking","running"):
        for frame,z in ((1,0),(max(2,end//2),.10 if pose=="running" else .025),(end,0)):
            root.location.z=z; root.keyframe_insert(data_path="location",frame=frame)
    elif pose in ("shocked","power_up"):
        root.location.z=.12; root.keyframe_insert(data_path="location",frame=1); root.location.z=0; root.keyframe_insert(data_path="location",frame=end); mouth.scale.z=2.4
    elif pose=="knocked_back":
        root.rotation_euler.y=-.2; root.keyframe_insert(data_path="rotation_euler",frame=1); root.rotation_euler.y=.25; root.keyframe_insert(data_path="rotation_euler",frame=end)
    elif pose=="punching":
        for frame,angle in ((1,-.1),(max(2,end//2),-.7),(end,.05)):
            root.rotation_euler.z=angle; root.keyframe_insert(data_path="rotation_euler",frame=frame)
    return root

def main():
    cfg=args_after_separator(); meta=json.loads(cfg.scene_json)
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    make_environment(meta.get("bg_prompt","city street at night"))
    pose=str(meta.get("pose","talking")).lower(); x={"left":-2.4,"center":0.0,"right":2.4}.get(meta.get("x_pos"),0.0)
    character("Hero",x,(.10,.34,.78),(.95,.58,.10),pose,cfg.duration)
    other=meta.get("other_character","none")
    if other in ("friend","bully","boss"):
        outfit=(.08,.55,.45) if other=="friend" else ((.68,.10,.14) if other=="bully" else (.12,.14,.20))
        character(other.title(),2.55 if x<.5 else -2.55,outfit,(.95,.72,.16),meta.get("other_pose","idle"),cfg.duration)
    world=bpy.data.worlds.new("Night sky"); world.use_nodes=True; world.node_tree.nodes["Background"].inputs["Color"].default_value=(.018,.03,.065,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.45; bpy.context.scene.world=world
    bpy.ops.object.light_add(type="AREA",location=(-4,-5,8)); key=bpy.context.object; key.data.energy=1650; key.data.shape="DISK"; key.data.size=7; look_at(key,(0,0,1.5))
    bpy.ops.object.light_add(type="AREA",location=(4,1,5)); rim=bpy.context.object; rim.data.energy=1100; rim.data.color=(.18,.42,1); rim.data.size=5; look_at(rim,(0,0,1.5))
    bpy.ops.object.camera_add(location=(0,-15.5,5)); camera=bpy.context.object; camera.data.lens={"closeup":58,"medium":48}.get(meta.get("camera"),42); look_at(camera,(0,.7,1.55)); bpy.context.scene.camera=camera
    end=max(2,int(cfg.duration*24)); camera.keyframe_insert(data_path="location",frame=1); camera.location.x+=.5; camera.keyframe_insert(data_path="location",frame=end)
    caption=str(meta.get("caption","")).strip()[:48]
    if caption:
        textmat=mat("3D caption",(1,.76,.08),emission=1); bpy.ops.object.text_add(location=(0,-1.1,.28),rotation=(math.radians(90),0,0))
        label=bpy.context.object; label.name="3D scene caption"; label.data.body=caption.upper(); label.data.align_x="CENTER"; label.data.size=.36; label.data.extrude=.012; label.data.materials.append(textmat)
    if meta.get("fx") in ("energy_aura","sparks"):
        glow=mat("Power effect",(.12,.55,1),emission=3)
        for i in range(12):
            a=math.tau*i/12; orb=sphere("Floating energy orb",(x+math.cos(a)*1.2,-.55,1.8+math.sin(a)*1.2),(.075,)*3,glow)
            orb.keyframe_insert(data_path="location",frame=1); orb.location.z+=.35; orb.keyframe_insert(data_path="location",frame=end)
    s=bpy.context.scene; s.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version>=(4,2,0) else "BLENDER_EEVEE"
    s.render.resolution_x=1280; s.render.resolution_y=720; s.render.resolution_percentage=100; s.render.fps=24
    s.frame_start=1; s.frame_end=max(48,end); s.render.image_settings.file_format="FFMPEG"; s.render.ffmpeg.format="MPEG4"
    s.render.ffmpeg.codec="H264"; s.render.ffmpeg.constant_rate_factor="MEDIUM"; s.render.filepath=os.path.abspath(cfg.output)
    s.render.use_file_extension=True; s.view_settings.view_transform="Standard"; s.render.film_transparent=False
    s.render.threads_mode="FIXED"; s.render.threads=max(1,min(8,os.cpu_count() or 2)); bpy.ops.render.render(animation=True)

if __name__=="__main__": main()
