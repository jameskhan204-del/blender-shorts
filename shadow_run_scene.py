import bpy, math

FPS = 24
TOTAL_FRAMES = 964
PREVIEW_FRAMES_16 = [20, 86, 126, 174, 250, 354, 456, 510, 620, 686, 720, 795, 858, 886, 924, 956]

def make_mat(n, c, r=0.85, s=0.14, e=0.0):
    m = bpy.data.materials.new(n); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1.0); b.inputs["Roughness"].default_value = r
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = s
    if e > 0:
        b.inputs["Emission Color"].default_value = (*c, 1.0); b.inputs["Emission Strength"].default_value = e
    return m

def smooth(o):
    for p in o.data.polygons: p.use_smooth = True

def box(n, sz, loc=(0,0,0), rot=(0,0,0), mat=None, par=None, bev=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; o.scale = sz
    bpy.ops.object.transform_apply(scale=True)
    if bev > 0:
        md = o.modifiers.new("B", "BEVEL"); md.width = bev; md.segments = 2; smooth(o)
    if mat: o.data.materials.append(mat)
    if par: o.parent = par
    return o

def cyl(n, r, d, loc=(0,0,0), rot=(0,0,0), mat=None, par=None, v=14):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = n; smooth(o)
    if mat: o.data.materials.append(mat)
    if par: o.parent = par
    return o

def sph(n, r, loc=(0,0,0), sc=(1,1,1), mat=None, par=None, sg=12):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=sg, ring_count=8, radius=r, location=loc)
    o = bpy.context.active_object; o.name = n; o.scale = sc
    bpy.ops.object.transform_apply(scale=True); smooth(o)
    if mat: o.data.materials.append(mat)
    if par: o.parent = par
    return o

def emp(n, loc=(0,0,0), par=None):
    o = bpy.data.objects.new(n, None); bpy.context.collection.objects.link(o)
    o.location = loc; o.rotation_mode = "XYZ"
    if par: o.parent = par
    return o

def kf(o, p, v, f, itp="LINEAR"):
    setattr(o, p, v); o.keyframe_insert(data_path=p, frame=f)
    if o.animation_data and o.animation_data.action:
        for fc in o.animation_data.action.fcurves:
            if fc.data_path == p:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - f) < 0.01: kp.interpolation = itp

def vis(o, show, f):
    for p in ("hide_render", "hide_viewport"):
        kf(o, p, not show, f, "CONSTANT")

def yaw_to(x0, y0, tx, ty):
    return math.atan2(ty - y0, tx - x0) - math.pi / 2.0

def cactus(n, loc, sc, mat, par):
    r = emp(n, loc, par); r.scale = (sc, sc, sc)
    cyl(f"{n}_t", 0.24, 2.5, (0,0,1.25), mat=mat, par=r, v=12); sph(f"{n}_c", 0.24, (0,0,2.5), mat=mat, par=r)
    for s, h, z in ((-1, 0.95, 1.35), (1, 0.85, 1.05)):
        cyl(f"{n}_h{s}", 0.15, 0.55, (0.34*s,0,z), (0,math.pi/2,0), mat=mat, par=r, v=10)
        cyl(f"{n}_v{s}", 0.15, h, (0.56*s,0,z+h/2), mat=mat, par=r, v=10)
        sph(f"{n}_p{s}", 0.15, (0.56*s,0,z+h), mat=mat, par=r, sg=10)

def add_building(n, loc, rot_z, w, d, h, wall_m, trim_m, M, par):
    r = emp(n, loc, par); r.rotation_euler = (0, 0, rot_z)
    box(f"{n}_w", (w, d, h), (0,0,h/2), mat=wall_m, par=r)
    box(f"{n}_par", (w+0.3, 0.4, 1.3), (0, d/2-0.15, h+0.6), mat=trim_m, par=r)
    box(f"{n}_cap", (w+0.5, 0.6, 0.25), (0, d/2-0.15, h+1.3), mat=M["wd"], par=r)
    box(f"{n}_sgn", (w*0.58, 0.14, 0.72), (0, d/2+0.12, h+0.45), mat=M["wlt"], par=r)
    box(f"{n}_dk", (w+0.4, 2.5, 0.28), (0, d/2+1.25, 0.14), mat=M["wd"], par=r)
    box(f"{n}_aw", (w+0.4, 2.7, 0.18), (0, d/2+1.3, 3.25), (0.14,0,0), mat=M["awn"], par=r)
    for px in (-w*0.46, w*0.46): box(f"{n}_ps{px:.1f}", (0.2,0.2,3.1), (px, d/2+2.35, 1.68), mat=M["wd"], par=r)
    box(f"{n}_drf", (1.6, 0.16, 2.3), (0, d/2+0.02, 1.4), mat=M["wd"], par=r)
    box(f"{n}_dr", (1.35, 0.18, 2.15), (0, d/2+0.05, 1.36), mat=M["wlt"], par=r)
    for wx in (-w*0.30, w*0.30):
        box(f"{n}_wf{wx:.1f}", (1.5, 0.14, 1.4), (wx, d/2+0.02, 1.95), mat=M["wlt"], par=r)
        box(f"{n}_wg{wx:.1f}", (1.25, 0.16, 1.15), (wx, d/2+0.05, 1.95), mat=M["win"], par=r)
        box(f"{n}_ws{wx:.1f}", (1.65, 0.26, 0.14), (wx, d/2+0.10, 1.25), mat=M["wd"], par=r)
    cyl(f"{n}_br", 0.34, 0.78, (w*0.36, d/2+1.4, 0.67), mat=M["wd"], par=r, v=12)
    box(f"{n}_cr", (0.68, 0.68, 0.68), (-w*0.36, d/2+1.4, 0.62), (0,0,0.2), mat=M["wlt"], par=r)

def build_world():
    w = bpy.data.worlds.new("W"); bpy.context.scene.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.14, 0.48, 0.88, 1.0); bg.inputs["Strength"].default_value = 0.72
    M = {
        "sand": make_mat("Sand", (0.76, 0.44, 0.18), 0.95, 0.06),
        "road": make_mat("Road", (0.54, 0.30, 0.13), 0.96, 0.06),
        "wd": make_mat("Wd", (0.28, 0.14, 0.06), 0.86, 0.12),
        "wlt": make_mat("Wlt", (0.56, 0.31, 0.12), 0.84, 0.12),
        "ad1": make_mat("Ad1", (0.76, 0.34, 0.16), 0.90, 0.08),
        "ad2": make_mat("Ad2", (0.86, 0.60, 0.26), 0.90, 0.08),
        "ad3": make_mat("Ad3", (0.64, 0.18, 0.12), 0.90, 0.08),
        "ad4": make_mat("Ad4", (0.14, 0.48, 0.52), 0.88, 0.10),
        "awn": make_mat("Awn", (0.68, 0.14, 0.10), 0.88, 0.10),
        "mesa": make_mat("Mesa", (0.62, 0.20, 0.08), 0.96, 0.05),
        "mcap": make_mat("Mcap", (0.84, 0.38, 0.14), 0.95, 0.05),
        "st": make_mat("St", (0.54, 0.46, 0.38), 0.88, 0.10),
        "wat": make_mat("Wat", (0.08, 0.58, 0.86), 0.15, 0.50),
        "cac": make_mat("Cac", (0.09, 0.46, 0.14), 0.80, 0.14),
        "bsh": make_mat("Bsh", (0.18, 0.36, 0.12), 0.92, 0.06),
        "win": make_mat("Win", (0.05, 0.08, 0.12), 0.25, 0.45),
        "lan": make_mat("Lan", (1.0, 0.72, 0.18), 0.2, 0.2, 4.5),
        "ir": make_mat("Ir", (0.10, 0.10, 0.12), 0.5, 0.35),
        "f1": make_mat("F1", (0.88, 0.16, 0.14), 0.9), "f2": make_mat("F2", (0.12, 0.68, 0.74), 0.9),
        "f3": make_mat("F3", (0.96, 0.76, 0.12), 0.9),
    }
    env = emp("ENV")
    box("Floor", (200,200,0.4), (12,4,-0.2), mat=M["sand"], par=env)
    box("RoadNS", (7.4,50,0.03), (0,2,0.006), mat=M["road"], par=env)
    box("RoadEW", (68,7.4,0.03), (15,4,0.014), mat=M["road"], par=env)
    # ZONE 1: DETAILED SALOON & WIDE-OPEN 6m PORCH (zero center posts!)
    box("Sal_B", (11.2, 6.2, 6.2), (0,-15.5,3.1), mat=M["ad3"], par=env)
    box("Sal_P", (11.6, 0.45, 8.0), (0,-12.3,4.0), mat=M["ad1"], par=env)
    box("Sal_Sgn", (6.8, 0.2, 1.0), (0,-12.0,6.2), mat=M["wlt"], par=env)
    box("Porch_D", (11.2, 4.0, 0.4), (0,-10.4,0.2), mat=M["wd"], par=env)
    box("Porch_R", (11.6, 4.4, 0.26), (0,-10.4,3.6), (0.08,0,0), mat=M["wd"], par=env)
    for px in (-5.0, -3.2, 3.2, 5.0): box(f"PP_{px}", (0.24,0.24,3.4), (px,-8.5,1.9), mat=M["wd"], par=env)
    for sx in (-4.1, 4.1): box(f"PR_{sx}", (1.8,0.14,0.14), (sx,-8.5,1.2), mat=M["wlt"], par=env)
    for dx in (-0.52, 0.52): box(f"SD_{dx}", (0.96,0.12,1.65), (dx,-12.1,1.45), mat=M["wlt"], par=env)
    for wx in (-3.2, 3.2):
        box(f"SWf_{wx}", (1.7,0.16,1.5), (wx,-12.1,2.0), mat=M["wlt"], par=env)
        box(f"SWg_{wx}", (1.4,0.18,1.2), (wx,-12.05,2.0), mat=M["win"], par=env)
    for lx in (-2.6, 2.6): box(f"Lan_{lx}", (0.26,0.26,0.38), (lx,-9.0,3.05), mat=M["lan"], par=env)
    cyl("PB1", 0.36, 0.82, (4.0,-9.8,0.81), mat=M["wd"], par=env); box("PC1", (0.76,0.76,0.76), (-4.0,-10.0,0.78), mat=M["wlt"], par=env)
    # ZONE 2: DENSE 360-DEG TOWN PLAZA (6 detailed buildings + fountain + wagon + water tower + lines)
    cyl("F_B", 2.15, 0.68, (0,4,0.34), mat=M["st"], par=env, v=16)
    cyl("F_W", 1.80, 0.56, (0,4,0.40), mat=M["wat"], par=env, v=16)
    cyl("F_P", 0.42, 1.9, (0,4,1.25), mat=M["st"], par=env, v=12)
    cyl("F_T", 1.0, 0.24, (0,4,2.15), mat=M["st"], par=env, v=12)
    cyl("F_J", 0.14, 0.75, (0,4,2.55), mat=M["wat"], par=env, v=10)
    add_building("HotelN", (0,18.5,0), math.pi, 11.4, 5.8, 5.8, M["ad2"], M["ad1"], M, env)
    box("ClkTw", (3.6,3.6,10.8), (0,18.0,5.4), mat=M["ad1"], par=env)
    cyl("ClkF", 1.1, 0.16, (0,16.1,8.8), (math.pi/2,0,0), mat=M["st"], par=env)
    add_building("West1", (-12.0,-2.8,0), -math.pi/2, 7.2, 5.4, 5.0, M["ad1"], M["ad3"], M, env)
    add_building("West2", (-12.0,9.8,0), -math.pi/2, 7.2, 5.4, 5.4, M["ad4"], M["wlt"], M, env)
    add_building("East1", (12.0,-3.2,0), math.pi/2, 7.0, 5.4, 5.0, M["ad2"], M["ad3"], M, env)
    add_building("East2", (12.0,11.6,0), math.pi/2, 7.0, 5.4, 5.4, M["ad3"], M["ad2"], M, env)
    # Western Water Tower & Covered Wagon prop
    for lx in (-1.0,1.0):
        for ly in (-1.0,1.0): box(f"WL_{lx}_{ly}", (0.24,0.24,5.6), (11.0+lx,17.2+ly,2.8), mat=M["wd"], par=env)
    cyl("WT", 2.0, 3.0, (11.0,17.2,6.9), mat=M["wlt"], par=env, v=14)
    # Wagon parked near (-6.5, 3.8)
    box("Wag_B", (1.6, 2.8, 0.75), (-6.6, 3.8, 0.95), mat=M["wlt"], par=env)
    cyl("Wag_T", 0.85, 2.7, (-6.6, 3.8, 1.65), (math.pi/2,0,0), mat=M["st"], par=env, v=12)
    for wx in (-7.45, -5.75):
        for wy in (2.8, 4.8): cyl(f"Wh_{wx}_{wy}", 0.52, 0.14, (wx,wy,0.52), (0,math.pi/2,0), mat=M["wd"], par=env, v=12)
    # Colorful overhead festival pennants (high Z=5.1 so never blocks lenses)
    for ly in (-2.5, 10.0):
        box(f"Ln_{ly}", (17.5,0.05,0.05), (0,ly,5.1), mat=M["ir"], par=env)
        for ci, cx in enumerate((-5.5,-3.3,-1.1,1.1,3.3,5.5)):
            box(f"Cl_{ly}_{ci}", (0.75,0.07,0.95), (cx,ly,4.6), mat=(M["f1"],M["f2"],M["f3"])[ci%3], par=env)
    # ZONE 3: RICH DESERT CANYON PASS, FENCES, ARCH, BUSHES & HERO CACTUS
    box("ArchN", (4.8,4.8,11.5), (36.5,12.2,5.75), (0,0.08,0.12), mat=M["mesa"], par=env)
    box("ArchS", (4.8,4.8,11.5), (36.5,-4.2,5.75), (0,-0.06,-0.1), mat=M["mesa"], par=env)
    box("ArchT", (5.4,19.0,3.6), (36.5,4.0,12.0), mat=M["mcap"], par=env)
    box("SgnP", (0.2,0.2,2.5), (17.8,8.2,1.25), mat=M["wd"], par=env)
    box("SgnB", (0.14,1.6,0.48), (17.8,8.2,2.2), (0,0,0.22), mat=M["wlt"], par=env)
    # Roadside split-rail fences along Zone 3 sides (outside camera lanes!)
    for fx in (19.5, 22.5, 25.5, 28.5, 31.5):
        box(f"FNp_{fx}", (0.18,0.18,1.3), (fx, 9.2, 0.65), mat=M["wd"], par=env)
        box(f"FSp_{fx}", (0.18,0.18,1.3), (fx, -1.8, 0.65), mat=M["wd"], par=env)
    box("FNr", (13.0,0.12,0.14), (25.5, 9.2, 1.0), mat=M["wlt"], par=env)
    box("FSr", (13.0,0.12,0.14), (25.5, -1.8, 1.0), mat=M["wlt"], par=env)
    # HERO CACTUS at (26.8, 5.8, 0.0)
    cactus("HERO_CACTUS", (26.8, 5.8, 0.0), 1.22, M["cac"], env)
    for i, (cx,cy,sc) in enumerate([(-6.8,-7.6,0.95),(6.8,-7.4,0.95),(19.0,-2.8,1.15),(21.8,10.5,1.25),(29.8,-2.6,1.15),(31.2,10.6,1.25),(42.0,0.8,1.35),(43.2,8.6,1.30)]):
        cactus(f"Cac_{i}", (cx,cy,0), sc, M["cac"], env)
    for i, (bx,by,bs) in enumerate([(18.8,7.4,0.65),(20.8,-1.6,0.55),(28.4,7.6,0.72),(32.0,-1.4,0.65),(4.8,-7.8,0.55),(-4.8,9.0,0.50)]):
        sph(f"Bush_{i}", bs, (bx,by,bs*0.55), (1.3,1.1,0.75), mat=M["bsh"], par=env, sg=8)
    for i, (rx,ry,rs) in enumerate([(16.8,-0.8,0.55),(27.8,6.8,0.52),(30.2,0.2,0.62),(38.8,7.4,0.85),(5.2,0.6,0.42)]):
        sph(f"Rk_{i}", rs, (rx,ry,rs*0.4), (1.4,1.0,0.55), mat=M["mcap"], par=env, sg=8)
    # 360-deg layered mesas well outside all camera paths
    for i, (mx,my,sx,sy,sz) in enumerate([(0,38,26,10,15),(-26,30,24,12,17),(26,32,26,12,16),(-34,4,12,38,16),(-28,-26,24,12,15),(0,-34,34,12,15),(28,-26,26,12,15),(58,18,14,28,18),(58,-10,14,26,17),(68,4,14,24,14)]):
        box(f"Ms_{i}", (sx,sy,sz), (mx,my,sz/2-0.5), mat=M["mesa"], par=env)
        box(f"Mc_{i}", (sx*0.72,sy*0.72,sz*0.36), (mx,my,sz+sz*0.14), mat=M["mcap"], par=env)
    # Punchy golden-hour directional sun + subtle cool-sky bounce fill (high contrast, rich color!)
    sd = bpy.data.lights.new("Sun", "SUN"); sd.energy = 5.2; sd.color = (1.0, 0.90, 0.72); sd.angle = math.radians(1.5)
    sn = bpy.data.objects.new("Sun", sd); bpy.context.collection.objects.link(sn)
    sn.rotation_euler = (math.radians(40), math.radians(-16), math.radians(-35))
    fd = bpy.data.lights.new("Fill", "SUN"); fd.energy = 0.42; fd.color = (0.65, 0.80, 1.0); fd.angle = math.radians(35)
    fl = bpy.data.objects.new("Fill", fd); bpy.context.collection.objects.link(fl)
    fl.rotation_euler = (math.radians(65), math.radians(15), math.radians(145))

def build_rig(n, sc, pc, sk=(0.94,0.76,0.60), hc=(0.07,0.06,0.06), hero=False, sh=False):
    root = emp(f"R_{n}"); pel = emp(f"{n}_P", (0,0,0.72), root)
    if sh:
        bm = make_mat(f"{n}_B", (0.012,0.012,0.018), 0.96, 0.03)
        sm = pm = km = hm = bm; fm = tm = make_mat(f"{n}_W", (1,1,1), 0.1, 0.1, 3.0)
    else:
        sm = make_mat(f"{n}_S", sc, 0.76, 0.15); pm = make_mat(f"{n}_Pn", pc, 0.84, 0.12)
        km = make_mat(f"{n}_K", sk, 0.70, 0.16); hm = make_mat(f"{n}_H", hc, 0.80, 0.14)
        fm = make_mat(f"{n}_F", (0.02,0.02,0.025), 0.4, 0.1, 0.04); tm = make_mat(f"{n}_T", (0.98,0.98,0.98), 0.2, 0.1, 0.4)
    hl = emp(f"{n}_HL", (-0.18,0,0.72), root); hr = emp(f"{n}_HR", (0.18,0,0.72), root)
    box(f"{n}_LL", (0.34,0.34,0.72), (0,0,-0.36), mat=pm, par=hl, bev=0.025)
    box(f"{n}_LR", (0.34,0.34,0.72), (0,0,-0.36), mat=pm, par=hr, bev=0.025)
    box(f"{n}_To", (0.72,0.36,0.76), (0,0,0.38), mat=sm, par=pel, bev=0.03)
    if hero:
        box(f"{n}_Zp", (0.04,0.03,0.72), (0,0.185,0.38), mat=make_mat("Zp",(0.9,0.9,0.94),0.4,0.4), par=pel)
        box(f"{n}_Hd", (0.58,0.20,0.24), (0,-0.20,0.68), mat=make_mat("Hd",(0.58,0.05,0.05),0.82), par=pel, bev=0.04)
    al = emp(f"{n}_AL", (-0.54,0,0.70), pel); ar = emp(f"{n}_AR", (0.54,0,0.70), pel)
    for k, p in (("L",al),("R",ar)):
        box(f"{n}_Sv{k}", (0.32,0.32,0.46), (0,0,-0.17), mat=sm, par=p, bev=0.025)
        box(f"{n}_Hn{k}", (0.30,0.30,0.26), (0,0,-0.53), mat=km, par=p, bev=0.025)
    hd = emp(f"{n}_Hd", (0,0,0.78), pel)
    cyl(f"{n}_Hm", 0.23, 0.44, (0,0,0.24), mat=km, par=hd, v=18)
    sph(f"{n}_Ht", 0.23, (0,0,0.44), (1,1,0.32), mat=km, par=hd, sg=14)
    if not sh:
        sph(f"{n}_Hc", 0.24, (0,-0.055,0.42), (0.98,0.96,0.54), mat=hm, par=hd, sg=12)
        if hero:
            for sx,sy,sz,rx,ry in ((-0.13,0.05,0.51,0.32,-0.32),(0,0.08,0.54,0.38,0),(0.13,0.05,0.51,0.32,0.32),(-0.07,-0.06,0.54,-0.2,-0.2),(0.07,-0.06,0.54,-0.2,0.2)):
                t = sph(f"{n}_Tu{sx:.2f}", 0.09, (sx,sy,sz), (0.85,0.85,1.3), mat=hm, par=hd, sg=10); t.rotation_euler=(rx,ry,0)
        else:
            box(f"{n}_Hb", (0.44,0.24,0.22), (0,-0.13,0.34), mat=hm, par=hd, bev=0.05)
    fy = 0.236
    el = sph(f"{n}_EL", 0.032, (-0.08,fy,0.27), (0.85,0.35,1.25), mat=fm, par=hd, sg=10)
    er = sph(f"{n}_ER", 0.032, (0.08,fy,0.27), (0.85,0.35,1.25), mat=fm, par=hd, sg=10)
    ll = box(f"{n}_LLg", (0.075,0.02,0.022), (-0.08,fy,0.27), (0,0.18,0), mat=fm, par=hd)
    lr = box(f"{n}_LRg", (0.075,0.02,0.022), (0.08,fy,0.27), (0,-0.18,0), mat=fm, par=hd)
    bl = box(f"{n}_BL", (0.085,0.022,0.024), (-0.085,fy+0.004,0.335), mat=fm, par=hd)
    br = box(f"{n}_BR", (0.085,0.022,0.024), (0.085,fy+0.004,0.335), mat=fm, par=hd)
    ms = {"smile": box(f"{n}_MS", (0.12,0.022,0.026), (0,fy,0.175), mat=fm, par=hd, bev=0.008)}
    for mn, w0, h0 in (("talk",0.12,0.075),("laugh",0.16,0.085)):
        me = emp(f"{n}_M{mn}", (0,fy,0.168), hd)
        box(f"{n}_{mn}b", (w0,0.02,h0), (0,0,0), mat=fm, par=me, bev=0.015)
        box(f"{n}_{mn}t", (w0*0.8,0.024,0.024), (0,0.004,0.024), mat=tm, par=me)
        ms[mn] = me
    ms["shock"] = sph(f"{n}_MSh", 0.052, (0,fy,0.165), (0.85,0.35,1.15), mat=fm, par=hd, sg=12)
    msc = emp(f"{n}_MSc", (0,fy,0.17), hd)
    for zi, zx in enumerate((-0.06,-0.02,0.02,0.06)):
        box(f"{n}_Sc{zi}", (0.05,0.024,0.022), (zx,0,0), (0,0.45 if zi%2==0 else -0.45,0), mat=fm, par=msc)
    ms["scowl"] = msc
    return {"r":root,"p":pel,"h":hd,"hl":hl,"hr":hr,"al":al,"ar":ar,"el":el,"er":er,"ll":ll,"lr":lr,"bl":bl,"br":br,"m":ms}

def face(rg, mood, f):
    lg = (mood == "laugh")
    for o in (rg["el"], rg["er"]): vis(o, not lg, f)
    for o in (rg["ll"], rg["lr"]): vis(o, lg, f)
    am = {"smug":"smile","talk":"talk","laugh":"laugh","shock":"shock","angry":"scowl","confused":"shock"}[mood]
    for k, mo in rg["m"].items():
        sh = (k == am); vis(mo, sh, f)
        for ch in mo.children: vis(ch, sh, f)
    ba = {"angry":(0.38,-0.38),"confused":(-0.22,0.28),"shock":(-0.25,0.25)}.get(mood,(0,0))
    kf(rg["bl"], "rotation_euler", (0,ba[0],0), f, "CONSTANT")
    kf(rg["br"], "rotation_euler", (0,ba[1],0), f, "CONSTANT")

def pose(rg, f, loc=None, yaw=None, sc=None, pr=(0,0,0), hr=(0,0,0),
         al=(0.12,0.08,0), ar=(0.12,-0.08,0), hl=(0,0,0), hrr=(0,0,0), itp="LINEAR"):
    if loc is not None: kf(rg["r"], "location", loc, f, itp)
    if yaw is not None: kf(rg["r"], "rotation_euler", (0,0,yaw), f, itp)
    if sc is not None: kf(rg["r"], "scale", sc, f, itp)
    kf(rg["p"], "rotation_euler", pr, f, itp); kf(rg["h"], "rotation_euler", hr, f, itp)
    kf(rg["al"], "rotation_euler", al, f, itp); kf(rg["ar"], "rotation_euler", ar, f, itp)
    kf(rg["hl"], "rotation_euler", hl, f, itp); kf(rg["hr"], "rotation_euler", hrr, f, itp)

def talk(rg, f0, f1, base="smug"):
    t = True
    for f in range(f0, f1, 4): face(rg, "talk" if t else base, f); t = not t
    face(rg, base, f1)

def sprint(rg, f0, f1, p0, p1, st=5, up=False):
    yw = yaw_to(p0[0], p0[1], p1[0], p1[1]); tot = max(1, f1 - f0)
    for i, f in enumerate(range(f0, f1+1, st)):
        u = (f - f0) / tot; s = 1.0 if i%2==0 else -1.0
        al = (2.72, -0.52+0.16*s, 0) if up else (0.95*s, 0.14, 0)
        ar = (2.72, 0.52+0.16*s, 0) if up else (-0.95*s, -0.14, 0)
        pose(rg, f, (p0[0]+(p1[0]-p0[0])*u, p0[1]+(p1[1]-p0[1])*u, 0.10 if i%2==0 else 0.0), yw,
             pr=(-0.24,0.06*s,0.10*s), hr=(0.12,0,-0.06*s), al=al, ar=ar, hl=(-0.85*s,0,0), hrr=(0.85*s,0,0))

def mk_pop(n, txt, cam, col):
    bpy.ops.object.text_add(location=(0,0,-20)); o = bpy.context.active_object; o.name = n
    o.data.body = txt; o.data.align_x = o.data.align_y = "CENTER"
    o.data.extrude = 0.06; o.data.bevel_depth = 0.015; o.data.size = 0.72
    o.data.materials.append(make_mat(f"M_{n}", col, 0.2, 0.1, 2.8))
    c = o.constraints.new("TRACK_TO"); c.target = cam; c.track_axis = "TRACK_Z"; c.up_axis = "UP_Y"
    vis(o, False, 1); return o

def pop(o, loc, f0, f1, sc=1.0):
    kf(o, "location", loc, f0, "CONSTANT"); vis(o, True, f0)
    kf(o, "scale", (0.01,0.01,0.01), f0); kf(o, "scale", (sc*1.25,)*3, f0+3); kf(o, "scale", (sc,)*3, f0+6)
    vis(o, False, f1)

def kcam(cam, tgt, f, cl, tl, lens=34.0):
    kf(cam, "location", cl, f); kf(tgt, "location", tl, f)
    cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f)

def orbit(cam, tgt, f0, f1, ctr, rad, z0, z1, a0, a1, tz=1.2, lens=30.0, st=10):
    for i in range(st+1):
        u = i / st; f = int(round(f0 + (f1 - f0) * u)); a = math.radians(a0 + (a1 - a0) * u)
        kcam(cam, tgt, f, (ctr[0]+rad*math.cos(a), ctr[1]+rad*math.sin(a), z0+(z1-z0)*u), (ctr[0],ctr[1],tz), lens)

def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = TOTAL_FRAMES
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 4
    sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.10
    sc.cycles.max_bounces = 1; sc.cycles.diffuse_bounces = 1; sc.cycles.glossy_bounces = 0
    sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.render.resolution_x = 720; sc.render.resolution_y = 1280;
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 0.12
    for lk in ("AgX - Punchy", "AgX - High Contrast"):
        try: sc.view_settings.look = lk; break
        except Exception: pass
    build_world()
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); bpy.context.collection.objects.link(cam)
    sc.camera = cam; tgt = emp("TGT", (0,0,1.3))
    tr = cam.constraints.new("TRACK_TO"); tr.target = tgt; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"
    hero = build_rig("HERO", (0.88,0.08,0.08), (0.12,0.28,0.58), hero=True)
    cA = build_rig("CA", (0.82,0.58,0.28), (0.34,0.22,0.12), hc=(0.30,0.16,0.08))
    cB = build_rig("CB", (0.08,0.62,0.68), (0.16,0.20,0.28), hc=(0.06,0.06,0.06))
    cC = build_rig("CC", (0.92,0.72,0.12), (0.28,0.18,0.14), hc=(0.45,0.22,0.08))
    cD = build_rig("CD", (0.48,0.22,0.68), (0.20,0.18,0.24), hc=(0.14,0.10,0.08))
    cE = build_rig("CE", (0.20,0.56,0.24), (0.32,0.24,0.16), hc=(0.36,0.20,0.10))
    hsh = build_rig("HSH", (0,0,0), (0,0,0), sh=True)
    csh = build_rig("CSH", (0,0,0), (0,0,0), sh=True)
    pEx = mk_pop("PEx", "!?", cam, (1.0,0.82,0.05)); pAl = mk_pop("PAl", "!", cam, (1.0,0.18,0.12)); pQm = mk_pop("PQm", "???", cam, (1.0,0.88,0.08))
    for rg, p in ((cA,(5.8,2.0,0)),(cB,(6.5,-2.5,0)),(cC,(-4.5,12.5,0)),(cD,(-7.2,8.5,0)),(cE,(7.2,8.5,0)),(hsh,(24.8,5.2,-6)),(csh,(3.8,1.5,-6))):
        pose(rg, 1, p, 0); face(rg, "angry" if rg in (hsh,csh) else "smug", 1)
    # SHOT 1 (1..68): Saloon Porch — clean steady dolly-in (zero pillar blocking!), Hero talks ONLY here
    pose(hero, 1, (0,-9.5,0.40), 0, pr=(-0.05,0,0), al=(0.45,0.22,0), ar=(0.82,-0.25,0))
    pose(hero, 34, (0,-9.5,0.40), 0, pr=(-0.08,0.04,0.06), hr=(-0.04,0.06,0.04), al=(0.95,0.32,0), ar=(0.35,-0.16,0))
    pose(hero, 68, (0,-9.5,0.40), 0, pr=(-0.04,0,-0.04), al=(0.38,0.18,0), ar=(1.05,-0.32,0))
    talk(hero, 2, 62, "smug")
    kcam(cam, tgt, 1, (-0.7,-6.0,1.92), (0,-9.5,1.72), 34.0); kcam(cam, tgt, 68, (0.6,-6.5,1.88), (0,-9.5,1.72), 36.0)
    # SHOT 2 (69..144): East Crossroads — Citizen looks down at shadow & bolts laterally (steady tracking pan)
    pose(hero, 69, (18.2,4.0,0), -math.pi/2)
    face(cA, "smug", 69); pose(cA, 69, (5.8,1.8,0), math.pi/2)
    pose(cA, 86, (4.4,1.8,0), math.pi/2, pr=(-0.22,0,0), hr=(-0.65,0,0), al=(0.3,0.18,0), ar=(0.3,-0.18,0))
    pose(csh, 69, (3.6,1.8,0.02), -math.pi/2, (1,1.3,0.03)); pose(csh, 92, (3.6,1.8,0.02), -math.pi/2, (1,1.3,0.03))
    face(cA, "shock", 92); pop(pEx, (4.4,1.8,2.65), 92, 114, 0.95)
    pose(cA, 98, (4.4,1.8,0.16), math.pi/2, pr=(0.14,0,0), al=(2.65,-0.52,0), ar=(2.65,0.52,0))
    sprint(cA, 102, 144, (4.4,1.8), (-3.2,1.6), 5, True)
    kcam(cam, tgt, 69, (4.5,-3.2,1.8), (4.2,1.8,1.15), 32.0); kcam(cam, tgt, 144, (-1.6,-3.2,1.75), (-2.8,1.6,1.2), 32.0)
    # SHOT 3 (145..204): Reverse Chase past Fountain (zero blocking NPCs!)
    pose(csh, 145, (-1.4,1.6,0), yaw_to(-1.4,1.6,-3.5,8.0), (1,1,0.1))
    pose(csh, 154, (-1.8,2.3,0), yaw_to(-1.4,1.6,-3.5,8.0), (1,1,1))
    sprint(cA, 145, 204, (-3.2,2.0), (-3.6,10.2), 5, True); sprint(csh, 155, 204, (-1.8,2.4), (-3.3,8.2), 5, False)
    kcam(cam, tgt, 145, (-4.3,7.6,1.55), (-2.5,2.3,1.25), 32.0); kcam(cam, tgt, 204, (-4.8,14.2,1.65), (-3.4,9.0,1.25), 32.0)
    # SHOT 4 (205..306): Wide High Crane over Busy Town Square (5 panicked NPCs hopping shade-to-shade!)
    pose(csh, 205, (0,0,-8))
    for rg in (cA,cB,cC,cD,cE): face(rg, "shock", 205)
    for i,(fx,fy,fz,f) in enumerate([(-6.0,5.2,0,205),(-3.8,4.6,0.78,224),(-2.2,4.2,0,242),(-4.0,4.6,0.78,266),(-6.0,5.2,0,288),(-4.8,5.0,0.55,306)]):
        pose(cA, f, (fx,fy,fz), -math.pi/2 if i%2==0 else math.pi/2, al=(2.65,-0.52,0), ar=(2.65,0.52,0), hl=(0.6 if fz else 0,0,0), hrr=(-0.6 if fz else 0,0,0))
    sprint(cB, 205, 306, (6.5,-2.5), (6.5,10.0), 5, True)
    for i,(fx,fy,fz,f) in enumerate([(-4.5,12.5,0,205),(-1.5,12.5,0.82,228),(1.8,12.5,0,252),(4.6,12.5,0.78,278),(2.2,12.5,0,306)]):
        pose(cC, f, (fx,fy,fz), -math.pi/2, al=(2.65,-0.52,0), ar=(2.65,0.52,0), hl=(0.55 if fz else 0,0,0), hrr=(-0.55 if fz else 0,0,0))
    sprint(cD, 205, 306, (-7.0,9.5), (-7.0,-2.0), 6, True); sprint(cE, 205, 306, (5.5,10.5), (-2.0,10.5), 6, True)
    kcam(cam, tgt, 205, (-7.8,-6.2,8.8), (0,5.2,0.9), 28.0); kcam(cam, tgt, 306, (6.8,-5.0,7.6), (0.4,5.8,0.9), 30.0)
    # SHOT 5 (307..378): Canyon Pass — Hero struts into noon sun (NO talking mouth, NO black wall clipping!)
    face(hero, "smug", 307)
    sprint(hero, 307, 344, (18.6,4.0), (23.2,4.0), 7, False)
    hy3 = yaw_to(23.2, 4.0, 22.8, 0.0)
    pose(hero, 354, (23.2,4.0,0), hy3, pr=(0.08,0,0), hr=(0.12,0,0), al=(0.14,0.22,0), ar=(0.14,-0.22,0))
    pose(hero, 378, (23.2,4.0,0), hy3, pr=(0.10,0,0), hr=(0.14,0,0), al=(0.12,0.25,0), ar=(0.12,-0.25,0))
    kcam(cam, tgt, 307, (22.0,0.4,1.20), (21.0,4.0,1.25), 32.0); kcam(cam, tgt, 378, (25.2,1.2,1.35), (23.2,4.0,1.35), 34.0)
    # SHOT 6 (379..474): OTS Reveal — Giant Angry Shadow peels upright right behind Hero
    shy = yaw_to(24.8, 5.2, 23.2, 4.0)
    pose(hero, 379, (23.2,4.0,0), hy3); pose(hero, 474, (23.2,4.0,0), hy3)
    face(hsh, "angry", 379)
    pose(hsh, 379, (24.8,5.2,0.02), shy, (1.1,1.6,0.03)); pose(hsh, 410, (24.8,5.2,0.02), shy, (1.15,1.8,0.04))
    pose(hsh, 442, (24.8,5.2,0), shy, (1.14,1.14,1.14), pr=(-0.18,0,0), al=(1.2,0.5,0), ar=(1.2,-0.5,0))
    pose(hsh, 474, (24.6,5.0,0), shy, (1.16,1.16,1.16), pr=(-0.22,0,0), al=(1.5,0.6,0), ar=(1.5,-0.6,0))
    kcam(cam, tgt, 379, (21.4,1.6,1.65), (24.5,5.0,0.6), 32.0); kcam(cam, tgt, 474, (22.3,2.5,1.60), (24.6,5.0,1.62), 38.0)
    # SHOT 7 (475..546): Cut to Porch Crowd — 3 citizens ALL facing camera with wide-V screaming arms!
    for rg in (cA,cB,cC): face(rg, "shock", 475)
    for i, f in enumerate(range(475, 547, 8)):
        b = 0.16 if i%2==0 else 0.0
        pose(cA, f, (-1.6,-9.6,0.40+b), 0, pr=(0.08,0,0), al=(2.72,-0.54,0), ar=(2.72,0.54,0))
        pose(cB, f, (0.0,-9.6,0.40+(0.16-b)), 0, pr=(0.08,0,0), al=(2.72,-0.54,0), ar=(2.72,0.54,0))
        pose(cC, f, (1.6,-9.6,0.40+b), 0, pr=(0.08,0,0), al=(2.72,-0.54,0), ar=(2.72,0.54,0))
    pop(pAl, (0,-9.6,2.95), 480, 544, 1.15)
    kcam(cam, tgt, 475, (0,-4.2,1.9), (0,-9.6,1.8), 30.0); kcam(cam, tgt, 546, (0,-5.0,1.95), (0,-9.6,1.85), 33.0)
    # SHOT 8 (547..644): Canyon Pass — Skid Stop & TRUE Crossed Arms (no T-pose, no mouth flapping!)
    face(hero, "smug", 547)
    pose(hero, 547, (22.2,3.8,0), hy3, pr=(-0.18,0,0), al=(0.7,0.1,0), ar=(-0.7,-0.1,0), hl=(-0.6,0,0), hrr=(0.6,0,0))
    pose(hero, 574, (23.1,4.0,0), hy3, pr=(0.18,0,0), al=(-0.3,0.4,0), ar=(-0.3,-0.4,0), hl=(0.45,0,0), hrr=(-0.35,0,0))
    pose(hero, 608, (23.2,4.0,0), hy3, pr=(0.05,0,0), hr=(0.06,0.08,0), al=(1.42,0,-0.88), ar=(1.28,0,0.88))
    pose(hero, 644, (23.2,4.0,0), hy3, pr=(0.05,0,0), hr=(0.06,-0.06,0), al=(1.42,0,-0.88), ar=(1.28,0,0.88))
    pose(hsh, 547, (24.8,5.2,0), shy, (1.14,1.14,1.14), pr=(-0.18,0,0), al=(1.3,0.5,0), ar=(1.3,-0.5,0))
    kcam(cam, tgt, 547, (22.2,0.8,1.45), (23.2,4.0,1.38), 34.0); kcam(cam, tgt, 644, (22.9,1.3,1.50), (23.2,4.0,1.38), 36.0)
    # SHOT 9 (645..738): ONE EARNED PAYOFF ORBIT — Wild Chicken Dance + Laugh on Chuckle (f 710)!
    face(hero, "smug", 645); face(hero, "laugh", 710)
    for i, f in enumerate(range(645, 739, 4)):
        s = 1.0 if i%2==0 else -1.0; up = (i%2==0)
        pose(hero, f, (23.2,4.0,0.22 if up else 0.0), hy3+0.20*s, pr=(-0.10,0.16*s,0.22*s), hr=(0.14*s,0.18*s,-0.15*s),
             al=(0.42, 1.48 if up else 0.42, 0.30*s), ar=(0.42, -1.48 if up else -0.42, 0.30*s),
             hl=(0.75 if s>0 else -0.25,0.15,0), hrr=(0.75 if s<0 else -0.25,-0.15,0))
    orbit(cam, tgt, 645, 738, (23.5,4.2), 3.9, 1.45, 1.65, -118, -62, 1.18, 30.0)
    # SHOT 10 (739..836): Shadow Freezes & Tilts Head FRONT-FACING Camera + Centered "???"!
    sh_front = yaw_to(24.8, 5.2, 23.6, 2.0)
    face(hsh, "confused", 739)
    pose(hsh, 739, (24.8,5.2,0), sh_front, (1.14,1.14,1.14), al=(0.22,0.26,0), ar=(0.22,-0.26,0))
    pose(hsh, 774, (24.8,5.2,0), sh_front, (1.14,1.14,1.14), pr=(0,0.06,0), hr=(0.04,0.52,0), al=(0.35,0.32,0), ar=(0.15,-0.15,0))
    pose(hsh, 836, (24.8,5.2,0), sh_front, (1.14,1.14,1.14), pr=(0,0.08,0), hr=(0.04,0.56,0), al=(0.35,0.32,0), ar=(0.15,-0.15,0))
    pop(pQm, (25.6,4.9,2.35), 765, 835, 0.92)
    kcam(cam, tgt, 739, (23.5,1.9,1.72), (25.0,5.2,1.72), 36.0); kcam(cam, tgt, 836, (23.8,2.3,1.72), (25.0,5.2,1.74), 40.0)
    # SHOT 11 (837..910): Clumsy Copy -> Clean Front-of-Cactus Impact (ZERO clipping inside cactus!)
    face(hero, "laugh", 837)
    for i, f in enumerate(range(837, 911, 8)):
        pose(hero, f, (22.0,3.6,0.08 if i%2==0 else 0), yaw_to(22.0,3.6,25.6,5.3), pr=(0.08,0,0), al=(1.1,-0.3,0), ar=(1.1,0.3,0))
    for i, f in enumerate(range(837, 875, 5)):
        u = (f - 837) / 38.0; s = 1.0 if i%2==0 else -1.0
        pose(hsh, f, (24.5+1.35*u, 4.7+0.65*u, 0.14 if s>0 else 0), sh_front, (1.14,1.14,1.14),
             pr=(0.08*u,0.24*s,0.18*s), hr=(0.05,0.36*s,0), al=(0.45,1.42 if s>0 else 0.35,0), ar=(0.45,-0.35 if s>0 else -1.42,0), hl=(0.45*s,0,0), hrr=(-0.45*s,0,0))
    face(hsh, "shock", 876); pop(pEx, (25.9,5.3,2.95), 876, 909, 1.15)
    pose(hsh, 882, (25.95,5.42,0.40), sh_front, (1.14,1.14,1.14), pr=(0.95,0.16,0), hr=(-0.35,0,0), al=(2.65,-0.55,0), ar=(2.65,0.55,0), hl=(1.15,0,0), hrr=(0.85,0,0))
    pose(hsh, 895, (25.6,5.0,0.68), sh_front+0.5, (1.14,1.14,1.14), pr=(0.50,-0.22,0), hr=(0.18,0,0), al=(2.75,-0.55,0), ar=(2.75,0.55,0), hl=(-0.65,0,0), hrr=(0.85,0,0))
    pose(hsh, 910, (26.2,4.2,0), -math.pi/2, (1.14,1.14,1.14), pr=(-0.28,0,0), al=(2.72,-0.52,0), ar=(2.72,0.52,0))
    kcam(cam, tgt, 837, (23.8,-0.6,1.95), (24.6,4.7,1.28), 32.0); kcam(cam, tgt, 875, (24.2,-0.4,1.90), (25.4,5.1,1.35), 32.0)
    kcam(cam, tgt, 880, (24.45,-0.3,2.14), (25.9,5.4,1.48), 34.0); kcam(cam, tgt, 885, (24.05,-0.4,1.74), (25.9,5.4,1.32), 34.0)
    kcam(cam, tgt, 894, (24.3,-0.3,1.92), (25.8,5.2,1.40), 32.0); kcam(cam, tgt, 910, (24.5,-0.3,1.92), (25.9,4.9,1.35), 32.0)
    # SHOT 12 (911..964): Shadow flees through Giant Red Rock Arch -> Hero Laughing Finale (face 100% open!)
    sprint(hsh, 911, 938, (26.4,4.2), (40.5,4.2), 4, True)
    kcam(cam, tgt, 911, (22.5,2.6,1.85), (30.5,4.2,1.65), 30.0); kcam(cam, tgt, 938, (22.9,2.8,1.95), (37.0,4.2,1.75), 32.0)
    face(hero, "laugh", 939)
    for i, f in enumerate((939,947,955,964)):
        h = 0.22 if i%2==1 else 0.0
        pose(hero, f, (23.2,4.0,h), hy3, pr=(0.08 if h else 0.02,0,0), hr=(0.12 if h else 0.04,0,0),
             al=(2.70 if h else 0.45, -0.58 if h else 0.30, 0), ar=(2.70 if h else 0.45, 0.58 if h else -0.30, 0))
    kcam(cam, tgt, 939, (22.4,1.2,1.45), (23.2,4.0,1.45), 35.0); kcam(cam, tgt, 964, (22.9,1.5,1.55), (23.2,4.0,1.48), 38.0)
    return sc

# Workflow CLI: 20 workers write disjoint frames, including markers for idle preview workers.
if __name__ == "__main__":
    import argparse
    import os
    import sys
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
