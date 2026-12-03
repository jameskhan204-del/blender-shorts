"""Sunnybrook Fear Zone — one continuous daylight town, CPU preview/full.
All timing derives from sunny_timing.json and the separately saved Whisper words.
"""
import bpy, bmesh, math, random, os, sys, json, argparse
from mathutils import Vector
sys.path.insert(0,os.getcwd())
from anim_engine import (build_r6_character, assert_no_character_overlap, material,
                         empty, key, aim_character_at, apply_auto_blink,
                         apply_lip_sync, set_expression, anim_talk_gestures)
P=argparse.ArgumentParser();P.add_argument('--mode',choices=['preview','full'],default='preview');P.add_argument('--chunk',type=int,choices=range(1,21));P.add_argument('--output-dir',default='build');args=P.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
T=json.load(open('sunny_timing.json'));FPS=24;END=T['frame_end'];random.seed(24)
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=END;s.render.fps=FPS;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if args.mode=='preview' else 100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=3 if args.mode=='preview' else 4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.08 if args.mode=='preview' else .05;s.cycles.max_bounces=2;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_input_passes='RGB_ALBEDO';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
world=bpy.data.worlds.new('Sunnybrook sky-blue daylight');s.world=world;world.use_nodes=True;n=world.node_tree.nodes;l=world.node_tree.links;bg=n.get('Background');bg.inputs['Strength'].default_value=.7;coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');r=n.new('ShaderNodeValToRGB');l.new(coord.outputs['Normal'],sep.inputs[0]);l.new(sep.outputs['Z'],r.inputs[0]);l.new(r.outputs[0],bg.inputs['Color']);r.color_ramp.elements[0].color=(.20,.54,.94,1);r.color_ramp.elements[1].color=(.56,.78,1,1)
def mat(name,rgb,rough=.55,metal=0,emission=0):
 m=material(name,(*rgb,1));p=m.node_tree.nodes['Principled BSDF'];p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if emission:p.inputs['Emission Color'].default_value=(*rgb,1);p.inputs['Emission Strength'].default_value=emission
 return m
white=mat('porcelain white',(.95,.97,1));ink=mat('ink dark',(.015,.023,.038));wood=mat('warm orange wood',(.49,.22,.06));gold=mat('gleaming gold',(1,.66,.03),.2,.65);grass=mat('bright grass',(.16,.68,.07));leaf=mat('tree green',(.07,.48,.035));pave=mat('gray cobbles',(.53,.58,.59));mortar=mat('light paving grout',(.69,.71,.69));blueglass=mat('reflective cyan glass',(.08,.58,.85),.18,.4);pink=mat('glossy hot pink',(1,.035,.36),.13);orange=mat('orange beak',(1,.29,.005));glow=mat('squeak luminous yellow',(1,.75,.03),emission=2);red=mat('ticket red',(.95,.025,.025));purple=mat('spider glossy purple',(.23,.025,.46),.1);teal=mat('armored teal',(.015,.52,.49),.28,.3);wheel=mat('tire',(.012,.018,.023));rainbow=[mat('bubble '+str(i),c,.12,.15) for i,c in enumerate([(.96,.25,.8),(.08,.85,1),(.94,.8,.15),(.43,.28,1)])]
def box(name,loc,dim,m,bev=.03,parent=None):
 mesh=bpy.data.meshes.new(name+' mesh');bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
 for v in bm.verts:v.co.x*=dim[0];v.co.y*=dim[1];v.co.z*=dim[2]
 if bev:bmesh.ops.bevel(bm,geom=list(bm.edges),offset=min(bev,min(dim)*.22),segments=1,affect='EDGES',clamp_overlap=True)
 bm.to_mesh(mesh);bm.free();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;mesh.materials.append(m);return o
def sph(name,loc,scale,m,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8);o=bpy.context.object;o.name=name;o.parent=parent;o.location=loc;o.scale=scale;o.data.materials.append(m);return o
def cyl(name,loc,radius,depth,m,parent=None,rot=(0,0,0)):
 bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=radius,depth=depth);o=bpy.context.object;o.name=name;o.parent=parent;o.location=loc;o.rotation_euler=rot;o.data.materials.append(m);return o
def beam(name,a,b,width,m,parent=None):
 a,b=Vector(a),Vector(b);o=box(name,(a+b)/2,(width,width,(a-b).length),m,.01,parent);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def text(name,txt,loc,size,m,parent=None,rot=(math.pi/2,0,0)):
 c=bpy.data.curves.new(name,'FONT');c.body=txt;c.align_x='CENTER';c.align_y='CENTER';c.size=size;c.extrude=.008;o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;o.rotation_euler=rot;c.materials.append(m);return o
def parent(name,loc=(0,0,0)):return empty(name,loc=loc)
def snap(o,frame,scale0,scale1,loc0=None,loc1=None):
 key(o,frame,scale=scale0,loc=loc0);key(o,frame+8,scale=scale1,loc=loc1,easing='BACK')
# Large seamless grass beneath the 60 x 60 m square.
box('Sunlit terrain',(0,0,-.35),(200,200,.6),grass,0);box('Sunnybrook Town Square 60m x 60m',(0,0,-.08),(60,60,.16),mortar,0)
# Patterned stone blocks are repeated flat geometry, not stripes.
for y in range(-17,18,2):
 for x in range(-17,18,2):box('cobblestone',(x+(.5 if y%4 else 0),y,.01),(1.88,1.88,.045),pave,.04)
for side in (-1,1):
 box('sidewalk',(side*21,0,.07),(4,44,.14),white);box('sidewalk',(0,side*21,.07),(44,4,.14),white)
# Colorful building facades, roof prisms and genuinely inset window panels.
colors=[(.91,.86,.68),(.92,.35,.30),(1,.76,.12),(.16,.48,.87),(.47,.78,.64),(.95,.53,.13)]
labels=['GOLD BANK','BAKERY','TOOL SHOP','SHERIFF HQ','CANDY','TOY STORE']
for i,(x,y,ang) in enumerate([(-14,24,0),(-4,24,0),(6,24,0),(16,24,0),(-24,2,-math.pi/2),(24,0,math.pi/2)]):
 g=parent(labels[i]+' building',(x,y,0));g.rotation_euler.z=ang;fac=mat(labels[i]+' facade',colors[i]);awning=mat(labels[i]+' awning',[(.18,.4,.68),(.9,.03,.04),(1,.65,.03),(.03,.18,.65),(.95,.4,.6),(.15,.65,.25)][i]);box('multi story '+labels[i],(0,0,3.8),(8,5,7.6),fac,parent=g)
 # Two roof halves create a pitched silhouette.
 for sign in (-1,1):
  roof=box('pitched roof',(0,sign*1.35,8.18),(8.6,3.25,.24),awning,parent=g);roof.rotation_euler.x=sign*.45
 box('front door',(0,-2.57,1.35),(1.5,.15,2.7),wood,parent=g);box('door inner panel',(0,-2.67,1.4),(1.05,.07,2.25),blueglass,parent=g)
 for z in (2.0,5.1):
  for xw in (-2.8,2.8):
   box('window recess',(xw,-2.53,z),(1.35,.15,1.7),ink,parent=g);box('cyan reflective inset glass',(xw,-2.63,z),(1.1,.05,1.45),blueglass,parent=g)
   for dx in (-.65,.65):box('deep white jamb',(xw+dx,-2.68,z),(.12,.18,1.8),white,parent=g)
   for dz in (-.83,.83):box('window sill',(xw,-2.68,z+dz),(1.4,.18,.12),white,parent=g)
   box('window mullion',(xw,-2.72,z),(.055,.07,1.45),white,parent=g)
 box('awning',(0,-2.98,3.35),(7.7,.95,.22),awning,parent=g);box('crisp sign board',(0,-2.67,6.76),(7.25,.16,.74),white,parent=g);text('shop label '+labels[i],labels[i],(0,-2.78,6.76),.53,ink,g)
 if i==0:
  for xx in (-3.5,-1.2,1.2,3.5):cyl('bank white column',(xx,-3.05,2),.16,3.6,white,g)
  box('bank gold door trim',(0,-2.77,2.82),(1.9,.13,.16),gold,parent=g)
  for k in range(3):box('bank stair',(0,-3.0-k*.32,.12-k*.03),(3.4,1+k*.65,.18),white,parent=g)
# Framing landscape and clouds surround every camera direction.
for i in range(16):
 a=2*math.pi*i/16;x,y=35*math.cos(a),35*math.sin(a);sph('rounded grassy hill',(x,y,-.5),(9,9,3.2),grass)
 if i%2==0:
  cyl('tree trunk',(x*.78,y*.78,1.65),.30,3.3,wood);sph('round tree canopy',(x*.78,y*.78,4.0),(1.8,1.6,1.8),leaf)
 for j in range(3):sph('chunky white 3D cloud',(x+j*1.15,y,15+1.2*(i%3)),(1.6,1.0,.75),white)
for x,y in [(-17,-12),(17,-12),(-17,12),(17,12)]:
 cyl('lamp post',(x,y,2.0),.09,4,ink);sph('lamp globe',(x,y,4.1),(.3,.3,.34),white)
 box('park bench seat',(x+2,y,.65),(1.8,.55,.12),wood);box('park bench back',(x+2,y+.24,1.05),(1.8,.12,.8),wood)
 for xx in (-.7,.7):box('bench leg',(x+2+xx,y,.34),(.12,.35,.68),wood)
for i in range(-9,10):
 for side in (-1,1):box('wooden fence post',(i*3,side*28,1),(.18,.18,2),wood)
for side in (-1,1):
 for z in (.5,1.5):box('wooden fence rail',(0,side*28,z),(56,.14,.14),wood)
# Grand arch at south entrance.
for x in (-5,5):box('arch timber post',(x,-17,3.25),(.5,.5,6.5),wood)
box('SUNNYBROOK overhead sign',(0,-17,6.05),(10.5,.5,1.8),wood);text('arch title','SUNNYBROOK',(0,-17.29,6.35),.92,white);text('arch subtitle','FEAR ZONE',(0,-17.29,5.65),.61,gold)
# Rule board stands beside story action.
for x in (10.7,14.3):box('rule board post',(x,-3,1.5),(.25,.25,3),wood)
box('wooden RULE BOARD',(12.5,-3,2.65),(4.7,.30,2.1),wood);box('paper on board',(12.5,-3.18,2.65),(4.25,.08,1.7),white)
text('rule board header','RULE BOARD',(12.5,-3.25,3.12),.40,red);text('rule one','RULE 1: DON\'T LOOK!',(12.5,-3.25,2.45),.34,ink)
# Warm sun plus wide soft blue-sky fill.
bpy.ops.object.light_add(type='SUN',location=(0,0,20));sun=bpy.context.object;sun.rotation_euler=(.45,-.5,-.4);sun.data.energy=4.5;sun.data.color=(1,.91,.76);sun.data.angle=.09
bpy.ops.object.light_add(type='AREA',location=(0,-10,15));fill=bpy.context.object;fill.data.energy=1300;fill.data.color=(.58,.78,1);fill.data.shape='DISK';fill.data.size=18;fill.rotation_euler=(Vector((0,0,0))-fill.location).to_track_quat('-Z','Y').to_euler()
# Distinct R6 characters and costume details, positions separated by >1.35m.
cast_specs=[('HERO_RIG',(-3,-7,0),(.78,.015,.035,1),(.08,.12,.25,1)),('SHERIFF_RIG',(0,0,0),(.64,.42,.19,1),(.17,.11,.055,1)),('MAYOR_RIG',(3,0,0),(.27,.04,.56,1),(.08,.04,.13,1)),('KID_1',(-8,4,0),(.02,.65,.75,1),(.18,.2,.34,1)),('KID_2',(8,4,0),(1,.32,.05,1),(.1,.22,.5,1)),('TOWN_1',(-8,-3,0),(.88,.13,.43,1),(.18,.22,.43,1)),('TOWN_2',(-11,-4,0),(.2,.65,.15,1),(.25,.15,.12,1)),('TOWN_3',(6,-5,0),(.06,.54,.85,1),(.12,.16,.22,1)),('TOWN_4',(9,-7,0),(.78,.22,.66,1),(.2,.12,.3,1)),('TOWN_5',(-5,10,0),(.92,.62,.03,1),(.17,.2,.3,1)),('TOWN_6',(7,11,0),(.05,.65,.48,1),(.3,.18,.09,1))]
cast={}
for i,(name,pos,shirt,pants) in enumerate(cast_specs):
 c=build_r6_character(name,pos,torso_color=shirt,limb_color=pants,detail_color=(1,1,1,1) if name=='HERO_RIG' else (.8,.7,.4,1));c['root'].scale=(.647,.647,.647);cast[name]=c;apply_auto_blink(c,seed=i+5)
 for side in (-1,1):
  sph(name+' rosy cheek',(side*.26,-.386,.25),(.095,.018,.055),pink,c['head'])
  for f in range(1,END,16):key(c['arm_L' if side<0 else 'arm_R'],f,rot=(.13*math.sin(f*.15+i),0,side*(.12+.22*math.sin(f*.2+i))),easing='EXPO')
hero=cast['HERO_RIG'];sheriff=cast['SHERIFF_RIG'];mayor=cast['MAYOR_RIG'];kid1=cast['KID_1'];kid2=cast['KID_2']
# Broad sheriff torso/arms and his layered costume.
sheriff['torso'].scale.x=1.35
for nm in ('arm_L','arm_R'):sheriff[nm].scale=(1.18,1.18,1)
for side in (-1,1):box('Sheriff tall boot',(side*.25,-.03,.20),(.5,.55,.38),wood,parent=sheriff['bounce'])
box('sheriff badge',(-.27,-.295,.19),(.18,.06,.19),gold,parent=sheriff['torso'])
cyl('wide cowboy brim',(0,0,.75),.67,.09,wood,sheriff['head']);cyl('cowboy hat crown',(0,0,.94),.36,.42,wood,sheriff['head'])
box('Sheriff moustache',(0,-.406,.20),(.40,.08,.07),ink,parent=sheriff['head']);shades=parent('tiltable sunglasses');shades.parent=sheriff['head'];shades.location=(0,-.414,.42)
for side in (-1,1):box('dark sunglass lens',(side*.18,0,0),(.3,.04,.14),ink,parent=shades)
cyl('Mayor black top hat brim',(0,0,.75),.52,.10,ink,mayor['head']);cyl('Mayor top hat crown',(0,0,1.0),.32,.5,ink,mayor['head'])
box('Mayor moustache',(0,-.409,.20),(.42,.07,.075),ink,parent=mayor['head'])
for z in (-.26,0,.25):sph('Mayor gold button',(.04,-.29,z),(.05,.035,.05),gold,mayor['torso'])
sash=box('Mayor red diagonal sash',(0,-.30,.05),(.20,.06,1.12),red,parent=mayor['torso']);sash.rotation_euler.y=-.55
text('Mayor sash letters','MAYOR',(0,-.34,.06),.11,white,mayor['torso'])
blind=parent('white knotted heist blindfold');blind.parent=mayor['head'];blind.location=(0,-.41,.43);box('white cloth blindfold',(0,0,0),(.73,.07,.20),white,parent=blind)
for dx in (-.45,.45):box('blindfold knotted tie',(dx,.1,0),(.26,.08,.08),white,parent=blind)
key(blind,1,scale=(.001,)*3);key(blind,round(32.1*24),scale=(.001,)*3);key(blind,round(32.15*24),scale=(1,)*3)
# Sturdy 3D hero hair peaks.
for x in (-.25,0,.25):
 spike=box('Hero spiky hair',(x,-.05,.83),(.18,.44,.3),ink,parent=hero['head']);spike.rotation_euler.y=x*.7
for c in (hero,sheriff,mayor,kid1,kid2):set_expression(c,1,'smug' if c is mayor else 'neutral')
apply_lip_sync(mayor,[T['dialogue_windows']['MAYOR_RIG']]);apply_lip_sync(hero,[T['dialogue_windows']['HERO_RIG']]);anim_talk_gestures(mayor,[T['dialogue_windows']['MAYOR_RIG']]);anim_talk_gestures(hero,[T['dialogue_windows']['HERO_RIG']])
key(shades,round(15.1*24),rot=(0,0,0));key(shades,round(15.1*24)+8,rot=(.25,0,0),easing='EXPO');key(shades,round(39.65*24),loc=(0,-.414,.42));key(shades,round(39.65*24)+6,loc=(0,-.7,.72),easing='BACK')
# Broccoli crowns and arcing leaves, at 3m / 6m sizes.
def broccoli(name,loc,size):
 g=parent(name,loc);box('broccoli stalk',(0,0,size*.24),(size*.22,size*.22,size*.48),grass,parent=g)
 for x,y,z,k in [(0,0,.68,.34),(-.22,0,.66,.24),(.22,0,.68,.25),(0,-.19,.67,.23),(0,.2,.7,.23),(0,0,.86,.22)]:sph('chunky broccoli floret',(x*size,y*size,z*size),(k*size,)*3,leaf,g)
 return g
broc=broccoli('3m BROCCOLI',(-9,7,0),3);bigbroc=broccoli('6m giant broccoli',(12,-6,0),6);snap(bigbroc,round(22.2*24),(.01,)*3,(1,)*3)
for i in range(12):
 a=i*math.tau/12;o=box('flying broccoli leaf',(12+math.cos(a)*2,-6+math.sin(a)*2,2+i*.12),(.18,.18,.18),leaf);snap(o,round(22.35*24),(.001,)*3,(1,)*3)
# Eight jointed legs, four eyes, then pop into a field of 48 bubbles.
spider=parent('cartoon spider',(8,7,.2));sph('glossy bulbous spider body',(0,0,.65),(.75,.72,.64),purple,spider)
for side in (-1,1):
 for j in range(4):
  a=(side*.5,(j-1.5)*.28,.75);b=(side*1.05,(j-1.5)*.45,1.05);c=(side*1.42,(j-1.5)*.5,.12);beam('spider upper bent leg',a,b,.12,purple,spider);beam('spider lower bent leg',b,c,.10,purple,spider)
for x in (-.38,-.13,.13,.38):sph('spider eye white',(x,-.65,.83),(.13,.09,.16),white,spider);sph('spider pupil',(x,-.735,.83),(.055,.035,.07),ink,spider)
key(spider,round(26.4*24),scale=(1,)*3);key(spider,round(26.4*24)+8,scale=(.001,)*3,easing='BACK')
for i in range(48):
 a=i*2.399;radius=.6+(i%6)*.33;obj=sph('iridescent pop bubble',(8+math.cos(a)*radius,7+math.sin(a)*radius,.6+(i%8)*.32),(.12,.12,.12),rainbow[i%4]);snap(obj,round(26.4*24),(.001,)*3,(1,)*3)
# Ducky silhouette (length oriented left/right); visible eyes and orange bill.
def duck(name,loc,diameter):
 g=parent(name,loc);q=diameter/2;sph('pink rubber duck body',(0,0,q*.7),(q,q*.70,q*.65),pink,g);sph('pink round duck head',(q*.45,0,q*1.32),(q*.42,)*3,pink,g);box('orange duck bill',(q*.86,0,q*1.28),(q*.40,q*.48,q*.17),orange,parent=g)
 for side in (-1,1):sph('duck eye',(q*.56,side*q*.36,q*1.43),(q*.10,q*.07,q*.10),white,g);sph('duck pupil',(q*.58,side*q*.42,q*1.43),(q*.045,)*3,ink,g)
 for z in (.95,1.13,1.3):sph('tail tuft',(-q*.75,0,q*z),(q*.18,)*3,pink,g)
 return g
tiny=duck('tiny 0.35m duck',(0,1,.03),.35);giant=duck('colossal 15m duck',(3,6,0),15);snap(giant,round(41.5*24),(.001,)*3,(1,)*3)
for i in range(3):
 bpy.ops.mesh.primitive_torus_add(major_segments=24,minor_segments=6,location=(.45,1.0,.3+i*.12),major_radius=.22+i*.10,minor_radius=.025);bpy.context.object.name='yellow SQUEAK ring';bpy.context.object.rotation_euler.x=math.pi/2;bpy.context.object.data.materials.append(glow)
text('SQUEAK lettering','SQUEAK!',(.7,.96,.85),.25,glow)
# Full-scale 7.5m armored truck + separate 0.35m pancake mesh.
truck=parent('GOLD TRUCK 7.5 x 2.5 x 2.8',(3,7,0));box('teal armored body',(0,0,1.45),(7.5,2.5,2.65),teal,parent=truck);box('gold stripe',(0,-1.27,1.32),(7.35,.08,.28),gold,parent=truck);box('windshield',(3.76,0,2.0),(.06,2.1,.9),blueglass,parent=truck);box('GOLD TRUCK name board',(0,-1.32,2.0),(4,.09,.55),white,parent=truck);text('GOLD TRUCK label','GOLD TRUCK',(0,-1.39,2),.40,ink,truck)
for xx in (-2.65,2.4):
 for yy in (-1.28,1.28):cyl('chunky truck wheel',(xx,yy,.55),.56,.35,wheel,truck,(math.pi/2,0,0));cyl('gold hubcap',(xx,yy*1.14,.55),.24,.37,gold,truck,(math.pi/2,0,0))
for yy in (-.85,.85):box('glowing headlights',(3.77,yy,.9),(.06,.38,.25),glow,parent=truck);door=box('open rear door',(-3.8,yy*1.45,1.35),(.12,1.1,2.5),teal,parent=truck);door.rotation_euler.z=yy*.7
for xx in (-3.4,-3.05,-2.7):
 for yy in (-.65,0,.65):box('stacked gold bar',(xx,yy,1.1),(.28,.48,.19),gold,parent=truck)
for i in range(6):sph('white truck exhaust',( -1.3-i*.45,7,.4+i*.18),(.25+i*.05,)*3,white)
key(truck,round(43*24),scale=(1,1,1));key(truck,round(43*24)+6,scale=(1,1,.01),easing='BACK')
pancake=box('0.35m crushed gold truck',(3,7,.175),(7.5,2.5,.35),teal);snap(pancake,round(43*24),(.001,)*3,(1,)*3)
for i in range(15):
 a=i*math.tau/15;obj=box('flying gold bar',(3+math.cos(a)*(2+i*.1),7+math.sin(a)*(2+i*.1),.8+(i%4)*.45),(.45,.25,.16),gold);snap(obj,round(43*24),(.001,)*3,(1,)*3)
for i in range(4):
 a=i*math.tau/4;obj=cyl('detached flying hubcap',(3+4*math.cos(a),7+4*math.sin(a),1.1),.33,.10,gold,rot=(math.pi/2,0,0));snap(obj,round(43*24),(.001,)*3,(1,)*3);key(obj,round(43*24)+8,rot=(math.pi/2,math.pi*2,0),easing='EXPO')
# Fine ticket and piles of coins.
box('red 500 COINS ticket',(1.8,-1.1,.9),(1.55,.08,1.05),red);text('500 COINS','500 COINS',(1.8,-1.15,.9),.25,white)
for i in range(14):cyl('shiny spilled coin',(1.5+(i%5)*.23,-1.7+(i//5)*.21,.08+i*.005),.12,.035,gold)
for i in range(12):
 a=i*math.tau/12;sph('white poof or impact dust',(3+math.cos(a)*4,7+math.sin(a)*4,.28),(.55,.42,.35),white)
# Fast discrete acting: target travel and throw use 6–10-frame ease-outs.
key(kid1['root'],110,loc=(-8,4,0));key(kid1['root'],118,loc=(-6,4,0),easing='EXPO')
key(mayor['root'],round(32*24),loc=(3,0,0));key(mayor['root'],round(32*24)+8,loc=(3,4,0),easing='EXPO')
key(hero['arm_R'],round(35.4*24),rot=(0,0,0));key(hero['arm_R'],round(35.4*24)+8,rot=(-1.3,0,-.2),easing='BACK')
key(tiny,round(35.5*24),loc=(0,1,.03));key(tiny,round(35.5*24)+8,loc=(6.5,7,2.45),easing='EXPO')
# A small ghostly fear silhouette rises behind Sheriff before the duck arrives.
ghostmat=mat('ghostly blue monster',(.49,.75,.95),.25);ghostmat.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.20;ghostmat.surface_render_method='DITHERED'
ghost=parent('faint monster silhouette',(0,2.7,0));sph('monster head',(0,0,3),(.8,.5,.8),ghostmat,ghost);box('monster body',(0,0,1.6),(1.5,.7,2.3),ghostmat,parent=ghost)
key(ghost,round(7.25*24),scale=(.001,)*3);key(ghost,round(7.25*24)+8,scale=(1,)*3,easing='BACK');key(ghost,round(10.0*24),scale=(1,)*3);key(ghost,round(10.0*24)+8,scale=(.001,)*3,easing='EXPO')
for i in range(7):sph('white POOF cloud',(-8+(i%3)*.25,-1+(i//3)*.2,1.1+i*.11),(.35,.28,.3),white)
# At every evaluated frame enforce nonpenetration on evaluated leg mesh bounds.
def prepare(f):
 s.frame_set(f);bpy.context.view_layer.update()
 # Faces follow the visible action/camera; the sheriff adds a fast whip turn.
 for c in cast.values():aim_character_at(c,s.camera.location)
 if round(39.62*24)<=f<=round(40.2*24):
  u=min(1,max(0,(f-round(39.62*24))/6));sheriff['root'].rotation_euler.z+=math.pi*(1-pow(2,-10*u) if u<1 else 1)
 bpy.context.view_layer.update()
 for c in cast.values():
  pieces=[o for side in ('L','R') for o in c['leg_'+side].children_recursive if o.type=='MESH'];lowest=min((o.matrix_world@Vector(v)).z for o in pieces for v in o.bound_box)
  if lowest<0:c['bounce'].location.z+=(-lowest)/c['root'].scale.z
  bpy.context.view_layer.update()
 assert_no_character_overlap(list(cast.values()),1.35)
# Narration-synced cuts; each beat uses complementary viewpoints.
shots=[(0,(-3,-7,1),(-6,-9,6),32),(2,(-3,-7,1),(4,-7,3),34),(4.1,(-8,5,1.5),(-5,-7,.6),35),(5.9,(8,6,1),(6,-6,.8),36),(7.25,(0,0,1.2),(1,-5,.5),42),(9.2,(0,0,1.1),(-4,-3,.5),40),(10.4,(0,1,.3),(1,-2.7,.18),65),(12.2,(0,1,.4),(-2,1,.5),50),(14.0,(3,0,1.25),(2,-4,1),55),(15.4,(0,0,1.45),(-3,-3,.35),65),(17.3,(12.5,-3,2.35),(4,-7,2),34),(19.5,(12.5,-3,2.35),(-4,-6,1.5),34),(21.4,(12,-6,2.4),(-5,-8,2),32),(23.5,(8,6,1),(6,-7,1),36),(25.5,(8,7,1),(-4,-7,1.5),38),(27.5,(1.8,-1.1,.9),(3,-5,1.2),48),(29.5,(1.8,-1.1,.9),(-3,-4,1.0),55),(31.6,(3,7,1.5),(8,-12,2),32),(33.5,(3,7,1.5),(-8,-11,2),32),(35.4,(3,7,1.5),(8,-13,2),30),(37.3,(-3,-7,1.2),(-3,-4,.7),50),(39.1,(0,0,1.4),(3,-4,.3),42),(40.9,(3,7,6),(-12,-20,7),25),(42.7,(3,7,5),(13,-22,4),27),(44.5,(3,7,4),(-15,-24,5),26)]
for i,(t,target,offset,lens) in enumerate(shots):
 bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='Sunny shot %02d'%i;cam.location=Vector(target)+Vector(offset);cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens;marker=s.timeline_markers.new(cam.name,frame=max(1,round(t*FPS)+1));marker.camera=cam
s.camera=bpy.data.objects['Sunny shot 00']
preview=[1.0,3.0,4.8,6.5,8.0,10.8,12.8,14.65,16.0,18.3,21.7,23.1,26.5,30.1,33.5,36.2,38.4,44.3]
os.makedirs(args.output_dir,exist_ok=True);json.dump(preview,open(os.path.join(args.output_dir,'preview_times.json'),'w'))
if args.mode=='preview':
 for i,t in enumerate(preview):
  if args.chunk is None or i%20==args.chunk-1:
   prepare(round(t*FPS));s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'shot_{i:02d}.png');print('RENDER PREVIEW',i,t,flush=True);bpy.ops.render.render(write_still=True)
else:
 start=(args.chunk-1)*END//20+1 if args.chunk else 1;end=args.chunk*END//20 if args.chunk else END
 for f in range(start,end+1):prepare(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
