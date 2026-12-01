"""A self-contained, brightly lit EEVEE cafeteria short. Run with -- preview/full."""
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
engines = scene.render.bl_rna.properties['engine'].enum_items.keys()
scene.render.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in engines else 'BLENDER_EEVEE'
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 288
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = False
if hasattr(scene, 'eevee'):
    if hasattr(scene.eevee, 'taa_render_samples'):
        scene.eevee.taa_render_samples = 32
    if hasattr(scene.eevee, 'use_gtao'):
        scene.eevee.use_gtao = True
scene.world.color = (0.65, 0.72, 0.85)
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.72, 0.83, 1.0, 1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.65
scene.view_settings.view_transform = 'AgX'

def material(name, color, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = 0.48
    shader.inputs['Metallic'].default_value = metallic
    return mat

cream = material('Warm ivory', (0.88, 0.86, 0.73))
teal = material('Turquoise', (0.05, 0.52, 0.48))
wood = material('Honey wood', (0.69, 0.36, 0.13))
steel = material('Brushed steel', (0.44, 0.53, 0.60), 0.7)
white = material('Ceramic white', (0.98, 0.98, 0.94))
dark = material('Charcoal', (0.025, 0.035, 0.055))
leaf = material('Salad green', (0.22, 0.65, 0.07))
tomato = material('Tomato', (0.9, 0.07, 0.035))
yellow = material('Golden yellow', (1.0, 0.64, 0.055))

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
box('Back wall', (0, 3.5, 2.25), (11, 0.18, 4.7), teal)
box('Left wall', (-5.3, 0, 2.25), (0.18, 7, 4.7), cream)
for x in (-3.6, 0, 3.6):
    box('Window frame', (x, 3.36, 2.7), (2.7, 0.1, 1.8), white)
    box('Sky blue window', (x, 3.28, 2.7), (2.45, 0.06, 1.56), material('Sky '+str(x), (0.52, 0.78, 0.98)))
    box('Window mullion', (x, 3.22, 2.7), (0.08, 0.06, 1.6), white)
box('Serving counter', (0, 2.15, 0.6), (8.2, 0.85, 1.2), teal)
box('Counter top', (0, 2.15, 1.23), (8.5, 1.0, 0.12), steel)
for x in (-2.6, -1.3, 0, 1.3, 2.6):
    box('Food tray', (x, 2.05, 1.33), (0.95, 0.55, 0.08), white)
    for j in range(3):
        sphere('Fresh food', (x-0.25+j*0.24, 2.05, 1.43), (0.15, 0.17, 0.12), leaf if j%2 else tomato)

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
    bind(sphere(name+' smile',point((0,-0.244,1.85)),(0.085,0.018,0.02),dark),'head')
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

character('Maya',-1.45,-0.55,(0.95,0.22,0.13),(0.52,0.28,0.13),0)
character('Leo',0,0.0,(0.05,0.34,0.85),(0.85,0.59,0.39),1.6)
character('Zara',1.45,-0.55,(0.96,0.66,0.05),(0.30,0.15,0.085),3.2)

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
for name,loc,power,size in [('Large softbox',(0,-4,7),1800,7),('Window fill',(-4,1,6),1300,5),('Rim',(4,3,6),1600,4)]:
    bpy.ops.object.light_add(type='AREA',location=loc)
    light=bpy.context.object
    light.name=name
    light.data.energy=power
    light.data.shape='DISK'
    light.data.size=size
    aim(light,(0,0,1))
bpy.ops.object.camera_add(location=(6,-12,7))
camera=bpy.context.object
camera.name='Portrait cafeteria camera'
camera.data.type='ORTHO'
camera.data.ortho_scale=9.4
aim(camera,(0,0.6,1.25))
scene.camera=camera
scene.frame_set(24)
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT/'cafeteria.blend'))
if mode == 'preview':
    for frame in sample_frames:
        scene.frame_set(frame)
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
