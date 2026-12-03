"""Ten-second CC0 street proof. --check performs validation without rendering."""
import bpy, math, os, sys, argparse, random, json, hashlib
from mathutils import Vector
sys.path.insert(0,os.getcwd())
from asset_loader import load_glb,tint_glb_building
from anim_engine import (build_r6_character,material,key,empty,apply_auto_blink,apply_lip_sync,
 set_expression,anim_walk_cycle,anim_point_accuse,anim_shock_jump,anim_idle_breathe,attach_to_hand,anim_throw_arc,isolate_shot_collections, set_camera_preset,setup_roblox_daylight,
 smooth_by_angle,assert_motion_alive)
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['animatic','full'],default='animatic');p.add_argument('--chunk',type=int,choices=range(1,21));p.add_argument('--output-dir',default='build');p.add_argument('--check',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=240;s.render.fps=24
s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if args.mode=='animatic' else 100
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=2 if args.mode=='animatic' else 4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.05;s.cycles.max_bounces=2;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
setup_roblox_daylight(s)
bpy.ops.object.light_add(type='SUN',location=(0,0,15));sun=bpy.context.object;sun.data.energy=4.8;sun.data.color=(1,.90,.77);sun.rotation_euler=(.48,-.55,-.4);sun.data.angle=.12
bpy.ops.object.light_add(type='AREA',location=(-4,-8,12));fill=bpy.context.object;fill.data.energy=900;fill.data.color=(.66,.80,1);fill.data.shape='DISK';fill.data.size=12;fill.rotation_euler=(Vector((0,0,0))-fill.location).to_track_quat('-Z','Y').to_euler()
def block(name,loc,dim,color):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;o.data.materials.append(material(name+' material',(*color,1)));return o
block('grass',(0,0,-.24),(42,28,.15),(.16,.62,.10));block('street',(0,0,-.18),(34,18,.2),(.18,.23,.3));block('sidewalk',(0,-2,-.035),(34,3,.07),(.68,.70,.67));block('pavement',(0,5,-.045),(34,3,.09),(.66,.67,.64))
# Fine procedural noise gives sidewalk and asphalt a subtle matte texture.
for name in ('street','sidewalk','pavement'):
 mat=bpy.data.objects[name].data.materials[0];nodes=mat.node_tree.nodes;links=mat.node_tree.links;bs=nodes.get('Principled BSDF');noise=nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=85;noise.inputs['Detail'].default_value=2;bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.12;bump.inputs['Distance'].default_value=.025;links.new(noise.outputs['Fac'],bump.inputs['Height']);links.new(bump.outputs[0],bs.inputs['Normal'])
for x in range(-15,16,3):block('sidewalk line',(x,-2,.003),(.04,2.9,.008),(.47,.5,.48))
for x in range(-15,16,4):block('street lane stripe',(x,1.3,-.075),(2,.12,.009),(1,.92,.67))
# GLBs are real imported Kenney models; failures are fatal.
buildings=[]
for (name,x),color in zip([('building_a.glb',-7),('building_b.glb',-1.5),('shop.glb',4.0),('building_a.glb',9.5)],['#E83F3F','#FFC933','#2EC4B6','#3A86FF']):
 building=load_glb('assets/'+name,(x,7,0),target_height=5.2,surface_z=0,name=name);tint_glb_building(building,color);buildings.append(building)
for x in (-11,-4.5,2.5,10):load_glb('assets/tree.glb',(x,4.2,0),target_height=3.4,surface_z=0,name='street tree')
for x in (-9,7):load_glb('assets/hydrant_or_lamp.glb',(x,3.9,0),target_height=3.7,surface_z=0,name='street lamp')
load_glb('assets/crate_or_bench.glb',(-7,3.8,0),target_height=.9,surface_z=0,name='bench')
car=load_glb('assets/car.glb',(2.3,.3,0),target_height=1.35,surface_z=-.08,name='parked car')
for x,y,z in [(-8,8,9),(-2,11,10),(6,10,8),(13,12,10)]:
 for dx,dy,dz in [(-.8,0,0),(0,.1,.25),(.85,0,0)]:
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,location=(x+dx,y+dy,z+dz));o=bpy.context.object;o.name='chunky white cloud';o.scale=(1.2,.7,.38);o.data.materials.append(material('cloud',(.95,.98,1,1)));smooth_by_angle(o)
hero=build_r6_character('HERO_RIG',(-4,-2,0),torso_color=(.9,.025,.05,1),limb_color=(.035,.1,.35,1),detail_color=(1,1,1,1));hero['root'].scale=(.8,)*3
for o in hero['head'].children:
 if o.type=='MESH' and o.name.endswith('_Head'):smooth_by_angle(o)
apply_auto_blink(hero,1,240,seed=19);set_expression(hero,1,'neutral');set_expression(hero,61,'smug');set_expression(hero,98,'talk_open');set_expression(hero,113,'angry')
anim_walk_cycle(hero,1,56,steps=20,move_to=(-1,-2,0))
key(hero['head'],61,rot=(0,0,0),easing='BACK');key(hero['head'],69,rot=(0,0,-.55));key(hero['head'],118,rot=(0,0,-.55));key(hero['head'],121,rot=(0,0,0))
anim_point_accuse(hero,61,120)
# Whip 180 degrees, then crouch/spring and celebrate.
key(hero['root'],181,rot=(0,0,math.pi/2),easing='EXPO');key(hero['root'],187,rot=(0,0,3*math.pi/2))
anim_shock_jump(hero,191);set_expression(hero,181,'shock');set_expression(hero,213,'happy')
anim_idle_breathe(hero,221,240)
shots=[]
for i,(a,b) in enumerate(((1,60),(61,120),(121,180),(181,240)),1):
 c=bpy.data.collections.new('Shot_%02d'%i);s.collection.children.link(c);shots.append((c,a,b))
def in_shot(o,n):
 for col in list(o.users_collection):col.objects.unlink(o)
 shots[n-1][0].objects.link(o)
# Throw ball stays on the socket, with world-space parabolic key compensation.
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12);ball=bpy.context.object;ball.name='glowing thrown ball';ball.scale=(.18,)*3;ball.data.materials.append(material('ball',(.95,.52,.04,1)));bs=ball.data.materials[0].node_tree.nodes['Principled BSDF'];bs.inputs['Emission Color'].default_value=(1,.3,.02,1);bs.inputs['Emission Strength'].default_value=2;smooth_by_angle(ball);in_shot(ball,3);attach_to_hand(hero,ball,(0,-.12,0))
# Place impact on the side of the hood nearest the Hero; coordinates are scene units.
impact=(2.0,-.6,.84);anim_throw_arc(ball,133,159,impact,2.85,spin=4*math.pi,character=hero);anim_throw_arc(ball,159,171,(.95,-.85,.30),1.65,spin=2*math.pi)
bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=8,major_radius=.45,minor_radius=.035,location=(impact[0],impact[1],impact[2]-.14));ring=bpy.context.object;ring.name='bright hood impact ring';ring.data.materials.append(material('impact yellow',(1,.75,.04,1)));ring.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(1,.7,.03,1);ring.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=4;in_shot(ring,3);key(ring,158,scale=(.001,)*3);key(ring,164,scale=(1,)*3,easing='BACK');key(ring,177,scale=(.001,)*3)
rng=random.Random(12)
for i in range(20):
 x,y,z=rng.uniform(-2.5,.7),rng.uniform(-2.8,-1.2),rng.uniform(1.5,3.5)
 o=block('confetti spark',(x,y,z),(.10,.08,.18),rng.choice(((1,.15,.1),(1,.75,.02),(.1,.8,.8),(.95,.25,.8))));in_shot(o,4);key(o,201,loc=(x,y,z-.7));key(o,219,loc=(x,y,z+.6),rot=(.8,1.2,.4))
isolate_shot_collections(s,shots)
# Five locked cuts. OTS tracks a point just above the car hood: the clear ray
# does not enter the car's box; the hood remains in view below the target.
obstacles=[o for root in buildings+[car] for o in root.children_recursive if o.type=='MESH']
prop_target=empty('Hood_Target',loc=(1.4,-.6,1.55))
c1=set_camera_preset('WIDE_ESTAB',hero,1,48,obstacles=obstacles)
c2=set_camera_preset('MED_3_4',hero,49,96,obstacles=obstacles)
c3=set_camera_preset('CLOSE_FACE',hero,97,120,obstacles=obstacles)
c4=set_camera_preset('OTS_LEFT',hero,121,180,obstacles=obstacles,prop_target=prop_target)
c5=set_camera_preset('LOW_HERO',hero,181,240,obstacles=obstacles);s.camera=c1
commands=[('walk',hero['root'],1,56,'translation'),('walk stride L',hero['leg_L'],1,16,'rotation'),('walk stride R',hero['leg_R'],1,16,'rotation'),('walk knee L',hero['knee_L'],1,16,'rotation'),('walk knee R',hero['knee_R'],1,16,'rotation'),('walk arm L',hero['arm_L'],1,16,'rotation'),('walk arm R',hero['arm_R'],1,16,'rotation'),('head turn',hero['head'],61,69,'rotation'),('torso point',hero['torso'],61,69,'rotation'),('point',hero['arm_R'],61,69,'rotation'),('throw wind-up',hero['arm_R'],121,133,'rotation'),('throw torso',hero['torso'],121,133,'rotation'),('parabolic thrown ball',ball,133,159,'translation'),('thrown ball spin',ball,133,159,'rotation'),('ball bounce',ball,159,171,'translation'),('180 degree whip',hero['root'],181,187,'rotation'),('shock jump',hero['bounce'],191,212,'translation'),('shock arm L',hero['arm_L'],191,198,'rotation'),('shock arm R',hero['arm_R'],191,198,'rotation')]
assert_motion_alive(s,commands,max_seconds=10.0)
# Verify shot-local collection isolation and mouth shape over boundaries without rendering.
for f in (1,60,61,120,121,180,181,240):
 s.frame_set(f);bpy.context.view_layer.update()
 for coll,a,b in shots:assert coll.hide_render == (not(a<=f<=b)),(f,coll.name)
print('ISOLATION CHECK OK',flush=True)
if args.check:sys.exit(0)
os.makedirs(args.output_dir,exist_ok=True)
# Animatic samples 120 even-spaced timeline frames at 12 fps; full is 24 fps.
frames=list(range(1,241,2 if args.mode=='animatic' else 1));start=(args.chunk-1)*len(frames)//20 if args.chunk else 0;end=args.chunk*len(frames)//20 if args.chunk else len(frames)
for index in range(start,end):
 s.frame_set(frames[index]);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{index+1:04d}.png');bpy.ops.render.render(write_still=True)
