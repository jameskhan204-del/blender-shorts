"""The 99-Lock Door.  Run Blender -- preview OR -- full start end.
Built from an empty scene. Frames evaluate deterministically for matrix rendering.
"""
import bpy,math,json,os,sys,time
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parent;C=json.loads((R/'story_config.json').read_text());A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['preview'];mode=A[0] if A else 'preview'
if mode not in ('preview','full'):raise SystemExit('Expected preview or full')
start=int(A[1]) if len(A)>1 else 1;end=int(A[2]) if len(A)>2 else 1121
if not 1<=start<=end<=1121:raise SystemExit('Invalid frame range')
OUT=Path(os.environ.get('RENDER_OUTPUT',R/'build'));OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=6;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.use_adaptive_sampling=True;s.cycles.max_bounces=1;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=0
s.render.use_persistent_data=True;s.render.resolution_x=480;s.render.resolution_y=854;s.render.resolution_percentage=int(os.environ.get('RENDER_SCALE','100'));s.render.fps=24;s.frame_start=1;s.frame_end=1121;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';s.view_settings.exposure=.05
s.world=bpy.data.worlds.new('Hall sky');s.world.use_nodes=True;BG=s.world.node_tree.nodes['Background'];BG.inputs['Strength'].default_value=.55

def rgb(v):
 a=[int(v[i:i+2],16)/255 for i in (1,3,5)];return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in a)
def material(n,c,metal=0,rough=.42,emit=0):
 m=bpy.data.materials.new(n);m.diffuse_color=(*rgb(c),1);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 if emit:p.inputs['Emission Color'].default_value=m.diffuse_color;p.inputs['Emission Strength'].default_value=emit
 return m
def empty(n,loc=(0,0,0),parent=None):
 o=bpy.data.objects.new(n,None);s.collection.objects.link(o);o.parent=parent;o.location=loc;return o
def box(n,loc,dim,mat,parent=None,bevel=.025):
 bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.name=n;o.parent=parent;o.location=loc;o.scale=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
 if bevel:m=o.modifiers.new('Edge bevel','BEVEL');m.width=bevel;m.segments=2;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def cyl(n,loc,r,d,mat,parent=None,bevel=0):
 bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=d);o=bpy.context.object;o.name=n;o.parent=parent;o.location=loc;o.data.materials.append(mat)
 if bevel:m=o.modifiers.new('Rounded rim','BEVEL');m.width=bevel;m.segments=4;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def ball(n,loc,dim,mat,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8);o=bpy.context.object;o.name=n;o.parent=parent;o.location=loc;o.scale=dim;o.data.materials.append(mat)
 for p in o.data.polygons:p.use_smooth=True
 return o
def line(n,a,b,r,mat,parent=None):
 a,b=Vector(a),Vector(b);o=cyl(n,(a+b)/2,r,(b-a).length,mat,parent);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def text(n,body,loc,size,mat,parent=None):
 d=bpy.data.curves.new(n,'FONT');d.body=body;d.align_x='CENTER';d.size=size;d.extrude=.008;d.bevel_depth=.002;o=bpy.data.objects.new(n,d);s.collection.objects.link(o);o.parent=parent;o.location=loc;d.materials.append(mat);return o
wall=material('Vanilla plaster','#E8DACA');white=material('Warm white','#F8F7EF');wood=material('Oak wood','#A86E42');darkwood=material('Walnut','#654133');rug=material('Runner rug','#D2664F');navy=material('Dark sky','#10204E',emit=.1)
blue=material('Hero hoodie','#278DD0');ivory=material('Twin ivory jacket','#F6E7CC');black=material('Ink','#141414');iron=material('Iron locks','#515D6C',metal=.6);gold=material('Metallic gold','#E9B52D',metal=.6);cyan=material('Cyan shield','#22E4FF',emit=1.2);yellow=material('Gold glow','#FFE600',emit=1.1);skin=material('Warm skin','#D89771');hair=material('Dark hair','#30241F');blond=material('Golden hair','#E4BC61');mothermat=material('Mother teal','#257D84');dadmat=material('Father burgundy','#963B4B');thiefmat=material('Thief charcoal','#26303E');tongue=material('Tongue','#E86A6A');red=material('Open mouth','#5A1010')
# A true deep hallway runs from y=-6 to y=+6; front is open for cameras.
box('12m wooden floor',(0,0,-.13),(6,12,.26),wood)
for i in range(13):box('Floor seam',(0,-5.5+i*.9,.005),(6,.015,.008),darkwood,bevel=0)
box('Long red runner',(0,-.2,.025),(1.25,9,.035),rug)
for x in (-.53,.53):box('Rug gold trim',(x,-.2,.047),(.035,8.7,.008),gold,bevel=0)
# Left wall with two side bedroom doors attached.
box('Left hallway wall',(-3.1,0,2.3),(.2,12,4.6),wall)
box('End wall',(0,6.0,2.3),(6,.2,4.6),wall)
for x in (-2.95,2.95):box('Baseboard',(x,0,.2),(.10,12,.24),white)
# Right wall is genuinely cut around a large openable window: no wall mesh in aperture.
box('Right front wall',(3.1,-4.2,2.3),(.2,3.6,4.6),wall);box('Right rear wall',(3.1,3.3,2.3),(.2,5.4,4.6),wall)
box('Right under window',(3.1,-.9,.55),(.2,3.0,1.1),wall);box('Right above window',(3.1,-.9,3.85),(.2,3.0,1.5),wall)
# Night beyond actual opening; thin glass panes are rotated open at the break-in.
box('Night sky beyond window',(8.0,-.9,2.3),(.08,9,6),navy)
for i in range(18):
 y=-2.2+((i*47)%260)/100;z=1.25+((i*37)%200)/100;ball('Star',(7.92,y,z),(.02,.025,.025),yellow)
for y in (-2.4,.6):box('Window side',(2.98,y,2.2),(.12,.12,2.3),white)
for z in (1.1,3.3):box('Window sill',(2.98,-.9,z),(.14,3.12,.12),white)
# Daylight pane retracts on the night break-in, leaving the opening unobstructed.
glass=material('Window soft glass','#8DD6EC',rough=.1);glass.node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value=.85;pane=empty('Opening window',(3.00,-2.37,1.15));box('Window sash',(0,1.5,1.05),(.06,2.9,2.08),glass,pane,.01)
# Paired doors on left wall, opening into the hallway; neither has permanent signage.
def door(name,y,mat):
 root=empty(name,(-2.95,y,0));root.rotation_euler[2]=math.pi/2
 box(name+' frame',(0,.01,1.6),(2.4,.18,3.2),gold if name=='Twin' else darkwood,root)
 d=empty(name+' hinged door',(-1.05,-.12,0),root);box(name+' panel',(1.05,0,1.6),(2.1,.18,3.05),mat,d)
 for z in (.7,1.5,2.3):box(name+' raised panel',(1.05,-.11,z),(1.65,.03,.08),gold if name=='Twin' else darkwood,d,.01)
 ball(name+' knob',(1.8,-.17,1.35),(.07,.05,.07),gold,d)
 return root,d
heroroot,herodoor=door('Hero oak door',1.7,wood);twinroot,twindoor=door('Twin white door',-2.0,white)
for i in range(99):
 x=.16+(i%11)*.18;z=.32+(i//11)*.30
 box('Padlock %02d'%i,(x,-.17,z),(.11,.055,.13),iron,herodoor,.012)
for i in range(4):line('Crossed iron chain',(.05,-.22,.54+i*.62),(2.05,-.22,.72+i*.62),.028,iron,herodoor)
# Framed art on far wall; nothing labelled as permanent title placards.
for x in (-1.7,1.6):
 box('Picture frame',(x,5.87,2.5),(1.25,.09,1.05),darkwood)
 box('Picture canvas',(x,5.8,2.5),(1.05,.02,.85),white,bevel=.01)
 box('Picture print',(x,5.77,2.5),(.65,.02,.45),mothermat,bevel=.01)
# Actor arms and head have independent local pivots. Faces are flush decals.
def actor(name,pos,shirt,hairmat,role):
 root=empty(name,pos);torso=box(name+' torso',(0,0,1.49),(1,.5,1),shirt,root)
 head=empty(name+' head',(0,0,2.40),root);cyl(name+' head cylinder',(0,0,0),.42,.82,skin,head,.14)
 for x in (-.43,.43):ball(name+' ear',(x,0,0),(.07,.07,.1),skin,head)
 for x,y,z in [(-.28,0,.38),(-.13,-.12,.44),(.1,-.11,.46),(.29,0,.4),(-.16,.15,.43),(.12,.15,.45)]:
  o=ball(name+' hair clump',(x,y,z),(.19,.16,.2),hairmat,head);o.rotation_euler[1]=x*.8
 for x in (-.14,.14):box(name+' dark eye',(x,-.405,.08),(.05,.01,.12),black,head,.02)
 mouth=box(name+' mouth',(0,-.425,-.15),(.22,.01,.035),black,head,.008)
 arms={};legs={}
 for side,sign in [('L',-1),('R',1)]:
  a=empty(name+' shoulder '+side,(sign*.74,0,1.96),root);box(name+' sleeve',(0,0,-.43),(.48,.48,.86),shirt,a);box(name+' skin hand',(0,0,-.95),(.4,.42,.18),skin,a);arms[side]=a
  l=empty(name+' hip '+side,(sign*.24,0,1),root);box(name+' leg',(0,0,-.50),(.48,.48,1),thiefmat if role=='thief' else darkwood,l);legs[side]=l
 if role=='hero':
  box('Hero hoodie pocket',(0,-.268,1.25),(.55,.025,.22),blue,root)
  for x in (-.14,.14):box('Raised hoodie drawstring',(x,-.275,1.75),(.035,.035,.3),white,root,.006)
 if role=='twin':
  for x in (-.30,.30):box('Gold lapel',(x,-.265,1.62),(.045,.03,.5),gold,root,.008)
  box('Twin golden tie',(0,-.27,1.54),(.1,.03,.4),gold,root,.01)
 if role=='thief':box('Black face mask',(0,-.44,-.13),(.68,.045,.20),thiefmat,head,.025)
 return {'root':root,'head':head,'arms':arms,'legs':legs,'mouth':mouth,'role':role,'home':Vector(pos)}
hero=actor('Hero',(-1.45,1.1,0),blue,hair,'hero');twin=actor('Twin',(.45,-1.0,0),ivory,blond,'twin');mother=actor('Mother',(.75,3.4,0),mothermat,hair,'parent');father=actor('Father',(1.9,3.4,0),dadmat,hair,'parent');thief=actor('Thief',(1.7,-1.5,0),thiefmat,hair,'thief');actors=[hero,twin,mother,father,thief]
# Floating callouts carry their own dark backing, appear only during specified 1.2s interval.
callouts=[]
for i,(body,when,col) in enumerate([('99 LOCKS!',13,yellow),('DANGER!',25,cyan),('KICK!',31,yellow),('SHATTER!',35,cyan),('CRASH!',38,yellow)]):
 g=empty('Callout '+body);back=box('Callout dark backing',(0,0,0),(2.9,.09,.55),black,g,.05);ob=text('Action lettering',body,(0,-.06,-.15),.36,col,g);ob.rotation_euler=(math.pi/2,0,0);callouts.append((g,when))
shields=[]
for i in range(24):
 o=box('Shield fragment %d'%i,(0,0,0),(.22,.05,.29),cyan if i%2 else yellow,bevel=.04);shields.append(o)
# Warm broad light becomes blue moonlight at 24.0s.
def light(n,pos,power,col,size,target):
 bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.name=n;o.data.energy=power;o.data.color=col;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
key=light('Soft house lights',(0,-4,5),500,(1,.84,.68),5,(0,0,1.4));moon=light('Window moonlight',(4,-1,4),120,(.36,.58,1),3,(0,0,1.5))
bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='Diagonal narrative camera';cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=36;s.camera=cam;target=empty('Camera target');con=cam.constraints.new('TRACK_TO');con.target=target;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
def smooth(a,b,t):return max(0,min(1,(t-a)/(b-a)))
def yaw_to(p,q):
 v=Vector(q)-Vector(p);return math.atan2(v.x,-v.y)
def render_visibility(ob,show):
 for c in ob.children:
  if c.type in {'MESH','FONT','CURVE'}:c.hide_render=not show
  render_visibility(c,show)
def animate(f):
 t=(f-1)/24;s.frame_set(f);night=t>=24;s.view_settings.exposure=-.25 if night else .05;BG.inputs['Color'].default_value=(*rgb('#687DB6' if night else '#F7E7CE'),1);BG.inputs['Strength'].default_value=.20 if night else .55;key.data.energy=200 if night else 500;key.data.color=(.55,.68,1) if night else (1,.84,.68);moon.data.energy=300 if night else 120
 for a in actors:
  a['root'].location=a['home'].copy();a['root'].rotation_euler=(0,0,0);a['head'].rotation_euler=(0,0,0);a['mouth'].scale=(1,1,1)
  for b in list(a['arms'].values())+list(a['legs'].values()):b.rotation_euler=(0,0,0)
  render_visibility(a['root'],a is not thief or 24<=t<39.2)
 if t<24:
  hero_target=twin['root'].location if t<12 else Vector((-2.95,1.7,1.5));twin_target=hero['root'].location
 else:
  hero_target=thief['root'].location if t>=31 else Vector((-2.95,1.7,1.5));twin_target=thief['root'].location
 hero['root'].rotation_euler[2]=yaw_to(hero['root'].location,hero_target);twin['root'].rotation_euler[2]=yaw_to(twin['root'].location,twin_target)
 mother['root'].rotation_euler[2]=yaw_to(mother['root'].location,hero['root'].location);father['root'].rotation_euler[2]=yaw_to(father['root'].location,hero['root'].location)
 thief['root'].rotation_euler[2]=yaw_to(thief['root'].location,twin['root'].location)
 for a in actors:
  a['head'].rotation_euler[2]=.08*math.sin(t*1.4+(actors.index(a)*.6))
 if 24<=t<35:thief['arms']['L'].rotation_euler[0]=.85;twin['mouth'].scale.z=3
 if 30.7<=t<32.4:hero['legs']['R'].rotation_euler[0]=-1.2*math.sin(math.pi*smooth(30.7,32.4,t))
 if t>=39.5:
  q=smooth(39.5,40.2,t);twin['root'].location.z=-.45*q;twin['legs']['L'].rotation_euler[0]=q;twin['legs']['R'].rotation_euler[0]=q;twin['mouth'].scale.z=3
 if t>=36:
  q=smooth(36,38.4,t);thief['root'].location=Vector((1.55+3.6*q,-.9,1.85*q));thief['root'].rotation_euler[1]=math.pi/2*q
 # Genuine opening through wall: pane hidden for break-in, out-of-aperture glass and wall do not intersect the flight path.
 render_visibility(pane,t<35);herodoor.rotation_euler[2]=-1.15*smooth(31,32.2,t);pane.rotation_euler[2]=0
 for ob in herodoor.children:
  if ob.name.startswith(('Padlock','Crossed iron chain')):ob.hide_render=t>=35
 for i,o in enumerate(shields):
  q=smooth(35,37.7,t);ang=math.tau*i/24;o.hide_render=not(35<=t<38.8);o.location=(-2.0+4.5*q+.7*math.cos(ang),1.7-2.4*q,1.7+.7*math.sin(ang));o.rotation_euler[1]=ang
 # Camera positions always diagonal to the hallway axis, cut every 1.5s.
 beat=int(t/1.5)
 if t<12:poses=[((1.2,-11.8,4.0),(-.2,.6,1.75)),((-1.4,-11.5,3.1),(-.2,.7,1.7))]
 elif t<24:poses=[((1.1,-11.4,3.4),(-.7,1.2,1.8)),((-.7,-11.0,4.2),(-.6,1.4,1.8))]
 elif t<31:poses=[((-1.4,-10.8,3.8),(.4,-.4,1.8)),((1.3,-11.0,3.0),(.3,-.3,1.8))]
 elif t<39:poses=[((-1.8,-10.5,4.1),(.45,-.4,1.9)),((-1.0,-10.8,3.0),(.5,-.5,1.9))]
 else:poses=[((1.1,-11.5,3.5),(-.3,.3,1.6)),((-1.0,-11.1,3.0),(-.2,.4,1.6))]
 pos,aim=poses[beat%2];cam.location=Vector(pos)+Vector((.08*math.sin(t*.5),.07*math.cos(t*.4),0));target.location=aim;cam.data.lens=35
 for g,when in callouts:
  active=when<=t<when+1.2;render_visibility(g,active);g.location=Vector(aim)+Vector((0,0,2.8));g.rotation_euler[2]=math.atan2(cam.location.x-g.location.x,-(cam.location.y-g.location.y))
 bpy.context.view_layer.update()

frames=C['preview_frames'] if mode=='preview' else range(start,end+1)
if mode=='full':(OUT/'animation').mkdir(exist_ok=True)
durations=[];began=time.monotonic()
for count,fr in enumerate(frames,1):
 then=time.monotonic();animate(fr);s.render.filepath=str(OUT/(f'shot_{fr:04d}.png' if mode=='preview' else f'animation/frame_{fr:04d}.png'))
 print(f'RENDER_START frame={fr}',flush=True);bpy.ops.render.render(write_still=True);durations.append(time.monotonic()-then);mean=sum(durations)/len(durations)
 progress={'mode':mode,'completed_frames':count,'total_frames':len(frames),'timeline_frame':fr,'mean_frame_seconds':round(mean,3),'estimated_serial_render_seconds':round(mean*1121),'estimated_four_worker_render_seconds':round(mean*281),'elapsed_seconds':round(time.monotonic()-began,2)}
 (OUT/'progress.json').write_text(json.dumps(progress,indent=2));print(f'Frame {fr}/1121 chunk {count}/{len(frames)} mean {mean:.2f}s',flush=True)
(OUT/'timing.json').write_text(json.dumps(progress,indent=2));print('RENDER_COMPLETE',mode,flush=True)
