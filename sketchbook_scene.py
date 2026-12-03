"""Sketchbook Ramp. Original stage-one procedural sets and 18 preview views."""
import bpy, math, os, sys, json, argparse, random
from mathutils import Vector, Matrix
import bmesh
sys.path.insert(0,os.getcwd())
from anim_engine import build_r6_character,assert_no_character_overlap,material,block,empty,key,aim_character_at,apply_auto_blink,apply_lip_sync,set_expression,anim_walk_cycle,anim_talk_gestures,anim_point_accuse,anim_idle_breathe

p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','full'],default='preview');p.add_argument('--chunk',type=int,choices=range(1,21));p.add_argument('--output-dir',default='build');p.add_argument('--validate-only',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);random.seed(11)
s=bpy.context.scene;FPS=24;END=992;s.frame_start=1;s.frame_end=END;s.render.fps=FPS;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if args.mode=='preview' else 100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=3 if args.mode=='preview' else 4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.08 if args.mode=='preview' else .05;s.cycles.max_bounces=2;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_input_passes='RGB_ALBEDO';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
world=bpy.data.worlds.new('Story Sky');s.world=world;world.use_nodes=True;wn=world.node_tree.nodes;wl=world.node_tree.links;bg=wn.get('Background');bg.inputs['Strength'].default_value=.42
coord=wn.new('ShaderNodeTexCoord');sep=wn.new('ShaderNodeSeparateXYZ');wl.new(coord.outputs['Normal'],sep.inputs[0]);r=wn.new('ShaderNodeValToRGB');wl.new(sep.outputs['Z'],r.inputs[0]);wl.new(r.outputs['Color'],bg.inputs['Color'])
for element,day,storm in [(r.color_ramp.elements[0],(.12,.34,.72,1),(.015,.03,.08,1)),(r.color_ramp.elements[1],(1,.5,.18,1),(.12,.2,.28,1))]:
 element.color=day;element.keyframe_insert('color',frame=1);element.keyframe_insert('color',frame=489);element.color=storm;element.keyframe_insert('color',frame=490)

def tex(name,c1,c2,kind='NOISE',scale=12,rough=.7,metal=0):
 m=material(name,(*c1,1));n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if kind=='BRICK':
  t=n.new('ShaderNodeTexBrick');t.inputs['Color1'].default_value=(*c1,1);t.inputs['Color2'].default_value=(*c2,1);t.inputs['Mortar'].default_value=(.14,.1,.09,1);t.inputs['Scale'].default_value=scale;t.inputs['Mortar Size'].default_value=.035
 elif kind=='WAVE':
  t=n.new('ShaderNodeTexWave');t.wave_type='BANDS';t.inputs['Scale'].default_value=scale;t.inputs['Distortion'].default_value=6
 else:t=n.new('ShaderNodeTexNoise');t.inputs['Scale'].default_value=scale;t.inputs['Detail'].default_value=3
 if kind!='BRICK':
  r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].color=(*c1,1);r.color_ramp.elements[1].color=(*c2,1);l.new(t.outputs['Fac'],r.inputs[0]);l.new(r.outputs[0],p.inputs['Base Color'])
 else:l.new(t.outputs['Color'],p.inputs['Base Color'])
 bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.04;l.new(t.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs[0],p.inputs['Normal']);return m

def emit(name,c,strength):
 m=material(name,(*c,1));p=m.node_tree.nodes['Principled BSDF'];p.inputs['Emission Color'].default_value=(*c,1);p.inputs['Emission Strength'].default_value=strength;return m
brick=tex('sunset brick',(.32,.11,.06),(.67,.28,.12),'BRICK',7);wood=tex('wood grain',(.12,.045,.018),(.46,.21,.07),'WAVE',7);pave=tex('paved stone',(.22,.2,.18),(.55,.47,.35),'BRICK',5);asphalt=tex('wet asphalt',(.025,.035,.05),(.12,.15,.18),'NOISE',75,.22);metal=tex('brushed steel',(.18,.23,.27),(.48,.58,.60),'WAVE',65,.25,.75);water=tex('rushing river',(.005,.025,.05),(.06,.22,.32),'WAVE',5,.18);leaf=tex('leafy canopy',(.04,.2,.07),(.2,.48,.14),'NOISE',18);cork=tex('corkboard',(.24,.11,.045),(.55,.28,.09),'NOISE',65);rock=tex('ravine stone',(.035,.05,.065),(.19,.23,.26),'NOISE',9)
cream=material('warm paper',(1,.78,.45,1));black=material('dark rubber',(.015,.02,.025,1));yellow=material('bus yellow',(1,.55,.02,1));white=material('foam white',(.8,.93,1,1));red=material('tomato red',(.8,.05,.035,1));green=material('lettuce green',(.16,.56,.04,1));cyan=emit('cyan ink',(.015,.8,1),4);lamp=emit('lamp glow',(1,.58,.1),7);glass=material('window glass',(.09,.28,.37,1));glass.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.3

# Build applied single-segment bevel mesh without repeated global operator updates.
# Each mesh has dimensions baked so animated scale keeps its normal meaning.
def box(name,loc,dim,m,bev=.025):
 mesh=bpy.data.meshes.new(name+'_mesh');bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
 for v in bm.verts:v.co.x*=dim[0];v.co.y*=dim[1];v.co.z*=dim[2]
 if bev:
  bmesh.ops.bevel(bm,geom=list(bm.edges),offset=min(bev,min(dim)*.22),segments=1,affect='EDGES',clamp_overlap=True)
 bm.to_mesh(mesh);bm.free();obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj);obj.location=loc;mesh.materials.append(m);return obj

def part(name,parent,loc,dim,m,bev=.025):
 o=box(name,(0,0,0),dim,m,bev);o.parent=parent;o.location=loc;return o

def sign(name,text,loc,rotation,size,mat,parent=None):
 curve=bpy.data.curves.new(name,'FONT');curve.body=text;curve.align_x='CENTER';curve.align_y='CENTER';curve.size=size;curve.extrude=.006
 o=bpy.data.objects.new(name,curve);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;o.rotation_euler=rotation;curve.materials.append(mat);return o
def sphere(name,loc,scale,m):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(m);return o
def lamp_area(loc,power,color,size=5):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.color=color;o.data.size=size;return o
def beam(name,a,b,width,m):
 a,b=Vector(a),Vector(b);o=box(name,(a+b)/2,(width,width,(a-b).length),m,.01);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
blueprint_ink=emit('cyan blueprint ink',(0,.28,.50),.6)
def book(cx,cy,cz):
 box('sketchbook cover',(cx,cy,cz),(1.1,.82,.10),wood);box('ivory page left',(cx-.26,cy,cz+.06),(.5,.76,.045),cream);box('ivory page right',(cx+.26,cy,cz+.06),(.5,.76,.045),cream)
 # Draw a visible miniature arched girder bridge, rather than generic ruled lines.
 z=cz+.092;xs=[-.42+i*.14 for i in range(7)]
 for dy in (-.12,.12):
  for i in range(6):
   x0,x1=xs[i],xs[i+1];y0=cy+dy+.10*math.sin(math.pi*(x0+.42)/.84);y1=cy+dy+.10*math.sin(math.pi*(x1+.42)/.84)
   beam('drawn cyan ramp rail',(cx+x0,y0,z),(cx+x1,y1,z),.028,blueprint_ink)
 for x in xs:
  y=cy+.10*math.sin(math.pi*(x+.42)/.84);beam('drawn cyan bridge crossbeam',(cx+x,y-.12,z),(cx+x,y+.12,z),.022,blueprint_ink)

def windows(cx,y,z):
 box('recess dark', (cx,y,z),(1.05,.18,1.6),black,.01);box('glass recessed',(cx,y-.11,z),(.84,.03,1.38),glass,.01)
 for dx in (-.5,.5):box('deep window jamb',(cx+dx,y-.19,z),(.12,.25,1.7),wood,.01)
 for dz in (-.8,.8):box('deep window sill',(cx,y-.19,z+dz),(1.12,.25,.12),wood,.01)
 box('crossbar',(cx,y-.23,z),(.06,.05,1.5),cream,.005)

# Set 1: a complete forty-metre campus: perimeter architecture and populated grounds.
box('40m campus paved ground',(0,0,-.16),(40,40,.32),pave)
# Four full wings are outside the courtyard; openings are modeled as framed inset windows.
for direction in range(4):
 group=empty('Campus wing',loc=(0,0,0));group.rotation_euler.z=direction*math.pi/2
 part('brick school wing',group,(0,13,4),(30,2,8),brick)
 part('stone school foundation',group,(0,11.95,.55),(30,.18,1.1),rock)
 part('roofline cream cornice',group,(0,11.9,8),(30,.32,.36),cream)
 part('flat pitched roof',group,(0,13,8.25),(31,2.8,.35),wood)
 for x in (-12,-9,-6,-3,0,3,6,9,12):
  for z in (2.4,5.7):
   part('recessed window surround',group,(x,11.92,z),(1.4,.22,1.8),black,.01)
   part('inset reflective glass',group,(x,11.78,z),(1.18,.04,1.56),glass,.01)
   for dx in (-.63,.63):part('stone window jamb',group,(x+dx,11.73,z),(.12,.2,1.85),cream,.01)
   for dz in (-.84,.84):part('stone window sill',group,(x,11.73,z+dz),(1.36,.22,.12),cream,.01)
   part('window mullion',group,(x,11.70,z),(.06,.05,1.6),cream,.005)
 for x in (-15,15):part('wing trim pillar',group,(x,11.8,4),(.35,.35,8),cream)
for a in range(4):
 group=empty('Perimeter fence',loc=(0,0,0));group.rotation_euler.z=a*math.pi/2
 for x in range(-19,20,2):part('iron fence picket',group,(x,19,1.25),(.08,.08,2.5),metal,.01)
 for z in (.45,2.15):part('iron fence horizontal',group,(0,19,z),(39,.08,.08),metal,.01)
for x,y in [(-10,-8),(-10,0),(-10,8),(10,-8),(10,0),(10,8),(-4,9),(4,9)]:
 box('tree trunk',(x,y,1.5),(.38,.38,3),wood)
 for dx,dy,dz in [(-.6,0,.2),(.6,0,.4),(0,.5,.7),(0,-.45,.5)]:sphere('leafy tree',(x+dx,y+dy,3+dz),(.9,.8,.9),leaf)
for x,y in [(-6,5),(6,5),(-6,-5),(6,-5)]:
 box('bench seat',(x,y,.8),(1.8,.55,.12),wood);box('bench back',(x,y+.25,1.2),(1.8,.1,.65),wood)
 for dx in (-.65,.65):box('bench leg',(x+dx,y,.4),(.12,.4,.8),metal)
 box('campus lamp post',(x+1.7,y,1.7),(.09,.09,3.4),metal);sphere('campus lamp',(x+1.7,y,3.5),(.2,.2,.25),lamp)
for x in (-3,0,3):box('red school locker',(x,11.1,1.2),(1,.55,2.4),red)
for cx in (-8,-3,3,8):
 for j in range(3):sphere('cloud',(cx+j*.7,10,9+j*.18),(.95,.4,.35),cream)
book(-1.65,-.95,.05)
magic=box('living ink object',(-1.65,-.95,.75),(.45,.45,.45),cyan)
key(magic,1,scale=(.01,)*3);key(magic,45,scale=(1,)*3,easing='BACK');key(magic,100,scale=(.01,)*3)
hover=box('neon hoverboard',(1.5,-.1,.12),(1.6,.65,.16),cyan);box('hoverboard black deck',(1.5,-.1,.23),(1.4,.55,.12),black)
for z,m,r in [(.95,wood,.62),(1.10,green,.64),(1.21,red,.62),(1.33,cream,.66)]:sphere('layered burger',(2.5,.6,z),(r,r*.72,.14),m)
for i in range(12):
 pos=(-1.6+random.uniform(-.6,.6),-.9+random.uniform(-.5,.5),.55+random.uniform(.1,1));o=box('ink sparkle',pos,(.06,.06,.06),cyan,.005);key(o,1,scale=(.1,.1,.1));key(o,70+i,scale=(1,1,1));key(o,130+i,scale=(.01,)*3)

# Set 2: four-wall attic with fine-grain separate wood planks and pitched rafters.
finewood=tex('fine wood grain',(.12,.055,.025),(.32,.16,.07),'NOISE',125,.72)
box('attic wall back',(100,4.5,3),(12,.3,6),finewood);box('attic wall front',(100,-4.5,3),(12,.3,6),finewood)
box('attic wall left',(94,0,3),(.3,9,6),finewood);box('attic wall right',(106,0,3),(.3,9,6),finewood)
for i in range(24):box('individual floor plank',(94.25+i*.5,0,-.12),(.49,9,.24),finewood,.004)
for y in (-4.2,-2.4,-.6,1.2,3.0,4.2):
 beam('pitched roof beam',(94,y,5.5),(100,y,8.0),.18,wood);beam('pitched roof beam',(100,y,8),(106,y,5.5),.18,wood)
box('attic roof left',(97,0,6.8),(6.5,9,.24),finewood).rotation_euler.y=-.39
box('attic roof right',(103,0,6.8),(6.5,9,.24),finewood).rotation_euler.y=.39
box('night window recess',(96.5,4.29,3.25),(2,.04,2.1),black,.01);box('blue night window',(96.5,4.25,3.25),(1.76,.03,1.85),glass,.01)
for dx in (-.95,0,.95):box('window timber',(96.5+dx,4.2,3.25),(.1,.12,2.1),wood,.01)
for z in (2.25,3.25,4.25):box('window timber',(96.5,4.2,z),(2,.12,.1),wood,.01)
for z in (2.2,3.0,3.8):
 box('book shelf',(104,4.2,z),(2.8,.45,.08),wood,.01)
 for i in range(8):box('shelf books',(102.9+i*.27,4.1,z+.26),(.19,.25,.45),[red,green,yellow,glass][i%4],.006)
box('desk surface',(100,1,1.0),(4,1.6,.18),finewood)
for x in (98.4,101.6):box('desk legs',(x,1,.48),(.18,1.3,.96),wood)
box('blueprint corkboard',(100,4.28,3.3),(3.8,.15,2.2),cork)
for x in (99.0,100.5):
 box('pinned blueprint',(x,4.17,3.3),(1.1,.03,1.4),cream,.005)
 for z in (2.95,3.3,3.65):box('ink blueprint rule',(x,4.145,z),(.85,.015,.015),metal,.002)
 for dx in (-.3,.3):box('ink blueprint upright',(x+dx,4.145,3.3),(.015,.015,1),metal,.002)
book(100,.55,1.12)
box('lamp foot',(101.5,.55,1.12),(.55,.55,.09),metal);beam('lamp arm',(101.5,.55,1.13),(101.35,.55,2.15),.08,metal);sphere('lamp shade',(101.35,.55,2.14),(.35,.35,.2),lamp);lamp_area((101.3,.5,2.1),260,(1,.56,.2),1.5)
for i in range(3):beam('pencil',(98.9+i*.12,.2,1.15),(99.1+i*.12,.9,1.16),.035,yellow)

# Set 3: a sixty-metre canyon with a twelve-metre drop and a sixteen-metre damaged bridge opening.
box('deep canyon river',(200,0,-12.2),(60,55,.4),water)
# Terraced slopes at both sides; bridge wings lead to central failed section.
for side in (-1,1):
 for level in range(4):
  x=200+side*(28-level*5);box('stepped rocky cliff',(x,0,-10+level*1.5),(6,56,4.0),rock)
 x=177 if side==-1 else 223
 box('highway bridge wing',(x,0,-.28),(30,10,.56),asphalt)
 box('raised pedestrian sidewalk',(x,-4.0,.05),(30,1.4,.10),pave,.01)
 for y in (-4.8,4.8):
  box('steel rail',(x,y,1.0),(30,.12,.15),metal,.01)
  for dx in range(-14,15,2):box('guardrail post',(x+dx,y,.52),(.12,.12,1.04),metal,.01)
 for dx in range(-12,13,3):box('road lane yellow dash',(x+dx,0,.02),(1.6,.14,.04),yellow,.004)
 for xx in ([166,180,191] if side==-1 else [209,220,234]):
  box('bridge supporting pier',(xx,0,-6.1),(1.4,9,12.2),rock)
  for yy in (-5.8,5.8):
   box('streetlight post',(xx,yy,2.5),(.12,.12,5),metal);sphere('street light',(xx,yy,5.05),(.22,.22,.22),lamp)
for i in range(80):box('white-water foam',(random.uniform(170,230),random.uniform(-26,26),-11.96),(random.uniform(.4,1.8),.09,.04),white,.004)
# Intact central deck is struck and removed at the aligned impact.
bridge=box('bridge center span BEFORE impact',(200,0,-.23),(16,10,.48),asphalt)
key(bridge,530,scale=(1,1,1));key(bridge,548,scale=(.001,.001,.001))
for i in range(24):
 pos=(200+random.uniform(-6,6),random.uniform(-4,4),random.uniform(.05,.5));debris=box('flying concrete debris',pos,(random.uniform(.25,.55),.3,.35),rock,.03)
 key(debris,530,scale=(.001,)*3);key(debris,545+i%6,scale=(1,)*3,loc=pos);key(debris,575,loc=(pos[0]+random.uniform(-2,2),pos[1],pos[2]-3),scale=(.01,)*3)
# 14m crane truck and lattice boom, with an animated heavy hook.
crane=empty('14m runaway crane',loc=(184,5.3,0));part('crane truck chassis',crane,(0,0,.75),(7.8,2.8,1.3),yellow)
part('crane cab',crane,(-2.6,0,1.8),(2.3,2.6,1.2),yellow);part('crane cab glass',crane,(-3.77,0,1.9),(.06,2.2,.8),glass,.01)
for x in (-2.8,0,2.8):
 for y in (-1.45,1.45):
  bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.55,depth=.3);o=bpy.context.object;o.name='crane tire';o.parent=crane;o.location=(x,y,.55);o.rotation_euler=(math.pi/2,0,0);o.data.materials.append(black)
boom=empty('lattice boom pivot',crane,(1.5,0,2.0));tip=Vector((9,0,12))
for y in (-.35,.35):
 o=part('lattice main girder',boom,tuple(tip/2+Vector((0,y,0))),(.18,.18,tip.length),yellow,.01);o.rotation_euler=tip.to_track_quat('Z','Y').to_euler()
for i in range(12):
 t=i/12;pos=tip*t;part('lattice cross brace',boom,(pos.x,0,pos.z),(.18,.9,.18),yellow,.01)
wire=part('heavy hook cable',boom,(9,0,9),(.10,.10,6),metal,.01);part('heavy wrecking hook',boom,(9,0,6),(.7,.7,1),metal,.05)
key(boom,510,rot=(0,0,0));key(boom,546,rot=(0,.28,0),easing='BACK')
# Steel girder arch: 16m long, 4.5m deck, framed with cyan rails and real cross-bracing.
ramp=empty('16m steel truss ramp',loc=(200,0,0))
for i in range(16):
 x=-7.5+i;z=.52*math.sin(math.pi*(i+.5)/16);segment=empty('ramp segment %02d'%i,ramp,(x,0,z))
 part('steel deck plate',segment,(0,0,-.12),(1.01,4.5,.24),metal,.01)
 for y in (-2.2,2.2):
  part('cyan side rail',segment,(0,y,.45),(1.05,.12,.12),cyan,.01);part('cyan lower girder',segment,(0,y,-.25),(1.05,.14,.14),cyan,.01);part('side post',segment,(0,y,.1),(.12,.12,.7),metal,.01)
  d=part('diagonal truss brace',segment,(0,y,.10),(.10,.10,1.05),cyan,.005);d.rotation_euler.y=(-.7 if i%2 else .7)
 part('steel crossbeam',segment,(0,0,-.24),(.12,4.5,.14),metal,.01)
 key(segment,760,scale=(.001,)*3);key(segment,775+i*2,scale=(1,)*3,easing='BACK');key(segment,910+i*3,scale=(1,)*3);key(segment,930+i*3,scale=(.001,)*3)
for i in range(96):
 x=195+(i%8)*.8;y=-2.1+(i%7)*.7;z=.2+random.uniform(.15,2.8);o=box('cyan and black ink shard',(x,y,z),(.12,.12,.12),cyan if i%3 else black,.005)
 key(o,900,scale=(.001,)*3);key(o,922+i%10,scale=(1,)*3);key(o,978+i%10,scale=(.001,)*3,loc=(x-.6,y,z+.8))
# Exact coach envelope: 9.5m length x 2.6m width x 3.1m overall height.
bus=empty('School bus',loc=(178,0,0))
part('bus lower body',bus,(-.55,0,.97),(7.9,2.6,1.35),yellow)
part('bus bonnet',bus,(4.05,0,.95),(1.4,2.48,1.25),yellow)
part('bus roof',bus,(-.35,0,3.0),(8.7,2.6,.20),yellow)
part('bus rear wall',bus,(-4.7,0,2.2),(.1,2.6,1.8),yellow)
part('bus windshield lower',bus,(3.85,0,1.35),(.1,2.4,.28),yellow)
for y in (-1.25,1.25):
 for x in (-4.5,-3.45,-2.4,-1.35,-.3,.75,1.8,2.85,3.8):part('yellow window pillar',bus,(x,y,2.2),(.12,.10,1.6),yellow,.01)
 for x in (-4.0,-2.95,-1.9,-.85,.2,1.25,2.3,3.35):part('window lower frame',bus,(x,y,1.48),(.94,.09,.11),metal,.01)
 for x in (-3.2,2.75):
  bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.55,depth=.30);o=bpy.context.object;o.name='black bus tire';o.parent=bus;o.location=(x,y*.92,.55);o.rotation_euler=(math.pi/2,0,0);o.data.materials.append(black)
for y in (-.85,.85):
 part('glowing front headlamp',bus,(4.72,y,.95),(.06,.42,.34),lamp,.01)
 part('red tail light',bus,(-4.72,y,1.05),(.06,.35,.35),red,.01)
part('SCHOOL BUS roof sign',bus,(4.02,0,2.82),(.10,1.72,.38),cream,.01)
sign('school bus label','SCHOOL BUS',(4.09,0,2.83),(math.pi/2,0,math.pi/2),.19,black,bus)
for x in (-3.9,-2.85,-1.8,-.75,.30,1.35,2.4):
 for y in (-.62,.62):
  part('seat',bus,(x,y,1.35),(.65,.75,.35),metal)
  part('seated student torso',bus,(x,y,1.7),(.40,.42,.48),[red,green][int(x*10)%2])
  part('seated student head',bus,(x,y,2.08),(.34,.35,.36),cream,.03)
  part('seated student hair',bus,(x,y,2.29),(.36,.37,.11),black,.02)
key(bus,570,loc=(176,0,0));key(bus,660,loc=(181,0,0));key(bus,830,loc=(187.2,0,0));key(bus,916,loc=(203,0,.4));key(bus,980,loc=(216,0,0))

# Forked emissive lightning appears only during the bridge impact.
for i,(a,b) in enumerate([((198,5,8),(199,5,6.3)),((199,5,6.3),(198.5,5,5.4)),((198.5,5,5.4),(200,5,3.8))]):
 bolt=beam('lightning',a,b,.12,cyan);key(bolt,518,scale=(.001,)*3);key(bolt,522,scale=(1,)*3);key(bolt,526,scale=(.001,)*3);key(bolt,539,scale=(.001,)*3);key(bolt,543,scale=(1,)*3);key(bolt,547,scale=(.001,)*3)
lamp_area((0,-4,8),1000,(1,.7,.4),8);lamp_area((100,-1,6),450,(1,.6,.22),5);lamp_area((200,-4,10),2500,(.5,.7,1),8)
def area_aim(name,loc,target,power,color,size):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=power;o.data.color=color;o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
area_aim('bus headlight bounce',(177,11,2.4),(177,7,1.0),380,(1,.87,.58),4)
area_aim('cool lightning rim',(177,4,5),(177,7,1),500,(.35,.7,1),5)
bpy.ops.object.light_add(type='SUN',location=(0,0,12));sun=bpy.context.object;sun.rotation_euler=(.45,-.4,-.3);sun.data.energy=1.4;sun.data.color=(1,.72,.5)

# Cast in distinct sets; separate rig instances never cross sets.
hero=build_r6_character('HERO_PLAZA',(-1.8,-.05,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1),limb_color=(.08,.10,.17,1));rich=build_r6_character('LEAD_RICH',(1.3,.55,0),skin=(.85,.58,.38,1),torso_color=(.64,.03,.10,1),hair_color=(.29,.16,.04,1));friend=build_r6_character('RICH_FRIEND',(3.0,1,0),skin=(.66,.42,.27,1),torso_color=(.3,.08,.45,1));attic=build_r6_character('HERO_ATTIC',(99.5,-.55,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1));hero3=build_r6_character('HERO_RIG',(189,-4,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1));crowd1=build_r6_character('BYSTANDER_A',(176,7,0),torso_color=(.48,.22,.05,1));crowd2=build_r6_character('BYSTANDER_B',(178,7,0),torso_color=(.12,.34,.19,1));chars=[hero,rich,friend,attic,hero3,crowd1,crowd2]
for i,c in enumerate(chars):
 c['root'].scale=(.647,.647,.647)  # 2.63m R6 rig becomes approximately 1.70m tall
 apply_auto_blink(c,seed=i+3);anim_idle_breathe(c,1,END)
aim_character_at(crowd1,(176,13,0));aim_character_at(crowd2,(178,13,0))
# Closed-mouth emotions outside the only two dialogue windows.
set_expression(rich,250,'smug');set_expression(hero3,650,'shock');set_expression(crowd1,650,'shock');set_expression(crowd2,650,'shock')
apply_lip_sync(rich,[(304,363)]);apply_lip_sync(hero3,[(827,838)])
anim_talk_gestures(rich,[(304,363)]);anim_talk_gestures(hero3,[(827,838)]);anim_point_accuse(rich,265,300)
aim_character_at(rich,(-1.8,-.05,0));aim_character_at(friend,(-1.8,-.05,0));aim_character_at(attic,(100,.55,0));aim_character_at(hero3,(190.5,-4,0));anim_walk_cycle(hero3,676,718,steps=14,move_to=(190.5,-4,0))
for f in range(390,480,8):key(attic['arm_R'],f,rot=(-.8,.12,.06*math.sin(f)));key(attic['elbow_R'],f,rot=(-.5,0,0))
# Plaza character also kneels for the opening sketchbook reveal.
for side in ('L','R'):
 key(hero['leg_'+side],1,rot=(-1.1,0,0));key(hero['leg_'+side],115,rot=(-1.1,0,0));key(hero['leg_'+side],145,rot=(0,0,0))
 key(hero['knee_'+side],1,rot=(1.3,0,0));key(hero['knee_'+side],115,rot=(1.3,0,0));key(hero['knee_'+side],145,rot=(0,0,0))
for f in range(1,115,8):key(hero['arm_R'],f,rot=(-.8,.1,.08*math.sin(f)));key(hero['elbow_R'],f,rot=(-.5,0,0))
# Drop on knees and mime the act of sketching.
key(hero3['bounce'],719,loc=(0,0,0));key(hero3['bounce'],729,loc=(0,0,-.45));key(hero3['bounce'],802,loc=(0,0,-.45));key(hero3['bounce'],820,loc=(0,0,0))
for side in ('L','R'):
 key(hero3['leg_'+side],719,rot=(0,0,0));key(hero3['leg_'+side],729,rot=(-1.1,0,0));key(hero3['leg_'+side],802,rot=(-1.1,0,0));key(hero3['leg_'+side],820,rot=(0,0,0))
 key(hero3['knee_'+side],719,rot=(0,0,0));key(hero3['knee_'+side],729,rot=(1.3,0,0));key(hero3['knee_'+side],802,rot=(1.3,0,0));key(hero3['knee_'+side],820,rot=(0,0,0))
for f in range(735,790,6):key(hero3['arm_R'],f,rot=(-.9,.15,.1*math.sin(f)));key(hero3['elbow_R'],f,rot=(-.5,0,0))
book(191.1,-4,.16)
for c in (crowd1,crowd2):
 for side,sgn in [('L',-1),('R',1)]:key(c['arm_'+side],650,rot=(0,-sgn*1.8,0));key(c['elbow_'+side],650,rot=(0,-sgn*.4,0))

# Grounding is resolved at each evaluated frame using exact transformed mesh
# bounds for both upper/lower legs and soles; no correction is baked into the rig.
def ground_character(c,surface_z):
 bpy.context.view_layer.update();legs=[]
 for side in ('L','R'):
  legs += [o for o in c['leg_'+side].children_recursive if o.type=='MESH']
 if not legs:raise RuntimeError('Missing leg meshes')
 min_z=min((o.matrix_world @ Vector(v)).z for o in legs for v in o.bound_box)
 c['bounce'].location.z+=(surface_z-min_z)/c['root'].scale.z
 bpy.context.view_layer.update()
 actual=min((o.matrix_world @ Vector(v)).z for o in legs for v in o.bound_box)
 if abs(actual-surface_z)>.0001:raise RuntimeError('Foot grounding failed '+str(actual))
 return actual

def prepare_frame(f):
 s.frame_set(f);ground_character(hero,0.0);ground_character(hero3,.10);assert_no_character_overlap(chars)

# 21 cuts cover the unmodified 41.35 sec narration; cuts within a beat use
# complementary yaw. Timeline markers select static, deliberate shots.
# Each tuple gives start seconds, set target, camera offset and focal length.
shots=[
(0,(-1.65,-.95,.34),(0,-3.5,.70),42),(2.0,(-1.65,-.95,.34),(3,-2.2,.75),38),(4.0,(-1.65,-.95,.50),(-3,-2,.80),38),
(6.1,(2,.2,.90),(3,-6,.30),34),(8.2,(2,.2,.90),(-4,-5,.30),37),(10.3,(1.2,.55,1),(-4.6,-2.7,.25),36),
(12.2,(1.3,.55,1.44),(-3,-1.5,.30),58),(14.1,(1.3,.55,1.44),(-2.3,2.3,.30),58),
(16.2,(99.6,.45,1.05),(4.5,-3,1.9),29),(18.2,(100,.55,1.05),(-4,-3,1.9),42),
(20.4,(191,3,4),(0,-21,9),27),(22.4,(191,3,4),(16,-16,8),29),(24.3,(180,0,1.5),(0,-18,3),32),(26.2,(183,0,1.5),(8,-14,2),32),
(28,(177,7,1.0),(0,7,1.4),40),(29.6,(190.5,-4,.6),(-3,2,1.0),42),(31.3,(191.1,-4,.25),(.4,1.6,1.65),37),(32.9,(200,0,.5),(-9,-20,8),28),
(34.4,(190.5,-4,1.05),(3.5,-3,.6),48),(36.1,(195.3,0,1.3),(-10,-18,-.3),22),(38.0,(206,0,1.4),(-10,-12,3),30),(39.8,(214,0,1.4),(7,-16,3),30)]
for i,(t,target,offset,lens) in enumerate(shots):
 bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='Shot_%02d'%i;cam.location=Vector(target)+Vector(offset);cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.lens=lens
 start=max(1,round(t*FPS)+1);stop=round(shots[i+1][0]*FPS) if i+1<len(shots) else END
 # Gentle follow for every shot. On the bus sequence it follows along the road;
 # on the hero dialogue a short focal-length increase provides the punch-in.
 move=Vector((1.1,0,.05)) if i>=19 else Vector((.12,.06,.04))
 startloc=cam.location.copy();rotation=cam.rotation_euler.copy();key(cam,start,loc=startloc,rot=rotation);key(cam,stop,loc=startloc+move,rot=rotation)
 cam.data.lens=lens;cam.data.keyframe_insert('lens',frame=start);cam.data.lens=lens*(1.10 if i==18 else 1.015);cam.data.keyframe_insert('lens',frame=stop)
 for fc in cam.animation_data.action.fcurves:
  if fc.data_path=='location':
   m=fc.modifiers.new('NOISE');m.scale=21;m.strength=.008;m.phase=fc.array_index*17
 marker=s.timeline_markers.new(cam.name,frame=start);marker.camera=cam
s.camera=bpy.data.objects['Shot_00']
preview=[1.3,3.8,7.5,9.4,11.2,13.7,15.0,17.7,21.7,23.0,25.8,28.4,30.6,32.5,33.6,34.6,36.7,39.2]
os.makedirs(args.output_dir,exist_ok=True)
json.dump(preview,open(os.path.join(args.output_dir,'preview_times.json'),'w'))
if args.validate_only:
 for t in preview:prepare_frame(round(t*FPS))
 for f in (1,31,719,729,734,780,802,820,880):prepare_frame(f)
 print('GROUNDING: hero plaza z=0; ravine sidewalk z=0.10 at sampled frames',flush=True)
 coords=[o.matrix_local @ Vector(v) for o in bus.children if o.type=='MESH' for v in o.bound_box]
 sizes=[max(p[i] for p in coords)-min(p[i] for p in coords) for i in range(3)]
 print('BUS_ENVELOPE',*(round(n,3) for n in sizes),flush=True)
 assert all(abs(actual-target)<.03 for actual,target in zip(sizes,(9.5,2.6,3.1))),sizes
 print('RAMP dimensions: 16m span, 4.5m deck; ink shards=96',flush=True)
 print('VALIDATED',END,'frames; dialogue windows 304-363, 827-838; preview frames',len(preview),flush=True);sys.exit(0)
if args.mode=='preview':
 indices=[i for i in range(len(preview)) if args.chunk is None or i%20==args.chunk-1]
 for i in indices:
  prepare_frame(round(preview[i]*FPS));s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'shot_{i:02d}.png');print('RENDER PREVIEW',i,preview[i],flush=True);bpy.ops.render.render(write_still=True)
else:
 start=(args.chunk-1)*END//20+1 if args.chunk else 1;end=args.chunk*END//20 if args.chunk else END
 for f in range(start,end+1):prepare_frame(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
