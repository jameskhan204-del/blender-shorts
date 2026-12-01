"""Config-driven rooftop short. Blender 4.2.3: -- preview | -- full.

All motion is deterministic at an arbitrary frame; preview and full use the same
camera, pose, facial-expression, and caption-word timing evaluation.
"""
import bpy
import json
import math
import os
from pathlib import Path
import sys
import time
import urllib.request
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / 'story_config.json').read_text())
OUTPUT = Path(os.environ.get('RENDER_OUTPUT', ROOT / 'build'))
OUTPUT.mkdir(parents=True, exist_ok=True)
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['preview']
mode = args[0] if args else 'preview'
if mode not in {'preview', 'full'}:
    raise SystemExit('Expected -- preview or -- full')
FPS = CONFIG['fps']
TOTAL = CONFIG['frame_count']
chunk_start = int(args[1]) if len(args) > 1 else 1
chunk_end = int(args[2]) if len(args) > 2 else TOTAL
if mode == 'full':
    chunk_start = max(1, min(TOTAL, chunk_start))
    chunk_end = max(chunk_start, min(TOTAL, chunk_end))
sample_frames = [12, 45, 78, 111, 144, 177, 210, 243, 276, 289, 312, 345, 378, 409, 442, 475, 508, 595]
sample_frames = CONFIG.get('preview_frames', sample_frames)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 8
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.use_adaptive_sampling = True
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.cycles.glossy_bounces = 1
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = int(os.environ.get('RENDER_SCALE', '100'))
scene.render.fps = FPS
scene.frame_start = 1
scene.frame_end = TOTAL
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.film_transparent = False
scene.render.use_persistent_data = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - High Contrast'
scene.view_settings.exposure = -0.35

def rgb(hex_color):
    value = hex_color.lstrip('#')
    values = [int(value[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4 for v in values)

palette = CONFIG['set']['colors']
scene.world.use_nodes = True
background = scene.world.node_tree.nodes['Background']
background.inputs['Color'].default_value = (*rgb(palette['sky']), 1)
background.inputs['Strength'].default_value = 0.35

def material(name, color, metallic=0, roughness=0.48):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb(color), 1)
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return mat

navy = material('Navy rooftop', palette['navy'])
wood = material('Plain warm wood', palette['wood'])
white = material('Porcelain and chef hat', '#E8E4D9')
dark = material('Expression ink', '#0C101B')
crimson = material('Crimson counter', palette['crimson'])
gold = material('Solid golden fork', palette['gold'], 0.8, 0.26)
noodle = material('Golden noodles', palette['gold'], 0.1)
noodle_shader = noodle.node_tree.nodes['Principled BSDF']
noodle_shader.inputs['Emission Color'].default_value = (*rgb(palette['gold']), 1)
marble = material('Veined marble', '#D9D7CC', 0.06, 0.31)
nodes = marble.node_tree.nodes
noise = nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 5
noise.inputs['Detail'].default_value = 3
ramp = nodes.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.43
ramp.color_ramp.elements[0].color = (*rgb('#555C69'), 1)
ramp.color_ramp.elements[1].position = 0.50
ramp.color_ramp.elements[1].color = (*rgb('#D9D7CC'), 1)
marble.node_tree.links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
marble.node_tree.links.new(ramp.outputs['Color'], nodes.get('Principled BSDF').inputs['Base Color'])

def finish(obj, name, mat):
    obj.name = name
    obj.data.materials.append(mat)
    return obj

def box(name, loc, size, mat, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(obj, name, mat)
    if bevel:
        mod = obj.modifiers.new('Soft edges', 'BEVEL')
        mod.width = bevel
        mod.segments = 2
        obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    return obj

def sphere(name, loc, size, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=loc)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    finish(obj, name, mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    return obj

def rod(name, a, b, radius, mat):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=radius, depth=(b-a).length, location=(a+b)/2)
    obj = bpy.context.object
    obj.rotation_euler = (b-a).to_track_quat('Z', 'Y').to_euler()
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return finish(obj, name, mat)

def empty(name, loc=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    obj.location = loc
    return obj

def tube(name, points, radius, mat):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.bevel_depth = radius
    data.bevel_resolution = 2
    spline = data.splines.new('POLY')
    spline.points.add(len(points)-1)
    for p, co in zip(spline.points, points):
        p.co = (*co, 1)
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj

def parent_local(obj, root):
    # Input geometry is authored in root-local coordinates.
    obj.parent = root
    return obj

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z', 'Y').to_euler()

# ROOFTOP KITCHEN: open skyline, marble island, low parapet, and warm festoon bulbs.
box('Rooftop deck', (0, 0.6, -0.12), (11, 9, 0.2), navy)
box('Back parapet', (0, 3.7, 0.5), (11, 0.18, 1.0), navy)
for x in (-5.4, 5.4):
    box('Side parapet', (x, 0.7, 0.5), (0.18, 6, 1.0), navy)
for i in range(17):
    x = -9+i*1.12
    height = 1.6+((i*7)%9)*0.28
    mat = material('Skyline '+str(i), ['#22384F', '#294862', '#344F6E'][i%3])
    box('Distant city tower', (x, 8+(i%3), height/2-0.2), (0.85, 0.9, height), mat, 0.015)
    for z in (0.7, 1.35, 2.0):
        if z < height-0.1:
            box('City window', (x, 7.53+(i%3), z), (0.30, 0.02, 0.10), gold, 0)
box('Kitchen island', (0, 0.9, 0.62), (5.3, 1.0, 1.2), crimson)
box('Marble counter', (0, 0.9, 1.27), (5.6, 1.15, 0.13), marble)
for x in (-2.15, 2.15):
    box('Counter wood inlay', (x, 0.382, 0.65), (0.5, 0.025, 0.8), wood)
box('Back prep unit', (-2.4, 2.8, 0.65), (2.2, 0.6, 1.3), navy)
box('Prep surface', (-2.4, 2.8, 1.34), (2.3, 0.7, 0.08), wood)
for i in range(5):
    sphere('Fresh tomato', (-3+i*0.22, 2.75, 1.45), (0.085, 0.085, 0.09), crimson)
for x in (-4.5, 4.5):
    rod('Festoon pole', (x, 2.9, 0), (x, 2.9, 3.8), 0.035, dark)
tube('Festoon wire', [(x, 2.9, 3.4+0.018*x*x) for x in [i*0.25 for i in range(-18, 19)]], 0.012, dark)
for x in (-4, -3, -2, -1, 0, 1, 2, 3, 4):
    sphere('Warm bulb', (x, 2.9, 3.31+0.018*x*x), (0.06, 0.06, 0.08), noodle)

# CHARACTERS: one armature per actor, expressions and mouth deformation stay bound.
actors = {}
def character(spec):
    name = spec['id']
    x, y = spec['position'][:2]
    shirt = material(name+' costume', spec['shirt'])
    skin = material(name+' skin', spec['skin'])
    hair = material(name+' hair', spec.get('hair', '#25140E'))
    arm = bpy.data.armatures.new(name+' skeleton')
    rig = bpy.data.objects.new(name+' rig', arm)
    scene.collection.objects.link(rig)
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    def bone(n, a, b, parent=None):
        eb = arm.edit_bones.new(n)
        eb.head = (x+a[0], y+a[1], a[2])
        eb.tail = (x+b[0], y+b[1], b[2])
        if parent:
            eb.parent = arm.edit_bones[parent]
    bone('root', (0,0,0), (0,0,1))
    bone('spine', (0,0,1), (0,0,1.65), 'root')
    bone('head', (0,0,1.65), (0,0,2.2), 'spine')
    for side, sign in [('L',-1), ('R',1)]:
        bone('arm.'+side, (sign*0.32,0,1.62), (sign*0.64,0,1.18), 'spine')
        bone('forearm.'+side, (sign*0.64,0,1.18), (sign*0.66,-0.04,0.88), 'arm.'+side)
        bone('leg.'+side, (sign*0.16,0,1.02), (sign*0.18,0,0.15), 'root')
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    def point(p):
        return (x+p[0], y+p[1], p[2])
    def bind(obj, bone_name):
        group = obj.vertex_groups.new(name=bone_name)
        group.add(list(range(len(obj.data.vertices))), 1, 'REPLACE')
        obj.modifiers.new('Armature deformation', 'ARMATURE').object = rig
        return obj
    bind(box(name+' torso', point((0,0,1.37)), (0.64,0.40,0.63), shirt,0.09), 'spine')
    bind(sphere(name+' head',point((0,0,1.96)),(0.28,0.255,0.32),skin),'head')
    bind(sphere(name+' hair',point((0,0.025,2.14)),(0.29,0.26,0.18),hair),'head')
    brows, eyes = [], []
    for dx in (-0.10,0.10):
        bind(sphere(name+' eye white',point((dx,-0.239,2.0)),(0.041,0.025,0.05),white),'head')
        eyes.append(bind(sphere(name+' pupil',point((dx,-0.262,2.0)),(0.018,0.012,0.026),dark),'head'))
        brows.append(bind(box(name+' brow',point((dx,-0.244,2.088)),(0.12,0.025,0.024),hair,0.005),'head'))
    mouth=bind(sphere(name+' animated mouth',point((0,-0.245,1.84)),(0.087,0.021,0.026),dark),'head')
    if spec.get('chef_hat'):
        bind(box(name+' hat band',point((0,0.01,2.29)),(0.57,0.48,0.13),white,0.03),'head')
        for dx, dz in [(-0.17,0.04),(0,0.10),(0.17,0.04)]:
            bind(sphere(name+' toque puff',point((dx,0.015,2.42+dz)),(0.19,0.22,0.17),white),'head')
        bind(box(name+' apron',point((0,-0.214,1.30)),(0.38,0.025,0.46),white,0.015),'spine')
    if spec.get('billionaire'):
        bind(box(name+' silk tie',point((0,-0.216,1.44)),(0.09,0.02,0.35),gold,0.012),'spine')
        bind(sphere(name+' gold lapel',point((0.22,-0.221,1.56)),(0.045,0.018,0.045),gold),'spine')
    for side, sign in [('L',-1),('R',1)]:
        bind(rod(name+' sleeve',point((sign*0.32,0,1.62)),point((sign*0.64,0,1.18)),0.105,shirt),'arm.'+side)
        bind(rod(name+' forearm',point((sign*0.64,0,1.18)),point((sign*0.66,-0.04,0.88)),0.072,skin),'forearm.'+side)
        bind(sphere(name+' hand',point((sign*0.66,-0.04,0.88)),(0.10,0.085,0.11),skin),'forearm.'+side)
        bind(rod(name+' trouser',point((sign*0.16,0,1.02)),point((sign*0.18,0,0.18)),0.115,dark),'leg.'+side)
        bind(box(name+' shoe',point((sign*0.18,-0.07,0.10)),(0.26,0.42,0.17),dark,0.035),'leg.'+side)
    actors[name]={'rig':rig,'mouth':mouth,'brows':brows,'eyes':eyes,'position':(x,y)}
    return rig
for spec in CONFIG['characters']:
    character(spec)

# Plain wooden bowl becomes the golden royal dish; +0.28m X offset is config data.
bowl_root=empty('Animated wooden bowl',CONFIG['props']['bowl']['position'])
profile=[(0.1,0),(0.2,0.025),(0.35,0.12),(0.43,0.25),(0.40,0.25),(0.32,0.13),(0.17,0.065),(0.10,0.06)]
verts,faces=[],[]
segments=48
for radius,z in profile:
    for i in range(segments):
        theta=math.tau*i/segments
        verts.append((radius*math.cos(theta),radius*math.sin(theta),z))
for j in range(len(profile)-1):
    for i in range(segments):
        faces.append((j*segments+i,j*segments+(i+1)%segments,(j+1)*segments+(i+1)%segments,(j+1)*segments+i))
mesh=bpy.data.meshes.new('Open wooden bowl mesh')
mesh.from_pydata(verts,[],faces)
mesh.update()
bowl=bpy.data.objects.new('One dollar wooden bowl',mesh)
scene.collection.objects.link(bowl)
bowl.parent=bowl_root
bowl.data.materials.append(wood)
for face in mesh.polygons:
    face.use_smooth=True
for j in range(7):
    radius=0.05+j*0.044
    points=[(radius*math.cos(math.tau*i/79),radius*math.sin(math.tau*i/79),0.19+0.01*math.sin(i*0.3+j)) for i in range(80)]
    parent_local(tube('Golden noodle strand',points,0.018,noodle),bowl_root)
# Chopsticks lie low and across the bowl rim, never projecting upward into faces.
for dy in (-0.025,0.025):
    parent_local(rod('Low rotated chopstick',(-0.34,-0.16+dy,0.28),(0.24,0.02+dy,0.28),0.009,wood),bowl_root)
# Visible stylized steam; emission is animated on the royal reveal.
steam=material('Warm gold steam','#FFB703')
steam_shader=steam.node_tree.nodes['Principled BSDF']
steam_shader.inputs['Emission Color'].default_value=(*rgb('#FFB703'),1)
for j in (-1,0,1):
    points=[(j*0.13+0.04*math.sin(i*0.6+j),0.015*math.cos(i),0.30+i*0.028) for i in range(14)]
    obj=parent_local(tube('Visible noodle steam',points,0.007,steam),bowl_root)
    obj['steam']=True

fork_root=empty('Falling golden fork')
parent_local(rod('Golden fork handle',(0,0,0),(0,0.36,0),0.018,gold),fork_root)
parent_local(box('Golden fork head',(0,0.40,0),(0.15,0.11,0.026),gold,0.012),fork_root)
for x in (-0.06,-0.02,0.02,0.06):
    parent_local(rod('Golden fork tine',(x,0.42,0),(x,0.55,0),0.009,gold),fork_root)

# Optional custom props are declarative; never execute code from story JSON.
for spec in CONFIG['set'].get('extra_props',[]):
    mat=material(spec['id']+' material',spec['color'])
    if spec['type']=='box':box(spec['id'],spec['position'],spec['size'],mat)
    elif spec['type']=='sphere':sphere(spec['id'],spec['position'],spec['size'],mat)

for name,loc,power,size,color in [
    ('Warm key',(-2,-4,5),370,4,(1.0,0.82,0.65)),
    ('Cool fill',(4,-1,4),150,3,(0.40,0.62,1.0)),
    ('Warm rooftop rim',(0,4,5),450,3,(1.0,0.66,0.27))]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object
    light.name=name
    light.data.energy=power
    light.data.color=color
    light.data.shape='DISK'
    light.data.size=size
    aim(light,(0,0.8,1.3))
bpy.ops.object.light_add(type='SUN',location=(-3,-4,7))
sun=bpy.context.object
sun.name='Golden rooftop sun'
sun.data.energy=2.6
sun.data.color=(1.0,0.92,0.80)
sun.data.angle=math.radians(12)
aim(sun,(0,1,0))
bpy.ops.object.light_add(type='POINT',location=(0,0,0))
glow=bpy.context.object
glow.name='Golden dish practical'
glow.data.color=rgb('#FFB703')
glow.data.shadow_soft_size=0.20

cameras=[]
scene.timeline_markers.clear()
for shot in CONFIG['camera_cuts']:
    target=empty(shot['name']+' target')
    if isinstance(shot['target'],str) and shot['target'].endswith('.face'):
        actor=actors[shot['target'].split('.')[0]]
        follow=target.constraints.new('COPY_LOCATION')
        follow.target=actor['rig']
        follow.subtarget='head'
        follow.head_tail=0.58
    bpy.ops.object.camera_add(location=shot['position'])
    camera=bpy.context.object
    camera.name=shot['name']
    camera.data.type='PERSP'
    camera.data.lens=shot['lens']
    camera.data.sensor_fit='VERTICAL'
    camera.data.sensor_height=36
    camera.data.clip_start=0.025
    camera.data.clip_end=200
    track=camera.constraints.new('TRACK_TO')
    track.target=target
    track.track_axis='TRACK_NEGATIVE_Z'
    track.up_axis='UP_Y'
    if shot.get('roll'):
        target.rotation_euler[1]=math.radians(shot['roll'])
        track.use_target_z=True
    marker=scene.timeline_markers.new(shot['name'],frame=shot['start_frame'])
    marker.camera=camera
    cameras.append((shot,camera,target))

def lerp(a,b,t):
    return Vector(a).lerp(Vector(b),max(0,min(1,t)))

def keyed_path(points,frame):
    if frame<=points[0]['frame']:return Vector(points[0]['value'])
    for a,b in zip(points,points[1:]):
        if frame<=b['frame']:
            return lerp(a['value'],b['value'],(frame-a['frame'])/(b['frame']-a['frame']))
    return Vector(points[-1]['value'])

def pose_direction(actor,bone_name,desired,parent_delta=None):
    pb=actor['rig'].pose.bones[bone_name]
    rest=pb.bone.matrix_local.to_quaternion()
    original=pb.bone.tail_local-pb.bone.head_local
    desired=Vector(desired)
    if parent_delta is not None:desired=parent_delta.inverted()@desired
    delta=original.rotation_difference(desired)
    pb.rotation_euler=(rest.inverted()@delta@rest).to_euler('XYZ')
    return delta

words=CONFIG['words']
def animate_frame(frame):
    t=(frame-1)/FPS
    scene.frame_set(frame)
    for actor_id,actor in actors.items():
        actor['rig'].location=(0,0,0.014*math.sin(t*2.4))
        for pb in actor['rig'].pose.bones:
            pb.rotation_mode='XYZ'
            pb.rotation_euler=(0,0,0)
        actor['rig'].pose.bones['head'].rotation_euler=(0.025*math.sin(t*1.7),0.035*math.sin(t),0)
        events=CONFIG['expressions'].get(actor_id,[{'time':0,'name':'neutral'}])
        expression=next((event['name'] for event in reversed(events) if t>=event['time']),'neutral')
        mouth=actor['mouth']
        opening=0
        active=next((w for w in words if w['start']<=t<w['end'] and w['speaker']==actor_id),None)
        if active:
            phase=(t-active['start'])/max(0.04,active['end']-active['start'])
            opening=(0.25+0.75*abs(math.sin(math.pi*phase*2)))
        mouth.rotation_euler[1]=0
        mouth.scale=(1,1,1)
        if expression=='smug':
            mouth.scale=(1.1,1,0.60+opening*1.7)
            mouth.rotation_euler[1]=-0.18
        elif expression=='shock':mouth.scale=(0.75,1,2.8+opening*1.3)
        elif expression=='angry':mouth.scale=(1.0,1,0.65+opening*2)
        else:mouth.scale=(0.9,1,0.7+opening*2)
        for i,brow in enumerate(actor['brows']):
            sign=-1 if i==0 else 1
            brow.location.z=2.088+(0.075 if expression=='shock' else 0)
            brow.rotation_euler[1]=sign*(0.28 if expression=='angry' else -0.20 if expression=='shock' else 0.10 if expression=='smug' else 0)
        for eye in actor['eyes']:
            eye.scale=(1,1,0.82 if expression=='smug' else 1.1 if expression=='shock' else 1)
        poses=CONFIG['poses'].get(actor_id,[{'time':0,'name':'idle'}])
        pose=next((event['name'] for event in reversed(poses) if t>=event['time']),'idle')
        if pose=='laugh':
            actor['rig'].pose.bones['head'].rotation_euler[0]=-0.13+0.08*math.sin(t*9)
            pose_direction(actor,'arm.R',(0.32,-0.25,-0.22))
        elif pose=='push':
            d=pose_direction(actor,'arm.L',(-0.30,0.38,-0.10))
            pose_direction(actor,'forearm.L',(-0.30,0.22,-0.12),d)
        elif pose=='sniff':actor['rig'].pose.bones['head'].rotation_euler[0]=0.15+0.03*math.sin(t*6)
        elif pose=='bite':
            d=pose_direction(actor,'arm.R',(0.24,-0.25,0.05))
            pose_direction(actor,'forearm.R',(-0.25,-0.12,0.40),d)
        elif pose=='beg':
            for side,sign in [('L',-1),('R',1)]:
                d=pose_direction(actor,'arm.'+side,(sign*0.25,-0.35,-0.05))
                pose_direction(actor,'forearm.'+side,(-sign*0.20,-0.10,0.30),d)
            actor['rig'].pose.bones['head'].rotation_euler[0]=0.10+0.025*math.sin(t*5)
        elif pose=='present':
            d=pose_direction(actor,'arm.R',(0.30,-0.20,-0.15))
            pose_direction(actor,'forearm.R',(0.12,-0.30,0.08),d)
    bowl_root.location=keyed_path(CONFIG['props']['bowl']['motion'],frame)
    fork_root.location=keyed_path(CONFIG['props']['fork']['motion'],frame)
    fork_root.rotation_euler=keyed_path(CONFIG['props']['fork']['rotation'],frame)
    reveal=max(0,min(1,(t-7)/2))
    noodle_shader.inputs['Emission Strength'].default_value=reveal*0.85
    steam_shader.inputs['Emission Strength'].default_value=reveal*0.6
    for obj in bowl_root.children:
        if obj.get('steam'):
            obj.hide_render=t<7
            obj.scale=(1+0.1*math.sin(t*2),1,0.7+0.25*math.sin(t*2.4)**2)
    glow.location=bowl_root.location+Vector((0,0,0.48))
    glow.data.energy=reveal*6
    shot,camera,target=next((v for v in reversed(cameras) if frame>=v[0]['start_frame']),cameras[0])
    progress=(frame-shot['start_frame'])/max(1,shot['end_frame']-shot['start_frame'])
    camera.location=lerp(shot['position'],shot.get('end_position',shot['position']),progress)
    if shot['target']=='bowl':target.location=bowl_root.location+Vector((0,0,0.28))
    elif shot['target']=='fork':target.location=fork_root.location+Vector((0,0.18,0.02))
    elif isinstance(shot['target'],list):target.location=shot['target']
    scene.camera=camera
    bpy.context.view_layer.update()
    return shot['name']

# Live progress: durable artifact plus stdout; a Check Run stays queryable while
# Actions log downloads may be unavailable for an in-progress job.
class Progress:
    def __init__(self):
        self.start=time.monotonic()
        self.durations=[]
        self.check_id=None
        self.token=os.environ.get('GITHUB_TOKEN')
        self.repo=os.environ.get('GITHUB_REPOSITORY')
        self.base='https://api.github.com/repos/'+(self.repo or '')
        if mode=='full' and self.token and self.repo:
            data=self.api('POST','/check-runs',{'name':'Live frame progress','head_sha':os.environ['GITHUB_SHA'],
                'status':'in_progress','external_id':os.environ.get('GITHUB_RUN_ID','local'),
                'details_url':os.environ.get('GITHUB_SERVER_URL','https://github.com')+'/'+self.repo+'/actions/runs/'+os.environ.get('GITHUB_RUN_ID',''),
                'output':{'title':f'Frame 0 / {TOTAL}', 'summary':'Starting Cycles CPU render.'}})
            self.check_id=data.get('id') if data else None
    def api(self,method,path,data):
        try:
            req=urllib.request.Request(self.base+path,data=json.dumps(data).encode(),method=method,
                headers={'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json','User-Agent':'blender-frame-progress','X-GitHub-Api-Version':'2022-11-28'})
            with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
        except Exception as error:
            print('Progress API warning:',type(error).__name__,flush=True)
            return None
    def report(self,frame,count,elapsed):
        self.durations.append(elapsed)
        mean=sum(self.durations)/len(self.durations)
        target=(chunk_end-chunk_start+1) if mode=='full' else len(sample_frames)
        remaining=max(0,target-count)*mean
        payload={'mode':mode,'completed_frames':count,'total_frames':target,'timeline_frame':frame,'chunk_start':chunk_start,'chunk_end':chunk_end,
            'percent':round(count/target*100,2),'elapsed_seconds':round(time.monotonic()-self.start,2),
            'mean_frame_seconds':round(mean,3),'estimated_remaining_seconds':round(remaining),
            'estimated_full_render_seconds':round(mean*TOTAL),'updated_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
        (OUTPUT/'progress.json').write_text(json.dumps(payload,indent=2))
        print(f'Frame {frame} / {TOTAL} (chunk {count} / {target}, {payload["percent"]:.2f}% complete) | ETA {remaining:.0f}s',flush=True)
        if self.check_id:
            data={'output':{'title':f'Frame {frame} / {TOTAL} (chunk {chunk_start}-{chunk_end}, {payload["percent"]:.2f}%)',
                'summary':'```json\n'+json.dumps(payload,indent=2)+'\n```'}}
            if count==target:data.update(status='completed',conclusion='success')
            self.api('PATCH',f'/check-runs/{self.check_id}',data)
        return payload

animate_frame(sample_frames[0])
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'rooftop.blend'))
tracker=Progress()
frames=sample_frames if mode=='preview' else range(chunk_start,chunk_end+1)
if mode=='full':(OUTPUT/'animation').mkdir(exist_ok=True)
for count,frame in enumerate(frames,1):
    started=time.monotonic()
    shot=animate_frame(frame)
    scene.render.filepath=str(OUTPUT/(f'shot_{frame:03d}.png' if mode=='preview' else f'animation/frame_{frame:04d}.png'))
    print(f'RENDER_START frame={frame} shot={shot}',flush=True)
    bpy.ops.render.render(write_still=True)
    payload=tracker.report(frame,count,time.monotonic()-started)
(OUTPUT/'timing.json').write_text(json.dumps(payload,indent=2))
print('RENDER_COMPLETE',mode,flush=True)
