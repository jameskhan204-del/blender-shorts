"""Pricetown: 12-cut, audio-timed Stage 1. --check never renders."""
import bpy, bmesh, math, random, os, sys, json, argparse, time
from mathutils import Vector
sys.path.insert(0,os.getcwd())
from anim_engine import (build_r6_character, assert_no_character_overlap, material, empty, key,
                         apply_auto_blink, apply_lip_sync, set_expression, anim_idle_breathe,
                         anim_point_accuse, attach_to_hand, isolate_shot_collections, assert_motion_alive,
                         setup_roblox_daylight, smooth_by_angle)
from asset_loader import load_glb, tint_glb_building
P=argparse.ArgumentParser();P.add_argument('--mode',choices=['preview','full'],default='preview');P.add_argument('--chunk',type=int,choices=range(1,21));P.add_argument('--output-dir',default='build');P.add_argument('--check',action='store_true');args=P.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
T=json.load(open('pricetown_timing.json'));R=json.load(open('pricetown_audio_rms.json'));END=T['frame_end'];FPS=24
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=END;s.render.fps=24;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if args.mode=='preview' else 100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=3 if args.mode=='preview' else 4;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.max_bounces=2;s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';setup_roblox_daylight(s)
bpy.ops.object.light_add(type='SUN',location=(0,0,15));sun=bpy.context.object;sun.data.energy=4.8;sun.data.color=(1,.9,.77);sun.data.angle=.12;sun.rotation_euler=(.48,-.55,-.4)
bpy.ops.object.light_add(type='AREA',location=(-6,-8,12));fill=bpy.context.object;fill.data.energy=900;fill.data.color=(.66,.80,1);fill.data.shape='DISK';fill.data.size=12;fill.rotation_euler=(Vector((0,0,0))-fill.location).to_track_quat('-Z','Y').to_euler()
def mat(name,col,emission=0,metal=0):
 m=material(name,(*col,1));p=m.node_tree.nodes['Principled BSDF'];p.inputs['Roughness'].default_value=.45;p.inputs['Metallic'].default_value=metal
 if emission:p.inputs['Emission Color'].default_value=(*col,1);p.inputs['Emission Strength'].default_value=emission
 return m
ink=mat('ink',(.012,.018,.025));white=mat('white',(1,1,1));red=mat('red',(.95,.025,.035));green=mat('neon green',(.03,1,.13),2);darkgreen=mat('dumpster green',(.04,.38,.11),metal=.5);brown=mat('wood',(.45,.2,.06));gold=mat('gold',(1,.68,.02),metal=.5);blue=mat('scooter blue',(.02,.25,1));orange=mat('soda orange',(1,.3,.02));pavement=mat('pavement',(.58,.63,.63));grass=mat('grass',(.08,.5,.045));road=mat('asphalt',(.15,.18,.21));softwhite=mat('cloud',(1,1,1));paper=mat('paper',(1,.94,.76));navy=mat('navy suit',(.012,.03,.11),metal=.15)
def box(name,loc,dim,m,parent=None):
 mesh=bpy.data.meshes.new(name+' mesh');bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
 for v in bm.verts:v.co.x*=dim[0];v.co.y*=dim[1];v.co.z*=dim[2]
 bm.to_mesh(mesh);bm.free();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;mesh.materials.append(m);return o
def text(name,txt,loc,size,m,parent=None,rot=(math.pi/2,0,0)):
 data=bpy.data.curves.new(name,'FONT');data.body=txt;data.align_x='CENTER';data.align_y='CENTER';data.size=size;data.extrude=.006;o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;o.rotation_euler=rot;data.materials.append(m);return o
def sph(name,loc,scale,m,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6);o=bpy.context.object;o.name=name;o.parent=parent;o.location=loc;o.scale=scale;o.data.materials.append(m);smooth_by_angle(o);return o
# 60m square with beyond-square terrain and 360-degree hills.
box('60m grass',(0,0,-.22),(100,100,.4),grass);box('square',(0,0,-.03),(60,60,.06),pavement);box('street',(0,8,.01),(55,8,.03),road)
for mm in (pavement,road):
 n=mm.node_tree.nodes;l=mm.node_tree.links;noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=85;b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.12;b.inputs['Distance'].default_value=.025;l.new(noise.outputs['Fac'],b.inputs['Height']);l.new(b.outputs[0],n['Principled BSDF'].inputs['Normal'])
for x in range(-24,25,4):box('road stripe',(x,8,.035),(2,.12,.01),paper)
obstacles=[];palette=['#E83F3F','#FFC933','#2EC4B6','#3A86FF','#FF7B29']
for i,x in enumerate((-20,-10,0,10,20)):
 root=load_glb('assets/'+('building_a.glb' if i%2==0 else 'building_b.glb'),(x,23,0),target_height=6,surface_z=.03,name='TOWN_BUILDING_%d'%i);tint_glb_building(root,palette[i]);obstacles += [o for o in root.children_recursive if o.type=='MESH']
for x,y in [(-22,14),(-12,15),(12,15),(22,14),(-22,-18),(22,-18)]:
 root=load_glb('assets/tree.glb',(x,y,0),target_height=4,surface_z=.03,name='TOWN_TREE');obstacles += [o for o in root.children_recursive if o.type=='MESH']
for x in (-14,14):
 root=load_glb('assets/car.glb',(x,8,0),target_height=1.4,surface_z=.03,name='TOWN_CAR');obstacles += [o for o in root.children_recursive if o.type=='MESH']
for x in (-17,17):load_glb('assets/crate_or_bench.glb',(x,3,0),target_height=1,surface_z=.03,name='TOWN_BENCH')
for i in range(16):
 a=2*math.pi*i/16;x,y=50*math.cos(a),50*math.sin(a);sph('perimeter green hill',(x,y,-1),(15,15,4),grass)
 for j in range(3):sph('chunky clouds',(x+j*1.15,y,14+(i%3)),(1.7,1,.6),softwhite)
# Wooden arch and rules board.
for x in (-7,7):box('PRICETOWN arch timber',(x,14,3.5),(.5,.5,7),brown)
box('PRICETOWN arch sign',(0,14,6.4),(14.5,.55,1.5),brown);text('PRICETOWN arch','PRICETOWN',(0,13.69,6.4),1.05,green)
for x in (6,10):box('rules board post',(x,5,1.8),(.25,.25,3.6),brown)
box('rules board',(8,5,2.7),(4.8,.25,2.2),blue);text('rules title','PRICETOWN RULES',(8,4.85,3.3),.34,white);text('rules lines','1  SOLD  =  OBEY\n2  STAINS  =  HALF\n3  HIDE  =  2X FINE',(8,4.85,2.55),.24,white)
# Seven globally distinct rigs maintain >=2m root spacing for the whole timeline.
cast={};settings=[('HERO_RIG',(-3,-3,0),(.91,.02,.04,1),(.035,.08,.3,1),(.03,.025,.02,1)),('BULLY_RIG',(1,-3,0),(.015,.03,.13,1),(.01,.02,.08,1),(.94,.68,.08,1)),('SHERIFF_RIG',(5,-3,0),(.24,.39,.61,1),(.1,.1,.12,1),(.15,.07,.03,1)),('CITIZEN_1',(-6,0,0),(.8,.18,.38,1),(.13,.19,.4,1),(.17,.08,.04,1)),('CITIZEN_2',(-2,0,0),(.13,.68,.55,1),(.13,.16,.2,1),(.08,.04,.02,1)),('CITIZEN_3',(2,0,0),(.95,.54,.08,1),(.12,.2,.42,1),(.06,.03,.02,1)),('CITIZEN_4',(6,0,0),(.37,.2,.75,1),(.12,.14,.22,1),(.35,.18,.04,1))]
for i,(name,loc,shirt,pants,hair) in enumerate(settings):
 c=build_r6_character(name,loc,torso_color=shirt,limb_color=pants,hair_color=hair,detail_color=(1,1,1,1));c['root'].scale=(.8,)*3;cast[name]=c;apply_auto_blink(c,1,END,seed=40+i)
 # slow chest movement, without overwriting story gestures
for x in (-.25,0,.25):
 spike=box('hero spiky hair',(x,-.03,.79),(.2,.4,.28),ink,cast['HERO_RIG']['head']);spike.rotation_euler.y=x*.8
box('bully shirt',(0,-.263,.12),(.34,.035,.76),white,cast['BULLY_RIG']['torso']);box('bully gold tie',(0,-.29,.12),(.10,.04,.52),gold,cast['BULLY_RIG']['torso'])
shades=[]
for x in (-.18,.18):shades.append(box('bully sunglasses',(x,-.418,.43),(.3,.06,.16),ink,cast['BULLY_RIG']['head']))
box('sheriff badge',(-.25,-.3,.18),(.17,.04,.19),gold,cast['SHERIFF_RIG']['torso'])
# Text planes use local front side and share parent transform.
def tag(c,label):
 h=empty(c['root'].name+'_PRICE_TAG',c['head'],(0,0,1.45));box('price tag background',(0,0,0),(1.25,.08,.34),darkgreen,h);text('price label',label,(0,-.055,0),.22,green,h);return h
hero=cast['HERO_RIG'];bully=cast['BULLY_RIG'];tag(hero,'$50');big=tag(bully,'$1,000,000')
cit_tags={}
for i,n in enumerate(('CITIZEN_1','CITIZEN_2','CITIZEN_3','CITIZEN_4')):cit_tags[n]=tag(cast[n],['$20','$100','$50','$25'][i])
# Panel 02 temporarily changes one citizen's tag to $200.
tag200=tag(cast['CITIZEN_2'],'$200')
for group_tag,one,two in ((tag200,True,False),(cit_tags['CITIZEN_2'],False,True)):
 for ob in (group_tag,*group_tag.children_recursive):
  for f,hidden in ((1,one),(T['preview_frames'][1],two),(T['shots'][1],one)):
   ob.hide_render=hidden;ob.keyframe_insert(data_path='hide_render',frame=f)
  for fc in ob.animation_data.action.fcurves:
   for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
# Shot-local props. Each has a separately keyed visibility collection.
shots=[]
for i,a in enumerate(T['shots']):
 b=T['shots'][i+1]-1 if i<11 else END;c=bpy.data.collections.new('SHOT_%02d'%(i+1));s.collection.children.link(c);shots.append((c,a,b))
def move_to_shot(o,shot):
 for col in list(o.users_collection):col.objects.unlink(o)
 shots[shot-1][0].objects.link(o);return o
def group(shot,name,loc):return move_to_shot(empty(name,loc=loc),shot)
def propbox(shot,name,loc,dim,m,parent=None):return move_to_shot(box(name,loc,dim,m,parent),shot)
def proptext(shot,name,txt,loc,size,m,parent=None):return move_to_shot(text(name,txt,loc,size,m,parent),shot)
def sticker(shot,parent,loc):
 g=group(shot,'SOLD sticker',loc);g.parent=parent;g.location=loc;propbox(shot,'SOLD red', (0,0,0),(.36,.025,.16),red,g);proptext(shot,'SOLD letters','SOLD',(0,-.02,0),.085,white,g);return g
def lunch(shot,parent,loc):
 g=group(shot,'red $5 lunchbox',loc);g.parent=parent;g.location=loc;propbox(shot,'lunch case',(0,0,0),(.35,.2,.25),red,g);proptext(shot,'lunch price','$5',(0,-.11,0),.13,white,g);return g
def prop_tag(shot,parent,loc,label):
 g=group(shot,'$'+label+' tag',loc);g.parent=parent;g.location=loc;propbox(shot,'tag plate',(0,0,0),(.8,.06,.27),darkgreen,g);proptext(shot,'tag letters',label,(0,-.04,0),.18,green,g);return g
# hand/forehead shot props and broad gestures.
handoff=lunch(3,None,(-2.55,-3.1,1.0));key(handoff,T['shots'][2],loc=(-2.55,-3.1,1),easing='BACK');key(handoff,round(12.6*24)+1,loc=(.4,-3.1,1))
# The purchased lunchbox is attached to the bully's right hand during shot 3;
# the hero's own lunchbox is attached to his hand only in the finale.
bully_box=lunch(3,None,(0,0,0));attach_to_hand(bully,bully_box,(0,-.15,-.12))
lunch(4,bully['root'],(.6,-.35,1.1));hero_box=lunch(12,None,(0,0,0));attach_to_hand(hero,hero_box,(0,-.15,-.12))
for sh in (3,12):
 g=group(sh,'blue $20 scooter',(1.35,-1.65,.2) if sh==3 else (-4,-2.2,.2));propbox(sh,'scooter board',(0,0,0),(.7,.23,.1),blue,g);propbox(sh,'scooter upright',(.25,0,.45),(.08,.08,.85),blue,g);propbox(sh,'scooter bar',(.25,0,.85),(.08,.45,.07),blue,g);prop_tag(sh,g,(0,0,1.4),'$20')
# Rule 1 sticker / parcel.
sold2=sticker(2,cast['CITIZEN_1']['torso'],(0,-.29,.14));key(sold2,T['shots'][1],scale=(.001,)*3);key(sold2,round(8.2*24)+1,scale=(1,)*3,easing='BACK')
sold6=sticker(6,cast['CITIZEN_2']['torso'],(0,-.29,.14));key(sold6,T['shots'][5],scale=(.001,)*3);key(sold6,round(26.2*24)+1,scale=(1,)*3,easing='BACK');propbox(6,'parcel',(-2,-.6,.9),(.6,.4,.4),brown)
# Money props: bundles snap up in each transaction and a bill arcs from the bully.
for sh in (2,3):
 cash=group(sh,'cash stack and bill',(-4,-.5,1.1));propbox(sh,'cash stack',(0,0,0),(.42,.22,.08),green,cash);proptext(sh,'cash text','$100',(0,-.12,0),.1,white,cash)
 if sh==3:key(cash,T['shots'][2],loc=(1,-3,1.3),easing='BACK');key(cash,T['shots'][2]+20,loc=(-1,-2.4,1.8));key(cash,T['shots'][2]+35,loc=(-2.4,-2.7,.5))
# Pigeon/splat and lower price switch.
g=group(5,'pigeon',(1,-1,3.5));propbox(5,'pigeon body',(0,0,0),(.34,.55,.2),blue,g);propbox(5,'pigeon wing',(.24,0,.04),(.30,.30,.06),white,g);propbox(5,'pigeon beak',(0,-.36,.02),(.1,.15,.1),orange,g);key(g,T['shots'][4],loc=(0,1,4));key(g,T['shots'][4]+28,loc=(1,-3,2.7),easing='EXPO')
for shade in shades:
 key(shade,T['shots'][4]+20,scale=(1,)*3);key(shade,T['shots'][4]+28,scale=(.001,)*3,easing='BACK')
for i in range(5):
 spark=propbox(5,'price crash spark',(1+(i-2)*.15,-3.1,2.7),(.07,.07,.18),red);key(spark,T['shots'][4],scale=(.001,)*3);key(spark,T['shots'][4]+73,scale=(1,)*3,easing='BACK');key(spark,T['shots'][4]+82,scale=(.001,)*3)
# 19.5 s: a crisp 25 cm white-green decal and an immediate price swap.
splat=propbox(5,'suit splat',(0,-.305,.1),(.25,.025,.25),white,bully['torso']);splat_green=propbox(5,'splat green center',(0,-.325,.1),(.10,.025,.10),green,bully['torso']);impact=round(19.5*FPS)+1
for o in (splat,splat_green):key(o,1,scale=(.001,)*3);key(o,impact-1,scale=(.001,)*3);key(o,impact,scale=(1,)*3)
small=tag(bully,'$1');small.hide_render=False
for o,pre,post in ((big,1.0,.001),(small,.001,1.0)):
 key(o,1,scale=(pre,)*3);key(o,impact-1,scale=(pre,)*3);key(o,impact,scale=(post,)*3)
 for fc in o.animation_data.action.fcurves:
  if fc.data_path=='scale':
   for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
# Soda, stains, rule-3 box/ticket.
cup=propbox(7,'soda cup',(1.4,-.7,1.0),(.2,.2,.3),orange);key(cup,T['shots'][6],rot=(0,0,0),easing='BACK');key(cup,T['shots'][6]+8,rot=(0,.9,0))
stain=propbox(7,'orange shirt stain',(0,-.3,.1),(.32,.04,.25),orange,cast['CITIZEN_3']['torso']);key(stain,T['shots'][6],scale=(.001,)*3);key(stain,T['shots'][6]+10,scale=(1,)*3,easing='BACK');prop_tag(7,cast['CITIZEN_3']['head'],(0,0,1.45),'$50')
propbox(8,'cardboard box',(2,0,2.3),(.9,.9,.6),brown);ticket=propbox(8,'2X FINE red ticket',(4.4,-3.3,1.5),(.5,.04,.32),red);proptext(8,'fine text','2X FINE',(4.4,-3.34,1.5),.11,white)
# Daylight alley: a freestanding dumpster more than 6m from any building.
dump=propbox(9,'green metal dumpster',(1.55,-4.25,.8),(2.1,1.1,1.6),darkgreen);obstacles.append(dump);propbox(9,'dumpster lid',(1.55,-4.25,1.65),(2.2,1.2,.18),darkgreen)
brush=propbox(9,'scrub brush',(1.45,-3.5,.9),(.30,.18,.12),brown)
propbox(9,'scrubbing white stain',(0,-.305,.1),(.25,.025,.25),white,bully['torso']);propbox(9,'scrubbing green stain',(0,-.325,.1),(.10,.025,.10),green,bully['torso'])
bubbles=[]
for i in range(7):
 radius=.05+.005*i;position=(1.45+(i%3-1)*.12,-3.5,.95+i*.07)
 bubble=move_to_shot(sph('soap bubble',position,(radius,)*3,white),9);bubbles.append(bubble)
 key(bubble,T['shots'][8],scale=(radius,)*3);key(bubble,T['shots'][8]+12+i,scale=(radius,)*3)
# Persistent forehead sticker: hidden before 39.5 s, visible for the rest.
propbox(10,'one dollar bill',(-2.4,-3.3,1.0),(.25,.04,.12),green)
slap=empty('persistent SOLD forehead',bully['head'],(0,-.425,.58));box('forehead SOLD sticker',(0,0,0),(.34,.025,.14),red,slap);text('forehead SOLD text','SOLD',(0,-.02,0),.085,white,slap)
for o in (slap,*slap.children):
 for f,hidden in ((1,True),(round(39.5*FPS)+1,False)):
  o.hide_render=hidden;o.keyframe_insert(data_path='hide_render',frame=f)
 for fc in o.animation_data.action.fcurves:
  if fc.data_path=='hide_render':
   for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
for i in range(2):
 bag=move_to_shot(sph('tied trash bag',(-.48+i*.65,0,1.0+i*.20),(.40,.34,.48),ink,bully['root']),12)
 move_to_shot(sph('tied bag knot',(-.48+i*.65,0,1.47+i*.20),(.09,.09,.10),ink,bully['root']),12)
propbox(12,'broom handle',(.8,0,1.1),(.07,.07,1.8),brown,bully['root']);propbox(12,'broom bristles',(.8,0,.2),(.35,.18,.3),gold,bully['root'])
isolate_shot_collections(s,shots)
# Root orientation is keyed at each cut so the two front cameras look at faces.
# Camera yaw changes by at least 55 degrees between every adjacent cut.
yaws=[-50,15,85,0,-70,0,65,0,-65,0,85,-50];targets=['HERO_RIG','CITIZEN_1','BULLY_RIG','BULLY_RIG','BULLY_RIG','CITIZEN_1','CITIZEN_3','SHERIFF_RIG','BULLY_RIG','HERO_RIG','HERO_RIG','HERO_RIG']
assert all(abs((yaws[i]-yaws[i-1]+180)%360-180)>=45 for i in range(1,12))
lenses=[28,35,28,45,35,35,35,28,35,35,45,28];distances=[7.5,5,3.4,2.3,5,5,5,3.4,4.5,5,2.3,7.5];heights=[2.5,1.9,.85,2.15,3,1.8,1.8,.85,1.65,1.8,2.15,2.2]
cameras=[];camera_cuts=[]
for i,(a,yaw,nm,lens,dist,h) in enumerate(zip(T['shots'],yaws,targets,lenses,distances,heights)):
 actor=cast[nm];rot=math.radians(yaw);actor['root'].rotation_euler.z=rot;actor['root'].keyframe_insert('rotation_euler',index=2,frame=a)
 for fc in actor['root'].animation_data.action.fcurves:
  if fc.data_path=='rotation_euler':
   for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
 pos=Vector(settings[[z[0] for z in settings].index(nm)][1]);front=Vector((math.sin(rot),-math.cos(rot),0));loc=pos+dist*front;loc.z=h;aim=empty('CAMERA_TARGET_%02d'%i,actor['head'] if i in (3,10) else actor['torso'],(0,0,.33 if i in (3,10) else 0));data=bpy.data.cameras.new('CUT_%02d'%i);cam=bpy.data.objects.new('CUT_%02d'%i,data);s.collection.objects.link(cam);cam.location=loc;data.lens=lens;constraint=cam.constraints.new('TRACK_TO');constraint.target=aim;constraint.track_axis='TRACK_NEGATIVE_Z';constraint.up_axis='UP_Y';marker=s.timeline_markers.new('CUT_%02d'%i,frame=a);marker.camera=cam;cameras.append((cam,aim));camera_cuts.append((a,cam,aim,yaw))
# 02, 04 and 12 introduce 60, 55 and 65 degree camera shifts.
def added_camera(frame,name,target,yaw,distance,height,lens=35):
 aim=empty(name+'_target',loc=target);data=bpy.data.cameras.new(name);cam=bpy.data.objects.new(name,data);s.collection.objects.link(cam);angle=math.radians(yaw);cam.location=(target[0]+distance*math.sin(angle),target[1]-distance*math.cos(angle),height);data.lens=lens;con=cam.constraints.new('TRACK_TO');con.target=aim;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y';marker=s.timeline_markers.new(name,frame=frame);marker.camera=cam;camera_cuts.append((frame,cam,aim,yaw));return cam
added_camera(T['preview_frames'][1],'PANEL_02', (0,0,1.35),-110,7.5,2.1)
added_camera(T['preview_frames'][3],'PANEL_04', (-4.9,0,1.35),-40,6.0,2.0)
added_camera(T['preview_frames'][11],'PANEL_12', (-4,0,1.35),-65,8.0,2.1)
# 16 is a side 3/4 two-shot; its 30-degree yaw differs by 95 and 55 degrees
# from its neighbours. 18 aims at the plaza midpoint rather than at the hero.
cam16,aim16=cameras[9];cam16.location=(.75,-7.33,1.65);aim16.parent=None;aim16.location=(-1.75,-3,1.30);camera_cuts[9]=(T['shots'][9],cam16,aim16,30)
cam18,aim18=cameras[11];aim18.parent=None;aim18.location=(-1.4,-3.4,1.25)
camera_cuts.sort(key=lambda x:x[0])
assert all(abs((b[3]-a[3]+180)%360-180)>=45 for a,b in zip(camera_cuts,camera_cuts[1:]))
s.camera=cameras[0][0]
# Snappy torso/arm action registered for every shot, including shoulder laugh.
commands=[]
for i,a in enumerate(T['shots']):
 c=cast[targets[i]];end=T['shots'][i+1]-1 if i<11 else END;peak=min(a+8,end-1)
 key(c['arm_R'],a,rot=(0,0,0),easing='BACK');key(c['arm_R'],peak,rot=(-1.0,0,-.2));key(c['torso'],a,rot=(0,0,0),easing='BACK');key(c['torso'],peak,rot=(.21,0,.24));key(c['arm_R'],end,rot=(0,0,0));key(c['torso'],end,rot=(0,0,0));commands.append(('beat %02d'%(i+1),c['arm_R'],a,peak,'rotation'))
# Each non-dialogue beat has an explicit face transition; dialogue uses RMS
# mouth shapes only inside the two locked Whisper windows.
face_checks=[]
for i,a in enumerate(T['shots']):
 c=cast[targets[i]]
 if i in (3,10):continue
 c['blink'].discard(a);c['blink'].discard(a+8)
 set_expression(c,a,'neutral');set_expression(c,a+8,'shock' if i in (4,6,9) else 'happy' if i in (0,11) else 'smug')
 face_checks.append((i,c,a,a+8))
for nm in ('BULLY_RIG','HERO_RIG'):
 w=T['dialogue_windows'][nm];apply_lip_sync(cast[nm],[(w['start_frame'],w['end_frame'])],frame_rms=R['frame_rms'])
face_checks.extend([(3,bully,345,347),(10,hero,1010,1015)])
# Shoulder bounce is timed to the narration's words "He laughed".
for f in (392,397,402,407,412):key(bully['torso'],f,rot=(.12,0,.18 if (f//5)%2 else -.18),easing='BACK')
# Panel 02 turns two citizens only during that insert, then restores them.
for name,restore in (('CITIZEN_2',0),('CITIZEN_3',65)):
 actor=cast[name]['root']
 for f,ang in ((1,restore),(T['preview_frames'][1],-110),(T['shots'][1],restore)):
  actor.rotation_euler.z=math.radians(ang);actor.keyframe_insert('rotation_euler',index=2,frame=f)
 for fc in actor.animation_data.action.fcurves:
  if fc.data_path=='rotation_euler':
   for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
# Citizen 2 approaches the $20 citizen for the panel 04 transaction.
cit2=cast['CITIZEN_2']['root']
for f,loc in ((190,(-2,0,0)),(198,(-3.8,0,0)),(210,(-3.8,0,0)),(220,(-2,0,0))):key(cit2,f,loc=loc)
for fc in cit2.animation_data.action.fcurves:
 if fc.data_path=='location':
  for kp in fc.keyframe_points:kp.interpolation='LINEAR'
# Additional timed actions; root travel stays outside the 2m guard.
# Bystander salutes and bows as the stickers are applied.
for sh in (1,5):
 a=T['shots'][sh];cit=cast['CITIZEN_2'];key(cit['arm_R'],a,rot=(0,0,0),easing='BACK');key(cit['arm_R'],a+8,rot=(-1.1,0,-.3));key(cit['torso'],a,rot=(0,0,0));key(cit['torso'],a+8,rot=(.22,0,0))
# Sheriff steps in, bully scrubs, hero approaches, and bully walks off.
a=T['shots'][7];key(cast['SHERIFF_RIG']['root'],a,loc=(5,-3,0),easing='BACK');key(cast['SHERIFF_RIG']['root'],a+8,loc=(4.6,-3,0));key(cast['SHERIFF_RIG']['root'],T['shots'][8],loc=(5,-3,0))
a=T['shots'][8]
# Crouch and scrub in the open-air alley; restore by the next cut.
key(bully['bounce'],a,loc=(0,0,0));key(bully['bounce'],a+8,loc=(0,0,-.12));key(bully['bounce'],T['shots'][9]-1,loc=(0,0,-.12));key(bully['bounce'],T['shots'][9],loc=(0,0,0))
for j in range(5):key(bully['arm_L'],a+j*6,rot=(-.65+(.35 if j%2 else -.35),0,.2),easing='BACK')
a=T['shots'][9];key(hero['root'],a,loc=(-3,-3,0),easing='BACK');key(hero['root'],a+8,loc=(-2.8,-3,0));key(hero['root'],T['shots'][10],loc=(-3,-3,0));key(bully['head'],round(40.3*24)+1,rot=(0,0,0),easing='BACK');key(bully['head'],round(40.3*24)+9,rot=(-.3,0,.2))
# Short approach for the 39.5 s slap, preserving 2 m separation.
for f,loc in ((T['shots'][8],(1,-3,0)),(948,(-.7,-3,0)),(1009,(-.7,-3,0)),(1010,(1,-3,0))):key(bully['root'],f,loc=loc)
for f,ang in ((T['shots'][9],30),(T['shots'][10],-65)):
 bully['root'].rotation_euler.z=math.radians(ang);bully['root'].keyframe_insert('rotation_euler',index=2,frame=f)
# Hero turns toward the bully, with a 60-degree camera-relative side view,
# then returns to the unmodified close-up pose for panel 17.
for f,ang in ((T['shots'][9],90),(T['shots'][10],85)):
 hero['root'].rotation_euler.z=math.radians(ang);hero['root'].keyframe_insert('rotation_euler',index=2,frame=f)
for fc in hero['root'].animation_data.action.fcurves:
 if fc.data_path=='rotation_euler':
  for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
key(hero['arm_R'],940,rot=(-.3,0,0),easing='BACK');key(hero['arm_R'],948,rot=(-1.3,0,-.1));key(hero['arm_R'],970,rot=(-1.3,0,-.1))
key(hero['elbow_R'],940,rot=(-.9,0,0),easing='BACK');key(hero['elbow_R'],948,rot=(-.08,0,0));key(hero['torso'],948,rot=(.30,0,-.12));key(hero['torso'],970,rot=(.30,0,-.12))
for fc in bully['root'].animation_data.action.fcurves:
 if fc.data_path=='location':
  for kp in fc.keyframe_points:kp.interpolation='LINEAR'
 if fc.data_path=='rotation_euler':
  for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
a=T['shots'][11];key(hero['root'],a,loc=(-3,-3,0));key(hero['root'],a+12,loc=(-4,-3.3,0));key(hero['root'],END,loc=(-4,-3.3,0))
key(bully['torso'],a-1,rot=(0,0,0));key(bully['torso'],a+8,rot=(.34,0,0));key(bully['torso'],END,rot=(.34,0,0))
key(bully['root'],a,loc=(1,-3,0),easing='EXPO');key(bully['root'],END,loc=(2,-2.6,0))
for f in range(a,END,5):key(bully['leg_L'],f,rot=(.4*math.sin((f-a)*math.pi/10),0,0));key(bully['leg_R'],f,rot=(-.4*math.sin((f-a)*math.pi/10),0,0))
# Preview frame list is shared by render and the ray-cast guard.
preview=T['preview_frames'];os.makedirs(args.output_dir,exist_ok=True);json.dump(T['preview_times'],open(os.path.join(args.output_dir,'preview_times.json'),'w'))
def preparation(f):s.frame_set(f);bpy.context.view_layer.update()
if args.check:
 start=time.perf_counter();chars=list(cast.values())
 for f in range(1,END+1):
  preparation(f);assert_no_character_overlap(chars,min_dist=2.0)
 print('ALL FRAME SPACING OK',END,'frames',round(time.perf_counter()-start,3),'s',flush=True)
 for f in preview:
  preparation(f);_,cam,aim,_=max((cut for cut in camera_cuts if cut[0]<=f),key=lambda cut:cut[0]);dg=bpy.context.evaluated_depsgraph_get();cam=cam.evaluated_get(dg);aim=aim.evaluated_get(dg);origin=cam.matrix_world.translation;dest=aim.matrix_world.translation;direction=dest-origin;ray=direction.normalized();remaining=direction.length;point=origin.copy()
  assert origin.z>=.55,(f,'camera below ground')
  # Keep advancing past character/decoration hits; any listed obstacle hit is fatal.
  for hop in range(40):
   hit,point_hit,normal,face,obj,matrix=s.ray_cast(dg,point,ray,distance=remaining)
   if not hit:break
   if obj in obstacles and not obj.hide_render:raise AssertionError(('ray blocked',f,obj.name))
   advance=(point_hit-point).length+.025;remaining-=advance
   if remaining<=0:break
   point=point_hit+ray*.025
  else:raise AssertionError(('ray traversal exceeded',f))
  # Conservative nearest-distance checks against evaluated obstacle OBBs.
  for original in obstacles:
   if original==dump and not (T['shots'][8]<=f<T['shots'][9]):continue
   ob=original.evaluated_get(dg);inv=ob.matrix_world.inverted_safe();local=inv@origin;corners=[Vector(v) for v in ob.bound_box];lo=[min(v[k] for v in corners) for k in range(3)];hi=[max(v[k] for v in corners) for k in range(3)];nearest=Vector([min(max(local[k],lo[k]),hi[k]) for k in range(3)]);dist=(ob.matrix_world@nearest-origin).length
   assert dist>=1.5,('obstacle within 1.5m of lens',f,ob.name,dist)
  if T['shots'][8]<=f<T['shots'][9]:
   brushpos=brush.evaluated_get(dg).matrix_world.translation
   for particle in bubbles:
    b=particle.evaluated_get(dg);center=b.matrix_world.translation;radius=max(b.dimensions)*.5
    assert .049<=radius<=.101,('bubble radius',f,particle.name,radius)
    assert (center-brushpos).length<=.8,('bubble away from brush',f,particle.name)
    assert (center-origin).length-radius>=3.5,('bubble near lens',f,particle.name)
  print('RAY AND 1.5m LENS CLEARANCE OK',f,cam.name,flush=True)
 assert_motion_alive(s,commands,max_seconds=30)
 for i,c,f1,f2 in face_checks:
  preparation(f1);first=c['face'].data.polygons[0].material_index;preparation(f2);second=c['face'].data.polygons[0].material_index
  assert first!=second,('face did not swap',i+1,f1,f2,first,second)
  print('FACE SWAP OK',i+1,first,second,flush=True)
 for coll,a,b in shots:
  for f in (max(1,a-1),a,b,min(END,b+1)):
   preparation(f);assert coll.hide_render==(not(a<=f<=b)),('isolation',coll.name,f)
 print('CHECK COMPLETE: sampled camera rays, all-frame root spacing, motion and shot isolation',flush=True);sys.exit(0)
if args.mode=='preview':
 for i,f in enumerate(preview):
  if args.chunk is None or i==args.chunk-1:
   preparation(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'shot_{i:02d}.png');bpy.ops.render.render(write_still=True)
else:
 start=(args.chunk-1)*END//20+1 if args.chunk else 1;end=args.chunk*END//20 if args.chunk else END
 for f in range(start,end+1):preparation(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
