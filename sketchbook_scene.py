"""Sketchbook Ramp. Original stage-one procedural sets and 18 preview views."""
import bpy, math, os, sys, json, argparse, random
from mathutils import Vector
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

def box(name,loc,dim,m,bev=.025):return block(name,None,loc,dim,m,bev)
def sphere(name,loc,scale,m):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=loc);o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(m);return o
def lamp_area(loc,power,color,size=5):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.color=color;o.data.size=size;return o
def beam(name,a,b,width,m):
 a,b=Vector(a),Vector(b);o=box(name,(a+b)/2,(width,width,(a-b).length),m,.01);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def book(cx,cy,cz):
 box('sketchbook cover',(cx,cy,cz),(1.1,.82,.10),wood);box('ivory page left',(cx-.26,cy,cz+.06),(.5,.76,.045),cream);box('ivory page right',(cx+.26,cy,cz+.06),(.5,.76,.045),cream)
 for x in (-.37,-.12,.1,.32):box('drawn bridge line',(cx+x,cy,cz+.086),(.014,.62,.006),cyan,.001)

def windows(cx,y,z):
 box('recess dark', (cx,y,z),(1.05,.18,1.6),black,.01);box('glass recessed',(cx,y-.11,z),(.84,.03,1.38),glass,.01)
 for dx in (-.5,.5):box('deep window jamb',(cx+dx,y-.19,z),(.12,.25,1.7),wood,.01)
 for dz in (-.8,.8):box('deep window sill',(cx,y-.19,z+dz),(1.12,.25,.12),wood,.01)
 box('crossbar',(cx,y-.23,z),(.06,.05,1.5),cream,.005)

# Set 1: brick school and richly modelled plaza.
box('school brick wall',(0,5,3.4),(15,.8,6.8),brick);box('plaza paving',(0,0,-.18),(19,18,.32),pave)
for x in (-5,-2.5,0,2.5,5):
 for z in (1.4,4):windows(x,4.52,z)
for cx in (-4,0,5):
 for j in range(3):sphere('golden cloud',(cx+j*.65,6.5,6.5+j*.12),(.8,.3,.3),cream)
for x in (-5.5,5.5):
 box('tree trunk',(x,1,1.5),(.38,.38,3),wood)
 for off in [(-.55,0,.2),(.55,0,.4),(0,.5,.7),(0,-.45,.5)]:sphere('tree leaves',(x+off[0],1+off[1],3+off[2]),(.8,.7,.8),leaf)
for x in (-4.5,4.8):
 box('bench seat',(x,1.8,.8),(1.8,.55,.12),wood);box('bench back',(x,2,.1+1.1),(1.8,.10,.65),wood)
 for dx in (-.65,.65):box('bench leg',(x+dx,1.8,.4),(.12,.4,.8),metal)
book(-1.65,-.95,1.02)
magic=box('living ink object',(-1.65,-.95,1.65),(.45,.45,.45),cyan)
key(magic,1,scale=(.01,)*3);key(magic,45,scale=(1,)*3,easing='BACK');key(magic,100,scale=(.01,)*3)
hover=box('neon hoverboard',(1.5,-.1,.12),(1.6,.65,.16),cyan);box('hoverboard black deck',(1.5,-.1,.23),(1.4,.55,.12),black)
for z,m,r in [(1.2,wood,.62),(1.35,green,.64),(1.46,red,.62),(1.58,cream,.66)]:sphere('layered burger',(2.5,.6,z),(r,r*.72,.14),m)
for i in range(12):
 pos=(-1.6+random.uniform(-.6,.6),-.9+random.uniform(-.5,.5),1.25+random.uniform(.1,1));o=box('ink sparkle',pos,(.06,.06,.06),cyan,.005);key(o,1,scale=(.1,.1,.1));key(o,70+i,scale=(1,1,1));key(o,130+i,scale=(.01,.01,.01))

# Set 2: freestanding attic corner at x=100.
box('attic planks',(100,4,3),(11,.6,6),wood);box('attic floor',(100,0,-.15),(12,10,.3),wood)
box('desk surface',(100,1,1.35),(4,1.6,.18),wood)
for x in (98.4,101.6):box('desk legs',(x,1,.65),(.18,1.3,1.3),wood)
box('blueprint corkboard',(100,3.58,3.3),(3.8,.18,2.2),cork)
for x in (99.0,100.5):
 box('pinned blueprint',(x,3.44,3.3),(1.1,.03,1.4),cream,.005)
 for z in (2.95,3.3,3.65):box('ink blueprint rule',(x,3.415,z),(.85,.015,.015),metal,.002)
 for dx in (-.3,.3):box('ink blueprint upright',(x+dx,3.415,3.3),(.015,.015,1),metal,.002)
book(100, .55,1.47)
box('lamp foot',(101.5,.55,1.49),(.55,.55,.09),metal);beam('lamp arm',(101.5,.55,1.5),(101.35,.55,2.55),.08,metal);sphere('lamp shade',(101.35,.55,2.54),(.35,.35,.2),lamp);lamp_area((101.3,.5,2.3),260,(1,.56,.2),1.5)
for i in range(3):beam('pencil',(98.9+i*.12,.2,1.5),(99.1+i*.12,.9,1.51),.035,yellow)

# Set 3: ravine, wet approach and cyan ramp, centred on x=200.
box('river',(200,0,-2.8),(19,18,.3),water);box('near road',(193,0,-.15),(11,7,.3),asphalt);box('far road',(207,0,-.15),(11,7,.3),asphalt)
for x in [188,190,192,194,206,208,210,212]:box('yellow road dash',(x,0,.02),(.9,.13,.03),yellow,.004)
for side in (-3.3,3.3):
 for x in (189,191,193,195,205,207,209,211):box('rail post',(x,side,.55),(.12,.12,1.1),metal,.01)
 for x in (192,208):box('steel guardrail',(x,side,1),(8,.13,.13),metal,.01)
for x in (195,205):
 for y in (-4,-2,0,2,4):sphere('rock cliff',(x,y,-1.5),(1.4,1.5,1.8),rock)
for i in range(24):box('river white foam',(random.uniform(196,204),random.uniform(-8,8),-2.6),(random.uniform(.3,1),.05,.03),white,.005)
box('crane platform',(193,4,.55),(2.4,1.6,1.1),yellow);crane=beam('yellow crane boom',(193,4,1.1),(198,4,6),.45,yellow);cable=beam('crane cable',(198,4,6),(198,4,1.6),.04,metal)
crane_rot=crane.rotation_euler.copy();key(crane,510,rot=crane_rot);key(crane,545,rot=(crane_rot.x,crane_rot.y+.45,crane_rot.z),easing='BACK');key(cable,510,loc=cable.location.copy());key(cable,545,loc=cable.location+Vector((1.0,0,-.5)),easing='BACK')
# Ramp extends between broken edges, cyan with steel cross beams.
ramp=empty('Ramp',loc=(200,0,-.06))
for x in range(-5,6):
 segment=empty('Ink ramp segment',ramp,(x,0,0));block('ink steel deck',segment,(0,0,0),(1.03,4.6,.28),cyan);block('ramp steel rib',segment,(0,0,.16),(.12,4.6,.08),metal,.01)
 key(segment,760,scale=(.001,.001,.001));key(segment,780+(x+5)*3,scale=(1,1,1),easing='BACK');key(segment,895+(x+5)*6,scale=(1,1,1));key(segment,915+(x+5)*6,scale=(.001,.001,.001))
for i in range(20):
 o=box('dissolving cyan cube',(203+random.uniform(-2,2),random.uniform(-2,2),random.uniform(.1,1)),(.09,.09,.09),cyan,.005);key(o,900,scale=(.01,)*3);key(o,930+i,scale=(1,)*3);key(o,980+i,scale=(.01,)*3)
bus=empty('School bus',loc=(190,0,0));block('yellow bus lower body',bus,(0,0,.65),(3.8,2,1.15),yellow);block('bus roof',bus,(0,0,2.15),(3.8,2,.18),yellow);block('bus rear',bus,(-1.87,0,1.65),(.12,2,1),yellow);block('bus bonnet',bus,(2.2,0,.7),(1,1.8,.9),yellow)
for y in (-.96,.96):
 for x in (-1.75,-.8,.2,1.15,1.8):block('bus window pillar',bus,(x,y,1.68),(.12,.12,.95),yellow,.01)
for y in (-1.03,1.03):
 for x in (-1.25,-.25,.75,1.5):block('bus window sill',bus,(x,y,1.24),(.72,.04,.06),metal,.01)
 for x in (-1.25,1.25):
  bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.4,depth=.18);o=bpy.context.object;o.name='bus wheel';o.parent=bus;o.location=(x,y,.45);o.rotation_euler=(math.pi/2,0,0);o.data.materials.append(black)
for y in (-.6,.6):block('glowing headlight',bus,(2.72,y,.8),(.08,.35,.28),lamp,.01)
key(bus,570,loc=(188,0,0));key(bus,660,loc=(191,0,0));key(bus,830,loc=(194,0,0));key(bus,916,loc=(203,0,0));key(bus,980,loc=(210,0,0))
# Stylized interior silhouettes visible in recessed windows.
for x in (-1.2,-.25,.7):
 for y in (-.5,.5):
  block('passenger torso',bus,(x,y,1.15),(.33,.35,.5),metal,.02)
  h=block('passenger head',bus,(x,y,1.55),(.31,.32,.33),cream,.025);block('passenger hair',bus,(x,y,1.74),(.33,.34,.11),black,.02)

# Forked emissive lightning appears only during the bridge impact.
for i,(a,b) in enumerate([((198,5,8),(199,5,6.3)),((199,5,6.3),(198.5,5,5.4)),((198.5,5,5.4),(200,5,3.8))]):
 bolt=beam('lightning',a,b,.12,cyan);key(bolt,518,scale=(.001,)*3);key(bolt,522,scale=(1,)*3);key(bolt,526,scale=(.001,)*3);key(bolt,539,scale=(.001,)*3);key(bolt,543,scale=(1,)*3);key(bolt,547,scale=(.001,)*3)
lamp_area((0,-4,8),1000,(1,.7,.4),8);lamp_area((100,-1,6),450,(1,.6,.22),5);lamp_area((200,-4,10),1000,(.5,.7,1),8)
bpy.ops.object.light_add(type='SUN',location=(0,0,12));sun=bpy.context.object;sun.rotation_euler=(.45,-.4,-.3);sun.data.energy=1.4;sun.data.color=(1,.72,.5)

# Cast in distinct sets; separate rig instances never cross sets.
hero=build_r6_character('HERO_PLAZA',(-1.8,-.05,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1),limb_color=(.08,.10,.17,1));rich=build_r6_character('LEAD_RICH',(1.3,.55,0),skin=(.85,.58,.38,1),torso_color=(.64,.03,.10,1),hair_color=(.29,.16,.04,1));friend=build_r6_character('RICH_FRIEND',(3.0,1,0),skin=(.66,.42,.27,1),torso_color=(.3,.08,.45,1));attic=build_r6_character('HERO_ATTIC',(99.5,-.55,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1));hero3=build_r6_character('HERO_RIG',(196,-2,0),skin=(.91,.65,.45,1),torso_color=(.03,.24,.48,1));crowd1=build_r6_character('BYSTANDER_A',(191,4.8,0),torso_color=(.48,.22,.05,1));crowd2=build_r6_character('BYSTANDER_B',(193,5,0),torso_color=(.12,.34,.19,1));chars=[hero,rich,friend,attic,hero3,crowd1,crowd2]
for i,c in enumerate(chars):apply_auto_blink(c,seed=i+3);anim_idle_breathe(c,1,END)
# Closed-mouth emotions outside the only two dialogue windows.
set_expression(rich,250,'smug');set_expression(hero3,650,'shock');set_expression(crowd1,650,'shock');set_expression(crowd2,650,'shock')
apply_lip_sync(rich,[(304,363)]);apply_lip_sync(hero3,[(827,838)])
anim_talk_gestures(rich,[(304,363)]);anim_talk_gestures(hero3,[(827,838)]);anim_point_accuse(rich,265,300)
aim_character_at(rich,(-1.8,-.05,0));aim_character_at(friend,(-1.8,-.05,0));aim_character_at(attic,(100,.55,0));aim_character_at(hero3,(198,-2,0));anim_walk_cycle(hero3,676,718,steps=14,move_to=(198,-2,0))
for f in range(390,480,8):key(attic['arm_R'],f,rot=(-.8,.12,.06*math.sin(f)));key(attic['elbow_R'],f,rot=(-.5,0,0))
# Drop on knees and mime the act of sketching.
key(hero3['bounce'],719,loc=(0,0,0));key(hero3['bounce'],729,loc=(0,0,-.45));key(hero3['bounce'],802,loc=(0,0,-.45));key(hero3['bounce'],820,loc=(0,0,0))
for side in ('L','R'):
 key(hero3['leg_'+side],719,rot=(0,0,0));key(hero3['leg_'+side],729,rot=(-1.1,0,0));key(hero3['leg_'+side],802,rot=(-1.1,0,0));key(hero3['leg_'+side],820,rot=(0,0,0))
 key(hero3['knee_'+side],719,rot=(0,0,0));key(hero3['knee_'+side],729,rot=(1.3,0,0));key(hero3['knee_'+side],802,rot=(1.3,0,0));key(hero3['knee_'+side],820,rot=(0,0,0))
for f in range(735,790,6):key(hero3['arm_R'],f,rot=(-.9,.15,.1*math.sin(f)));key(hero3['elbow_R'],f,rot=(-.5,0,0))
book(198,-2.9,.12)
for c in (crowd1,crowd2):
 for side,sgn in [('L',-1),('R',1)]:key(c['arm_'+side],650,rot=(0,-sgn*1.8,0));key(c['elbow_'+side],650,rot=(0,-sgn*.4,0))

# 21 cuts cover the unmodified 41.35 sec narration; cuts within a beat use
# complementary yaw. Timeline markers select static, deliberate shots.
# Each tuple gives start seconds, set target, camera offset and focal length.
shots=[
(0,(-1.65,-.95,1.15),(0,-3.8,3.3),38),(2.0,(-1.65,-.95,1.15),(3,-2.2,2.6),38),(4.0,(-1.65,-.95,1.15),(-3,-2,2.4),38),
(6.1,(2,.2,1.2),(3,-6,2.5),34),(8.2,(2,.2,1.2),(-4,-5,2.6),37),(10.3,(0,.2,1.35),(-5,2,3),36),
(12.2,(1.3,.55,2.25),(-4,-2,1.0),58),(14.1,(1.3,.55,2.25),(-3,3,1),58),
(16.2,(99.55,.45,1.55),(5,-3,2.3),29),(18.2,(100,.55,1.6),(-4,-3,2.3),42),
(20.4,(197,2,1),(0,-9,11),29),(22.4,(197,2,1),(8,-6,8),32),(24.3,(190.5,0,1.0),(0,-8,3.6),35),(26.2,(193,0,1),(5,-5,2.8),35),
(28,(192,4.5,1.6),(0,5,2.7),40),(29.6,(198,-2,1),(-5,-3,3.2),36),(31.3,(198,-2.9,.25),(0,.6,5.5),30),(32.9,(200,0,.5),(-6,-8,7),29),
(34.4,(198,-2,1.8),(5,-3,1.5),48),(36.1,(199,0,1.1),(-5,-5,-.4),30),(38.0,(206,0,1),(-7,6,3),32),(39.8,(209,0,1),(5,-6,3),32)]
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
 for t in preview:s.frame_set(round(t*FPS));assert_no_character_overlap(chars)
 print('VALIDATED',END,'frames; dialogue windows 304-363, 827-838; preview frames',len(preview),flush=True);sys.exit(0)
if args.mode=='preview':
 indices=[i for i in range(len(preview)) if args.chunk is None or i%20==args.chunk-1]
 for i in indices:
  s.frame_set(round(preview[i]*FPS));assert_no_character_overlap(chars);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'shot_{i:02d}.png');print('RENDER PREVIEW',i,preview[i],flush=True);bpy.ops.render.render(write_still=True)
else:
 start=(args.chunk-1)*END//20+1 if args.chunk else 1;end=args.chunk*END//20 if args.chunk else END
 for f in range(start,end+1):s.frame_set(f);assert_no_character_overlap(chars);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
