"""Shadow Run: a fresh enclosed desert set, edited against Whisper word timings.

CLI contract: preview uses the shared 20-worker workflow. `--check` renders diagnostic frames.
"""
import argparse,json,math,os,sys,random
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,os.getcwd())
from anim_engine import (build_r6_character,set_face,apply_alive_idle,anim_sprint_lean,
 anim_shock_recoil,anim_shout_lean,anim_cheer_jump,spawn_comic_popup,apply_natural_lighting,
 _camera_segment_hits_box,key,block,empty)
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','full'],default='preview');p.add_argument('--chunk',type=int,default=1);p.add_argument('--output-dir',default='build');p.add_argument('--check',action='store_true');p.add_argument('--quick-check',action='store_true');p.add_argument('--build-only',action='store_true');p.add_argument('--inspect-dir',default='/var/tmp/inspect');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);a.build_only=a.build_only or '--' not in sys.argv
T=json.loads(Path('shadow_timestamps.json').read_text());P=T['phrases'];F=lambda s:max(1,round(s*24)+1);w=T['words']
def frame(phrase,end=False):return F(P[phrase]['end' if end else 'start'])
def wordframe(text,which=0):
 z=[v for v in w if v['word'].strip(' ,.!?').lower()==text.lower()];return F(z[which]['start'])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=T['frame_end'];s.render.fps=24;s.render.resolution_percentage=100
s.render.resolution_x,s.render.resolution_y=(360,640) if a.mode=='preview' else (720,1280);s.frame_step=1;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=int(os.environ.get('PREVIEW_SAMPLES','6')) if a.mode=='preview' else 8;s.cycles.max_bounces=int(os.environ.get('PREVIEW_MAX_BOUNCES','2')) if a.mode=='preview' else 2;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.08;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.render.image_settings.file_format='PNG'
lighting=apply_natural_lighting('sunny_day');sun=lighting['sun'];sun.data.angle=math.radians(1);sun.data.energy=3.3
az=math.radians(35);el=math.radians(38);direction=Vector((math.cos(el)*math.sin(az),-math.cos(el)*math.cos(az),math.sin(el)));sun.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
bg=lighting['world'].node_tree.nodes['Background'];bg.inputs['Color'].default_value=(.62,.72,.85,1);bg.inputs['Strength'].default_value=.85
fill=bpy.data.lights.new('Warm sky and ground front fill','AREA');fill.energy=0.85;fill.color=(1,.79,.57);fill.shape='DISK';fill.size=5;fo=bpy.data.objects.new('Warm sky and ground front fill',fill);s.collection.objects.link(fo);fo.location=(0,-3,3.5);fo.rotation_euler=(Vector((0,0,1))-fo.location).to_track_quat('-Z','Y').to_euler()
# A broad softbox models bounce from the sunlit sand without sharp face shadows.
soft=bpy.data.lights.new('Sand bounce softbox','AREA');soft.energy=90;soft.color=(1,.81,.66);soft.shape='DISK';soft.size=6;light=bpy.data.objects.new('Sand bounce softbox',soft);s.collection.objects.link(light);light.location=(-1,-3,2.8);light.rotation_euler=(Vector((0,0,1.25))-light.location).to_track_quat('-Z','Y').to_euler()

def mat(name,color,rough=.93,spec=.12):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color[:3],1);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color[:3],1);bs.inputs['Roughness'].default_value=rough;bs.inputs['Specular IOR Level'].default_value=spec;return m
dirt=mat('Dusty ochre earth',(.51,.27,.11),.93,.12);wood=mat('Weathered cedar',(.27,.12,.055));plank=mat('Sun-bleached boardwalk',(.46,.27,.12));darkwood=mat('Deep wood shadows',(.12,.055,.025));rock=mat('Sandy flat rocks',(.61,.37,.18));sand=mat('Sandstone',(.68,.40,.22));terra=mat('Terracotta',(.58,.20,.105));clay=mat('Adobe gold',(.74,.48,.25));cactus=mat('Saguaro green',(.12,.30,.10));spine=mat('Dry spines',(.74,.69,.39));mesas=[mat('Mesa strata %d'%i,c) for i,c in enumerate([(.27,.07,.035),(.4,.105,.05),(.54,.17,.07),(.65,.25,.11),(.76,.34,.16)])]
# Subtle procedural ochre variation, retaining matte 0.93 / 0.12.
nt=dirt.node_tree;noise=nt.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=9;noise.inputs['Detail'].default_value=2;bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.035;nt.links.new(noise.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])
def cube(name,loc,scale,material,bev=0):
 o=block(name,None,loc,scale,material,bev);return o
def cyl(name,loc,radius,depth,material,vertices=12):
 bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(material);return o
def cone(name,loc,r1,r2,depth,material,vertices=7):
 bpy.ops.mesh.primitive_cone_add(vertices=vertices,radius1=r1,radius2=r2,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(material);return o
def stick(name,a,b,r,material):
 delta=Vector(b)-Vector(a);o=cyl(name,(Vector(a)+Vector(b))/2,r,delta.length,material,8);o.rotation_euler=delta.to_track_quat('Z','Y').to_euler();return o
floor=cube('Endless ochre canyon floor',(0,0,-.13),(90,90,.26),dirt)
# Two subtly raised wheel grooves and flat embedded stones.
for x in (-.95,.95):cube('Wheel rut',(x,0,.008),(.12,30,.012),darkwood)
rng=random.Random(704)
for i in range(46):
 x=rng.uniform(-3,3);y=rng.uniform(-13,13)
 if abs(x)<1.35 and abs(y)<3:continue
 o=cyl('Flat road stone',(x,y,.025),rng.uniform(.08,.22),.05,rock,7);o.scale.y=.62
# Ten individually coloured fresh-built storefronts, five on each side.
building_obstacles=[]
for side in (-1,1):
 for j in range(5):
  x=side*5.35;y=(j-2)*4.5;h=3.1+.35*((j+side)%3);facade=(terra,sand,clay,plank,sand)[j];width=4.05
  body=cube('Storefront %s %s'%(side,j),(x,y,h/2),(3.0,width,h),facade,.04);building_obstacles.append(body)
  frontx=side*3.82
  cube('Boardwalk',(side*3.3,y,.12),(1.18,width,.24),plank)
  for k in range(9):cube('Individual walk board',(side*3.3,y-1.8+k*.45,.25),(1.2,.035,.03),darkwood)
  for dy in (-1.72,1.72):
   cyl('Porch support',(side*2.83,y+dy,1.55),.075,2.8,wood)
  aw=cube('Slanted wood awning',(side*3.25,y,2.84),(1.55,4.05,.15),wood);aw.rotation_euler.y=side*math.radians(-9)
  cube('Front door',(frontx,y-.9,1.03),(.055,.82,2.05),darkwood)
  for dy in (.42,1.38):
   cube('Window frame',(frontx,y+dy,1.63),(.08,.78,1.05),darkwood)
   cube('Sunlit window',(frontx-side*.05,y+dy,1.63),(.04,.61,.86),mat('Dusty turquoise glass %s %s %s'%(side,j,dy),(.19,.38,.35),.8,.1))
  cube('False front sign',(frontx,y,2.70),(.07,2.3,.42),plank)
  for k in range(7):cube('Vertical upper timber',(frontx,y-1.75+k*.58,h-.24),(.08,.035,.45),darkwood)
  # Each facade has porch-side dressing, not reusable buildings.
  cyl('Barrel',(side*2.65,y+1.45,.48),.28,.92,wood);cube('Crate',(side*2.78,y-1.35,.36),(.58,.58,.72),plank,.02)
# 360 degree terraced rock horizon, beyond the shops, with broad overlapping mesas.
for i in range(40):
 ang=2*math.pi*i/40;r=19+1.2*math.sin(i*2.3);x=r*math.sin(ang);y=r*math.cos(ang)
 for layer in range(5):
  h=1.35;z=.675+layer*h;rad=3.6-layer*.30+(.12*math.sin(i));o=cone('Layered red canyon mesa',(x,y,z),rad,rad*.92,h,mesas[layer],7);o.rotation_euler.z=ang
# Hitch rails, ropes, and drying flags span the enclosed street.
for y in (-7,5):
 for x in (-2.65,2.65):cyl('Hitching post',(x,y,.62),.07,1.24,wood)
 stick('Hitch rail',(-2.65,y,1.05),(2.65,y,1.05),.045,wood)
for ob in bpy.data.objects:
 if ob.name.startswith(('Hitching post','Hitch rail','Porch support')):ob.hide_render=True
for y in (-8,6):
 stick('Laundry rope',(-2.8,y,3.35),(0,y,3.08),.018,darkwood);stick('Laundry rope',(0,y,3.08),(2.8,y,3.35),.018,darkwood)
 for j in range(5):cube('Drying cloth',(-1.85+j*.9,y,2.8),(.57,.035,.58),(clay,sand,terra)[j%3])
def saguaro(name,x,y,height=2.25):
 body=cyl(name+' trunk',(x,y,height/2),.22,height,cactus,12)
 for i in range(10):
  ang=i*math.tau/10;stick(name+' rib',(x+.225*math.sin(ang),y+.225*math.cos(ang),.10),(x+.225*math.sin(ang),y+.225*math.cos(ang),height-.1),.013,spine)
 for sign,z in [(-1,.83),(1,1.27)]:
  stick(name+' branch',(x,y,z),(x+sign*.45,y,z+.16),.13,cactus);cyl(name+' upturned branch',(x+sign*.45,y,z+.43),.13,.58,cactus,10)
 return body
hero_cactus=saguaro('HERO SAGUARO',0,2.2,2.35)
# Clear the citizen camera for its separate beat; restore the hero cactus to
# the 2.2m sunny-spot mark at the cut before the hero enters that location.
cactus_group=empty('Hero cactus shot-staging group')
for ob in list(bpy.data.objects):
 if ob!=cactus_group and ob.name.startswith('HERO SAGUARO'):ob.parent=cactus_group
t=frame('Everyone spends all day panicking');u=frame('Then I stepped straight into the')
for f,pos in ((1,(0,0,0)),(t-1,(0,0,0)),(t,(-2.0,0,0)),(u-1,(-2.0,0,0)),(u,(0,0,0))):key(cactus_group,f,loc=pos,easing='CONSTANT')
for x,y in [(-2.4,-5), (2.8,-8.8),(-2.5,5.5),(2.5,8.7),(-3,10)]:saguaro('Saguaro',x,y,1.6+(y%2)*.23)
# Cast: all new V2 characters and materials.
hero=build_r6_character('RedHoodie',(0,0,0),torso_color=(.55,.025,.035,1),limb_color=(.035,.10,.24,1),hair_color=(.02,.012,.01,1),version=2)
A=build_r6_character('CITIZEN_A',(-1.7,-.4,0),torso_color=(.53,.35,.18,1),limb_color=(.20,.13,.09,1),hair_color=(.10,.045,.02,1),version=2)
B=build_r6_character('CITIZEN_B',(1.8,-.3,0),torso_color=(.025,.44,.42,1),limb_color=(.17,.1,.07,1),hair_color=(.025,.02,.015,1),version=2)
C=build_r6_character('CITIZEN_C',(2.5,1.0,0),torso_color=(.82,.55,.08,1),limb_color=(.22,.16,.1,1),hair_color=(.10,.055,.025,1),version=2)
shadow=build_r6_character('HERO_SHADOW',(1.2,1.0,0),skin=(.0021,.0021,.00273,1),torso_color=(.0021,.0021,.00273,1),limb_color=(.0021,.0021,.00273,1),hair_color=(.0021,.0021,.00273,1),detail_color=(.0021,.0021,.00273,1),version=2)
for rig in (hero,A,B,C,shadow):apply_alive_idle(rig,1,s.frame_end)
# Readable white decal silhouettes: preserve PNG alpha, not its dark fill.
for ob in [shadow['root']]+list(shadow['root'].children_recursive):
 if ob.type!='MESH':continue
 for m in ob.data.materials:
  if not m or not m.use_nodes:continue
  bs=m.node_tree.nodes.get('Principled BSDF')
  if ob.get('v2_face_patch'):
   for link in list(bs.inputs['Base Color'].links):m.node_tree.links.remove(link)
   bs.inputs['Base Color'].default_value=(1,1,1,1);bs.inputs['Emission Color'].default_value=(1,1,1,1);bs.inputs['Emission Strength'].default_value=.8
  else:bs.inputs['Base Color'].default_value=(.0021,.0021,.00273,1);bs.inputs['Roughness'].default_value=.96;bs.inputs['Specular IOR Level'].default_value=.05
# Shadow-only white alpha decals: angry, confused and shock facial acting.
# Reuse the existing curved face patches; only their private images change.
def shadow_expression(name):
 import numpy as np
 n=256;y,x=np.mgrid[0:n,0:n].astype(np.float32);mask=np.zeros((n,n),dtype=bool)
 def oval(cx,cy,rx,ry):return ((x-cx)/rx)**2+((y-cy)/ry)**2<=1
 def stroke(a,b,width):
  ax,ay=a;bx,by=b;dx=bx-ax;dy=by-ay;t=np.clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy),0,1)
  return (x-(ax+t*dx))**2+(y-(ay+t*dy))**2 <= width*width
 if name=='angry':
  mask |= oval(88,146,10,20)|oval(168,146,10,20)
  mask |= stroke((63,188),(109,174),5)|stroke((147,174),(193,188),5)
  for a,b in zip([(78,78),(96,87),(113,76),(130,87),(147,76),(164,87)],[(96,87),(113,76),(130,87),(147,76),(164,87),(178,78)]):mask |= stroke(a,b,4)
 elif name=='confused':
  mask |= oval(88,146,10,20)|oval(168,146,10,20)
  mask |= stroke((63,190),(110,195),5)|stroke((146,181),(193,176),5)
  mask |= (oval(132,81,22,27)&~oval(132,81,13,18))|stroke((147,65),(157,69),4)
 else:
  mask |= oval(88,146,10,20)|oval(168,146,10,20)
  mask |= stroke((64,185),(110,185),5)|stroke((146,185),(192,185),5)
  mask |= oval(128,83,23,30)&~oval(128,83,14,21)
 pixels=np.ones((n,n,4),dtype=np.float32);pixels[:,:,3]=mask.astype(np.float32)
 image=bpy.data.images.new('Shadow expression '+name,width=n,height=n,alpha=True);image.pixels.foreach_set(pixels.ravel());image.update();return image
for expr,design in [('angry','angry'),('smug','confused'),('shock_o','shock')]:
 patch=shadow['face_patches'][expr]
 for node in patch.data.materials[0].node_tree.nodes:
  if node.type=='TEX_IMAGE':node.image=shadow_expression(design)
# Slim zip and cloth collar; a soft rounded hood rests behind the neck.
zipper=mat('Hoodie zipper',(.31,.23,.20));block('Slim hoodie zip',hero['torso'],(0,-.195,-.01),(.012,.012,.55),zipper,.005)
shirt=bpy.data.materials.get('RedHoodie_torso')
for sign in (-1,1):block('Hoodie neckline',hero['torso'],(sign*.10,-.195,.305),(.16,.012,.045),shirt,.01)
bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=(0,0,0));hood=bpy.context.object;hood.name='Soft hood behind neck';hood.parent=hero['head'];hood.location=(0,.16,.015);hood.scale=(.27,.11,.19);hood.data.materials.append(shirt)
for poly in hood.data.polygons:poly.use_smooth=True
# Embedded organic tapered locks, not a row of flat crown triangles.
for x,y,z,sx,sy,sz,tilt in [(-.16,-.03,.395,.10,.13,.13,-.42),(-.08,-.06,.43,.10,.14,.16,-.28),(0,-.06,.445,.11,.14,.18,.08),(.09,-.04,.43,.10,.14,.16,.30),(.16,-.01,.39,.095,.12,.13,.48),(-.06,.12,.41,.11,.10,.12,-.20),(.07,.12,.41,.11,.10,.12,.20)]:
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=(0,0,0));ob=bpy.context.object;ob.name='Sculpted hair tuft';ob.parent=hero['head'];ob.location=(x,y,z);ob.scale=(sx,sy,sz);ob.rotation_euler.y=tilt;ob.data.materials.append(bpy.data.materials.get('RedHoodie_hair'))
 for poly in ob.data.polygons:poly.use_smooth=True
# Key all facial swaps and acting to actual word/phrase timings.
for rig in (A,B,C):set_face(rig,'scared',frame('Everyone spends all day panicking'))
for f,expr in [(1,'smug'),(wordframe('deadly'),'talk_open'),(frame('Then I stepped straight into the'),'smug'),(frame('Instead I stopped dead'),'smug'),(frame('and started doing the goofiest chicken dance on Earth'),'happy_open'),(F(29.8),'laugh'),(frame('and ran away from me'),'laugh')]:set_face(hero,expr,f)
for f,expr in [(1,'neutral'),(frame('If you look down'),'shock_o'),(frame('Everyone spends all day panicking'),'scared'),(frame('The whole street screamed'),'shock_o')]:set_face(A,expr,f)
set_face(B,'shock_o',frame('The whole street screamed'))
for f,expr in [(1,'angry'),(F(15.8),'angry'),(frame('right behind me'),'angry'),(frame('My shadow froze'),'shock_o'),(frame('It tilted its head in pure confusion'),'smug'),(frame('tripped over a cactus'),'shock_o')]:set_face(shadow,expr,f)
anim_shout_lean(hero,1,frame('If you look down')-1)
anim_shock_recoil(A,frame('If you look down'),frame('you must sprint')-1)
anim_sprint_lean(A,(-1.7,-.4,0),(-2.5,4,0),frame('you must sprint'),frame('Everyone spends all day panicking')-1)
for idx,rig in enumerate((A,B,C)):
 start=frame('Everyone spends all day panicking')+idx*3;end=frame('Then I stepped straight into the')-1
 anim_cheer_jump(rig,start,min(start+22,end));anim_sprint_lean(rig,tuple(rig['root'].location),(-2.5+idx*2.4,2.8,0),min(start+23,end-2),end)
# Hero steps into the light, then immediately stops on the spoken word stopped.
key(hero['root'],1,loc=(0,0,0));key(hero['root'],frame('Then I stepped straight into the')-1,loc=(0,0,0));key(hero['root'],frame('Then I stepped straight into the'),loc=(0,.3,0));key(hero['root'],frame('bright noon sun'),loc=(0,0,0));key(hero['root'],frame('Instead I stopped dead'),loc=(0,0,0));key(hero['root'],wordframe('stopped'),loc=(0,0,0))
for f,z in [(1,.04),(frame('A giant dark shadow stretched across the dirt'),.04),(wordframe('stretched'),.04),(frame('right behind me'),1.0)]:key(shadow['root'],f,scale=(1,1,z))
# Crowd recoils at the word screamed and holds a post.
for rig in (A,B):anim_shock_recoil(rig,frame('The whole street screamed'),frame('Instead I stopped dead')-1)
# Arms cross at the actual word crossed; flaps follow the chicken phrase.
cross=wordframe('crossed')
for side,sgn in [('L',-1),('R',1)]:key(hero['arm_'+side],cross,rot=(-1.05,sgn*.45,sgn*.35));key(hero['elbow_'+side],cross,rot=(-1.1,0,0))
dance=frame('and started doing the goofiest chicken dance on Earth');stop=frame('My shadow froze')
for f in range(dance,stop,3):
 q=((f-dance)//3)%2;key(hero['bounce'],f,loc=(0,0,.10 if q else 0));key(hero['head'],f,rot=(.16 if q else -.12,0,.10 if q else -.10))
 for side,sign in [('L',-1),('R',1)]:key(hero['arm_'+side],f,rot=(-.35,sign*(.25 if q else .70),0));key(hero['elbow_'+side],f,rot=(-1.0,0,0));key(hero['knee_'+side],f,rot=(.25 if q else 0,0,0))
# Blender invalidates RNA keyframe references on removal. Retrieve each point
# afresh, in reverse index order, so removing one cannot stale the next.
def remove_keyframes(fc,first,last,include_edges=False):
 for i in range(len(fc.keyframe_points)-1,-1,-1):
  point=fc.keyframe_points[i];t=point.co.x
  if (first<=t<=last) if include_edges else (first<t<last):
   try:fc.keyframe_points.remove(point,fast=True)
   except RuntimeError:pass
 fc.update()
freeze=frame('My shadow froze');tilt=frame('It tilted its head in pure confusion');key(shadow['head'],freeze,rot=(0,0,0));key(shadow['head'],tilt,rot=(0,math.radians(28),0))
for fc in shadow['head'].animation_data.action.fcurves:
 if fc.data_path=='rotation_euler':
  remove_keyframes(fc,tilt,frame('tried copying my terrible moves'))
key(shadow['head'],frame('tried copying my terrible moves')-1,rot=(0,math.radians(28),0))
copyf=F(34.2);trip=F(36.2);run=F(37.8)
for f in range(copyf,trip,5):
 q=((f-copyf)//5)%2
 for side,sign in [('L',-1),('R',1)]:key(shadow['arm_'+side],f,rot=(-.45,sign*(.2 if q else .8),0));key(shadow['elbow_'+side],f,rot=(-1,0,0))
key(shadow['root'],copyf,loc=(1.2,1,0),rot=(0,0,0));key(shadow['root'],trip,loc=(1.0,1.5,0),rot=(0,0,0));impact=F(37.5);key(shadow['root'],impact,loc=(.58,1.76,.12),rot=(0,-.55,-.2),easing='BACK');key(shadow['root'],run-1,loc=(.45,1.85,.12),rot=(0,-.8,-.35));anim_sprint_lean(shadow,(.45,1.85,0),(0,7.8,0),run,s.frame_end)
for side,sign in [('L',-1),('R',1)]:
 key(shadow['arm_'+side],impact,rot=(-1.5,sign*.55,0),easing='BACK');key(shadow['elbow_'+side],impact,rot=(-1.0,0,0))
anim_cheer_jump(hero,run,s.frame_end)
# Staging the screamed crowd around the nearer porch post while it stays in shot.
for rig,x in ((A,-.65),(B,.65)):
 key(rig['root'],frame('The whole street screamed'),loc=(x,-5,0),rot=(0,0,0));key(rig['root'],frame('Instead I stopped dead')-1,loc=(x,-5,0),rot=(0,0,0))
# No reaction post: keep the crowd camera unobstructed.
# Prevent movement interpolating through other shots and blocking a lens.
key(A['root'],1,rot=(0,0,0));key(A['root'],frame('you must sprint')-1,rot=(0,0,0))
for rig,offx in ((A,-4.8),(B,4.8),(C,5.2)):
 t=frame('Then I stepped straight into the');key(rig['root'],t,loc=(offx,-11,0));key(rig['root'],frame('The whole street screamed')-1,loc=(offx,-11,0))
for rig,x in ((A,-.65),(B,.65)):
 t=frame('The whole street screamed');end=frame('Instead I stopped dead')
 for f,dy in ((t,0),(t+4,.10),(t+8,.16),(end-1,.16)):key(rig['root'],f,loc=(x,-5+dy,0),rot=(0,0,0))
 key(rig['root'],end,loc=(-4.8 if rig is A else 4.8,-11,0))
key(C['root'],frame('Instead I stopped dead'),loc=(5.2,-11,0))
for rig in (A,B):
 for side,sign in [('L',-1),('R',1)]:
  arm=rig['arm_'+side];start=frame('The whole street screamed');end=frame('Instead I stopped dead')-1
  for fc in arm.animation_data.action.fcurves:
   if fc.data_path=='rotation_euler':
    remove_keyframes(fc,start,end)
  elbow=rig['elbow_'+side]
  for fc in elbow.animation_data.action.fcurves:
   if fc.data_path=='rotation_euler':
    remove_keyframes(fc,start,end)
  key(arm,start,rot=(0,-sign*1.9,0));key(arm,start+4,rot=(0,-sign*2.25,0),easing='BACK');key(arm,end,rot=(0,-sign*2.25,0))
  key(elbow,start,rot=(-.10,0,0));key(elbow,start+4,rot=(-.10,0,0));key(elbow,end,rot=(-.10,0,0))


def camera(name,loc,target,lens=32):
 d=bpy.data.cameras.new(name);d.lens=lens;o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
# 10 narrative beats expanded into shorter audio-word cuts.
H1=camera('Hero angled medium close',(1.18,-2.09,1.55),(0,0,1.42),34)
H2=camera('Hero low three-quarter',(-1.28,-1.92,.92),(0,0,1.38),32)
DANCE=camera('Full body chicken dance',(1.4,-3.1,1.38),(0,0,.98),28)
CA=camera('Citizen look down',(-1.72,-2.42,1.40),(-1.70,-.4,1.40),28)
CAM=camera('Citizen bolt low 3 quarter',(-.1,-3.5,1.05),(-1.7,1,1.13),23)
ST=camera('Three citizens in street',(0,-4.8,2.2),(0,.7,1.0),21)
CB=camera('Citizen tight',(.4,4.8,1.5),(.4,2.8,1.48),28)
# Track the running performers from the front rather than a stationary back view.
for cam,rig in ((CAM,A),(CB,B)):
 c=cam.constraints.new('TRACK_TO');c.target=rig['head'];c.track_axis='TRACK_NEGATIVE_Z';c.up_axis='UP_Y'
key(CAM,frame('you must sprint'),loc=(-1.7,-2.8,1.45));key(CAM,frame('Everyone spends all day panicking')-1,loc=(-1.7,-6.4,1.45))
key(A['root'],frame('you must sprint'),loc=(-1.7,-.4,0),rot=(0,0,0));key(A['root'],frame('Everyone spends all day panicking')-1,loc=(-1.7,-4,0),rot=(0,0,0))
key(CB,frame('Everyone spends all day panicking'),loc=(1.8,-2.1,1.50));key(CB,frame('Then I stepped straight into the')-1,loc=(-.1,1.0,1.50))
key(B['root'],frame('Everyone spends all day panicking'),rot=(0,0,0));key(B['root'],frame('Then I stepped straight into the')-1,rot=(0,0,0))
# Keep the narrator out of the three-citizen group shot, with snap-at-cut staging.
t=frame('Everyone spends all day panicking');u=frame('Then I stepped straight into the')
key(hero['root'],t-1,loc=(0,0,0));key(hero['root'],t,loc=(-5,-11,0));key(hero['root'],u-1,loc=(-5,-11,0))
# Detached road-level shadow following the first runner.
chase=cyl('Citizen chasing shadow',(0,0,0),.35,.018,mat('Chasing shadow',(.006,.006,.008),.96,.05),16);chase.parent=A['root'];chase.location=(0,.5,.02);chase.scale=(.72,1.65,1)


SH=camera('Shadow over shoulder reveal',(2.1,-3.2,1.7),(.35,1.1,1.12),27)
SF=camera('Shadow angled close',(2.25,-.82,1.55),(1.2,1,1.50),36)
CROWD=camera('Crowd reaction',(-.08,-7.0,1.48),(-.08,-5,1.4),28)
CROWD2=camera('Crowd reaction angle',(.8,-6.7,1.43),(-.1,-5,1.38),27)
# Side three-quarter framing and temporary cactus spacing for the stumble cut.
DUO=camera('Hero and cactus stumble',(2.8,-5.0,1.95),(.55,1.05,1.16),28)
for f,pos in ((trip-1,(0,0,0)),(trip,(1,0,0)),(run-1,(1,0,0)),(run,(0,0,0))):key(cactus_group,f,loc=pos,easing='CONSTANT')
ESC=camera('Shadow escape',(2.6,3.0,1.65),(.3,4.15,1.10),26)
# Explicit cinematic action cameras and time-bounded animation overrides.
RULECAM=camera('Rule and lateral sprint 3.8m',(-.25,-4.15,1.65),(0,-.4,1.0),26)
HOPCAM=camera('Street hops 5.8m',(0,-5.8,2.15),(0,0,1.05),23)
ESC2=camera('Unobstructed downstreet escape',(2.3,-3.8,1.7),(0,4.5,1.05),24)
def clear_motion(ob,first,last,paths=('location','rotation_euler')):
 if ob.animation_data and ob.animation_data.action:
  for fc in ob.animation_data.action.fcurves:
   if fc.data_path in paths:
    remove_keyframes(fc,first,last,include_edges=True)
# Look at the ground, then run across the camera rather than toward it.
start=frame('If you look down');sprint=frame('you must sprint');hop=frame('Everyone spends all day panicking');sunbeat=frame('Then I stepped straight into the')
clear_motion(A['root'],start,hop-1);key(A['root'],start,loc=(-1.45,-.4,0),rot=(0,0,0));key(A['root'],sprint,loc=(-1.45,-.4,0),rot=(0,0,0));key(A['root'],hop-1,loc=(1.45,-.4,0),rot=(0,0,0))
clear_motion(A['head'],start,sprint-1,('rotation_euler',));key(A['head'],start,rot=(math.radians(35),0,0));key(A['head'],sprint-1,rot=(math.radians(35),0,0))
chase.location=(-.75,0,.02)
for i,rig in enumerate((A,B,C)):
 lo=hop;hi=sunbeat-1;clear_motion(rig['root'],lo,hi)
 x=-1.5+i*1.5
 key(rig['root'],lo,loc=(x,.65,0),rot=(0,0,0));key(rig['root'],hi,loc=(x+.65,.65,0),rot=(0,0,0))
 for f in range(lo,hi,12):key(rig['bounce'],f,loc=(0,0,.35 if ((f-lo)//12)%2 else 0))
# Brake at the Whisper word, then exaggerate the chicken dance on six-frame beats.
key(hero['root'],frame('The whole street screamed')-1,loc=(0,.75,0));key(hero['root'],wordframe('stopped'),loc=(0,0,0))
for f in range(dance,stop,6):
 q=((f-dance)//6)%2;key(hero['bounce'],f,loc=(0,0,.22 if q else 0));key(hero['torso'],f,rot=(.05,0,.22 if q else -.22))
 for side,sign in [('L',-1),('R',1)]:
  key(hero['arm_'+side],f,rot=(-.3,sign*(.15 if q else math.radians(65)),0));key(hero['elbow_'+side],f,rot=(-1.1 if q else -.35,0,0));key(hero['knee_'+side],f,rot=(.45 if q else .05,0,0))
# Early, sustained imitation and a backwards 45-degree cactus impact.
for f in range(copyf,trip,6):
 q=((f-copyf)//6)%2
 for side,sign in [('L',-1),('R',1)]:key(shadow['arm_'+side],f,rot=(-.35,sign*(.2 if q else 1.1),0));key(shadow['elbow_'+side],f,rot=(-1.0 if q else -.25,0,0))
key(shadow['root'],trip,loc=(1.0,1.45,0),rot=(0,0,0));key(shadow['root'],F(37.5),loc=(.58,1.76,.12),rot=(0,-math.radians(45),0),easing='BACK')
set_face(shadow,'shock_o',trip);set_face(shadow,'smug',tilt)
for f,cam,label in []:pass
cuts=[(1,H1,'intro'),(start,RULECAM,'look'),(sprint,RULECAM,'lateral sprint'),(hop,HOPCAM,'hops'),(sunbeat,H2,'step'),(frame('bright noon sun'),H1,'sun'),(frame('A giant dark shadow stretched across the dirt'),SH,'stretch'),(frame('right behind me'),SF,'upright'),(frame('The whole street screamed'),CROWD,'crowd'),(frame('Instead I stopped dead'),H1,'brake'),(frame('In my tracks crossed my arms'),H2,'cross'),(dance,DANCE,'chicken'),(freeze,SF,'freeze'),(tilt,SF,'confusion'),(copyf,DUO,'copy'),(trip,DUO,'stumble'),(run,ESC2,'escape'),(F(39),H1,'laugh')]

camera_origins={cam.name:cam.location.copy() for _,cam,_ in cuts}
for f,cam,label in cuts:marker=s.timeline_markers.new(label,frame=f);marker.camera=cam
s.camera=H1
# Camera-space popup positions: bound every corner within safe normalized range.
def safe_popup(name,png,cam,start,end,norm=(.65,.72),size=.32):
 s.frame_set(start);s.camera=cam;bpy.context.view_layer.update();v=cam.data.view_frame(scene=s);near=v[0].z;xs=[q.x for q in v];ys=[q.y for q in v];z=-1.4;factor=z/near
 x=(min(xs)+(max(xs)-min(xs))*norm[0])*factor;y=(min(ys)+(max(ys)-min(ys))*norm[1])*factor
 world=cam.matrix_world@Vector((x,y,z));obj=spawn_comic_popup(name,'assets/popups/shadow_'+png+'.png',world,start,end,size);obj.constraints[0].target=cam
 return obj
popups=[]
popups.append(safe_popup('Rule exclamation','exclaim',RULECAM,frame('If you look down'),frame('you must sprint')-1,norm=(.81,.76),size=.24))
popups.append(safe_popup('Crowd alert','alert',CROWD,frame('The whole street screamed'),wordframe('run')-1,norm=(.81,.76),size=.24))
popups.append(safe_popup('Shadow confusion','q_marks',SF,tilt,copyf-1,norm=(.81,.76),size=.24))
trip_popup=safe_popup('Cactus shock','exclaim',DUO,trip,run-1,norm=(.68,.82),size=.24);popups.append(trip_popup)

def set_frame(f):
 s.frame_set(f);s.camera=next(cam for st,cam,lab in reversed(cuts) if f>=st)
 if not s.camera.animation_data:s.camera.location=camera_origins[s.camera.name].copy()
 # Separate side-by-side citizens in X without changing their keyed paths.
 bpy.context.view_layer.update()
 citizens=[A,B,C]
 for i in range(len(citizens)):
  for j in range(i+1,len(citizens)):
   r1=citizens[i]['root'];r2=citizens[j]['root'];dx=r2.location.x-r1.location.x
   if abs(r2.location.y-r1.location.y)<.8 and abs(dx)<1.2:
    r2.location.x=r1.location.x+(1.2 if dx>=0 else -1.2)
 bpy.context.view_layer.update()
 # Camera ray is translated backward by the minimum amount required to leave
 # each 2.2m exclusion sphere around all character roots and heads.
 cam=s.camera;direction=cam.matrix_world.to_quaternion()@Vector((0,0,1));direction.normalize()
 for rig in (hero,A,B,C,shadow):
  for ob in (rig['root'],rig['head']):
   center=ob.matrix_world.translation;v=cam.location-center;radius=2.2
   if v.length<radius:
    b=v.dot(direction);shift=-b+math.sqrt(max(0,b*b+radius*radius-v.length_squared))+.01;cam.location+=direction*shift
 bpy.context.view_layer.update()
 for ob in popups:ob.constraints[0].target=s.camera
 bpy.context.view_layer.update()
 if trip<=f<run:
  # Keep the billboard in front of the camera, directly over the moving head.
  head=shadow['head'].matrix_world@Vector((0,0,.68));n=world_to_camera_view(s,DUO,head)
  v=DUO.data.view_frame(scene=s);factor=-1.4/v[0].z;xs=[q.x for q in v];ys=[q.y for q in v]
  nx=max(.18,min(.82,n.x));ny=max(.20,min(.83,n.y+.06))
  trip_popup.location=DUO.matrix_world@Vector(((min(xs)+(max(xs)-min(xs))*nx)*factor,(min(ys)+(max(ys)-min(ys))*ny)*factor,-1.4))
  bpy.context.view_layer.update()
if a.build_only:
 set_frame(1)
 print('SCENE BUILD COMPLETE (no render)',flush=True)
 sys.exit(0)
os.makedirs(a.output_dir,exist_ok=True)
if a.check:
 assert s.frame_end==964 and s.render.fps==24
 for name in ('neutral','happy_open','smug','angry','shock_o','scared','sad_tired','eyes_closed','talk_open','laugh'):assert Path('assets/faces/'+name+'.png').is_file()
 for f,cam,label in cuts:
  stopf=next((x[0]-1 for x in cuts if x[0]>f),s.frame_end);test=(f+stopf)//2;set_frame(test)
  for ob in building_obstacles:
   # Check toward the visual target, not against the heavy imported meshes.
   target=cam.matrix_world@Vector((0,0,-1.6))
   assert not _camera_segment_hits_box(cam.matrix_world.translation,target,ob),('blocked lens',label,ob.name)
  for ob in popups:
   if not ob.hide_render:
    for pt in ob.bound_box:
     n=world_to_camera_view(s,cam,ob.matrix_world@Vector(pt));assert .02<=n.x<=.98 and .05<=n.y<=.95,('popup outside safe area',label,ob.name,tuple(n))
  print('CHECK',label,'frame',test,'camera',cam.name,flush=True)
 # One Blender process, tiny Cycles diagnostics when xvfb/workbench unavailable.
 os.makedirs(a.inspect_dir,exist_ok=True);s.render.resolution_x=180;s.render.resolution_y=320;s.cycles.samples=6;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
 for i,(f,cam,label) in enumerate(cuts):
  if a.quick_check and label not in ('hop','trip','escape'):continue
  stopf=cuts[i+1][0]-1 if i+1<len(cuts) else s.frame_end;set_frame((f+stopf)//2);s.render.filepath=os.path.join(a.inspect_dir,'cut_%02d_%s.png'%(i,label));bpy.ops.render.render(write_still=True)
 if a.quick_check:
  print('QUICK VISUAL CHECK COMPLETE',flush=True);sys.exit(0)
 # Overhead bird's-eye diagnostics.
 top=camera('INSPECT overhead',(0,0,33),(0,0,0),20);set_frame(frame('right behind me'));s.camera=top;mark=next(m for m in s.timeline_markers if m.frame==frame('right behind me'));saved=mark.camera;mark.camera=top;s.render.resolution_x=512;s.render.resolution_y=512;s.render.filepath=os.path.join(a.inspect_dir,'top_down.png');bpy.ops.render.render(write_still=True);mark.camera=saved
 print('SANITY AND DIAGNOSTIC SNAPSHOTS COMPLETE',flush=True);sys.exit(0)
# First frame from each of the ten user-described beats for preview.
preview=[frame('If you look down'),F(5.3),hop,F(11.0),frame('A giant dark shadow stretched across the dirt'),F(19.1),frame('The whole street screamed'),F(21.4),frame('Instead I stopped dead'),F(28.8),freeze,F(33.2),copyf,F(37.3),run,F(39.0)]
if a.mode=='preview':
 for i,f in enumerate(preview):
  if i%20!=a.chunk-1:continue
  set_frame(f);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),'shot_%02d.png'%i);bpy.ops.render.render(write_still=True)
 Path(a.output_dir,'demo_chunk_%02d.txt'%a.chunk).write_text('ok')
else:raise SystemExit('Full render is blocked until explicit approval')
