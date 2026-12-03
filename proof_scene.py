"""Ten-second CC0 street proof. --check performs validation without rendering."""
import bpy, math, os, sys, argparse, random, json, hashlib
from mathutils import Vector
sys.path.insert(0,os.getcwd())
from asset_loader import load_glb
from anim_engine import (build_r6_character,material,key,empty,apply_auto_blink,apply_lip_sync,
 set_expression,anim_walk_cycle,attach_to_hand,anim_throw_arc,isolate_shot_collections,
 smooth_by_angle,assert_motion_alive)
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['animatic','full'],default='animatic');p.add_argument('--chunk',type=int,choices=range(1,21));p.add_argument('--output-dir',default='build');p.add_argument('--check',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=240;s.render.fps=24
s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if args.mode=='animatic' else 100
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=2 if args.mode=='animatic' else 4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.05;s.cycles.max_bounces=2;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
world=bpy.data.worlds.new('sky #5BA4F5');s.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs['Color'].default_value=(.1046,.3712,.9131,1);world.node_tree.nodes['Background'].inputs['Strength'].default_value=.8
bpy.ops.object.light_add(type='SUN',location=(0,0,15));sun=bpy.context.object;sun.data.energy=4.5;sun.data.color=(1,.90,.77);sun.rotation_euler=(.48,-.55,-.4);sun.data.angle=.12
bpy.ops.object.light_add(type='AREA',location=(-4,-8,12));fill=bpy.context.object;fill.data.energy=900;fill.data.shape='DISK';fill.data.size=12;fill.rotation_euler=(Vector((0,0,0))-fill.location).to_track_quat('-Z','Y').to_euler()
def block(name,loc,dim,color):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;o.data.materials.append(material(name+' material',(*color,1)));return o
block('street',(0,0,-.18),(34,18,.2),(.18,.23,.3));block('sidewalk',(0,-2,-.035),(34,3,.07),(.68,.70,.67));block('pavement',(0,5,-.045),(34,3,.09),(.66,.67,.64))
for x in range(-15,16,3):block('sidewalk line',(x,-2,.003),(.04,2.9,.008),(.47,.5,.48))
for x in range(-15,16,4):block('street lane stripe',(x,1.3,-.075),(2,.12,.009),(1,.92,.67))
# GLBs are real imported Kenney models; failures are fatal.
for name,x in [('building_a.glb',-7),('building_b.glb',-1.5),('shop.glb',4.0),('building_a.glb',9.5)]:load_glb('assets/'+name,(x,7,0),target_height=5.2,surface_z=0,name=name)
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
envelope=json.load(open('proof_audio_rms.json'));assert envelope['source_md5']==hashlib.md5(open('Roblox.mp3','rb').read()).hexdigest(),'proof audio envelope source mismatch'
apply_auto_blink(hero,1,240,seed=19);apply_lip_sync(hero,[(70,110)],frame_rms=envelope['frame_rms']);set_expression(hero,1,'neutral');set_expression(hero,181,'shock');set_expression(hero,204,'happy')
anim_walk_cycle(hero,1,56,steps=20,move_to=(-1,-2,0))
# Head/torso turn and point, with held pose and a clean reset before throw.
key(hero['head'],61,rot=(0,0,0),easing='BACK');key(hero['head'],69,rot=(0,0,-.55),easing='BACK');key(hero['head'],118,rot=(0,0,-.55));key(hero['head'],121,rot=(0,0,0))
key(hero['torso'],61,rot=(0,0,0),easing='BACK');key(hero['torso'],69,rot=(0,0,-.45),easing='BACK');key(hero['torso'],118,rot=(0,0,-.45));key(hero['torso'],121,rot=(0,0,0))
key(hero['arm_R'],61,rot=(0,0,0),easing='BACK');key(hero['arm_R'],69,rot=(-1.35,0,-.25),easing='BACK');key(hero['arm_R'],118,rot=(-1.35,0,-.25));key(hero['arm_R'],121,rot=(0,0,0))
key(hero['elbow_R'],61,rot=(0,0,0));key(hero['elbow_R'],69,rot=(-.15,0,0));key(hero['elbow_R'],121,rot=(0,0,0))
key(hero['arm_R'],125,rot=(.7,0,.2),easing='BACK');key(hero['arm_R'],133,rot=(-1.35,0,-.2),easing='BACK');key(hero['elbow_R'],125,rot=(-1.0,0,0));key(hero['elbow_R'],133,rot=(-.12,0,0),easing='BACK')
# 180-degree whip then vertical hop.
key(hero['root'],181,rot=(0,0,math.pi/2));key(hero['root'],187,rot=(0,0,3*math.pi/2),easing='EXPO')
key(hero['bounce'],201,loc=(0,0,0));key(hero['bounce'],209,loc=(0,0,.38),easing='BACK');key(hero['bounce'],219,loc=(0,0,0))
for side,sign in [('L',-1),('R',1)]:key(hero['arm_'+side],201,rot=(0,0,0));key(hero['arm_'+side],209,rot=(0,-sign*2.35,0),easing='BACK')
shots=[]
for i,(a,b) in enumerate(((1,60),(61,120),(121,180),(181,240)),1):
 c=bpy.data.collections.new('Shot_%02d'%i);s.collection.children.link(c);shots.append((c,a,b))
def in_shot(o,n):
 for col in list(o.users_collection):col.objects.unlink(o)
 shots[n-1][0].objects.link(o)
# Throw ball stays on the socket, with world-space parabolic key compensation.
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12);ball=bpy.context.object;ball.name='glowing thrown ball';ball.scale=(.18,)*3;ball.data.materials.append(material('ball',(.95,.52,.04,1)));bs=ball.data.materials[0].node_tree.nodes['Principled BSDF'];bs.inputs['Emission Color'].default_value=(1,.3,.02,1);bs.inputs['Emission Strength'].default_value=2;smooth_by_angle(ball);in_shot(ball,3);attach_to_hand(hero,ball,(0,-.12,0))
# Place impact on the side of the hood nearest the Hero; coordinates are scene units.
impact=(2.0,-.6,.84);anim_throw_arc(ball,133,159,impact,2.85,spin=4*math.pi);anim_throw_arc(ball,159,171,(.95,-.85,.30),1.65,spin=2*math.pi)
bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=8,major_radius=.45,minor_radius=.035,location=(impact[0],impact[1],impact[2]-.14));ring=bpy.context.object;ring.name='bright hood impact ring';ring.data.materials.append(material('impact yellow',(1,.75,.04,1)));ring.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value=(1,.7,.03,1);ring.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=4;in_shot(ring,3);key(ring,158,scale=(.001,)*3);key(ring,164,scale=(1,)*3,easing='BACK');key(ring,177,scale=(.001,)*3)
rng=random.Random(12)
for i in range(20):
 x,y,z=rng.uniform(-2.5,.7),rng.uniform(-2.8,-1.2),rng.uniform(1.5,3.5)
 o=block('confetti spark',(x,y,z),(.10,.08,.18),rng.choice(((1,.15,.1),(1,.75,.02),(.1,.8,.8),(.95,.25,.8))));in_shot(o,4);key(o,201,loc=(x,y,z-.7));key(o,219,loc=(x,y,z+.6),rot=(.8,1.2,.4))
isolate_shot_collections(s,shots)
def cam(name,first,loc,target,lens,end=None,endloc=None,endtarget=None):
 data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();o.data.lens=lens;key(o,first,loc=loc,rot=o.rotation_euler)
 if end:
  o.location=endloc;o.rotation_euler=(Vector(endtarget or target)-o.location).to_track_quat('-Z','Y').to_euler();key(o,end,loc=endloc,rot=o.rotation_euler)
 marker=s.timeline_markers.new(name,frame=first);marker.camera=o
 return o
c1=cam('shot1 tracking',1,(-5.5,-7,1.25),(-4,-2,1.1),32,60,(-2.5,-7,1.25),(-1,-2,1.1))
c2=cam('shot2 punch',61,(4,-9,2.3),(.5,-.6,1.15),25,75,(3.6,-7.5,2.2))
c3=cam('shot3 side',121,(.2,-9,1.8),(.5,-.8,1.3),28,180,(.4,-8.5,1.8))
c4=cam('shot4 hero pullback',181,(-3.5,-5,.7),(-1,-2,1.4),35,240,(-5,-7,.7));s.camera=c1
commands=[('walk',hero['root'],1,56,'translation'),('walk stride L',hero['leg_L'],1,16,'rotation'),('walk stride R',hero['leg_R'],1,16,'rotation'),('walk knee L',hero['knee_L'],1,16,'rotation'),('walk knee R',hero['knee_R'],1,16,'rotation'),('walk arm L',hero['arm_L'],1,16,'rotation'),('walk arm R',hero['arm_R'],1,16,'rotation'),('tracking camera',c1,1,60,'translation'),('head turn',hero['head'],61,69,'rotation'),('torso turn',hero['torso'],61,69,'rotation'),('point',hero['arm_R'],61,69,'rotation'),('punch camera',c2,61,75,'translation'),('throw wind-up',hero['arm_R'],125,133,'rotation'),('parabolic thrown ball',ball,133,159,'translation'),('thrown ball spin',ball,133,159,'rotation'),('ball bounce',ball,159,171,'translation'),('side camera',c3,121,180,'translation'),('180 degree whip',hero['root'],181,187,'rotation'),('celebration hop',hero['bounce'],201,219,'translation'),('celebration arm L',hero['arm_L'],201,209,'rotation'),('celebration arm R',hero['arm_R'],201,209,'rotation'),('camera pullback',c4,181,240,'translation')]
assert_motion_alive(s,commands)
# Verify shot-local collection isolation and mouth shape over boundaries without rendering.
for f in (1,60,61,120,121,180,181,240):
 s.frame_set(f);bpy.context.view_layer.update()
 for coll,a,b in shots:assert coll.hide_render == (not(a<=f<=b)),(f,coll.name)
 if f in (1,60,61,120,121,180,181,240):assert hero['face'].data.polygons[0].material_index not in (8,9),('mouth open',f)
s.frame_set(111);bpy.context.view_layer.update();assert hero['face'].data.polygons[0].material_index not in (8,9),'mouth must close at 111'
print('ISOLATION AND CLOSED-MOUTH CHECKS OK',flush=True)
if args.check:sys.exit(0)
os.makedirs(args.output_dir,exist_ok=True)
# Proof renders each real 24fps frame. A separate every-other-frame 12fps video
# is encoded by the merge job, so the proof is not artificial frame duplication.
start=(args.chunk-1)*240//20+1 if args.chunk else 1;end=args.chunk*240//20 if args.chunk else 240
for f in range(start,end+1):
 s.frame_set(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
