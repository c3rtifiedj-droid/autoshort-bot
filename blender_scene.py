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
    trim=mat("Environment trim",(0.95,0.55,0.12),0.15); glass=mat("Blue glass",(0.08,0.38,0.55),0.25,0.2); piano_black=mat("Piano black",(.025,.035,.055))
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
    elif any(k in p for k in ("music room","band room","music classroom")):
        cube("Music room rear wall",(0,4.3,3.2),(20,.4,6.4),wall)
        for x in (-6,-3,0,3,6):
            cube("Acoustic wall panel",(x,4.05,3.1),(1.5,.08,2.4),glass,.04)
        cube("Music stage",(0,1.8,.18),(11,4,.36),wood,.08)
        cube("Keyboard body",(-2,.4,1.18),(3.2,.8,.38),piano_black,.05)
        for i in range(21):
            cube("Keyboard white key",(-3.38+i*.138,-.04,1.42),(.13,.42,.09),mat("Ivory key",(.92,.92,.88)),.01)
        for i in (1,2,4,5,6,8,9,11,12,13,15,16,18,19):
            cube("Keyboard black key",(-3.38+i*.138,-.20,1.49),(.075,.22,.10),piano_black,.008)
        for x in (-6,5):
            cube("Music speaker",(x,2.8,1.45),(1.1,.65,2.3),piano_black,.06)
            sphere("Speaker cone",(x,2.43,1.7),(.32,.08,.32),trim)
        # Small friendly robot, visibly present when the narration introduces it.
        robot_body=mat("Robot enamel",(.18,.28,.38),.55,.28)
        robot_glow=mat("Robot cyan lights",(.08,.85,1),.15,.2,2.2)
        cube("Tiny robot body",(1.25,.15,1.0),(.72,.55,.82),robot_body,.10)
        cube("Tiny robot head",(1.25,.10,1.72),(.82,.62,.62),robot_body,.12)
        for ex in (.98,1.52):
            sphere("Robot glowing eye",(ex,-.225,1.78),(.085,.045,.085),robot_glow)
        cube("Robot mouth",(1.25,-.235,1.53),(.20,.045,.045),trim,.015)
        cube("Robot antenna",(1.25,.10,2.12),(.07,.07,.30),robot_body,.025)
        sphere("Robot antenna light",(1.25,.10,2.30),(.12,.12,.12),robot_glow)
        for side in (-1,1):
            cube("Robot arm",(1.25+side*.48,.12,1.05),(.18,.22,.62),robot_body,.05)
            sphere("Robot hand",(1.25+side*.48,.10,.72),(.14,.14,.14),robot_glow)
    elif any(k in p for k in ("school","classroom","hallway","locker")):
        cube("School rear wall",(0,4.3,3.2),(20,.4,6.4),wall)
        for x in range(-8,9,2):
            cube("Locker",(x,3.98,1.55),(1.65,.18,2.8),glass,.07)
            cube("Locker handle",(x+.55,3.84,1.55),(.07,.08,.35),trim,.02)
        for x in (-5,0,5): cube("Ceiling light",(x,0,5.8),(2.4,1,.08),trim)
    elif any(k in p for k in ("bedroom","bed room","house","home","apartment")):
        cube("Bedroom back wall",(0,4.2,3),(18,.35,6),wall)
        cube("Bedroom window",(0,3.98,3.6),(4,.08,2.5),glass,.04)
        cube("Window frame top",(0,3.9,4.9),(4.3,.16,.12),trim)
        cube("Bed frame",(-3,.7,.48),(4.2,3,.55),wood,.12)
        cube("Mattress",(-3,.45,.86),(4.05,2.85,.38),mat("Soft mattress",(.62,.68,.78)),.12)
        cube("Pillow",(-4,.0,1.12),(1.15,.8,.22),mat("Pillow fabric",(.9,.9,.86)),.12)
        cube("Bedside table",(1.2,.8,.75),(1.15,1,.95),wood,.08)
        cube("Bedside lamp base",(1.2,.8,1.28),(.42,.42,.12),trim)
        sphere("Bedside lamp shade",(1.2,.8,1.68),(.38,.38,.42),trim)
        cube("Wardrobe",(5,3.1,1.7),(2.2,.75,3.4),wood,.08)
        for x in (4.45,5.55): cube("Wardrobe handle",(x,2.68,1.7),(.06,.08,.38),trim,.02)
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

def character(name,x,outfit_rgb,accent_rgb,pose,duration,expression=None,facing="camera"):
    """Build a distinct block avatar with shoulder/hip pivots and readable actions."""
    identity=str(name).lower()
    expression=str(expression or pose).lower()
    skin_rgb={"hero":(.68,.43,.29),"friend":(.88,.66,.48),"bully":(.48,.29,.20),"boss":(.72,.57,.43),"robot":(.22,.30,.38)}.get(identity,(.72,.49,.34))
    hair_rgb={"hero":(.035,.025,.02),"friend":(.24,.10,.035),"bully":(.88,.63,.18),"boss":(.28,.30,.34),"robot":(.08,.12,.16)}.get(identity,(.08,.06,.05))
    skin=mat(name+" skin",skin_rgb); clothes=mat(name+" outfit",outfit_rgb)
    accent=mat(name+" accent",accent_rgb,.12); hair=mat(name+" hair",hair_rgb)
    dark=mat(name+" dark",(.025,.035,.055)); eyes=mat(name+" eyes",(.18,.92,1),emission=1.4) if identity=="robot" else mat(name+" eyes",(.95,.98,1),emission=.08)
    root=bpy.data.objects.new(name+" root",None); bpy.context.collection.objects.link(root)
    root.location=(x,-.35,0)
    root.rotation_euler.z={"camera":0.0,"left":-math.pi/2,"right":math.pi/2,"away":math.pi,"three_quarter":math.pi/4}.get(str(facing).lower(),0.0)

    def attach(obj):
        obj.parent=root
        obj.matrix_parent_inverse=root.matrix_world.inverted()
        return obj

    def pivot(label,location):
        obj=bpy.data.objects.new(name+" "+label,None)
        bpy.context.collection.objects.link(obj)
        obj.location=location
        attach(obj)
        return obj

    head_pivot=pivot("head pivot",(x,-.04,2.42))
    def attach_head(obj):
        obj.parent=head_pivot
        obj.matrix_parent_inverse=head_pivot.matrix_world.inverted()
        return obj

    attach(cube(name+" torso",(x,0,1.48),(.92,.52,1),clothes,.09))
    attach(cube(name+" belt",(x,-.28,1.08),(.78,.06,.12),accent,.025))
    attach_head(cube(name+" head",(x,-.04,2.42),(.84,.66,.78),skin,.10))
    if identity=="robot":
        # Mechanical silhouette: no hair or human skin, with a lit face and chest.
        attach_head(cube(name+" robot forehead plate",(x,-.405,2.68),(.62,.055,.12),accent,.025))
        for dx in (-.48,.48):
            attach_head(cube(name+" robot ear bolt",(x+dx,-.02,2.43),(.16,.22,.20),accent,.035))
        attach_head(cube(name+" robot antenna",(x,-.02,3.02),(.075,.075,.30),accent,.02))
        attach_head(sphere(name+" robot antenna light",(x,-.02,3.19),(.12,.12,.12),eyes))
        attach(cube(name+" robot chest screen",(x,-.285,1.62),(.48,.055,.38),dark,.04))
        attach(cube(name+" robot chest light",(x,-.325,1.66),(.24,.025,.09),eyes,.015))
    elif identity=="bully":
        attach_head(cube(name+" spiked hair",(x,-.04,2.88),(.94,.70,.28),hair,.04))
        for dx in (-.30,0,.30):
            attach_head(cube(name+" hair spike",(x+dx,-.04,3.08),(.20,.48,.32),hair,.025))
    elif identity=="friend":
        attach_head(cube(name+" swept hair",(x,-.02,2.84),(.92,.70,.25),hair,.09))
        attach_head(cube(name+" side fringe",(x-.30,-.39,2.70),(.28,.12,.35),hair,.04))
        attach(cube(name+" backpack",(x,.30,1.55),(.70,.25,.78),mat(name+" backpack",(.16,.12,.09)),.07))
    elif identity=="boss":
        attach_head(cube(name+" formal hair",(x,-.04,2.82),(.88,.68,.18),hair,.035))
        attach_head(cube(name+" glasses",(x,-.425,2.48),(.62,.055,.10),accent,.025))
    else:
        attach_head(cube(name+" hair",(x,-.04,2.82),(.88,.68,.2),hair,.05))
        attach(cube(name+" jacket stripe",(x,-.285,1.55),(.12,.035,.58),accent,.015))

    for ex in (-.18,.18):
        attach_head(cube(name+" eye",(x+ex,-.385,2.48),(.085,.045,.1),eyes,.02))
    mouth_size=(.22,.05,.17) if expression in ("shocked","surprised","scared") else ((.24,.05,.045) if expression in ("happy","smiling") else (.17,.045,.055))
    mouth=attach_head(cube(name+" mouth",(x,-.39,2.25),mouth_size,dark,.015))
    brow_mat=mat(name+" eyebrows",(.12,.075,.055))
    for ex in (-.18,.18):
        brow=attach_head(cube(name+" eyebrow",(x+ex,-.405,2.66),(.23,.07,.055),brow_mat,.02))
        if expression in ("angry","determined","focused"):
            brow.rotation_euler[1]=-.28 if ex<0 else .28
        elif expression in ("shocked","surprised","scared"):
            brow.location.z+=.07

    arms=[]; legs=[]
    for side in (-1,1):
        shoulder=pivot("shoulder pivot",(x+side*.48,-.02,1.92))
        arm=cube(name+" arm",(x+side*.63,-.02,1.52),(.29,.4,.88),clothes,.07)
        arm.parent=shoulder; arm.matrix_parent_inverse=shoulder.matrix_world.inverted()
        hand=cube(name+" hand",(x+side*.64,-.06,1.02),(.28,.34,.25),skin,.06)
        hand.parent=shoulder; hand.matrix_parent_inverse=shoulder.matrix_world.inverted()
        arms.append((shoulder,side))

        hip=pivot("hip pivot",(x+side*.24,0,.96))
        leg=cube(name+" leg",(x+side*.24,0,.57),(.36,.42,.78),dark,.06)
        leg.parent=hip; leg.matrix_parent_inverse=hip.matrix_world.inverted()
        shoe=cube(name+" shoe",(x+side*.24,-.14,.12),(.5,.6,.22),accent,.05)
        shoe.parent=hip; shoe.matrix_parent_inverse=hip.matrix_world.inverted()
        legs.append((hip,side))

    end=max(2,int(duration*24))
    # Head acting keeps attention on the scene partner or the important prop.
    head_pivot.rotation_mode="XYZ"
    head_yaw={"left":-.24,"right":.24,"away":math.pi,"three_quarter":.16}.get(str(facing).lower(),0.0)
    head_pivot.rotation_euler.z=head_yaw
    head_pivot.keyframe_insert(data_path="rotation_euler",frame=1)
    head_pivot.rotation_euler.z=head_yaw+(.10 if expression in ("talking","happy") else -.06)
    head_pivot.keyframe_insert(data_path="rotation_euler",frame=end)
    if pose in ("walking","running"):
        cycles=3 if pose=="walking" else 5
        for obj,side in arms:
            obj.rotation_mode="XYZ"
            for step in range(cycles*2+1):
                frame=1+int((end-1)*step/(cycles*2))
                phase=math.sin(step*math.pi/2)
                obj.rotation_euler[0]=side*(.48*phase)
                obj.keyframe_insert(data_path="rotation_euler",frame=frame)
        for obj,side in legs:
            obj.rotation_mode="XYZ"
            for step in range(cycles*2+1):
                frame=1+int((end-1)*step/(cycles*2))
                phase=math.sin(step*math.pi/2)
                obj.rotation_euler[0]=-side*(.62*phase)
                obj.keyframe_insert(data_path="rotation_euler",frame=frame)
        stride=.42 if pose=="walking" else .78
        for step in range(cycles*2+1):
            frame=1+int((end-1)*step/(cycles*2))
            root.location.x=x+stride*step/(cycles*2)
            root.keyframe_insert(data_path="location",index=0,frame=frame)
        for frame,z in ((1,0),(max(2,end//2),.10 if pose=="running" else .025),(end,0)):
            root.location.z=z
            root.keyframe_insert(data_path="location",index=2,frame=frame)
    else:
        # Dialogue and reactions use visible shoulder gestures rather than a frozen idle pose.
        if pose in ("talking","pointing","reaching","waving"):
            mid=max(2,end//2)
            for shoulder,side in arms:
                shoulder.rotation_mode="XYZ"
                if pose=="talking":
                    values=((1,.10*side),(mid,.58*side),(end,.08*side))
                    for frame,value in values:
                        shoulder.rotation_euler[0]=value
                        shoulder.keyframe_insert(data_path="rotation_euler",frame=frame)
                elif pose=="pointing" and side==1:
                    for frame,value in ((1,-.25),(mid,-1.05),(end,-.72)):
                        shoulder.rotation_euler[0]=value
                        shoulder.keyframe_insert(data_path="rotation_euler",frame=frame)
                elif pose=="reaching":
                    for frame,value in ((1,-.15),(mid,-.88),(end,-.65)):
                        shoulder.rotation_euler[0]=value
                        shoulder.keyframe_insert(data_path="rotation_euler",frame=frame)
                elif pose=="waving" and side==1:
                    for frame,value in ((1,-.25),(mid,-1.35),(end,-1.05)):
                        shoulder.rotation_euler[0]=value
                        shoulder.rotation_euler[1]=-.35
                        shoulder.keyframe_insert(data_path="rotation_euler",frame=frame)
        for obj,side in arms:
            obj.rotation_mode="XYZ"
            if pose in ("shocked","power_up"):
                obj.rotation_euler[0]=0
                obj.rotation_euler[1]=-side*1.15
            else:
                obj.rotation_euler[0]=side*.12
            if pose=="punching" and side==1:
                obj.rotation_euler[0]=-1.25
            obj.keyframe_insert(data_path="rotation_euler",frame=1)
            if pose in ("shocked","power_up"):
                obj.rotation_euler[1]=-side*1.32
            else:
                obj.rotation_euler[0]+=.3*side
            obj.keyframe_insert(data_path="rotation_euler",frame=end)
        for obj,side in legs:
            obj.rotation_mode="XYZ"
            obj.rotation_euler[0]=.5 if pose=="sitting" else 0
            obj.keyframe_insert(data_path="rotation_euler",frame=1)
            obj.rotation_euler[0]=-.18*side if pose=="punching" else (.5 if pose=="sitting" else 0)
            obj.keyframe_insert(data_path="rotation_euler",frame=max(2,end//2))
            obj.rotation_euler[0]=.5 if pose=="sitting" else 0
            obj.keyframe_insert(data_path="rotation_euler",frame=end)
        if pose in ("shocked","power_up"):
            root.location.z=.12
            root.keyframe_insert(data_path="location",index=2,frame=1)
            root.location.z=0
            root.keyframe_insert(data_path="location",index=2,frame=end)
            mouth.scale.z=2.4
        elif pose=="knocked_back":
            root.rotation_euler.x=-.2
            root.keyframe_insert(data_path="rotation_euler",index=0,frame=1)
            root.rotation_euler.x=.25
            root.keyframe_insert(data_path="rotation_euler",index=0,frame=end)
        elif pose=="punching":
            base_yaw=root.rotation_euler.z
            for frame,angle in ((1,-.1),(max(2,end//2),-.7),(end,.05)):
                root.rotation_euler.z=base_yaw+angle
                root.keyframe_insert(data_path="rotation_euler",index=2,frame=frame)
    return root

def make_glowing_key():
    """Place a clearly visible, luminous golden key on the hallway floor."""
    gold=mat("Glowing golden key", (1.0, .58, .055), .35, .22, 3.5)
    dark_gold=mat("Key teeth", (.95, .42, .025), .25, .3, 1.6)
    bpy.ops.mesh.primitive_torus_add(major_segments=32, minor_segments=12, location=(-1.48, -.72, .20), major_radius=.23, minor_radius=.065, rotation=(math.pi/2, 0, 0))
    ring=bpy.context.object; ring.name="Glowing key ring"; ring.data.materials.append(gold)
    shaft=cube("Glowing key shaft",(-1.02,-.72,.20),(.72,.105,.105),gold,.035)
    cube("Key tooth one",(-.82,-.72,.13),(.12,.11,.18),dark_gold,.02)
    cube("Key tooth two",(-.62,-.72,.13),(.12,.11,.18),dark_gold,.02)
    bpy.ops.object.light_add(type="POINT", location=(-1.05,-.82,.65))
    glow=bpy.context.object; glow.name="Key golden glow"; glow.data.energy=38; glow.data.color=(1.0,.48,.08); glow.data.shadow_soft_size=.65


def main():
    cfg=args_after_separator(); meta=json.loads(cfg.scene_json)
    bpy.ops.object.select_all(action="SELECT"); bpy.ops.object.delete(use_global=False)
    make_environment(meta.get("bg_prompt","city street at night"))
    if meta.get("prop") == "glowing_key":
        make_glowing_key()
    pose=str(meta.get("pose","talking")).lower(); x={"left":-2.4,"center":0.0,"right":2.4}.get(meta.get("x_pos"),0.0)
    other=meta.get("other_character","none")
    hero_facing=meta.get("facing","three_quarter")
    # Two-shot blocking brings both avatars into the portrait camera's narrower field of view.
    if other in ("friend","bully","boss","robot"):
        x=-1.35 if x<.5 else 1.35
    other_x=1.35 if x<.5 else -1.35
    if other in ("friend","bully","boss","robot") and "facing" not in meta:
        hero_facing="right" if other_x>x else "left"
    character("Hero",x,(.10,.34,.78),(.95,.58,.10),pose,cfg.duration,meta.get("expression",pose),hero_facing)
    other=meta.get("other_character","none")
    if other in ("friend","bully","boss","robot"):
        outfit=(.20,.32,.42) if other=="robot" else ((.08,.55,.45) if other=="friend" else ((.68,.10,.14) if other=="bully" else (.12,.14,.20)))
        other_pose=meta.get("other_pose","idle")
        other_facing=meta.get("other_facing","left" if other_x>x else "right")
        character(other.title(),other_x,outfit,(.95,.72,.16),other_pose,cfg.duration,meta.get("other_expression",other_pose),other_facing)
    world=bpy.data.worlds.new("Night sky"); world.use_nodes=True; world.node_tree.nodes["Background"].inputs["Color"].default_value=(.018,.03,.065,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.45; bpy.context.scene.world=world
    bpy.ops.object.light_add(type="AREA",location=(-4,-5,8)); key=bpy.context.object; key.data.energy=1650; key.data.shape="DISK"; key.data.size=7; look_at(key,(0,0,1.5))
    bpy.ops.object.light_add(type="AREA",location=(4,1,5)); rim=bpy.context.object; rim.data.energy=1100; rim.data.color=(.18,.42,1); rim.data.size=5; look_at(rim,(0,0,1.5))
    camera_angle=str(meta.get("camera_angle","three_quarter")).lower()
    two_shot=other in ("friend","bully","boss","robot")
    shot=str(meta.get("camera","medium")).lower()
    # Portrait framing is composed intentionally, not a landscape crop.
    # Wider two-shots keep both avatars in frame; close-ups favor the active speaker.
    distance=12.0 if two_shot or shot=="wide" else (10.5 if shot=="closeup" else 12.0)
    lens=35 if two_shot or shot=="wide" else (52 if shot=="closeup" else 44)
    camera_offsets={
        "front":(0,-distance,4.9),
        "three_quarter":(-distance*.24,-distance,5.15),
        "side":(-distance*.58,-distance*.72,4.8),
        "over_shoulder":(-distance*.20,-distance*.88,4.35),
    }
    ox,oy,oz=camera_offsets.get(camera_angle,camera_offsets["three_quarter"])
    bpy.ops.object.camera_add(location=(ox,oy,oz)); camera=bpy.context.object
    camera.data.lens=lens
    camera.data.sensor_fit="VERTICAL"
    camera.data.lens= lens
    look_at(camera,(0,.65,1.55)); bpy.context.scene.camera=camera
    end=max(2,int(cfg.duration*24))
    camera.keyframe_insert(data_path="location",frame=1)
    camera.data.keyframe_insert(data_path="lens",frame=1)
    move=str(meta.get("camera_move","push_in")).lower()
    if move=="track":
        camera.location.x+=.85
        camera.location.y+=.45
    elif move=="orbit":
        camera.location.x+=1.15
        camera.location.y+=.25
    elif move=="pull_back":
        camera.location.y-=1.0
    else:
        camera.location.y+=.8
        camera.data.lens+=4 if shot=="closeup" else 1.5
    camera.keyframe_insert(data_path="location",frame=end)
    camera.data.keyframe_insert(data_path="lens",frame=end)
    caption=str(meta.get("caption","")).strip()[:48]
    if caption:
        # Camera-parented title card stays in the lower safe area instead of crossing the characters.
        panelmat=mat("Caption panel",(.012,.018,.03),roughness=.9)
        panel=cube("Caption backing",(0,0,0),(3.9,.46,.06),panelmat,.06)
        panel.parent=camera; panel.location=(0,-0.98,-8.2); panel.rotation_euler=(0,0,0)
        textmat=mat("3D caption",(1,.78,.12),emission=1)
        bpy.ops.object.text_add()
        label=bpy.context.object; label.name="3D scene caption"; label.data.body=caption.upper()
        label.data.align_x="CENTER"; label.data.align_y="CENTER"; label.data.size=.12
        label.data.extrude=.003; label.data.materials.append(textmat)
        label.parent=camera; label.location=(0,-0.98,-8.12); label.rotation_euler=(0,0,0)
    if meta.get("fx") in ("energy_aura","sparks"):
        glow=mat("Power effect",(.12,.55,1),emission=3)
        for i in range(12):
            a=math.tau*i/12; orb=sphere("Floating energy orb",(x+math.cos(a)*1.2,-.55,1.8+math.sin(a)*1.2),(.075,)*3,glow)
            orb.keyframe_insert(data_path="location",frame=1); orb.location.z+=.35; orb.keyframe_insert(data_path="location",frame=end)
    s=bpy.context.scene; s.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version>=(4,2,0) else "BLENDER_EEVEE"
    s.render.resolution_x=1080; s.render.resolution_y=1920; s.render.resolution_percentage=max(25,min(100,int(os.getenv("BLENDER_RENDER_SCALE","100")))); s.render.fps=24
    # EEVEE temporal samples are the dominant cost on software-rendered CI runners.
    if hasattr(s,"eevee") and hasattr(s.eevee,"taa_render_samples"):
        s.eevee.taa_render_samples=max(1,int(os.getenv("BLENDER_EEVEE_SAMPLES","64")))
    s.frame_start=1; s.frame_end=max(48,end)
    s.render.pixel_aspect_x=1; s.render.pixel_aspect_y=1
    # Smooth motion between authored keys; no abrupt linear camera or limb snaps.
    for obj in bpy.data.objects:
        if obj.animation_data and obj.animation_data.action:
            for curve in obj.animation_data.action.fcurves:
                for key in curve.keyframe_points: key.interpolation="BEZIER"
    s.render.image_settings.file_format="FFMPEG"; s.render.ffmpeg.format="MPEG4"
    s.render.ffmpeg.codec="H264"; s.render.ffmpeg.constant_rate_factor="MEDIUM"; s.render.filepath=os.path.abspath(cfg.output)
    s.render.use_file_extension=True; s.view_settings.view_transform="Standard"; s.render.film_transparent=False
    s.render.threads_mode="FIXED"; s.render.threads=max(1,min(8,os.cpu_count() or 2)); bpy.ops.render.render(animation=True)

if __name__=="__main__": main()
