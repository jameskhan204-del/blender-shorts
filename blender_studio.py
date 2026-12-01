"""A cinematic, six-shot Cycles CPU cafeteria short. Run with -- preview/full."""
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sample_frames = [24, 72, 120, 168, 216, 264]
OUTPUT = Path(__file__).resolve().parent / 'build'
OUTPUT.mkdir(exist_ok=True)
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['preview']
mode = args[0] if args else 'preview'
if mode not in {'preview', 'full'}:
    raise SystemExit('Expected preview or full')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 12
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 288
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = False
def rgb(hex_color):
    """Convert authored sRGB hex colors to Blender scene-linear RGB."""
    values = [int(hex_color.lstrip('#')[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values)

scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (*rgb('#1D8FE1'), 1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.35
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - High Contrast'
scene.view_settings.exposure = -0.35

def material(name, color, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = 0.48
    shader.inputs['Metallic'].default_value = metallic
    return mat

cream = material('Warm stone', rgb('#9C9489'))
navy = material('Deep navy walls', rgb('#1E293B'))
crimson = material('Crimson enamel', rgb('#DC2626'))
teal = material('Rich teal', rgb('#087F8C'))
wood = material('Warm wood', rgb('#B07D4F'))
steel = material('Brushed steel', (0.44, 0.53, 0.60), 0.7)
white = material('Ceramic white', (0.98, 0.98, 0.94))
dark = material('Charcoal', (0.025, 0.035, 0.055))
leaf = material('Salad green', (0.22, 0.65, 0.07))
tomato = material('Tomato', (0.9, 0.07, 0.035))
yellow = material('Golden noodles', rgb('#FFB703'), 0.25)
gold_shader = yellow.node_tree.nodes['Principled BSDF']
gold_shader.inputs['Emission Color'].default_value = (*rgb('#FFB703'), 1)
gold_shader.inputs['Emission Strength'].default_value = 0.7

def finish(obj, name, mat):
    obj.name = name
    obj.data.materials.append(mat)
    return obj

def box(name, loc, scale, mat, bevel=0.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(obj, name, mat)
    if bevel:
        mod = obj.modifiers.new('Soft edges', 'BEVEL')
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    return obj

def sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=loc)
    obj = bpy.context.object
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(obj, name, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj

def rod(name, a, b, radius, mat):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=radius, depth=(b-a).length, location=(a+b)/2)
    obj = bpy.context.object
    obj.rotation_euler = (b-a).to_track_quat('Z', 'Y').to_euler()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return finish(obj, name, mat)

box('Floor', (0, 0, -0.12), (11, 10, 0.2), cream)
box('Back wall', (0, 3.5, 2.25), (11, 0.18, 4.7), navy)
box('Left wall', (-5.3, 0, 2.25), (0.18, 7, 4.7), navy)
for x in (-3.6, 0, 3.6):
    box('Window frame', (x, 3.36, 2.7), (2.7, 0.1, 1.8), white)
    box('Sky blue window', (x, 3.28, 2.7), (2.45, 0.06, 1.56), material('Sky '+str(x), rgb('#1D8FE1')))
    box('Window mullion', (x, 3.22, 2.7), (0.08, 0.06, 1.6), white)
box('Serving counter', (0, 2.15, 0.6), (8.2, 0.85, 1.2), crimson)
box('Counter top', (0, 2.15, 1.23), (8.5, 1.0, 0.12), steel)
for x in (-2.6, -1.3, 1.3, 2.6):
    box('Food tray', (x, 2.05, 1.33), (0.95, 0.55, 0.08), white)
    for j in range(3):
        sphere('Fresh food', (x-0.25+j*0.24, 2.05, 1.43), (0.15, 0.17, 0.12), leaf if j%2 else tomato)

box('Crimson wall stripe', (0, 3.37, 1.5), (10.6, 0.08, 0.16), crimson)

# Tables are offset to leave a clear view of all three performers.
for x, y in [(-3.25, -0.3), (3.25, 0.2)]:
    box('Table top', (x, y, 0.98), (1.8, 1.2, 0.12), wood)
    for dx in (-0.65, 0.65):
        for dy in (-0.4, 0.4):
            rod('Table leg', (x+dx,y+dy,0), (x+dx,y+dy,0.95), 0.045, steel)
    sphere('Lunch plate', (x,y,1.07), (0.35,0.28,0.035), white)
    sphere('Lunch apple', (x,y,1.18), (0.12,0.12,0.12), tomato)
    for dy in (-0.95, 0.95):
        box('Bench', (x,y+dy,0.52), (1.75,0.35,0.12), teal)
        for dx in (-0.6,0.6):
            rod('Bench leg',(x+dx,y+dy,0),(x+dx,y+dy,0.5),0.05,steel)

def character(name, x, y, shirt_color, skin_color, phase):
    shirt = material(name+' shirt', shirt_color)
    skin = material(name+' skin', skin_color)
    hair = material(name+' hair', (0.065, 0.033, 0.021))
    armdata = bpy.data.armatures.new(name+' skeleton')
    rig = bpy.data.objects.new(name+' rig', armdata)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    def bone(n, a, b, parent=None):
        eb = armdata.edit_bones.new(n)
        eb.head = (x+a[0],y+a[1],a[2])
        eb.tail = (x+b[0],y+b[1],b[2])
        if parent:
            eb.parent = armdata.edit_bones[parent]
    bone('root',(0,0,0),(0,0,1))
    bone('spine',(0,0,1),(0,0,1.65),'root')
    bone('head',(0,0,1.65),(0,0,2.2),'spine')
    for side, sign in [('L',-1),('R',1)]:
        bone('arm.'+side,(sign*0.32,0,1.62),(sign*0.69,0,1.16),'spine')
        bone('forearm.'+side,(sign*0.69,0,1.16),(sign*0.74,-0.04,0.86),'arm.'+side)
        bone('leg.'+side,(sign*0.16,0,1.02),(sign*0.18,0,0.15),'root')
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    def bind(obj, bone_name):
        group = obj.vertex_groups.new(name=bone_name)
        group.add(list(range(len(obj.data.vertices))),1.0,'REPLACE')
        mod = obj.modifiers.new('Armature deformation','ARMATURE')
        mod.object = rig
    def point(a): return (x+a[0],y+a[1],a[2])
    bind(box(name+' torso',point((0,0,1.37)),(0.64,0.4,0.63),shirt,0.12),'spine')
    bind(sphere(name+' head',point((0,0,1.96)),(0.28,0.255,0.32),skin),'head')
    bind(sphere(name+' hair',point((0,0.025,2.14)),(0.29,0.26,0.18),hair),'head')
    for dx in (-0.10,0.10):
        bind(sphere(name+' eye',point((dx,-0.239,2.0)),(0.038,0.027,0.045),white),'head')
        bind(sphere(name+' pupil',point((dx,-0.263,2.0)),(0.018,0.012,0.025),dark),'head')
    if name == 'Boss':
        bind(sphere(name+' shocked mouth',point((0,-0.246,1.85)),(0.055,0.025,0.078),dark),'head')
    else:
        # An asymmetric smile, with the Hero's right corner lifted into a smirk.
        mouth = box(name+' smirk',point((0,-0.251,1.85)),(0.15,0.018,0.022),dark,0.006)
        mouth.rotation_euler[1] = -0.16 if name == 'Chef Hero' else 0
        bind(mouth,'head')
    for dx in (-0.10,0.10):
        brow = box(name+' eyebrow',point((dx,-0.241,2.10 if name == 'Boss' else 2.075)),(0.11,0.024,0.022),hair,0.005)
        brow.rotation_euler[1] = (0.24 if dx < 0 else -0.24) if name == 'Boss' else -0.13
        bind(brow,'head')
    for side, sign in [('L',-1),('R',1)]:
        bind(rod(name+' sleeve',point((sign*0.32,0,1.62)),point((sign*0.69,0,1.16)),0.11,shirt),'arm.'+side)
        bind(rod(name+' forearm',point((sign*0.69,0,1.16)),point((sign*0.74,-0.04,0.86)),0.075,skin),'forearm.'+side)
        bind(sphere(name+' hand',point((sign*0.74,-0.04,0.86)),(0.10,0.085,0.11),skin),'forearm.'+side)
        bind(rod(name+' trouser',point((sign*0.16,0,1.02)),point((sign*0.18,0,0.18)),0.12,dark),'leg.'+side)
        bind(box(name+' shoe',point((sign*0.18,-0.07,0.10)),(0.26,0.42,0.17),white),'leg.'+side)
    for frame in range(1,290,12):
        t = (frame/288)*math.tau*2 + phase
        for n in ['spine','head','arm.L','arm.R','forearm.L','forearm.R']:
            pb = rig.pose.bones[n]
            pb.rotation_mode = 'XYZ'
            if n == 'spine': pb.rotation_euler = (0,0,0.06*math.sin(t))
            elif n == 'head': pb.rotation_euler = (0.04*math.cos(t),0.10*math.sin(t),0)
            elif n.startswith('forearm'): pb.rotation_euler = (0.35+0.35*math.sin(t),0,0)
            else: pb.rotation_euler = (0.15*math.sin(t),0,0.45*math.sin(t+(0 if n.endswith('L') else math.pi)))
            pb.keyframe_insert(data_path='rotation_euler',frame=frame)
    return rig

rival = character('Purple Rival', -1.55, 0.45, rgb('#6D28D9'), rgb('#C98A61'), 0)
hero = character('Chef Hero', 0, 2.85, rgb('#1E293B'), rgb('#C98A61'), 1.6)
boss = character('Boss', 1.65, 0.1, rgb('#1765C1'), rgb('#75452E'), 3.2)

# Hold a true bent-elbow double-biceps flex throughout the Rival's shot.
for frame in (49, 61, 72, 73, 85, 96):
    scene.frame_set(frame)
    for side, sign in [('L', -1), ('R', 1)]:
        upper = rival.pose.bones['arm.'+side]
        lower = rival.pose.bones['forearm.'+side]
        upper_rest = upper.bone.matrix_local.to_quaternion()
        lower_rest = lower.bone.matrix_local.to_quaternion()
        upper_delta = Vector((sign*0.37, 0, -0.46)).rotation_difference(Vector((sign*0.38, 0, 0.28)))
        upper.rotation_euler = (upper_rest.inverted() @ upper_delta @ upper_rest).to_euler('XYZ')
        lower_goal = upper_delta.inverted() @ Vector((-sign*0.07, -0.02, 0.42))
        lower_delta = Vector((sign*0.05, -0.04, -0.30)).rotation_difference(lower_goal)
        lower.rotation_euler = (lower_rest.inverted() @ lower_delta @ lower_rest).to_euler('XYZ')
        upper.keyframe_insert(data_path='rotation_euler', frame=frame)
        lower.keyframe_insert(data_path='rotation_euler', frame=frame)

# A real open bowl with concentric noodles, rather than a solid sphere hiding them.
bowl_center = (0, 1.84, 1.32)
verts, faces = [], []
profile = [(0.10, 0), (0.20, 0.025), (0.35, 0.12), (0.43, 0.25), (0.40, 0.25), (0.32, 0.13), (0.17, 0.065), (0.10, 0.06)]
segments = 64
for radius, z in profile:
    for i in range(segments):
        theta = math.tau*i/segments
        verts.append((radius*math.cos(theta), radius*math.sin(theta), z))
for j in range(len(profile)-1):
    for i in range(segments):
        k = j*segments+i
        faces.append((k,j*segments+(i+1)%segments,(j+1)*segments+(i+1)%segments,k+segments))
mesh = bpy.data.meshes.new('Open noodle bowl mesh')
mesh.from_pydata(verts, [], faces)
mesh.update()
bowl = bpy.data.objects.new('Golden Noodle bowl', mesh)
scene.collection.objects.link(bowl)
bowl.location = bowl_center
bowl.data.materials.append(crimson)
for polygon in mesh.polygons:
    polygon.use_smooth = True

def tube(name, points, radius, mat):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 3
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for p, co in zip(spline.points, points):
        p.co = (*co, 1)
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj

for j in range(7):
    radius = 0.05+j*0.044
    points=[]
    for i in range(100):
        theta=math.tau*i/99
        points.append((radius*math.cos(theta),1.84+radius*math.sin(theta),1.51+0.01*math.sin(theta*5+j)))
    tube('Glowing Golden Noodle strand',points,0.018,yellow)
for x in (-0.16,0.13):
    sphere('Bowl garnish',(x,1.82,1.55),(0.07,0.025,0.018),leaf)
rod('Chopstick 1',(-0.24,1.56,1.60),(0.35,2.05,1.68),0.012,wood)
rod('Chopstick 2',(-0.19,1.53,1.60),(0.40,2.02,1.68),0.012,wood)

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

# Restrained fill lights preserve saturated surfaces and a warm/cool cinema split.
for name,loc,power,size,color in [
        ('Warm key',(0,-3,5),420,4,(1.0,0.82,0.64)),
        ('Cool fill',(-4,1,4),170,3,(0.42,0.65,1.0)),
        ('Golden rim',(3,3,5),500,3,(1.0,0.66,0.28))]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object
    light.name=name
    light.data.energy=power
    light.data.color=color
    light.data.shape='DISK'
    light.data.size=size
    aim(light,(0,1,1.4))
bpy.ops.object.light_add(type='SUN',location=(-3,-4,6))
sun=bpy.context.object
sun.name='Warm golden Sun'
sun.data.energy=2.6
sun.data.color=(1.0,0.92,0.80)
sun.data.angle=math.radians(12)
aim(sun,(0,1,0))
bpy.ops.object.light_add(type='POINT',location=(0,1.84,1.8))
bpy.context.object.name='Golden Noodle practical glow'
bpy.context.object.data.energy=7
bpy.context.object.data.color=rgb('#FFB703')
bpy.context.object.data.shadow_soft_size=0.18

# Every camera uses a TRACK_TO constraint, and every shot is a true timeline cut.
def target_empty(name, location, rig=None):
    target=bpy.data.objects.new(name,None)
    scene.collection.objects.link(target)
    target.location=location
    if rig is not None:
        target.location=(0,0,0)
        follow=target.constraints.new('COPY_LOCATION')
        follow.target=rig
        follow.subtarget='head'
        follow.head_tail=0.58
    return target

hero_face=target_empty('Hero face tracking target',(0,0,0),hero)
boss_face=target_empty('Boss face tracking target',(0,0,0),boss)
shot_specs=[
    # start, preview frame, name, position, target, focal length
    (1,24,'01 Wide cafeteria establishing',(4,-7,4.2),target_empty('Wide target',(0,1.1,1.25)),38),
    (49,72,'02 Low angle Rival flex',(-2.2,-2.3,0.85),target_empty('Rival chest',(-1.55,0.45,1.65)),36),
    (97,120,'03 Hero smirk closeup',(0.15,1.31,2.05),hero_face,55),
    (145,168,'04 Golden Noodle insert',(0.65,-0.15,1.95),target_empty('Noodle bowl target',(0,1.84,1.57)),48),
    (193,216,'05 Boss shocked reaction',(1.85,-1.45,2.09),boss_face,55),
    (241,264,'06 Dramatic Hero finale',(0.95,1.05,1.55),target_empty('Finale target',(0,2.85,1.93)),42),
]
scene.timeline_markers.clear()
shot_cameras={}
for start,preview,name,position,target,lens in shot_specs:
    bpy.ops.object.camera_add(location=position)
    camera=bpy.context.object
    camera.name=name
    camera.data.type='PERSP'
    camera.data.lens=lens
    camera.data.sensor_fit='VERTICAL'
    camera.data.sensor_height=36
    camera.data.clip_start=0.03
    camera.data.clip_end=150
    track=camera.constraints.new('TRACK_TO')
    track.target=target
    track.track_axis='TRACK_NEGATIVE_Z'
    track.up_axis='UP_Y'
    if preview==264:
        target.rotation_euler[1]=math.radians(-12)
        track.use_target_z=True
    marker=scene.timeline_markers.new(name,frame=start)
    marker.camera=camera
    shot_cameras[preview]=camera
scene.camera=shot_cameras[24]
scene.frame_set(24)
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'cafeteria.blend'))
if mode == 'preview':
    for frame in sample_frames:
        scene.frame_set(frame)
        scene.camera=shot_cameras[frame]
        print('Rendering shot',frame,scene.camera.name)
        scene.render.filepath=str(OUTPUT/f'shot_{frame:03d}.png')
        bpy.ops.render.render(write_still=True)
else:
    # Render PNG frames and encode externally for compatibility across Blender versions.
    import subprocess
    frames=OUTPUT/'animation'
    frames.mkdir(exist_ok=True)
    scene.render.filepath=str(frames/'frame_')
    bpy.ops.render.render(animation=True)
    subprocess.run(['ffmpeg','-y','-framerate','24','-i',str(frames/'frame_%04d.png'),
                    '-c:v','libx264','-pix_fmt','yuv420p','-crf','20',str(OUTPUT/'cafeteria.mp4')],check=True)
print('Finished cafeteria render:',mode)
