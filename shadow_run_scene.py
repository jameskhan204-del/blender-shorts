import bpy
import math
import os
import sys

FPS = 24
TOTAL_FRAMES = 964  # 40.15s @ 24fps matching audio/shadow_run.mp3

# 16 Start + Peak verification frames covering all 12 shots across 3 locations
PREVIEW_FRAMES = [
    18, 56,     # Shot 1: Porch 110-deg orbit (Hero talking -> town reveal)
    84, 128,    # Shot 2: East Crossroads (Citizen looks down -> sprints laterally)
    162, 194,   # Shot 3: 180-deg Reverse chase past town fountain
    230, 286,   # Shot 4: Overhead crane sweeping town square hops
    325, 368,   # Shot 5: Canyon Pass low-angle orbit stepping into noon sun
    410, 464,   # Shot 6: OTS reverse reveal -> Shadow peels upright angry
    508,        # Shot 7: Town Porch whip-cut (citizens screaming arms high)
    610,        # Shot 8: Canyon Pass skid stop + arms crossed
    690, 728,   # Shot 9: Full-body 360-deg orbit chicken dance + chuckle laugh
]
# Note: preview sheet hook may also sample frames 795 (confused head tilt),
# 862 (shadow copying), 894 (cactus crash), 926 (horizon escape), 954 (laugh finale)
# if rendering 20 panels; for 16 panels use this balanced 16-frame list:
PREVIEW_FRAMES_16 = [
    24, 96, 176, 256,
    350, 456, 510, 616,
    688, 728, 760, 816,
    860, 894, 926, 954,
]

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def make_mat(name, color, rough=0.88, spec=0.14, emit=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec
    if emit > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emit
    return mat

def set_smooth(obj):
    if obj.type == "MESH" and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True

def add_box(name, size, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        set_smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def add_cyl(name, rad, depth, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, parent=None, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    set_smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def add_sphere(name, rad, loc=(0, 0, 0), scale=(1, 1, 1), mat=None, parent=None, segs=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=10, radius=rad, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    set_smooth(obj)
    if mat:
        obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
    return obj

def add_empty(name, loc=(0, 0, 0), parent=None):
    emp = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(emp)
    emp.location = loc
    emp.rotation_mode = "XYZ"
    if parent:
        emp.parent = parent
    return emp

def kf(obj, data_path, val, frame, interp="LINEAR"):
    setattr(obj, data_path, val)
    obj.keyframe_insert(data_path=data_path, frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.01:
                        kp.interpolation = interp

def kf_vis(obj, visible, frame):
    obj.hide_render = not visible
    obj.hide_viewport = not visible
    obj.keyframe_insert(data_path="hide_render", frame=frame)
    obj.keyframe_insert(data_path="hide_viewport", frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path in ("hide_render", "hide_viewport"):
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.01:
                        kp.interpolation = "CONSTANT"

def yaw_toward(x0, y0, tx, ty):
    # Characters are built facing +Y locally
    return math.atan2(ty - y0, tx - x0) - math.pi / 2.0

def build_cactus(name, loc, scale=1.0, mat=None, parent=None):
    root = add_empty(name, loc=loc, parent=parent)
    root.scale = (scale, scale, scale)
    add_cyl(f"{name}_trunk", 0.24, 2.5, (0, 0, 1.25), mat=mat, parent=root, verts=12)
    add_sphere(f"{name}_top", 0.24, (0, 0, 2.5), mat=mat, parent=root, segs=12)
    # Left arm
    add_cyl(f"{name}_armL_h", 0.16, 0.55, (-0.34, 0, 1.35), (0, math.pi / 2, 0), mat=mat, parent=root, verts=10)
    add_cyl(f"{name}_armL_v", 0.16, 0.95, (-0.56, 0, 1.82), mat=mat, parent=root, verts=10)
    add_sphere(f"{name}_armL_t", 0.16, (-0.56, 0, 2.30), mat=mat, parent=root, segs=10)
    # Right arm
    add_cyl(f"{name}_armR_h", 0.16, 0.55, (0.34, 0, 1.05), (0, math.pi / 2, 0), mat=mat, parent=root, verts=10)
    add_cyl(f"{name}_armR_v", 0.16, 0.85, (0.56, 0, 1.48), mat=mat, parent=root, verts=10)
    add_sphere(f"{name}_armR_t", 0.16, (0.56, 0, 1.90), mat=mat, parent=root, segs=10)
    return root

def build_world():
    world = bpy.data.worlds.new("DesertWorld")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.52, 0.74, 0.95, 1.0)
    bg.inputs["Strength"].default_value = 0.85

    mats = {
        "sand": make_mat("Sand", (0.76, 0.56, 0.34), rough=0.95, spec=0.08),
        "road": make_mat("Road", (0.64, 0.45, 0.26), rough=0.95, spec=0.08),
        "wood": make_mat("Wood", (0.38, 0.22, 0.11), rough=0.88, spec=0.12),
        "wood_lt": make_mat("WoodLt", (0.54, 0.34, 0.17), rough=0.86, spec=0.12),
        "adobe1": make_mat("Adobe1", (0.78, 0.46, 0.28), rough=0.92, spec=0.08),
        "adobe2": make_mat("Adobe2", (0.84, 0.68, 0.46), rough=0.92, spec=0.08),
        "adobe3": make_mat("Adobe3", (0.68, 0.32, 0.22), rough=0.92, spec=0.08),
        "mesa": make_mat("Mesa", (0.72, 0.35, 0.20), rough=0.96, spec=0.05),
        "mesa_top": make_mat("MesaTop", (0.82, 0.47, 0.28), rough=0.96, spec=0.05),
        "stone": make_mat("Stone", (0.60, 0.54, 0.46), rough=0.90, spec=0.10),
        "water": make_mat("Water", (0.18, 0.58, 0.78), rough=0.20, spec=0.45),
        "cactus": make_mat("Cactus", (0.16, 0.48, 0.19), rough=0.82, spec=0.15),
        "dark_win": make_mat("DarkWin", (0.10, 0.08, 0.07), rough=0.50, spec=0.25),
        "lantern": make_mat("Lantern", (1.0, 0.78, 0.30), rough=0.2, emit=3.5),
        "fabric1": make_mat("Fabric1", (0.85, 0.25, 0.22), rough=0.9),
        "fabric2": make_mat("Fabric2", (0.22, 0.65, 0.72), rough=0.9),
        "fabric3": make_mat("Fabric3", (0.92, 0.78, 0.25), rough=0.9),
        "iron": make_mat("Iron", (0.14, 0.14, 0.16), rough=0.55, spec=0.35),
    }
    env = add_empty("WORLD_ENV")
    # Massive desert ground covering all 3 zones (180m x 180m)
    add_box("DesertFloor", (180, 180, 0.4), (10, 5, -0.2), mat=mats["sand"], parent=env)
    # Dusty crossroads roads (N-S through plaza + E-W into Zone 3 Canyon Pass)
    add_box("Road_NS", (7.5, 48, 0.04), (0, 2, 0.006), mat=mats["road"], parent=env)
    add_box("Road_EW", (64, 7.5, 0.04), (14, 4, 0.014), mat=mats["road"], parent=env)
    # =========================================================================
    # ZONE 1: ELEVATED SHADED SALOON PORCH & OVERLOOK (X=-4..4, Y=-14..-9)
    # =========================================================================
    add_box("Saloon_Main", (10.5, 6.0, 6.2), (0, -15.5, 3.1), mat=mats["wood_lt"], parent=env)
    add_box("Saloon_Facade", (10.8, 0.5, 7.6), (0, -12.4, 3.8), mat=mats["adobe3"], parent=env)
    add_box("Porch_Deck", (10.6, 3.8, 0.4), (0, -10.6, 0.2), mat=mats["wood"], parent=env)
    add_box("Porch_Roof", (11.0, 4.2, 0.28), (0, -10.6, 3.55), (0.08, 0, 0), mat=mats["wood"], parent=env)
    for px in (-4.8, -2.2, 2.2, 4.8):
        add_box(f"PorchPost_{px}", (0.24, 0.24, 3.4), (px, -8.8, 1.85), mat=mats["wood"], parent=env)
    # Porch railings leaving center steps open
    add_box("Rail_L", (2.6, 0.14, 0.14), (-3.5, -8.8, 1.15), mat=mats["wood_lt"], parent=env)
    add_box("Rail_R", (2.6, 0.14, 0.14), (3.5, -8.8, 1.15), mat=mats["wood_lt"], parent=env)
    # Swinging saloon doors + glowing warm lantern
    add_box("SaloonDoor_L", (0.95, 0.12, 1.5), (-0.52, -12.1, 1.35), mat=mats["wood"], parent=env)
    add_box("SaloonDoor_R", (0.95, 0.12, 1.5), (0.52, -12.1, 1.35), mat=mats["wood"], parent=env)
    add_box("Lantern_Glow", (0.26, 0.26, 0.36), (-2.2, -9.2, 2.95), mat=mats["lantern"], parent=env)
    add_cyl("Porch_Barrel1", 0.38, 0.85, (3.4, -9.8, 0.82), mat=mats["wood"], parent=env)
    add_box("Porch_Crate", (0.75, 0.75, 0.75), (-3.6, -10.0, 0.77), mat=mats["wood_lt"], parent=env)
    # =========================================================================
    # ZONE 2: 360-DEGREE TOWN CROSSROADS & FOUNTAIN PLAZA (X=-14..12, Y=-7..16)
    # =========================================================================
    # Central stone fountain at (0, 4) — iconic landmark visible from every angle!
    add_cyl("Fountain_Base", 2.1, 0.65, (0, 4, 0.32), mat=mats["stone"], parent=env, verts=16)
    add_cyl("Fountain_Water", 1.75, 0.55, (0, 4, 0.38), mat=mats["water"], parent=env, verts=16)
    add_cyl("Fountain_Pillar", 0.42, 1.8, (0, 4, 1.2), mat=mats["stone"], parent=env, verts=12)
    add_cyl("Fountain_Bowl", 0.95, 0.22, (0, 4, 2.05), mat=mats["stone"], parent=env, verts=12)
    # North Grand Clock Tower & Hotel (Y = +16)
    add_box("North_Hotel", (12.0, 6.0, 6.0), (0, 18.0, 3.0), mat=mats["adobe2"], parent=env)
    add_box("Clock_Tower", (3.6, 3.6, 10.5), (0, 17.5, 5.25), mat=mats["adobe1"], parent=env)
    add_cyl("Clock_Face", 1.05, 0.16, (0, 15.65, 8.6), (math.pi / 2, 0, 0), mat=mats["stone"], parent=env)
    add_box("North_Awning", (12.2, 2.8, 0.22), (0, 13.8, 3.2), (-0.12, 0, 0), mat=mats["wood"], parent=env)
    # West Buildings (Sheriff & Shady Laundry Alley, X = -11)
    for idx, by in enumerate((-3.0, 10.0)):
        m = mats["adobe1"] if idx == 0 else mats["wood_lt"]
        add_box(f"WestBldg_{idx}", (6.0, 7.6, 5.4), (-11.5, by, 2.7), mat=m, parent=env)
        add_box(f"WestBoard_{idx}", (2.4, 7.8, 0.22), (-7.4, by, 0.11), mat=mats["wood"], parent=env)
        add_box(f"WestAwning_{idx}", (2.8, 7.8, 0.20), (-7.2, by, 3.2), (0, 0.14, 0), mat=mats["wood"], parent=env)
        add_box(f"WestWin_{idx}", (0.2, 1.6, 1.4), (-8.45, by, 2.0), mat=mats["dark_win"], parent=env)
    # East Buildings (General Store + Water Tower flanking entrance to Zone 3 Canyon Pass)
    for idx, by in enumerate((-3.5, 11.5)):
        m = mats["adobe2"] if idx == 0 else mats["adobe3"]
        add_box(f"EastBldg_{idx}", (6.0, 7.0, 5.2), (11.5, by, 2.6), mat=m, parent=env)
        add_box(f"EastBoard_{idx}", (2.4, 7.2, 0.22), (7.4, by, 0.11), mat=mats["wood"], parent=env)
        add_box(f"EastAwning_{idx}", (2.8, 7.2, 0.20), (7.2, by, 3.2), (0, -0.14, 0), mat=mats["wood"], parent=env)
        add_box(f"EastWin_{idx}", (0.2, 1.6, 1.4), (8.45, by, 2.0), mat=mats["dark_win"], parent=env)
    # Iconic Western Water Tower at (10.5, 16.5)
    for lx in (-1.1, 1.1):
        for ly in (-1.1, 1.1):
            add_box(f"WT_Leg_{lx}_{ly}", (0.25, 0.25, 5.5), (10.5 + lx, 16.5 + ly, 2.75), mat=mats["wood"], parent=env)
    add_cyl("WT_Tank", 2.0, 3.0, (10.5, 16.5, 6.8), mat=mats["wood_lt"], parent=env, verts=14)
    # Overhead colorful laundry lines across town square (high at Z=4.8 so never blocks cameras)
    for ly in (-2.0, 9.5):
        add_box(f"Line_{ly}", (17.0, 0.05, 0.05), (0, ly, 4.9), mat=mats["iron"], parent=env)
        for ci, cx in enumerate((-5.0, -1.8, 1.8, 5.0)):
            fm = (mats["fabric1"], mats["fabric2"], mats["fabric3"])[ci % 3]
            add_box(f"Cloth_{ly}_{ci}", (0.85, 0.08, 1.05), (cx, ly, 4.32), mat=fm, parent=env)
    # =========================================================================
    # ZONE 3: BLAZING OPEN DESERT CANYON PASS & RED ROCK ARCH (X=18..48, Y=-8..16)
    # =========================================================================
    # Dramatic Red Rock Natural Arch spanning the pass at X=34, Y=4!
    add_box("Arch_Pillar_N", (4.5, 4.5, 11.0), (35.0, 11.5, 5.5), (0, 0.08, 0.12), mat=mats["mesa"], parent=env)
    add_box("Arch_Pillar_S", (4.5, 4.5, 11.0), (35.0, -3.5, 5.5), (0, -0.06, -0.1), mat=mats["mesa"], parent=env)
    add_box("Arch_Span", (5.0, 17.5, 3.4), (35.0, 4.0, 11.6), mat=mats["mesa_top"], parent=env)
    # Wooden desert signpost at edge of Zone 3 entrance (X=17.5, Y=8.5)
    add_box("Sign_Post", (0.20, 0.20, 2.4), (17.5, 8.5, 1.2), mat=mats["wood"], parent=env)
    add_box("Sign_Board", (0.14, 1.5, 0.45), (17.5, 8.5, 2.15), (0, 0, 0.25), mat=mats["wood_lt"], parent=env)
    # HERO SAGUARO CACTUS in Zone 3 — exact collision prop at (26.2, 5.2, 0)
    build_cactus("HERO_CACTUS", (26.2, 5.2, 0.0), scale=1.18, mat=mats["cactus"], parent=env)
    # Supporting desert cacti scattered cleanly outside camera lanes
    for idx, (cx, cy, sc) in enumerate([
        (-7.0, 3.5, 0.95), (6.8, 3.8, 0.90), (-5.8, -8.2, 0.92), (5.8, -8.0, 0.95),
        (19.5, -2.5, 1.15), (22.5, 11.0, 1.25), (29.5, -2.2, 1.10), (30.5, 10.8, 1.20),
        (41.0, 1.0, 1.30), (42.5, 8.5, 1.25),
    ]):
        build_cactus(f"Cactus_{idx}", (cx, cy, 0.0), scale=sc, mat=mats["cactus"], parent=env)
    # 360-DEGREE LAYERED RED ROCK CANYON MESAS RING (zero empty sky horizon anywhere!)
    mesa_ring = [
        (0, 34, 24, 10, 13), (-24, 28, 22, 12, 15), (24, 30, 24, 12, 14),
        (-32, 4, 12, 34, 14), (-26, -24, 22, 12, 13), (0, -32, 32, 12, 14),
        (26, -24, 24, 12, 13), (54, 16, 14, 26, 16), (56, -8, 14, 24, 15),
        (64, 4, 14, 20, 12),
    ]
    for i, (mx, my, sx, sy, sz) in enumerate(mesa_ring):
        add_box(f"MesaBase_{i}", (sx, sy, sz), (mx, my, sz / 2 - 0.5), mat=mats["mesa"], parent=env)
        add_box(f"MesaCap_{i}", (sx * 0.72, sy * 0.72, sz * 0.35), (mx, my, sz + sz * 0.14), mat=mats["mesa_top"], parent=env)
    # Desert rocks along roadsides
    for i, (rx, ry, rs) in enumerate([
        (-4.5, 6.2, 0.45), (4.8, 1.0, 0.4), (16.0, 0.5, 0.55), (21.5, 0.2, 0.45),
        (28.5, 8.2, 0.65), (31.0, 0.4, 0.5), (38.0, 7.2, 0.75),
    ]):
        add_sphere(f"Rock_{i}", rs, (rx, ry, rs * 0.42), (1.3, 1.0, 0.55), mat=mats["mesa_top"], parent=env, segs=8)
    # =========================================================================
    # BRIGHT WARM NOON LIGHTING + SOFT FRONT BOUNCE (ZERO FACE SHADOW NOISE)
    # =========================================================================
    sun_data = bpy.data.lights.new("NoonSun", type="SUN")
    sun_data.energy = 4.2
    sun_data.color = (1.0, 0.94, 0.84)
    sun_data.angle = math.radians(1.6)
    sun = bpy.data.objects.new("NoonSun", sun_data)
    bpy.context.collection.objects.link(sun)
    # Crisp 3/4 high noon sun casting long dramatic shadows across dirt
    sun.rotation_euler = (math.radians(42), math.radians(-18), math.radians(-38))
    # Warm desert sand bounce fill from opposite low angle so chins/faces stay bright & smooth
    fill_data = bpy.data.lights.new("WarmFill", type="SUN")
    fill_data.energy = 1.15
    fill_data.color = (0.95, 0.88, 0.78)
    fill_data.angle = math.radians(28.0)
    fill = bpy.data.objects.new("WarmFill", fill_data)
    bpy.context.collection.objects.link(fill)
    fill.rotation_euler = (math.radians(65), math.radians(15), math.radians(145))
    return mats

def build_r6_rig(name, shirt_col, pants_col, skin_col=(0.94, 0.78, 0.64),
                 hair_col=(0.08, 0.07, 0.07), is_hero=False, is_shadow=False):
    root = add_empty(f"RIG_{name}")
    pelvis = add_empty(f"{name}_Pelvis", (0, 0, 0.72), parent=root)
    if is_shadow:
        body_mat = make_mat(f"{name}_Black", (0.015, 0.015, 0.02), rough=0.96, spec=0.03)
        shirt_m = pants_m = skin_m = hair_m = body_mat
        feat_mat = make_mat(f"{name}_GlowW", (1.0, 1.0, 1.0), rough=0.1, emit=2.6)
        teeth_mat = feat_mat
    else:
        shirt_m = make_mat(f"{name}_Shirt", shirt_col, rough=0.78, spec=0.15)
        pants_m = make_mat(f"{name}_Pants", pants_col, rough=0.84, spec=0.12)
        skin_m = make_mat(f"{name}_Skin", skin_col, rough=0.72, spec=0.16)
        hair_m = make_mat(f"{name}_Hair", hair_col, rough=0.82, spec=0.14)
        feat_mat = make_mat(f"{name}_FeatBlk", (0.02, 0.02, 0.025), rough=0.4, emit=0.05)
        teeth_mat = make_mat(f"{name}_TeethW", (0.98, 0.98, 0.98), rough=0.2, emit=0.4)
    # Legs hinged cleanly at hip Z=0.72 (extend down to Z=0.0)
    hip_l = add_empty(f"{name}_HipL", (-0.18, 0, 0.72), parent=root)
    hip_r = add_empty(f"{name}_HipR", (0.18, 0, 0.72), parent=root)
    add_box(f"{name}_LegL", (0.34, 0.34, 0.72), (0, 0, -0.36), mat=pants_m, parent=hip_l, bevel=0.025)
    add_box(f"{name}_LegR", (0.34, 0.34, 0.72), (0, 0, -0.36), mat=pants_m, parent=hip_r, bevel=0.025)
    # Torso sitting above pelvis (Z=0.0 to 0.76 local = 0.72 to 1.48 world)
    add_box(f"{name}_Torso", (0.72, 0.36, 0.76), (0, 0, 0.38), mat=shirt_m, parent=pelvis, bevel=0.03)
    if is_hero:
        zip_m = make_mat(f"{name}_Zip", (0.86, 0.86, 0.90), rough=0.45, spec=0.35)
        hood_m = make_mat(f"{name}_HoodDark", (0.68, 0.07, 0.07), rough=0.82, spec=0.12)
        add_box(f"{name}_Zipper", (0.04, 0.03, 0.72), (0, 0.185, 0.38), mat=zip_m, parent=pelvis)
        add_box(f"{name}_HoodBack", (0.58, 0.20, 0.24), (0, -0.20, 0.68), mat=hood_m, parent=pelvis, bevel=0.04)
    # Arms hinged cleanly at shoulders (Z=0.70 local = 1.42 world)
    arm_l = add_empty(f"{name}_ArmL", (-0.54, 0, 0.70), parent=pelvis)
    arm_r = add_empty(f"{name}_ArmR", (0.54, 0, 0.70), parent=pelvis)
    # Sleeves + skin hands
    add_box(f"{name}_SleeveL", (0.32, 0.32, 0.46), (0, 0, -0.17), mat=shirt_m, parent=arm_l, bevel=0.025)
    add_box(f"{name}_HandL", (0.30, 0.30, 0.26), (0, 0, -0.53), mat=skin_m, parent=arm_l, bevel=0.025)
    add_box(f"{name}_SleeveR", (0.32, 0.32, 0.46), (0, 0, -0.17), mat=shirt_m, parent=arm_r, bevel=0.025)
    add_box(f"{name}_HandR", (0.30, 0.30, 0.26), (0, 0, -0.53), mat=skin_m, parent=arm_r, bevel=0.025)
    # Head hinged at neck (Z=0.78 local = 1.50 world)
    head = add_empty(f"{name}_Head", (0, 0, 0.78), parent=pelvis)
    add_cyl(f"{name}_HeadMesh", 0.23, 0.44, (0, 0, 0.24), mat=skin_m, parent=head, verts=20)
    add_sphere(f"{name}_HeadTop", 0.23, (0, 0, 0.44), (1.0, 1.0, 0.32), mat=skin_m, parent=head, segs=16)
    # Classic rounded Roblox spiky hair (NO flat paper crown!)
    if not is_shadow:
        add_sphere(f"{name}_HairCap", 0.245, (0, -0.055, 0.42), (0.98, 0.96, 0.54), mat=hair_m, parent=head, segs=14)
        if is_hero:
            for sx, sy, sz, rx, ry in [
                (-0.14, 0.08, 0.51, 0.35, -0.35), (0.0, 0.11, 0.54, 0.42, 0.0),
                (0.14, 0.08, 0.51, 0.35, 0.35), (-0.08, -0.04, 0.55, -0.2, -0.2),
                (0.08, -0.04, 0.55, -0.2, 0.2),
            ]:
                sp = add_sphere(f"{name}_Tuft_{sx}", 0.095, (sx, sy, sz), (0.85, 0.85, 1.35), mat=hair_m, parent=head, segs=10)
                sp.rotation_euler = (rx, ry, 0)
        else:
            add_box(f"{name}_HairBack", (0.44, 0.24, 0.22), (0, -0.12, 0.34), mat=hair_m, parent=head, bevel=0.05)
    # Expressive 3D-flat cartoon faces at Y = +0.236 (facing +Y)
    fy = 0.236
    eye_l = add_sphere(f"{name}_EyeL", 0.032, (-0.08, fy, 0.27), (0.85, 0.35, 1.25), mat=feat_mat, parent=head, segs=10)
    eye_r = add_sphere(f"{name}_EyeR", 0.032, (0.08, fy, 0.27), (0.85, 0.35, 1.25), mat=feat_mat, parent=head, segs=10)
    laugh_l = add_box(f"{name}_LaughL", (0.075, 0.02, 0.022), (-0.08, fy, 0.27), (0, 0.18, 0), mat=feat_mat, parent=head)
    laugh_r = add_box(f"{name}_LaughR", (0.075, 0.02, 0.022), (0.08, fy, 0.27), (0, -0.18, 0), mat=feat_mat, parent=head)
    brow_l = add_box(f"{name}_BrowL", (0.085, 0.022, 0.024), (-0.085, fy + 0.004, 0.335), mat=feat_mat, parent=head)
    brow_r = add_box(f"{name}_BrowR", (0.085, 0.022, 0.024), (0.085, fy + 0.004, 0.335), mat=feat_mat, parent=head)
    mouths = {}
    mouths["smile"] = add_box(f"{name}_M_Smile", (0.12, 0.022, 0.026), (0, fy, 0.175), mat=feat_mat, parent=head, bevel=0.008)
    m_talk = add_empty(f"{name}_M_Talk", (0, fy, 0.17), parent=head)
    add_box(f"{name}_M_TalkBg", (0.12, 0.02, 0.075), (0, 0, 0), mat=feat_mat, parent=m_talk, bevel=0.015)
    add_box(f"{name}_M_TalkTh", (0.095, 0.024, 0.022), (0, 0.004, 0.022), mat=teeth_mat, parent=m_talk)
    mouths["talk"] = m_talk
    m_laugh = add_empty(f"{name}_M_Laugh", (0, fy, 0.165), parent=head)
    add_box(f"{name}_M_LaughBg", (0.16, 0.022, 0.085), (0, 0, 0), mat=feat_mat, parent=m_laugh, bevel=0.018)
    add_box(f"{name}_M_LaughTh", (0.135, 0.026, 0.026), (0, 0.004, 0.026), mat=teeth_mat, parent=m_laugh)
    mouths["laugh"] = m_laugh
    m_shock = add_sphere(f"{name}_M_Shock", 0.052, (0, fy, 0.165), (0.85, 0.35, 1.15), mat=feat_mat, parent=head, segs=12)
    mouths["shock"] = m_shock
    m_scowl = add_empty(f"{name}_M_Scowl", (0, fy, 0.17), parent=head)
    for zi, zx in enumerate((-0.06, -0.02, 0.02, 0.06)):
        ang = 0.45 if zi % 2 == 0 else -0.45
        add_box(f"{name}_Scowl_{zi}", (0.05, 0.024, 0.022), (zx, 0, 0), (0, ang, 0), mat=feat_mat, parent=m_scowl)
    mouths["scowl"] = m_scowl
    return {
        "root": root, "pelvis": pelvis, "head": head,
        "hip_l": hip_l, "hip_r": hip_r, "arm_l": arm_l, "arm_r": arm_r,
        "eye_l": eye_l, "eye_r": eye_r, "laugh_l": laugh_l, "laugh_r": laugh_r,
        "brow_l": brow_l, "brow_r": brow_r, "mouths": mouths,
    }

def set_face(rig, mood, frame):
    is_laugh = (mood == "laugh")
    for obj in (rig["eye_l"], rig["eye_r"]):
        kf_vis(obj, not is_laugh, frame)
    for obj in (rig["laugh_l"], rig["laugh_r"]):
        kf_vis(obj, is_laugh, frame)
    active_m = {
        "smug": "smile", "talk": "talk", "laugh": "laugh",
        "shock": "shock", "angry": "scowl", "confused": "shock",
    }[mood]
    for m_name, m_obj in rig["mouths"].items():
        show = (m_name == active_m)
        kf_vis(m_obj, show, frame)
        for ch in m_obj.children:
            kf_vis(ch, show, frame)
    if mood == "angry":
        kf(rig["brow_l"], "rotation_euler", (0, 0.38, 0), frame, "CONSTANT")
        kf(rig["brow_r"], "rotation_euler", (0, -0.38, 0), frame, "CONSTANT")
    elif mood == "confused":
        kf(rig["brow_l"], "rotation_euler", (0, -0.22, 0), frame, "CONSTANT")
        kf(rig["brow_r"], "rotation_euler", (0, 0.28, 0), frame, "CONSTANT")
    elif mood == "shock":
        kf(rig["brow_l"], "rotation_euler", (0, -0.25, 0), frame, "CONSTANT")
        kf(rig["brow_r"], "rotation_euler", (0, 0.25, 0), frame, "CONSTANT")
    else:
        kf(rig["brow_l"], "rotation_euler", (0, 0.0, 0), frame, "CONSTANT")
        kf(rig["brow_r"], "rotation_euler", (0, 0.0, 0), frame, "CONSTANT")

def pose_rig(rig, frame, loc=None, yaw=None, scale=None,
             pelvis_rot=(0, 0, 0), pelvis_dz=0.0, head_rot=(0, 0, 0),
             arm_l=(0.12, 0.08, 0), arm_r=(0.12, -0.08, 0),
             hip_l=(0, 0, 0), hip_r=(0, 0, 0), interp="LINEAR"):
    if loc is not None:
        kf(rig["root"], "location", loc, frame, interp)
    if yaw is not None:
        kf(rig["root"], "rotation_euler", (0, 0, yaw), frame, interp)
    if scale is not None:
        kf(rig["root"], "scale", scale, frame, interp)
    kf(rig["pelvis"], "location", (0, 0, 0.72 + pelvis_dz), frame, interp)
    kf(rig["pelvis"], "rotation_euler", pelvis_rot, frame, interp)
    kf(rig["head"], "rotation_euler", head_rot, frame, interp)
    kf(rig["arm_l"], "rotation_euler", arm_l, frame, interp)
    kf(rig["arm_r"], "rotation_euler", arm_r, frame, interp)
    kf(rig["hip_l"], "rotation_euler", hip_l, frame, interp)
    kf(rig["hip_r"], "rotation_euler", hip_r, frame, interp)

def animate_talking(rig, f_start, f_end, base_mood="smug"):
    f = f_start
    toggle = True
    while f <= f_end:
        set_face(rig, "talk" if toggle else base_mood, f)
        toggle = not toggle
        f += 4
    set_face(rig, base_mood, f_end)

def animate_sprint(rig, f_start, f_end, p_start, p_end, step_frames=5, arms_up=False):
    yaw = yaw_toward(p_start[0], p_start[1], p_end[0], p_end[1])
    total = max(1, f_end - f_start)
    f = f_start
    step = 0
    while f <= f_end:
        t = (f - f_start) / total
        x = p_start[0] + (p_end[0] - p_start[0]) * t
        y = p_start[1] + (p_end[1] - p_start[1]) * t
        s = 1.0 if step % 2 == 0 else -1.0
        bounce = 0.08 if step % 2 == 0 else 0.0
        if arms_up:
            al = (2.65, 0.35 + 0.25 * s, 0)
            ar = (2.65, -0.35 + 0.25 * s, 0)
        else:
            al = (0.95 * s, 0.14, 0)
            ar = (-0.95 * s, -0.14, 0)
        pose_rig(
            rig, f, loc=(x, y, bounce), yaw=yaw,
            pelvis_rot=(-0.24, 0.06 * s, 0.10 * s),
            head_rot=(0.14, 0, -0.06 * s),
            arm_l=al, arm_r=ar,
            hip_l=(-0.85 * s, 0, 0), hip_r=(0.85 * s, 0, 0),
        )
        f += step_frames
        step += 1

def add_3d_popup(name, text_str, cam_obj, col=(1.0, 0.82, 0.08)):
    bpy.ops.object.text_add(location=(0, 0, -20))
    txt = bpy.context.active_object
    txt.name = name
    txt.data.body = text_str
    txt.data.align_x = "CENTER"
    txt.data.align_y = "CENTER"
    txt.data.extrude = 0.06
    txt.data.bevel_depth = 0.015
    txt.data.size = 0.72
    mat = make_mat(f"Mat_{name}", col, rough=0.2, emit=2.4)
    txt.data.materials.append(mat)
    c = txt.constraints.new(type="TRACK_TO")
    c.target = cam_obj
    c.track_axis = "TRACK_Z"
    c.up_axis = "UP_Y"
    kf_vis(txt, False, 1)
    return txt

def show_popup(txt, loc, f_start, f_end, scale=1.0):
    kf(txt, "location", loc, f_start, "CONSTANT")
    kf_vis(txt, True, f_start)
    kf(txt, "scale", (0.01, 0.01, 0.01), f_start, "LINEAR")
    kf(txt, "scale", (scale * 1.25, scale * 1.25, scale * 1.25), f_start + 3, "LINEAR")
    kf(txt, "scale", (scale, scale, scale), f_start + 6, "LINEAR")
    kf_vis(txt, False, f_end)

def key_cam(cam, target, frame, cam_loc, tgt_loc, lens=34.0, interp="LINEAR"):
    kf(cam, "location", cam_loc, frame, interp)
    kf(target, "location", tgt_loc, frame, interp)
    cam.data.lens = lens
    cam.data.keyframe_insert(data_path="lens", frame=frame)

def animate_orbit(cam, target, f_start, f_end, center, radius, z_start, z_end,
                  ang_start_deg, ang_end_deg, tgt_z=1.35, lens=34.0, steps=12):
    for i in range(steps + 1):
        u = i / steps
        f = int(round(f_start + (f_end - f_start) * u))
        ang = math.radians(ang_start_deg + (ang_end_deg - ang_start_deg) * u)
        cx = center[0] + radius * math.cos(ang)
        cy = center[1] + radius * math.sin(ang)
        cz = z_start + (z_end - z_start) * u
        key_cam(cam, target, f, (cx, cy, cz), (center[0], center[1], tgt_z), lens=lens)

def build_scene():
    clear_scene()
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = TOTAL_FRAMES
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.10
    scene.cycles.max_bounces = 1
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0
    scene.cycles.transmission_bounces = 0
    scene.cycles.volume_bounces = 0
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.render.use_motion_blur = False
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    build_world()
    cam_data = bpy.data.cameras.new("MainCam")
    cam = bpy.data.objects.new("MainCam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam_target = add_empty("CAM_TARGET", (0, 0, 1.3))
    track = cam.constraints.new(type="TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    hero = build_r6_rig("HERO", (0.86, 0.10, 0.10), (0.14, 0.30, 0.56), is_hero=True)
    cit_a = build_r6_rig("CIT_A", (0.76, 0.64, 0.44), (0.36, 0.25, 0.16), hair_col=(0.30, 0.18, 0.09))
    cit_b = build_r6_rig("CIT_B", (0.12, 0.64, 0.66), (0.18, 0.22, 0.28), hair_col=(0.08, 0.08, 0.08))
    cit_c = build_r6_rig("CIT_C", (0.88, 0.70, 0.16), (0.28, 0.22, 0.18), hair_col=(0.45, 0.24, 0.10))
    hero_sh = build_r6_rig("HERO_SHADOW", (0, 0, 0), (0, 0, 0), is_shadow=True)
    cit_sh = build_r6_rig("CIT_SHADOW", (0, 0, 0), (0, 0, 0), is_shadow=True)
    pop_exclaim = add_3d_popup("POP_EXCLAIM", "!?", cam, (1.0, 0.80, 0.06))
    pop_alert = add_3d_popup("POP_ALERT", "!", cam, (1.0, 0.22, 0.14))
    pop_qmarks = add_3d_popup("POP_QMARKS", "???", cam, (1.0, 0.86, 0.10))
    pose_rig(hero_sh, 1, loc=(24.0, 4.0, -5.0), yaw=0, scale=(1, 1, 0.04))
    pose_rig(cit_sh, 1, loc=(0.0, 4.0, -5.0), yaw=0, scale=(1, 1, 0.04))
    set_face(hero_sh, "angry", 1)
    set_face(cit_sh, "angry", 1)
    # SHOT 1 (f 1..68): ZONE 1 SALOON PORCH — 110-DEGREE ORBIT!
    pose_rig(hero, 1, loc=(0.0, -9.6, 0.40), yaw=0.0,
             pelvis_rot=(-0.06, 0, 0), arm_l=(0.45, 0.22, 0), arm_r=(0.75, -0.25, 0))
    pose_rig(hero, 34, loc=(0.0, -9.6, 0.40), yaw=0.0,
             pelvis_rot=(-0.10, 0.04, 0.08), head_rot=(-0.05, 0.06, 0.05),
             arm_l=(0.95, 0.35, 0), arm_r=(0.35, -0.18, 0))
    pose_rig(hero, 68, loc=(0.0, -9.6, 0.40), yaw=0.0,
             pelvis_rot=(-0.05, 0, -0.05), arm_l=(0.35, 0.16, 0), arm_r=(1.10, -0.35, 0))
    animate_talking(hero, 2, 62, "smug")
    animate_orbit(cam, cam_target, 1, 68, center=(0.0, -9.6), radius=2.7,
                  z_start=1.95, z_end=2.25, ang_start_deg=65, ang_end_deg=170, tgt_z=1.72, lens=32.0)
    # SHOT 2 (f 69..144): ZONE 2 EAST CROSSROADS — LOOK DOWN & SPRINT!
    pose_rig(hero, 69, loc=(17.0, 4.0, 0.0), yaw=-math.pi / 2)
    set_face(cit_a, "smug", 69)
    pose_rig(cit_a, 69, loc=(6.0, 2.0, 0.0), yaw=math.pi / 2)
    pose_rig(cit_a, 86, loc=(4.6, 2.0, 0.0), yaw=math.pi / 2,
             pelvis_rot=(-0.18, 0, 0), head_rot=(-0.62, 0, 0),
             arm_l=(0.35, 0.2, 0), arm_r=(0.35, -0.2, 0))
    pose_rig(cit_sh, 69, loc=(3.8, 2.0, 0.02), yaw=-math.pi / 2, scale=(1.0, 1.3, 0.03))
    pose_rig(cit_sh, 92, loc=(3.8, 2.0, 0.02), yaw=-math.pi / 2, scale=(1.0, 1.3, 0.03))
    set_face(cit_a, "shock", 92)
    show_popup(pop_exclaim, (4.6, 2.0, 2.65), 92, 114, scale=0.95)
    pose_rig(cit_a, 98, loc=(4.6, 2.0, 0.14), yaw=math.pi / 2,
             pelvis_rot=(0.15, 0, 0), head_rot=(-0.35, 0, 0),
             arm_l=(2.2, 0.45, 0), arm_r=(2.2, -0.45, 0))
    animate_sprint(cit_a, 102, 144, (4.6, 2.0), (-3.0, 1.2), step_frames=5, arms_up=True)
    key_cam(cam, cam_target, 69, (4.8, -3.6, 1.75), (4.6, 2.0, 1.15), lens=30.0)
    key_cam(cam, cam_target, 98, (4.4, -3.6, 1.60), (4.3, 2.0, 1.05), lens=30.0)
    key_cam(cam, cam_target, 144, (-1.8, -3.6, 1.65), (-2.6, 1.2, 1.20), lens=30.0)
    # SHOT 3 (f 145..204): 180-DEGREE REVERSE CHASE PAST FOUNTAIN!
    pose_rig(cit_sh, 145, loc=(-1.2, 1.4, 0.0), yaw=yaw_toward(-1.2, 1.4, -3.5, 7.5), scale=(1.0, 1.0, 0.12))
    pose_rig(cit_sh, 155, loc=(-1.6, 2.2, 0.0), yaw=yaw_toward(-1.2, 1.4, -3.5, 7.5), scale=(1.0, 1.0, 1.0))
    animate_sprint(cit_a, 145, 204, (-3.0, 2.0), (-3.8, 10.5), step_frames=5, arms_up=True)
    animate_sprint(cit_sh, 156, 204, (-1.8, 2.4), (-3.3, 8.4), step_frames=5, arms_up=False)
    key_cam(cam, cam_target, 145, (-4.2, 7.5, 1.55), (-2.4, 2.2, 1.25), lens=32.0)
    key_cam(cam, cam_target, 204, (-5.2, 14.5, 1.65), (-3.5, 9.2, 1.25), lens=32.0)
    # SHOT 4 (f 205..306): OVERHEAD CRANE SWEEP ACROSS TOWN SQUARE!
    pose_rig(cit_sh, 205, loc=(0, 0, -8.0))
    # Preserve each object's prior visibility before hiding the entire shadow rig.
    for obj in (cit_sh["root"], *cit_sh["root"].children_recursive):
        kf_vis(obj, not obj.hide_render, 204)
        kf_vis(obj, False, 205)
    set_face(cit_a, "shock", 205)
    set_face(cit_b, "shock", 205)
    set_face(cit_c, "shock", 205)
    for i, (fx, fy, fz, f) in enumerate([
        (-6.2, 5.0, 0.0, 205), (-4.0, 4.6, 0.75, 224), (-2.2, 4.2, 0.0, 240),
        (-4.2, 4.6, 0.75, 265), (-6.2, 5.0, 0.0, 286), (-5.2, 5.2, 0.55, 306),
    ]):
        pose_rig(cit_a, f, loc=(fx, fy, fz), yaw=-math.pi / 2 if i % 2 == 0 else math.pi / 2,
                 arm_l=(2.4, 0.4, 0), arm_r=(2.4, -0.4, 0),
                 hip_l=(0.6 if fz > 0 else 0, 0, 0), hip_r=(-0.6 if fz > 0 else 0, 0, 0))
    animate_sprint(cit_b, 205, 306, (6.4, -2.5), (6.4, 10.0), step_frames=5, arms_up=True)
    for i, (fx, fy, fz, f) in enumerate([
        (-4.5, 12.6, 0.0, 205), (-1.5, 12.6, 0.80, 228), (1.8, 12.6, 0.0, 250),
        (4.5, 12.6, 0.75, 278), (2.2, 12.6, 0.0, 306),
    ]):
        pose_rig(cit_c, f, loc=(fx, fy, fz), yaw=-math.pi / 2,
                 arm_l=(2.2, 0.35, 0), arm_r=(2.2, -0.35, 0),
                 hip_l=(0.55 if fz > 0 else 0, 0, 0), hip_r=(-0.55 if fz > 0 else 0, 0, 0))
    key_cam(cam, cam_target, 205, (-7.5, -6.5, 9.5), (0.0, 5.5, 0.8), lens=28.0)
    key_cam(cam, cam_target, 306, (8.0, -3.0, 7.2), (0.5, 6.2, 0.9), lens=30.0)
    # SHOT 5 (f 307..378): ZONE 3 CANYON PASS — LOW HEROIC ORBIT!
    set_face(hero, "smug", 307)
    animate_talking(hero, 307, 368, "smug")
    animate_sprint(hero, 307, 345, (19.0, 4.0), (23.2, 4.0), step_frames=7, arms_up=False)
    pose_rig(hero, 354, loc=(23.5, 4.0, 0.0), yaw=-math.pi / 2,
             pelvis_rot=(0.08, 0, 0), head_rot=(0.12, 0, 0),
             arm_l=(0.15, 0.25, 0), arm_r=(0.15, -0.25, 0))
    pose_rig(hero, 378, loc=(23.5, 4.0, 0.0), yaw=-math.pi / 2,
             pelvis_rot=(0.10, 0, 0), head_rot=(0.14, 0, 0),
             arm_l=(0.12, 0.28, 0), arm_r=(0.12, -0.28, 0))
    animate_orbit(cam, cam_target, 307, 378, center=(23.2, 4.0), radius=3.0,
                  z_start=1.15, z_end=1.65, ang_start_deg=-65, ang_end_deg=35, tgt_z=1.35, lens=32.0)
    # SHOT 6 (f 379..474): OTS REVERSE REVEAL — GIANT ANGRY SHADOW!
    hero_yaw_z3 = yaw_toward(23.5, 4.0, 20.0, 2.5)
    sh_yaw_z3 = yaw_toward(25.3, 4.6, 23.5, 4.0)
    pose_rig(hero, 379, loc=(23.5, 4.0, 0.0), yaw=hero_yaw_z3,
             arm_l=(0.15, 0.16, 0), arm_r=(0.15, -0.16, 0))
    pose_rig(hero, 474, loc=(23.5, 4.0, 0.0), yaw=hero_yaw_z3,
             arm_l=(0.15, 0.16, 0), arm_r=(0.15, -0.16, 0))
    set_face(hero_sh, "angry", 379)
    pose_rig(hero_sh, 379, loc=(25.3, 4.6, 0.02), yaw=sh_yaw_z3, scale=(1.1, 1.6, 0.03))
    pose_rig(hero_sh, 412, loc=(25.3, 4.6, 0.02), yaw=sh_yaw_z3, scale=(1.15, 1.9, 0.04))
    pose_rig(hero_sh, 444, loc=(25.3, 4.6, 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(-0.18, 0, 0), arm_l=(1.2, 0.55, 0), arm_r=(1.2, -0.55, 0))
    pose_rig(hero_sh, 474, loc=(25.1, 4.5, 0.0), yaw=sh_yaw_z3, scale=(1.15, 1.15, 1.15),
             pelvis_rot=(-0.22, 0, 0), arm_l=(1.55, 0.65, 0), arm_r=(1.55, -0.65, 0))
    key_cam(cam, cam_target, 379, (21.5, 2.2, 1.75), (24.8, 4.4, 0.55), lens=32.0)
    key_cam(cam, cam_target, 425, (21.8, 2.5, 1.65), (25.2, 4.6, 1.20), lens=34.0)
    key_cam(cam, cam_target, 474, (22.6, 3.1, 1.60), (25.1, 4.5, 1.65), lens=38.0)
    # SHOT 7 (f 475..546): WHIP-CUT BACK TO TOWN PORCH — "RUN!"
    set_face(cit_a, "shock", 475)
    set_face(cit_b, "shock", 475)
    for step_i, f in enumerate(range(475, 547, 8)):
        b = 0.14 if step_i % 2 == 0 else 0.0
        pose_rig(cit_a, f, loc=(-1.0, -9.8, 0.40 + b), yaw=yaw_toward(-1.0, -9.8, 23.5, 4.0),
                 pelvis_rot=(0.10, 0, 0), arm_l=(2.75, 0.35, 0), arm_r=(2.75, -0.35, 0))
        pose_rig(cit_b, f, loc=(1.0, -9.8, 0.40 + (0.14 - b)), yaw=yaw_toward(1.0, -9.8, 23.5, 4.0),
                 pelvis_rot=(0.10, 0, 0), arm_l=(2.75, 0.35, 0), arm_r=(2.75, -0.35, 0))
    show_popup(pop_alert, (0.0, -9.8, 2.95), 482, 544, scale=1.15)
    key_cam(cam, cam_target, 475, (0.4, -4.8, 1.85), (0.0, -9.8, 1.80), lens=29.0)
    key_cam(cam, cam_target, 546, (0.2, -5.3, 1.95), (0.0, -9.8, 1.85), lens=29.0)
    # SHOT 8 (f 547..644): ZONE 3 — SKID STOP & ARMS CROSSED!
    chicken_yaw = yaw_toward(23.5, 4.0, 22.8, 0.2)
    set_face(hero, "smug", 547)
    animate_talking(hero, 547, 636, "smug")
    pose_rig(hero, 547, loc=(22.4, 3.6, 0.0), yaw=chicken_yaw,
             pelvis_rot=(-0.18, 0, 0), arm_l=(0.7, 0.1, 0), arm_r=(-0.7, -0.1, 0),
             hip_l=(-0.6, 0, 0), hip_r=(0.6, 0, 0))
    pose_rig(hero, 574, loc=(23.3, 3.9, 0.0), yaw=chicken_yaw,
             pelvis_rot=(0.18, 0, 0), head_rot=(-0.05, 0, 0),
             arm_l=(-0.3, 0.45, 0), arm_r=(-0.3, -0.45, 0),
             hip_l=(0.45, 0, 0), hip_r=(-0.35, 0, 0))
    pose_rig(hero, 608, loc=(23.5, 4.0, 0.0), yaw=chicken_yaw,
             pelvis_rot=(0.06, 0, 0), head_rot=(0.06, 0.08, 0),
             arm_l=(1.18, -0.62, 0.35), arm_r=(1.18, 0.62, -0.35),
             hip_l=(0, 0, 0), hip_r=(0, 0, 0))
    pose_rig(hero, 644, loc=(23.5, 4.0, 0.0), yaw=chicken_yaw,
             pelvis_rot=(0.06, 0, 0), head_rot=(0.06, -0.06, 0),
             arm_l=(1.18, -0.62, 0.35), arm_r=(1.18, 0.62, -0.35))
    pose_rig(hero_sh, 547, loc=(25.2, 4.6, 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(-0.18, 0, 0), arm_l=(1.3, 0.5, 0), arm_r=(1.3, -0.5, 0))
    animate_orbit(cam, cam_target, 547, 644, center=(23.5, 4.0), radius=2.7,
                  z_start=1.35, z_end=1.65, ang_start_deg=-155, ang_end_deg=-95, tgt_z=1.38, lens=35.0)
    # SHOT 9 (f 645..738): FULL-BODY 360-DEG CHICKEN DANCE + LAUGH!
    set_face(hero, "talk", 645)
    set_face(hero, "laugh", 710)
    for idx, f in enumerate(range(645, 739, 5)):
        s = 1.0 if idx % 2 == 0 else -1.0
        flap_up = (idx % 2 == 0)
        al = (0.55, 1.45 if flap_up else 0.55, 0.45 * s)
        ar = (0.55, -1.45 if flap_up else -0.55, 0.45 * s)
        hop_z = 0.22 if flap_up else 0.0
        pose_rig(
            hero, f, loc=(23.5, 4.0, hop_z), yaw=chicken_yaw + 0.22 * s,
            pelvis_rot=(-0.12, 0.16 * s, 0.25 * s),
            head_rot=(0.15 * s, 0.20 * s, -0.18 * s),
            arm_l=al, arm_r=ar,
            hip_l=(0.75 if s > 0 else -0.25, 0.15, 0),
            hip_r=(0.75 if s < 0 else -0.25, -0.15, 0),
        )
    animate_orbit(cam, cam_target, 645, 738, center=(23.6, 4.0), radius=3.8,
                  z_start=1.45, z_end=1.65, ang_start_deg=-130, ang_end_deg=-45, tgt_z=1.15, lens=30.0)
    # SHOT 10 (f 739..836): SHADOW FROZE & CONFUSED HEAD TILT!
    set_face(hero_sh, "confused", 739)
    pose_rig(hero_sh, 739, loc=(25.2, 4.6, 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(0, 0, 0), head_rot=(0, 0, 0),
             arm_l=(0.25, 0.28, 0), arm_r=(0.25, -0.28, 0))
    pose_rig(hero_sh, 774, loc=(25.2, 4.6, 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(0, 0.06, 0), head_rot=(0.05, 0.56, 0),
             arm_l=(0.35, 0.35, 0), arm_r=(0.15, -0.15, 0))
    pose_rig(hero_sh, 836, loc=(25.2, 4.6, 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(0, 0.08, 0), head_rot=(0.05, 0.60, 0),
             arm_l=(0.35, 0.35, 0), arm_r=(0.15, -0.15, 0))
    show_popup(pop_qmarks, (25.6, 3.6, 2.35), 765, 835, scale=0.95)
    key_cam(cam, cam_target, 739, (24.2, 2.0, 1.75), (25.2, 4.6, 1.72), lens=36.0)
    key_cam(cam, cam_target, 836, (24.5, 2.3, 1.72), (25.2, 4.6, 1.74), lens=42.0)
    # SHOT 11 (f 837..910): CLUMSY COPY -> BIG CACTUS CRASH!
    set_face(hero, "laugh", 837)
    for idx, f in enumerate(range(837, 911, 8)):
        b = 0.08 if idx % 2 == 0 else 0.0
        pose_rig(hero, f, loc=(22.4, 3.4, b), yaw=yaw_toward(22.4, 3.4, 25.6, 4.9),
                 pelvis_rot=(0.10, 0, 0), arm_l=(0.9, -0.3, 0), arm_r=(0.9, 0.3, 0))
    for idx, f in enumerate(range(837, 877, 6)):
        u = (f - 837) / 40.0
        sx = 24.6 + 1.15 * u
        sy = 4.5 + 0.55 * u
        s = 1.0 if idx % 2 == 0 else -1.0
        pose_rig(hero_sh, f, loc=(sx, sy, 0.12 if s > 0 else 0.0), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
                 pelvis_rot=(0.10 * u, 0.22 * s, 0.18 * s),
                 head_rot=(0.05, 0.35 * s, 0),
                 arm_l=(0.6, 1.35 if s > 0 else 0.4, 0),
                 arm_r=(0.6, -0.4 if s > 0 else -1.35, 0),
                 hip_l=(0.45 * s, 0, 0), hip_r=(-0.45 * s, 0, 0))
    set_face(hero_sh, "shock", 878)
    show_popup(pop_exclaim, (25.8, 5.0, 2.85), 878, 909, scale=1.15)
    pose_rig(hero_sh, 882, loc=(25.85, 5.05, 0.38), yaw=sh_yaw_z3, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(0.95, 0.15, 0), head_rot=(-0.4, 0, 0),
             arm_l=(2.6, 0.85, 0), arm_r=(2.6, -0.85, 0),
             hip_l=(1.15, 0, 0), hip_r=(0.85, 0, 0))
    pose_rig(hero_sh, 896, loc=(25.6, 4.9, 0.65), yaw=sh_yaw_z3 + 0.6, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(0.55, -0.25, 0), head_rot=(0.2, 0, 0),
             arm_l=(2.8, 0.6, 0), arm_r=(2.8, -0.6, 0),
             hip_l=(-0.7, 0, 0), hip_r=(0.9, 0, 0))
    pose_rig(hero_sh, 910, loc=(26.0, 4.2, 0.0), yaw=-math.pi / 2, scale=(1.12, 1.12, 1.12),
             pelvis_rot=(-0.3, 0, 0), arm_l=(2.7, 0.4, 0), arm_r=(2.7, -0.4, 0))
    key_cam(cam, cam_target, 837, (23.8, -0.4, 1.95), (24.6, 4.5, 1.25), lens=32.0)
    key_cam(cam, cam_target, 877, (24.2, -0.2, 1.90), (25.3, 4.8, 1.35), lens=32.0)
    key_cam(cam, cam_target, 881, (24.45, -0.1, 2.12), (25.7, 5.0, 1.45), lens=34.0)
    key_cam(cam, cam_target, 885, (24.05, -0.2, 1.75), (25.7, 5.0, 1.35), lens=34.0)
    key_cam(cam, cam_target, 892, (24.3, -0.1, 1.92), (25.7, 5.0, 1.40), lens=32.0)
    key_cam(cam, cam_target, 910, (24.5, -0.1, 1.92), (25.8, 4.8, 1.35), lens=32.0)
    # SHOT 12 (f 911..964): OPEN HORIZON ESCAPE -> LAUGH FINALE!
    animate_sprint(hero_sh, 911, 938, (26.5, 4.0), (39.0, 4.2), step_frames=4, arms_up=True)
    key_cam(cam, cam_target, 911, (22.8, 2.8, 1.85), (30.0, 4.1, 1.65), lens=30.0)
    key_cam(cam, cam_target, 938, (23.2, 3.0, 1.95), (36.0, 4.2, 1.75), lens=32.0)
    set_face(hero, "laugh", 939)
    for idx, f in enumerate((939, 947, 955, 964)):
        hop = 0.24 if idx % 2 == 1 else 0.0
        pose_rig(hero, f, loc=(23.5, 4.0, hop), yaw=hero_yaw_z3,
                 pelvis_rot=(0.12 if hop > 0 else 0.04, 0, 0),
                 head_rot=(0.18 if hop > 0 else 0.06, 0, 0),
                 arm_l=(2.6 if hop > 0 else 0.4, 0.45, 0),
                 arm_r=(2.6 if hop > 0 else 0.4, -0.45, 0))
    animate_orbit(cam, cam_target, 939, 964, center=(23.5, 4.0), radius=2.55,
                  z_start=1.35, z_end=1.60, ang_start_deg=-115, ang_end_deg=-80, tgt_z=1.42, lens=36.0)
    return scene

# Workflow CLI: 20 workers write disjoint frames, including markers for idle preview workers.
if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=['preview', 'full'], default='preview')
    parser.add_argument('--chunk', type=int, default=1)
    parser.add_argument('--output-dir', default='build')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not 1 <= args.chunk <= 20:
        parser.error('--chunk must be between 1 and 20')
    scene = build_scene()
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_percentage = 100
    if args.mode == 'preview':
        scene.render.resolution_x, scene.render.resolution_y = 360, 640
        scene.cycles.samples = int(os.environ.get('PREVIEW_SAMPLES', '6'))
        scene.cycles.max_bounces = int(os.environ.get('PREVIEW_MAX_BOUNCES', '2'))
    else:
        scene.cycles.samples = int(os.environ.get('FULL_CPU_SAMPLES', '4'))
        scene.cycles.adaptive_threshold = float(os.environ.get('FULL_CPU_ADAPTIVE_THRESHOLD', '0.10'))
        scene.cycles.max_bounces = int(os.environ.get('FULL_CPU_MAX_BOUNCES', '1'))
        scene.cycles.glossy_bounces = int(os.environ.get('FULL_CPU_GLOSSY_BOUNCES', '0'))
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    if os.environ.get('SHADOW_DEVICE') == 'GPU':
        prefs = bpy.context.preferences.addons['cycles'].preferences
        devices = []
        for backend in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                devices = [d for d in prefs.devices if d.type != 'CPU']
                if devices:
                    for device in prefs.devices:
                        device.use = device in devices
                    break
            except Exception:
                devices = []
        if not devices:
            raise RuntimeError('No supported Kaggle GPU available')
        scene.cycles.device = 'GPU'
    output = Path(args.output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if args.mode == 'preview':
        for i, frame_number in enumerate(PREVIEW_FRAMES_16):
            if i % 20 != args.chunk - 1:
                continue
            scene.frame_set(frame_number)
            scene.render.filepath = str(output / f'shot_{i:02d}.png')
            bpy.ops.render.render(write_still=True)
        (output / f'demo_chunk_{args.chunk:02d}.txt').write_text('ok')
    else:
        n = scene.frame_end - scene.frame_start + 1
        first = scene.frame_start + (args.chunk - 1) * n // 20
        last = scene.frame_start + args.chunk * n // 20
        if os.environ.get('SHADOW_ALL_FRAMES') == '1':
            first, last = scene.frame_start, scene.frame_end + 1
        for frame_number in range(first, last):
            scene.frame_set(frame_number)
            scene.render.filepath = str(output / f'frame_{frame_number:04d}.png')
            bpy.ops.render.render(write_still=True)
