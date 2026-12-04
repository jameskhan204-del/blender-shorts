"""Blinktown Stage 1: one audio-timed sunset plaza, with isolated per-shot rigs/props.

Run --check for the no-render preflight; preview chunks produce one of 18 shots.
"""
import argparse, json, math, os, random, sys, time
from pathlib import Path
import bpy, bmesh
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, os.getcwd())
from anim_engine import (build_r6_character, material, empty, key, set_expression,
    apply_lip_sync, assert_no_character_overlap, isolate_shot_collections, assert_motion_alive)
from asset_loader import load_glb, tint_glb_building

p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','full'],default='preview');p.add_argument('--chunk',type=int,choices=range(1,21));p.add_argument('--output-dir',default='build');p.add_argument('--check',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
t=json.load(open('blinktown_timing.json'));rms=json.load(open('blinktown_audio_rms.json'))['frame_rms'];END=t['frame_end'];starts=t['shots'];preview=t['preview_frames'];FPS=24
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=END;s.render.fps=24;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if a.mode=='preview' else 100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=2 if a.mode=='preview' else 4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.05;s.cycles.max_bounces=1 if a.mode=='preview' else 2;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
s.use_nodes=True;cn=s.node_tree.nodes;cn.clear();inp=cn.new('CompositorNodeRLayers');hue=cn.new('CompositorNodeHueSat');hue.inputs['Saturation'].default_value=1.15;out=cn.new('CompositorNodeComposite');s.node_tree.links.new(inp.outputs['Image'],hue.inputs['Image']);s.node_tree.links.new(hue.outputs['Image'],out.inputs['Image'])
world=bpy.data.worlds.new('Blinktown sunset gradient');s.world=world;world.use_nodes=True;n=world.node_tree.nodes;l=world.node_tree.links;bg=n.get('Background');bg.inputs['Strength'].default_value=.8;tex=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(1,179/255,107/255,1);ramp.color_ramp.elements[1].color=(58/255,134/255,1,1);flip=n.new('ShaderNodeMath');flip.operation='MULTIPLY';flip.inputs[1].default_value=-1;l.new(tex.outputs['Normal'],sep.inputs[0]);l.new(sep.outputs['Z'],flip.inputs[0]);l.new(flip.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],bg.inputs['Color'])
bpy.ops.object.light_add(type='SUN',location=(0,0,15));sun=bpy.context.object;sun.name='Sunset sun';sun.data.energy=4.5;sun.data.color=(1,.84,.68);sun.rotation_euler=(.9,-.7,-.45)
bpy.ops.object.light_add(type='AREA',location=(-6,-6,10));fill=bpy.context.object;fill.name='Cyan silver bounce';fill.data.energy=900;fill.data.color=(.43,.88,1);fill.data.shape='DISK';fill.data.size=12;fill.rotation_euler=(Vector((0,0,1))-fill.location).to_track_quat('-Z','Y').to_euler()

def mat(name, color, metal=0, rough=.55, emission=0, alpha=1):
 m=material(name,(*color,alpha));p=m.node_tree.nodes['Principled BSDF'];p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough;p.inputs['Transmission Weight'].default_value=0.0
 p.inputs['Emission Strength'].default_value=emission
 if emission:p.inputs['Emission Color'].default_value=(*color,1)
 if alpha<1:p.inputs['Alpha'].default_value=alpha;m.surface_render_method='DITHERED'
 return m
sand=mat('ochre cobblestone',(.34,.19,.095));stone=mat('sandstone trim',(.72,.48,.25));terrain=mat('canyon earth',(.43,.17,.08));ink=mat('ink',(.015,.022,.04));white=mat('glowing white',(.92,.98,1),emission=1.8);cyan=mat('cyan glow',(.02,.85,1),emission=2);water=mat('fountain turquoise',(.015,.65,.78),metal=.3,rough=.2);gold=mat('gold',(.93,.58,.04),metal=.75,rough=.24);red=mat('alarm red',(.95,.015,.015),emission=1.6);silver=mat('cyan silver',(.722,.957,1),metal=.92,rough=.06);glass=mat('mirror glass',(.02,.85,1),metal=.92,rough=.06,alpha=.22);grey=mat('stone grey',(.48,.49,.51));purple=mat('bandit matte purple #6B21A8',(107/255,33/255,168/255),metal=0,rough=.8);goggle_frame=mat('matte dark grey goggle frame',(.12,.13,.15),rough=.85);goggle_lens=mat('non-glowing pale blue goggle lenses',(.65,.83,.9),rough=.6);mirror_panel=mat('opaque mirror panel #CFEFFF',(207/255,239/255,1),metal=.95,rough=.05,alpha=1);rule_stone=mat('dark charcoal rule stone #4A4E57',(74/255,78/255,87/255));rule_white=mat('nonemissive embossed white text',(.98,.98,.98),rough=.7)
# Shader grain and mortar for every angle, rather than a white test plane.
nt=sand.node_tree;v=nt.nodes.new('ShaderNodeTexVoronoi');v.distance='EUCLIDEAN';v.feature='DISTANCE_TO_EDGE';v.inputs['Scale'].default_value=3.6;noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=75;bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.32;bump.inputs['Distance'].default_value=.065;nt.links.new(v.outputs['Distance'],bump.inputs['Height']);nt.links.new(bump.outputs['Normal'],nt.nodes['Principled BSDF'].inputs['Normal'])

def box(name,loc,dim,ma,parent=None):
 mesh=bpy.data.meshes.new(name+' mesh');bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
 for vert in bm.verts:vert.co.x*=dim[0];vert.co.y*=dim[1];vert.co.z*=dim[2]
 bm.to_mesh(mesh);bm.free();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;o.data.materials.append(ma);return o

def sphere(name,loc,scale,ma,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8);o=bpy.context.object;o.name=name;o.parent=parent;o.location=loc;o.scale=scale;o.data.materials.append(ma);return o

def torus(name,loc,major,minor,ma,parent=None,rot=(0,0,0)):
 bpy.ops.mesh.primitive_torus_add(major_segments=20,minor_segments=8,major_radius=major,minor_radius=minor);o=bpy.context.object;o.name=name;o.parent=parent;o.location=loc;o.rotation_euler=rot;o.data.materials.append(ma);return o

def label(name,string,loc,size,ma,parent=None):
 cu=bpy.data.curves.new(name,'FONT');cu.body=string;cu.align_x='CENTER';cu.align_y='CENTER';cu.size=size;ob=bpy.data.objects.new(name,cu);bpy.context.collection.objects.link(ob);ob.parent=parent;ob.location=loc;ob.rotation_euler=(math.pi/2,0,0);ob.data.materials.append(ma);return ob
# Textured nine metre asphalt road with raised sidewalks and a crosswalk.
asphalt=mat('charcoal asphalt #353B45',(.208,.231,.271));pave=mat('sidewalk #C8CDD6',(.784,.804,.839));yellow=mat('road yellow',(.98,.70,.055))
nt=asphalt.node_tree;grain=nt.nodes.new('ShaderNodeTexNoise');grain.inputs['Scale'].default_value=120;bump2=nt.nodes.new('ShaderNodeBump');bump2.inputs['Strength'].default_value=.18;bump2.inputs['Distance'].default_value=.025;nt.links.new(grain.outputs['Fac'],bump2.inputs['Height']);nt.links.new(bump2.outputs['Normal'],nt.nodes['Principled BSDF'].inputs['Normal'])
box('nine metre asphalt road',(0,0,-.15),(9,70,.30),asphalt)
for x in (-5.6,5.6):
 box('raised sidewalk',(x,0,-.02),(2.2,70,.30),pave);box('raised curb',(math.copysign(4.55,x),0,.16),(.16,70,.32),pave)
 for y in range(-18,22,2):
  for dx in (-.5,.5):box('sidewalk paving tile',(x+dx,y,.141),(.95,1.94,.018),pave)
for y in range(-18,20,4):box('yellow dashed centre line',(0,y,.012),(.15,2,.024),yellow)
for x in (-3.4,-2.2,-1,.2,1.4,2.6,3.8):box('white crosswalk stripe',(x,-5,.018),(.65,2,.025),white)
palette=['#DC143C','#2456D6','#009E9C','#F5C928','#F5E5C6','#8B45BC']
buildings=[]
positions=[(x,y) for x in (-7.5,7.5) for y in (-12,-6,0,6,12,18)]+[(-4.2,18),(4.2,18),(-3.8,-16),(3.8,-16)]
for i,(x,y) in enumerate(positions):
 root=load_glb('assets/'+('building_a.glb' if i%2==0 else 'building_b.glb'),(x,y,0),target_height=5.5+(i%3)*.5,surface_z=.02,name='BLINKTOWN_BUILDING_%02d'%i);tint_glb_building(root,palette[i%len(palette)],trim_color='#E9E9E9');buildings.append(root)
for x in (-5.6,5.6):
 for y in (-11,0,11):
  box('eyeball lamp pole',(x,y,1.5),(.13,.13,3),ink);sphere('eyeball lamp globe',(x,y,3.1),(.28,.28,.28),white);sphere('lamp iris',(x,y-.26,3.1),(.13,.04,.13),cyan)
 for y in (-7,7):
  load_glb('assets/tree.glb',(x,y,0),target_height=2.8,surface_z=.15,name='GLB sidewalk tree')
  load_glb('assets/crate_or_bench.glb',(x,y+2,0),target_height=.7,surface_z=.15,name='GLB sidewalk bench')
for x,y,z in [(-13,-4,11),(9,6,12),(0,17,13),(14,-15,12),(-15,15,12)]:
 for dx,sc in [(-1.3,.9),(0,1.25),(1.3,.9)]:sphere('chunky cloud',(x+dx,y,z),(sc*1.4,sc,sc*.55),white)
def cylinder(name,loc,r,depth,ma):
 bpy.ops.mesh.primitive_cylinder_add(vertices=32,radius=r,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(ma);return o
cylinder('FOUNTAIN stone lower basin',(-3.2,4,.28),1.15,.56,pave);cylinder('FOUNTAIN cyan lower water',(-3.2,4,.58),.99,.07,water);cylinder('FOUNTAIN stone pedestal',(-3.2,4,.98),.20,.8,pave);cylinder('FOUNTAIN stone upper bowl',(-3.2,4,1.37),.62,.17,pave);cylinder('FOUNTAIN cyan upper water',(-3.2,4,1.48),.53,.07,water)

shots=[];characters={};camera_by_shot={};motions=[];hero_checks=[]
for i,start in enumerate(starts):
 end=starts[i+1]-1 if i+1<len(starts) else END;coll=bpy.data.collections.new('SHOT_%02d'%(i+1));s.collection.children.link(coll);shots.append((coll,start,end));characters[i+1]=[]

def move(o,sh):
 for col in list(o.users_collection):col.objects.unlink(o)
 shots[sh-1][0].objects.link(o);return o

def group(sh,name,loc):return move(empty(name,loc=loc),sh)
def B(sh,name,loc,dim,ma,parent=None):return move(box(name,loc,dim,ma,parent),sh)
def S(sh,name,loc,scale,ma,parent=None):return move(sphere(name,loc,scale,ma,parent),sh)
def T(sh,name,loc,major,minor,ma,parent=None,rot=(0,0,0)):return move(torus(name,loc,major,minor,ma,parent,rot),sh)
def L(sh,name,string,loc,size,ma,parent=None):return move(label(name,string,loc,size,ma,parent),sh)
angles=[0]*11
def xy(sh,x,y,z=0):
 ang=math.radians(angles[sh-1]);return (x*math.cos(ang)-y*math.sin(ang),x*math.sin(ang)+y*math.cos(ang),z)
def local_group(sh,name,x=0,y=0,z=0):
 o=group(sh,name,xy(sh,x,y,z));o.rotation_euler.z=math.radians(angles[sh-1]);return o

def rig(sh,name,x,y,shirt,pants,hair=(.04,.025,.02,1),scale=.88,emotion='neutral'):
 c=build_r6_character(name+'_S%02d'%sh,xy(sh,x,y,0),torso_color=shirt,limb_color=pants,hair_color=hair);c['root'].rotation_euler.z=math.radians(angles[sh-1]);c['root'].scale=(scale,)*3
 for o in (c['root'],*list(c['root'].children_recursive)):move(o,sh)
 characters[sh].append(c);set_expression(c,starts[sh-1],emotion)
 start,end=shots[sh-1][1:];mid=(start+end)//2
 key(c['arm_R'],start,rot=(0,0,0));key(c['arm_R'],mid,rot=(-.45,0,-.45));key(c['arm_R'],end,rot=(0,0,0));key(c['torso'],start,rot=(0,0,0));key(c['torso'],mid,rot=(.05,0,.09));key(c['torso'],end,rot=(0,0,0));motions.append(('shot %02d %s gesture'%(sh,name),c['arm_R'],start,end,'rotation'))
 return c

navy=(.025,.07,.22,1);blue=(.18,.43,.78,1);dark=(.04,.06,.1,1);skin=(.92,.66,.45,1);civil1=(.95,.35,.13,1);civil2=(.025,.66,.61,1);civil3=(.9,.68,.17,1)
def decorate(sh,c,kind):
 torso=c['torso'];head=c['head']
 if kind=='thief':
  for z in (-.34,-.16,.02,.20,.38):B(sh,'striped shirt',(0,-.255,z),(1.0,.03,.085),white,torso)
  B(sh,'purple bandit mask',(0,-.38,.415),(.68,.02,.19),purple,head)
  S(sh,'red money bag',(.45,.37,1.25),(.35,.28,.4),red,c['root'])
 if kind in ('rookie','sheriff'):
  B(sh,'gold star badge',(-.25,-.3,.18),(.26,.06,.27),gold,torso)
  if kind=='sheriff':
   B(sh,'sheriff hat brim',(0,0,.76),(1.2,1,.10),stone,head);B(sh,'sheriff hat crown',(0,0,.92),(.7,.65,.3),stone,head)
  else:
   for x in (-.25,0,.25):B(sh,'spiky hair',(x,0,.79),(.2,.42,.26),ink,head)
 if kind=='guard':
  for x in (-.23,.23):
   g=T(sh,'matte goggle rim',(x,-.405,.42),.105,.018,goggle_frame,head,(math.pi/2,0,0));S(sh,'goggle lens',(x,-.418,.42),(.09,.015,.09),goggle_lens,head)

def bank(sh,y=3.4):
 g=local_group(sh,'OPEN GOLD BANK VAULT',0,y,0)
 B(sh,'bank left column',(-2,0,1.9),(.65,.6,3.8),stone,g);B(sh,'bank right column',(2,0,1.9),(.65,.6,3.8),stone,g);B(sh,'bank lintel',(0,0,3.7),(4.6,.7,.65),gold,g);interior=B(sh,'bank interior',(0,.32,1.6),(3.4,.25,2.7),ink,g)
 for row in range(3):
  for col in range(3):B(sh,'glowing stacked gold bars',((col-1)*.62,.06,.55+row*.35),(.55,.45,.27),gold,g)
 B(sh,'swung vault door',(2.55,-.7,1.6),(.35,1.5,2.6),gold,g);T(sh,'round vault door wheel',(2.36,-1.0,1.6),.7,.08,silver,g,(0,math.pi/2,0))
 L(sh,'bank title','BANK',(0,-.4,3.7),.38,ink,g)
 return interior

def lamp(sh,x):
 g=local_group(sh,'eyeball streetlamp',x,1.8,0);B(sh,'lamp pole',(0,0,1.4),(.12,.12,2.8),ink,g);globe=S(sh,'eyeball globe',(0,0,3),(.27,.27,.27),white,g);S(sh,'cyan iris',(0,-.25,3),(.14,.05,.14),cyan,g);return globe

def fountain(sh):
 g=local_group(sh,'plaza fountain',1.3,2.8,0);B(sh,'fountain base',(0,0,.3),(2,1.6,.6),stone,g);B(sh,'cyan fountain water',(0,0,.64),(1.7,1.3,.12),water,g);B(sh,'fountain pillar',(0,0,1),(.3,.3,.8),stone,g);S(sh,'fountain top',(0,0,1.45),(.6,.55,.18),water,g);return g

def flash(sh,x,y):
 g=local_group(sh,'TELEPORT FLASH',x,y,.12);ring=T(sh,'cyan teleport ring',(0,0,0),.75,.08,cyan,g)
 for i in range(8):
  ang=math.tau*i/8;S(sh,'teleport spark',(.7*math.cos(ang),.7*math.sin(ang),.45),(.08,.08,.22),cyan,g)
 return ring

def giantmirror(sh,rookie):
 # The prop travels with the rookie while remaining independently shot-isolated.
 g=group(sh,'GIANT HANDHELD MIRROR',(0,0,0));g.parent=rookie['root'];g.location=(.8,-.72,1.5);g.scale=(1/.82,)*3
 B(sh,'handheld mirror glass',(0,-.035,0),(1.16,.08,1.60),mirror_panel,g)
 for x in (-.62,.62):B(sh,'mirror frame side',(x,-.03,0),(.10,.16,1.75),cyan,g)
 for z in (-.84,.84):B(sh,'mirror frame top',(0,-.03,z),(1.34,.16,.1),cyan,g)
 B(sh,'mirror handle',(0,0,-1.05),(.12,.16,.4),silver,g);return g

# Close eye-level story cameras; shot 6 is a low tilt-up.
camera_specs=[(-50,5.2,1.5,0,0,1.25),(55,5.0,1.4,0,0,1.2),(-40,5.3,1.4,0,1.2,1.4),(70,4.0,1.0,0,0,1.2),(-35,3.4,1.35,-1.4,0,1.55),(25,6.2,.6,0,1.4,1.4),(90,2.2,1.35,0,0,1.35),(48,4.2,1.5,0,.6,1.5),(-40,3.2,1.4,-1.4,0,1.4),(65,3.0,1.25,0,0,1.3),(45,4.2,1.4,0,.5,1.3)]
for sh,(yaw,dist,z,tx,ty,tz) in enumerate(camera_specs,1):
 start,end=shots[sh-1][1:];ang=math.radians(yaw);loc=(tx+dist*math.sin(ang),ty-dist*math.cos(ang),z);target=Vector((tx,ty,tz));data=bpy.data.cameras.new('Blinktown camera %02d'%sh);data.lens=16;cam=bpy.data.objects.new(data.name,data);s.collection.objects.link(cam);cam.location=loc;cam.rotation_euler=(target-Vector(loc)).to_track_quat('-Z','Y').to_euler();mark=s.timeline_markers.new('CUT_%02d'%sh,frame=start);mark.camera=cam;camera_by_shot[sh]=cam
cam=camera_by_shot[9];center=Vector((-1.4,0,1.4))
for f,yaw in ((starts[8],-40),(starts[9]-1,20)):
 ang=math.radians(yaw);loc=Vector((center.x+3.2*math.sin(ang),center.y-3.2*math.cos(ang),1.4));key(cam,f,loc=loc,rot=(center-loc).to_track_quat('-Z','Y').to_euler(),easing='LINEAR')

def check_prop(sh,name,obj,frame):hero_checks.append((sh,name,obj,frame))
# 01: teleport from plaza; 02: point to fountain.
c1=rig(1,'CITIZEN_1',-1.4,0,civil1,dark);c2=rig(1,'CITIZEN_2',1.4,0,civil2,dark);eye=lamp(1,-1.3);lamp(1,2.8);ring=flash(1,-1.4,0);check_prop(1,'eyeball lamp',eye,preview[0]);check_prop(1,'teleport ring',ring,preview[1]);key(c1['head'],starts[0],rot=(0,0,0));key(c1['head'],starts[0]+48,rot=(0,0,.7));key(c2['head'],starts[0],rot=(0,0,0));key(c2['head'],starts[0]+48,rot=(0,0,-.7))
tele=math.floor(3.44*24)+1
for f,sc in [(1,1),(tele-1,1),(tele,.001)]:key(c1['root'],f,scale=(sc,)*3,easing='CONSTANT')
for f,sc in [(1,.001),(tele-1,.001),(tele,1),(tele+10,.001)]:key(ring.parent,f,scale=(sc,)*3,easing='CONSTANT')
c1=rig(2,'CITIZEN_1',-1.4,0,civil1,dark);c2=rig(2,'CITIZEN_2',1.4,-.4,civil2,dark);fount=fountain(2);ring2=flash(2,1.3,2.8);check_prop(2,'fountain',fount,preview[2]);check_prop(2,'teleport ring',ring2,preview[2]);key(c1['arm_R'],starts[1]+8,rot=(-1.2,0,-.4))
tele2=math.floor(4.96*24)+1
key(c1['root'],tele2-1,loc=xy(2,-1.4,0),easing='CONSTANT');key(c1['root'],tele2,loc=xy(2,1.3,2.8),easing='CONSTANT')
for f,sc in [(starts[1],.001),(tele2-1,.001),(tele2,1),(tele2+12,.001)]:key(ring2.parent,f,scale=(sc,)*3,easing='CONSTANT')
# 03: guards at bank, with onlookers/staring duel represented by two extra actors.
g1=rig(3,'GUARD_1',-2.4,2.3,blue,dark);g2=rig(3,'GUARD_2',2.4,2.3,blue,dark);decorate(3,g1,'guard');decorate(3,g2,'guard');vault=bank(3);check_prop(3,'goggle guard one',g1['head'],preview[3]);check_prop(3,'goggle guard two',g2['head'],preview[3]);check_prop(3,'gold vault',vault,preview[3])
c1=rig(3,'CITIZEN_1',-1.15,-.7,civil1,dark,emotion='angry');c2=rig(3,'CITIZEN_2',1.15,-.7,civil2,dark,emotion='angry');c1['root'].rotation_euler.z=math.radians(angles[2]+90);c2['root'].rotation_euler.z=math.radians(angles[2]-90);duel=math.floor(7.6*24)+1
for c in (c1,c2):
 for f,sc in [(starts[2],.001),(duel-1,.001),(duel,.88)]:key(c['root'],f,scale=(sc,)*3,easing='CONSTANT')
for c in (g1,g2):
 for f,sc in [(starts[2],.88),(duel-1,.88),(duel,.001)]:key(c['root'],f,scale=(sc,)*3,easing='CONSTANT')

# 04: rotating mirror cube and sprint toward a visible open vault.
sheriff=rig(4,'SHERIFF_RIG',-1.5,0,navy,dark,scale=.76);decorate(4,sheriff,'sheriff');thief=rig(4,'THIEF_RIG',1.5,0,(.1,.1,.12,1),dark,emotion='smug');decorate(4,thief,'thief');cube=local_group(4,'SPINNING MIRROR CUBE',-1.5,0,1.02);B(4,'thin translucent cube panel',(0,.92,0),(1.9,.025,1.9),glass,cube)
for x in (-.95,.95):
 for y in (-.95,.95):B(4,'cube corner',(x,y,0),(.055,.055,1.9),cyan,cube)
for z in (-.95,.95):
 for x in (-.95,.95):B(4,'cube rim side',(x,0,z),(.055,1.9,.055),cyan,cube)
 for y in (-.95,.95):B(4,'cube rim front',(0,y,z),(1.9,.055,.055),cyan,cube)
key(cube,starts[3],rot=(0,0,0));key(cube,starts[4]-1,rot=(0,0,math.tau));motions.append(('spinning mirror cube',cube,starts[3],starts[4]-1,'rotation'));
for f in range(starts[3],starts[4],8):
 for leg,sign in (('leg_L',1),('leg_R',-1)):key(thief[leg],f,rot=(sign*.65*math.sin((f-starts[3])*.3),0,0))
key(thief['root'],starts[3],loc=xy(4,1.5,0));key(thief['root'],starts[4]-1,loc=xy(4,2.4,0));key(thief['torso'],starts[3],rot=(math.radians(25),0,0));key(thief['torso'],starts[4]-1,rot=(math.radians(25),0,0));vault4=bank(4,2.3);check_prop(4,'spinning mirror cube',cube,preview[5]);check_prop(4,'gold vault',vault4,preview[6])
# 05: the only thief dialogue and his shoulder-shaking laugh.
thief=rig(5,'THIEF_RIG',-1.4,0,(.1,.1,.12,1),dark,emotion='smug');decorate(5,thief,'thief');rook=rig(5,'ROOKIE_RIG',1.4,0,blue,dark,scale=.82,emotion='panic');decorate(5,rook,'rookie');bank(5);win=t['dialogue_windows']['THIEF_RIG'];apply_lip_sync(thief,[(win['start_frame'],win['end_frame'])],frame_rms=rms)
for f in range(math.floor(18.38*24)+1,math.ceil(19.34*24),4):key(thief['torso'],f,rot=(0,0,.22 if f%8<4 else -.22))
# 06: three rising stone rule tablets and dust.
c1=rig(6,'CITIZEN_1',-3.3,1,civil1,dark);c2=rig(6,'CITIZEN_2',3.3,1,civil2,dark)
for j,x in enumerate((-2,0,2),1):
 g=local_group(6,'RULE %d TABLET'%j,x,1.7,0);slab=B(6,'stone tablet %d'%j,(0,0,1.3),(1.4,.28,2.6),rule_stone,g);number=L(6,'rule lettering %d'%j,str(j),(0,-.16,1.42),1.0,rule_white,g);number.data.extrude=.012;key(g,starts[5],loc=xy(6,x,1.7,-2.4));key(g,starts[5]+12,loc=xy(6,x,1.7,0),easing='BACK');check_prop(6,'RULE %d'%j,slab,preview[9])
 for k in range(3):S(6,'dust puff',(x+(k-1)*.35,1.5,.22),(.25,.18,.17),stone)
# 07: tense duel; characters face one another, at safe >=2m root spacing.
c1=rig(7,'CITIZEN_1',-1.15,0,civil1,dark,emotion='angry');c2=rig(7,'CITIZEN_2',1.15,0,civil2,dark,emotion='angry');c1['root'].rotation_euler.z=math.radians(angles[6]+90);c2['root'].rotation_euler.z=math.radians(angles[6]-90);key(c1['head'],starts[6],rot=(0,0,0));key(c1['head'],starts[6]+8,rot=(0,0,.28));key(c1['head'],starts[6]+16,rot=(0,0,0))
# 08: siren only in this collection, with keyed red light pulse.
c1=rig(8,'CITIZEN_2',-1.4,0,civil2,dark,emotion='neutral');set_expression(c1,math.floor(27.82*24)+1,'panic');guard=rig(8,'GUARD_1',-6,12,blue,dark);decorate(8,guard,'guard');bank(8);key(c1['arm_R'],starts[7],rot=(-1.2,0,-.4));key(c1['arm_R'],starts[8]-1,rot=(-1.2,0,-.4));sir=local_group(8,'ALARM SIREN',0,3.4,4.15);dome=S(8,'red siren dome',(0,0,0),(.35,.35,.28),red,sir);B(8,'siren rotating highlight',(.2,0,.06),(.17,.09,.11),white,sir);key(sir,starts[7],rot=(0,0,0));key(sir,starts[8]-1,rot=(0,0,math.tau*2));bpy.ops.object.light_add(type='POINT',location=xy(8,0,2,3));alarm=bpy.context.object;alarm.name='SHOT_08 RED TOWN LIGHT';move(alarm,8);alarm.data.color=(1,.015,.015)
for f,power in [(1,0),(math.floor(27.82*24),0),(math.floor(27.82*24)+1,500),(math.floor(28.10*24),50),(math.floor(28.36*24),500),(starts[8]-1,500),(starts[8],0)]:alarm.data.energy=power;alarm.data.keyframe_insert('energy',frame=f)
check_prop(8,'red alarm dome',dome,preview[12]);check_prop(8,'red town light',alarm,preview[12])
# 09: fully grey citizen with closed eyes.
c3=rig(9,'CITIZEN_3',-1.4,0,civil3,dark,emotion='neutral');other=rig(9,'CITIZEN_1',1.4,0,civil1,dark,emotion='shock');freeze=math.floor(31.38*24)+1;set_expression(c3,freeze,'blink_closed')
for ob in c3['root'].children_recursive:
 if ob.type=='MESH' and ob is not c3['face']:
  for m in ob.data.materials:
   if m and m.use_nodes:
    socket=m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'];before=tuple(socket.default_value);socket.keyframe_insert('default_value',frame=freeze-1);socket.default_value=(.48,.49,.51,1);socket.keyframe_insert('default_value',frame=freeze)
for joint in ('torso','arm_R','arm_L','head'):
 for f in (freeze,starts[9]-1):key(c3[joint],f,rot=(0,0,0),easing='CONSTANT')
check_prop(9,'stone citizen',c3['head'],preview[14])
# 10: rookie shoves a large mirror into a shocked thief, then the only rookie dialogue.
rook=rig(10,'ROOKIE_RIG',-1.4,0,blue,dark,scale=.82,emotion='angry');decorate(10,rook,'rookie');thief=rig(10,'THIEF_RIG',1.4,0,(.1,.1,.12,1),dark,emotion='shock');decorate(10,thief,'thief');mir=giantmirror(10,rook);bank(10);win=t['dialogue_windows']['ROOKIE_RIG'];apply_lip_sync(rook,[(win['start_frame'],win['end_frame'])],frame_rms=rms)
for f,x in [(starts[9],.8),(math.floor(35.42*24)+1,.8),(math.floor(35.75*24)+1,2.55),(starts[10]-1,2.55)]:key(mir,f,loc=(x,-.72,1.5),easing='LINEAR')
for arm in ('arm_L','arm_R'):
 key(rook[arm],starts[9],rot=(-1.1,0,0));key(rook[arm],starts[10]-1,rot=(-1.1,0,0))
check_prop(10,'giant handheld mirror',mir,preview[15])
# 11: three-character payoff, mirror and handcuffs.
rook=rig(11,'ROOKIE_RIG',-2.5,0,blue,dark,scale=.82,emotion='happy');decorate(11,rook,'rookie');thief=rig(11,'THIEF_RIG',0,0,(.1,.1,.12,1),dark,emotion='shock');decorate(11,thief,'thief');sheriff=rig(11,'SHERIFF_RIG',0,2.5,navy,dark);decorate(11,sheriff,'sheriff');mir=giantmirror(11,rook);mir.location.x=2.1;cuffs=group(11,'SILVER HANDCUFFS',(0,0,0));cuffs.parent=sheriff['elbow_R'];cuffs.location=(0,-.15,-.45);T(11,'cuff loop one',(-.22,0,0),.22,.055,silver,cuffs,(math.pi/2,0,0));T(11,'cuff loop two',(.22,0,0),.22,.055,silver,cuffs,(math.pi/2,0,0));B(11,'cuff chain',(0,0,0),(.18,.06,.06),silver,cuffs);check_prop(11,'mirror payoff',mir,preview[17]);check_prop(11,'handcuffs',cuffs,preview[17]);key(sheriff['root'],starts[10],loc=xy(11,0,3.0));key(sheriff['root'],END,loc=xy(11,0,2.25));key(sheriff['arm_R'],starts[10],rot=(-1.15,0,0));key(sheriff['arm_R'],END,rot=(-1.15,0,0));motions.append(('sheriff stomp',sheriff['root'],starts[10],END,'translation'))
for f in range(starts[10],END+1,12):
 for leg,sign in (('leg_L',1),('leg_R',-1)):key(sheriff[leg],f,rot=(sign*.35*math.sin((f-starts[10])*.16),0,0))
# Secondary profile and dialogue cuts.
extra_cameras={}
for sh,at,yaw,dist,tx,ty,tz in ((3,duel,90,2.6,0,-.7,1.35),(5,math.floor(18.38*24)+1,30,3.4,1.4,0,1.5),(10,math.floor(37.8*24)+1,-25,2.8,-1.4,0,1.5)):
 ang=math.radians(yaw);loc=Vector((tx+dist*math.sin(ang),ty-dist*math.cos(ang),1.4));target=Vector((tx,ty,tz));data=bpy.data.cameras.new('reaction camera %02d'%sh);data.lens=16;cam=bpy.data.objects.new(data.name,data);s.collection.objects.link(cam);cam.location=loc;cam.rotation_euler=(target-loc).to_track_quat('-Z','Y').to_euler();extra_cameras[sh]=(at,cam);mark=s.timeline_markers.new('CLOSE_%02d'%sh,frame=at);mark.camera=cam


isolate_shot_collections(s,shots)
os.makedirs(a.output_dir,exist_ok=True);json.dump(t['preview_times'],open(os.path.join(a.output_dir,'preview_times.json'),'w'))
def shot_for_frame(f):return max(i+1 for i,x in enumerate(starts) if x<=f)
def prepare(f):
 s.frame_set(f);sh=shot_for_frame(f);s.camera=extra_cameras[sh][1] if sh in extra_cameras and f>=extra_cameras[sh][0] and (sh==10 or f<starts[sh]-6) else camera_by_shot[sh]
 # The staring camera is computed per frame from the actual animated heads,
 # perpendicular to their eye line; nobody can put their back into the lens.
 if sh==7 or (sh==3 and s.camera==extra_cameras[3][1]):
  left,right=(characters[3][2],characters[3][3]) if sh==3 else characters[7]
  p1=left['head'].matrix_world.translation.copy();p2=right['head'].matrix_world.translation.copy();mid=(p1+p2)*.5;axis=(p2-p1).normalized();side=axis.cross(Vector((0,0,1))).normalized()
  pos=mid+side*3.2;pos.z=mid.z;s.camera.location=pos;s.camera.rotation_euler=(mid-pos).to_track_quat('-Z','Y').to_euler();bpy.context.view_layer.update()
 # During the thief's quoted line, put the lens in front of his own facing vector.
 if sh==5 and s.camera==camera_by_shot[5]:
  actor=characters[5][0];origin=actor['root'].matrix_world.translation.copy();forward=(actor['root'].matrix_world.to_quaternion() @ Vector((0,-1,0))).normalized();head=actor['head'].matrix_world.translation.copy();pos=origin+forward*2.8;pos.z=head.z;s.camera.location=pos;s.camera.rotation_euler=(head-pos).to_track_quat('-Z','Y').to_euler();bpy.context.view_layer.update()

def assert_hero_props_visible():
 for sh,name,obj,f in hero_checks:
  prepare(f);assert obj.name in bpy.data.objects and shot_for_frame(f)==sh,(name,'missing or wrong shot',f)
  assert not obj.hide_render and not shots[sh-1][0].hide_render,(name,'hidden',f)
  if obj.type=='EMPTY':assert any(child.type in {'MESH','FONT','LIGHT'} for child in obj.children_recursive),(name,'empty prop')
  point=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation
  projected=world_to_camera_view(s,s.camera,point)
  assert projected.z>0 and 0<=projected.x<=1 and 0<=projected.y<=1,(name,'outside camera frustum',f,tuple(projected))
  print('HERO PROP IN FRUSTUM',name,f,flush=True)
 required={'eyeball lamp','teleport ring','fountain','goggle guard one','goggle guard two','gold vault','spinning mirror cube','RULE 1','RULE 2','RULE 3','red alarm dome','red town light','stone citizen','giant handheld mirror','mirror payoff','handcuffs'}
 assert required <= {name for _,name,_,_ in hero_checks},'missing hero prop validation'

if a.check:
 start=time.perf_counter();errors=[]
 def problem(kind,detail):errors.append((kind,detail));print('CHECK FAILED',kind,detail,flush=True)
 # Structural checks on the actual scene and render configuration.
 try:
  assert len(buildings)>=14
  assert all(any((o.location.x<-7 if side=='left' else o.location.x>7 if side=='right' else o.location.y>=18 if side=='far' else o.location.y<=-16) for o in buildings) for side in ('left','right','far','back'))
  assert all(2.2<=spec[1]<=6.5 for spec in camera_specs[1:])
  assert s.render.resolution_x*s.render.resolution_percentage//100==360 and s.render.resolution_y*s.render.resolution_percentage//100==640 and s.cycles.samples==2 and s.cycles.max_bounces==1
  for material_ in (silver,glass):assert material_.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value==0
  assert cuffs.parent==sheriff['elbow_R']
 except Exception as e:problem('structural',str(e))
 # Non-ground props are checked using their world-space axis-aligned bounding
 # boxes, not ray_cast: this includes GLB meshes without traversing triangles.
 # Actor anatomy / clothing is not a prop, but attached mirrors/cuffs are.
 ground_prefix=('nine metre asphalt road','raised sidewalk','raised curb','sidewalk paving tile','yellow dashed centre line','white crosswalk stripe')
 def actor_part(ob):
  p=ob;is_hero=False
  while p:
   if p.name.startswith(('GIANT HANDHELD MIRROR','SILVER HANDCUFFS')):is_hero=True
   if p.name.endswith('_Root') and ('_S' in p.name):return not is_hero
   p=p.parent
  return False
 prop_meshes=[o for o in s.objects if o.type in {'MESH','FONT'} and not o.name.startswith(ground_prefix) and not actor_part(o)]
 shot_objects=[(ob,first,last) for coll,first,last in shots for ob in list(coll.all_objects)]
 def distance_to_aabb(origin,obj):
  points=[obj.matrix_world @ Vector(c) for c in obj.bound_box]
  mn=[min(p[i] for p in points) for i in range(3)];mx=[max(p[i] for p in points) for i in range(3)]
  return math.sqrt(sum((mn[i]-origin[i] if origin[i]<mn[i] else origin[i]-mx[i] if origin[i]>mx[i] else 0)**2 for i in range(3)))
 needed={'eyeball lamp','teleport ring','fountain','goggle guard one','goggle guard two','gold vault','spinning mirror cube','RULE 1','RULE 2','RULE 3','red alarm dome','red town light','stone citizen','giant handheld mirror','mirror payoff','handcuffs'}
 if not needed <= {name for _,name,_,_ in hero_checks}:problem('hero registration',str(needed-{name for _,name,_,_ in hero_checks}))
 samples=sorted(set(range(1,END+1,8)) | set(preview) | {item[3] for item in hero_checks})
 for f in samples:
  prepare(f);sh=shot_for_frame(f)
  try:assert_no_character_overlap(characters[sh],min_dist=2.0)
  except Exception as e:problem('spacing frame %d'%f,str(e))
  for sh0,name,obj,ff in hero_checks:
   if ff!=f:continue
   try:
    assert sh0==sh and not obj.hide_render and not obj.hide_viewport
    if obj.type=='EMPTY':assert any(child.type in {'MESH','FONT','LIGHT'} for child in obj.children_recursive)
    projected=world_to_camera_view(s,s.camera,obj.matrix_world.translation)
    assert projected.z>0 and .05<=projected.x<=.95 and .05<=projected.y<=.95,tuple(round(v,4) for v in projected)
    if name=='handcuffs':
     for child in obj.children_recursive:
      if child.type=='MESH':
       for corner in child.bound_box:
        q=world_to_camera_view(s,s.camera,child.matrix_world @ Vector(corner));assert q.z>0 and .05<=q.x<=.95 and .05<=q.y<=.95,('cuff bounds',child.name,tuple(q))
    print('HERO FRUSTUM OK',name,f,flush=True)
   except Exception as e:problem('hero %s frame %d'%(name,f),str(e))
  if f in (preview[4],preview[10]):
   pair=(characters[3][2],characters[3][3]) if sh==3 else characters[7]
   try:
    p1=pair[0]['head'].matrix_world.translation;p2=pair[1]['head'].matrix_world.translation;mid=(p1+p2)*.5;axis=(p2-p1).normalized();origin=s.camera.matrix_world.translation;cam_dir=(mid-origin).normalized()
    forward=[(c['head'].matrix_world.to_quaternion() @ Vector((0,-1,0))).normalized() for c in pair]
    dots=[cam_dir.dot(d) for d in forward];q=[world_to_camera_view(s,s.camera,p) for p in (p1,p2)]
    assert all(abs(d)<.2 for d in dots),('not profile',dots)
    assert (origin-mid).length>3.19 and (origin-mid).length<3.21 and abs(cam_dir.dot(axis))<.01,('bad perpendicular camera',tuple(origin),tuple(mid))
    assert all(p.z>0 and .05<p.x<.95 and .05<p.y<.95 for p in q) and abs(q[0].x-q[1].x)>.15,('not side by side',tuple(q[0]),tuple(q[1]))
    print('PROFILE CAMERA OK',f,'dots',dots,flush=True)
   except Exception as e:problem('profile camera %d'%f,str(e))
  if f==preview[7]:
   try:
    actor=characters[5][0];head=actor['head'].matrix_world.translation;origin=s.camera.matrix_world.translation;direction=(head-origin).normalized();forward=(actor['root'].matrix_world.to_quaternion() @ Vector((0,-1,0))).normalized();d=direction.dot(forward)
    assert d<-.5,('thief not facing camera',d)
    print('THIEF FRONT CAMERA OK',f,'dot',d,flush=True)
   except Exception as e:problem('thief camera %d'%f,str(e))
  if f in preview:
   origin=s.camera.matrix_world.translation
   if origin.z<.6:problem('camera height frame %d'%f,str(origin.z))
   for obj,first,last in shot_objects:
    if obj.hide_viewport!=obj.hide_render:problem('visibility mismatch frame %d'%f,obj.name)
    if not first<=f<=last and (not obj.hide_viewport or not obj.hide_render):problem('shot leak frame %d'%f,obj.name)
   nearby=[]
   for obj in prop_meshes:
    if obj.hide_viewport or obj.hide_render:continue
    d=distance_to_aabb(origin,obj)
    if d<1.2:nearby.append((obj.name,round(d,3)))
   if nearby:problem('prop bbox near lens frame %d'%f,repr(nearby))
   else:print('LENS BBOX CLEAR',f,flush=True)
 try:assert_motion_alive(s,motions,max_seconds=120)
 except Exception as e:problem('motion',str(e))
 print('NO-RENDER PREFLIGHT', 'FAILED' if errors else 'PASSED',len(errors),'issues; %.2fs'%(time.perf_counter()-start),flush=True)
 sys.exit(1 if errors else 0)
if a.mode=='preview':
 for i,f in enumerate(preview):
  if a.chunk is None or i==a.chunk-1:
   prepare(f);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),f'shot_{i:02d}.png');bpy.ops.render.render(write_still=True)
else:
 first=(a.chunk-1)*END//20+1 if a.chunk else 1;last=a.chunk*END//20 if a.chunk else END
 for f in range(first,last+1):prepare(f);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
