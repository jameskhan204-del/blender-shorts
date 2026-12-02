import bpy, math, os, sys, json, time, random, argparse
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(9)
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
# Backward-compatible positional invocations, plus explicit automation flags.
if argv and argv[0] in ('preview','full'):
 legacy_mode=argv.pop(0);legacy_chunk=argv.pop(0) if argv and not argv[0].startswith('--') else None
 argv=['--mode',legacy_mode]+(['--chunk',legacy_chunk] if legacy_chunk else [])+argv
parser=argparse.ArgumentParser(description='Cycles story renderer')
parser.add_argument('--mode',choices=['preview','full'],default='preview')
parser.add_argument('--device',choices=['auto','gpu','cpu'],default='auto')
parser.add_argument('--chunk',type=int,choices=range(1,17),default=None)
parser.add_argument('--output-dir',default='build')
parser.add_argument('--require-gpu',action='store_true',help='Fail so the orchestration can fall back instead of rendering on Kaggle CPU')
parser.add_argument('--validate-only',action='store_true',help='Build the scene and report configuration without rendering')
args=parser.parse_args(argv);mode=args.mode;output_dir=os.path.abspath(args.output_dir)
DURATION=41.325714; FPS=24; END=int(round(float(DURATION)*24))
s=bpy.context.scene;s.frame_start=1;s.frame_end=END;s.render.fps=FPS;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=50 if mode=='preview' else 100
s.render.engine='CYCLES'
def choose_device(request,backends=('OPTIX','CUDA')):
 if request=='cpu':return None
 prefs=bpy.context.preferences.addons['cycles'].preferences
 for backend in backends:
  try:
   prefs.compute_device_type=backend;prefs.get_devices()
   devices=[d for d in prefs.devices if d.type==backend]
   if devices:
    selected_id=devices[0].id
    for d in prefs.devices:d.use=(d.type==backend and d.id==selected_id)
    print('CYCLES_GPU_BACKEND',backend,'selected_devices',1,'available_devices',len(devices),flush=True)
    return backend
  except Exception as exc:print('GPU backend unavailable:',backend,str(exc),flush=True)
 return None
backend=choose_device(args.device)
if args.require_gpu and not backend:raise RuntimeError('No OPTIX or CUDA GPU detected; orchestration should use CPU fallback')
s.cycles.device='GPU' if backend else 'CPU'
s.cycles.samples=(6 if mode=='preview' else 12) if backend else (3 if mode=='preview' else 6)
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.04 if backend else (.08 if mode=='preview' else .05)
s.cycles.max_bounces=2 if backend else 1;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1 if backend else 0;s.cycles.transmission_bounces=2
s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_input_passes='RGB_ALBEDO';s.render.use_persistent_data=True
print('RENDER_CONFIGURATION',mode,s.cycles.device,'samples',s.cycles.samples,'resolution_percent',s.render.resolution_percentage,flush=True)
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';s.view_settings.exposure=.05
s.render.image_settings.file_format='PNG';s.render.film_transparent=False
world=bpy.data.worlds.new('Golden hour sky gradient');s.world=world;world.use_nodes=True
n=world.node_tree.nodes;l=world.node_tree.links;n.clear();out=n.new('ShaderNodeOutputWorld');bg=n.new('ShaderNodeBackground');bg.inputs['Strength'].default_value=.9;coord=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');l.new(coord.outputs['Normal'],sep.inputs[0]);invert=n.new('ShaderNodeMath');invert.operation='MULTIPLY';invert.inputs[1].default_value=-1;l.new(sep.outputs['Z'],invert.inputs[0]);mapping=n.new('ShaderNodeMapRange');mapping.inputs['From Min'].default_value=-.05;mapping.inputs['From Max'].default_value=.75;l.new(invert.outputs[0],mapping.inputs['Value']);r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.30;r.color_ramp.elements[0].color=(1,.76,.48,1);r.color_ramp.elements[1].position=.78;r.color_ramp.elements[1].color=(.16,.56,1,1);l.new(mapping.outputs['Result'],r.inputs[0]);l.new(r.outputs[0],bg.inputs['Color']);l.new(bg.outputs[0],out.inputs['Surface'])
def mat(name,color,metal=0,rough=.65,emit=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
 if emit:p.inputs['Emission Color'].default_value=(*color,1);p.inputs['Emission Strength'].default_value=emit
 return m
def image_mat(name,path,alpha=False):
 m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');i=n.new('ShaderNodeTexImage');i.image=bpy.data.images.load(os.path.abspath(path),check_existing=True);l.new(i.outputs['Color'],p.inputs['Base Color'])
 if alpha:l.new(i.outputs['Alpha'],p.inputs['Alpha']);m.surface_render_method='DITHERED'
 return m
M={k:mat(k,c) for k,c in {'skin':(.96,.66,.43),'hair':(.12,.065,.035),'dark':(.025,.035,.05),'white':(.74,.74,.70),'grass':(.25,.53,.21),'road':(.12,.14,.16),'roof':(.48,.18,.12),'wall':(.72,.70,.62),'glass':(.06,.5,.39),'silver':(.58,.64,.65),'red':(.8,.035,.045),'navy':(.025,.09,.24),'wood':(.35,.17,.07),'gold':(1,.65,.08),'tile':(.56,.75,.75)}.items()}
for k in ['hero_jacket','hero_denim','mom_cardigan','boss_suit','mayor_suit','worker_suit','guard_suit']:
 M[k]=image_mat(k,'tex/'+k+'.png')
 n=M[k].node_tree.nodes;l=M[k].node_tree.links;p=n.get('Principled BSDF');noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=120;noise.inputs['Detail'].default_value=3;b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.13;b.inputs['Distance'].default_value=.012;l.new(noise.outputs['Fac'],b.inputs['Height']);l.new(b.outputs[0],p.inputs['Normal'])
faces=[line.strip().split(' ',1)[1] for line in open('tex/face_manifest.txt') if line.strip()]
for k in faces:M[k]=image_mat(k,'tex/'+k+'.png',True)
M['jetblack']=mat('jet black hair',(.012,.012,.016));M['brown']=mat('warm brown hair',(.17,.07,.032));M['blonde']=mat('boss blond hair',(.7,.47,.12));M['gray']=mat('silver grey hair',(.35,.36,.37));M['trouser']=mat('warm brown trousers',(.19,.12,.08));M['yellow']=mat('road markings',(.70,.48,.06));M['brick']=mat('mortar red brick',(.42,.12,.08));M['cream']=mat('clinic warm cream',(.72,.68,.57));M['metal']=mat('metal',(.36,.42,.45),.6)
M['glowgreen']=mat('green neon',(0.03,.85,.26),emit=2);M['glowred']=mat('red neon',(1,.03,.02),emit=2);M['gloworange']=mat('orange neon',(1,.3,.01),emit=2);M['cloud']=mat('cloud',(.9,.97,1))
# Procedural subtle surface detail: noise + wave + brick drive bump on set materials.
for key in ['grass','tile','road','wall']:
 m=M[key];n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=45;brick=n.new('ShaderNodeTexBrick');brick.inputs['Scale'].default_value=5;wave=n.new('ShaderNodeTexWave');wave.inputs['Scale'].default_value=4;mix=n.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.2;l.new(noise.outputs['Fac'],mix.inputs[1]);l.new(brick.outputs['Fac'],mix.inputs[2]);b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=.08;b.inputs['Distance'].default_value=.025;l.new(mix.outputs[0],b.inputs['Height']);l.new(b.outputs[0],p.inputs['Normal'])
def cube(name,loc,dim,material,bev=.025):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=bpy.context.object;o.name=name;o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if bev:
  mod=o.modifiers.new('soft chamfer','BEVEL');mod.width=bev;mod.segments=2;o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 o.data.materials.append(material);return o
def cyl(name,loc,rad,depth,material,verts=24):
 bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=rad,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(material);bpy.ops.object.shade_smooth();mod=o.modifiers.new('beveled rims','BEVEL');mod.width=.055;mod.segments=2;o.modifiers.new('normals','WEIGHTED_NORMAL');return o
def text(body,loc,size,material,align='CENTER'):
 cu=bpy.data.curves.new('sign letters','FONT');cu.body=body;cu.align_x=align;cu.align_y='CENTER';cu.size=size;cu.extrude=.002;o=bpy.data.objects.new(body,cu);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(math.pi/2,0,0);cu.materials.append(material);return o
def plane(name,loc,dim,material):
 bpy.ops.mesh.primitive_plane_add(size=1,location=loc,rotation=(math.pi/2,0,0));o=bpy.context.object;o.name=name;o.scale=(dim[0],dim[2],1);o.data.materials.append(material);return o
def sun():
 bpy.ops.object.light_add(type='SUN',location=(0,0,12));o=bpy.context.object;o.data.energy=3.8;o.data.color=(1,.65,.37);o.rotation_euler=(math.radians(66),0,math.radians(-35));o.data.angle=math.radians(1.2)
sun()
def tree(x,y,z=0):
 cyl('tree trunk',(x,y,z+1),.18,2,M['wood'],12)
 for dx,dy,dz in [(-.55,0,2.4),(.45,0,2.5),(0,.35,3),(0,-.35,2.7)]:
  bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=.9,location=(x+dx,y+dy,z+dz));bpy.context.object.data.materials.append(M['grass'])
def make_character(name,x,y,z,body='hero_jacket',pants='hero_denim',expression='neutral_smile',hair='jetblack',scale=1):
 root=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(root);root.location=(x,y,z);root.scale=(scale,)*3
 costumes={'hoodie':'hero_jacket','jeans':'hero_denim','cardigan':'mom_cardigan','suit':'boss_suit','coveralls':'worker_suit','navy':'guard_suit'}
 body=costumes.get(body,body);pants=costumes.get(pants,pants)
 if 'Mom' in name:body='mom_cardigan';pants='trouser';hair='brown'
 if 'Rich boss' in name:body='boss_suit';pants='dark';hair='blonde'
 if 'Mayor' in name:body='mayor_suit';pants='navy';hair='gray'
 if 'Guard' in name:body='guard_suit';pants='navy';hair='dark'
 if 'NPC' in name:hair='dark' if hair=='jetblack' else hair
 def part(o):o.parent=root;return o
 base=M['dark'] if body in ('hero_jacket','boss_suit','mayor_suit') else M['wall']
 part(cube(name+' torso',(0,0,1.25),(.95,.46,1.06),base));part(plane(name+' printed jacket',(0,-.234,1.25),(.94,.01,1.05),M[body]))
 for sx in [-1,1]:
  sleeve=M['dark'] if body=='hero_jacket' else M['navy'] if body in ('mayor_suit','guard_suit') else M['grass'] if body=='mom_cardigan' else M['dark'] if body=='boss_suit' else M['tile']
  arm=part(cube(name+' arm',(sx*.65,0,1.27),(.31,.4,.92),sleeve));arm.rotation_euler[1]=sx*.10
  part(cube(name+' hand',(sx*.69,0,.77),(.3,.4,.23),M['skin']));leg=part(cube(name+' leg',(sx*.25,0,.38),(.45,.43,.75),M['dark'] if pants=='hero_denim' else M[pants]));part(cube(name+' shoe',(sx*.25,-.07,.085),(.46,.6,.17),M['dark']))
  if pants=='hero_denim':part(plane(name+' distressed denim print',(sx*.25,-.219,.4),(.44,.01,.71),M['hero_denim']))
 if body=='hero_jacket':
  for zz in [.95,1.04,1.13,1.22]:part(cube(name+' right forearm bandage',(-.65,-.003,zz),(.325,.415,.075),M['white'],.009))
 part(cyl(name+' 24-sided smooth head',(0,0,2.11),.40,.62,M['skin'],24))
 expressions={'happy_wide':'happy_blush','worried_glossy':'worried_frown','zombie_tired':'dizzy_spiral','smug_grin':'cocky_grin','shock_open':'surprised_gasp','sleeping_zzz':'peaceful_sleeping'}
 expression=expressions.get(expression,expression)
 face=part(plane('face.'+expression,(0,-.402,2.11),(.68,.001,.68),M[expression]));face['expression']=expression
 if hair=='jetblack':
  # Swept tapered locks and asymmetrical bangs derived from hero reference.
  for j in range(13):
   ang=2*math.pi*j/13;rx=.31*math.cos(ang);ry=.25*math.sin(ang);bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.14,radius2=.015,depth=.48,location=(rx,ry,2.53+(.06 if j%3 else 0)));o=bpy.context.object;o.name=name+' swept spiky hair';o.data.materials.append(M[hair]);o.rotation_euler=(.65*math.sin(ang),-.65*math.cos(ang),ang);part(o)
  for j in range(5):
   xx=(j-2)*.13;bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.12,radius2=.02,depth=.34,location=(xx,-.31,2.38));o=bpy.context.object;o.name=name+' choppy fringe';o.rotation_euler[0]=math.pi; o.data.materials.append(M[hair]);part(o)
 else:
  part(cube(name+' hair cap',(0,0,2.49),(.71,.59,.18),M[hair],.08))
  if hair=='brown':part(cube(name+' hair bun',(0,.28,2.46),(.33,.3,.3),M[hair],.12))
 return root
def swap_faces(root, schedule):
 first=next(o for o in root.children if o.name.startswith('face.')); orig=first['expression']; names={e for _,e in schedule};names.add(orig); planes={orig:first}
 for e in names-{orig}:
  o=plane('face.'+e,(0,-.402,2.11),(.68,.001,.68),M[e]);o.parent=root;planes[e]=o
 for e,o in planes.items():
  for t,active in [(0,orig)]+schedule:
   o.hide_render=e!=active;o.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Every Lie Shrinks You: three separate school sets. Each floor is modeled in 3D.
def aim_character_at(char,target_xyz):
 d=Vector(target_xyz)-char.location;char.rotation_euler[2]=math.atan2(d.x,-d.y);return char
def line3(name,a,b,radius,material):
 mid=(Vector(a)+Vector(b))/2;d=Vector(b)-Vector(a);o=cyl(name,mid,radius,d.length,material,12);o.rotation_euler=d.to_track_quat('Z','Y').to_euler();return o
M['paper']=mat('ivory paper',(.73,.73,.69));M['chalk']=mat('chalkboard green',(.045,.17,.12));M['burgundy']=mat('burgundy tie',(.34,.02,.045));M['curtain']=mat('red theater velvet',(.49,.025,.035));M['blazer']=mat('navy blazer cloth',(.025,.06,.15));M['plaster']=mat('warm school plaster',(.56,.59,.57));M['floor']=mat('matte floor tile',(.32,.35,.36));M['mahogany']=mat('mahogany',(.27,.10,.055));M['chrome']=mat('microphone chrome',(.55,.59,.62),metal=.8,rough=.23)
def room(cx,cy,w=17,d=16,ht=6):
 cube('floor',(cx,cy,-.10),(w,d,.2),M['floor']);cube('rear wall',(cx,cy+d/2,ht/2),(w,.24,ht),M['plaster']);cube('left wall',(cx-w/2,cy,ht/2),(.24,d,ht),M['plaster']);cube('right wall',(cx+w/2,cy,ht/2),(.24,d,ht),M['plaster']);cube('ceiling',(cx,cy,ht),(w,d,.2),M['white'])
 for i in [-3,1,5]:
  bpy.ops.object.light_add(type='AREA',location=(cx,cy+i,ht-.3));l=bpy.context.object;l.name='ceiling softbox';l.data.energy=550;l.data.shape='DISK';l.data.size=5
 for x in [cx-w/2+.16,cx+w/2-.16]:cube('wall baseboard',(x,cy,.15),(.12,d,.3),M['white'])
def actor(name,pos,body='hero_jacket',pants='hero_denim',expression='neutral_smile',hair='jetblack',scale=1,target=None):
 a=make_character(name,*pos,body=body,pants=pants,expression=expression,hair=hair,scale=scale);aim_character_at(a,target or (pos[0],pos[1]-4,0));return a
def desk(x,y,z=0):
 cube('desk top',(x,y,z+1.05),(1.3,.8,.12),M['wood']);
 for dx in [-.5,.5]:
  for dy in [-.3,.3]:cube('desk leg',(x+dx,y+dy,z+.52),(.07,.07,1.04),M['metal'])
 cube('answer sheet',(x,y,z+1.12),(.52,.38,.012),M['paper'],.002);line3('pencil',(x-.25,y-.15,z+1.14),(x+.26,y+.03,z+1.14),.018,M['gold'])
def glasses(a):
 for x in [-.18,.18]:
  o=cube('principal spectacle rim',(x,-.425,2.14),(.29,.035,.20),M['dark'],.02);o.parent=a
  o=cube('principal spectacle lens',(x,-.447,2.14),(.24,.015,.15),M['glass'],.01);o.parent=a
 o=cube('spectacle bridge',(0,-.45,2.14),(.10,.02,.025),M['metal'],.005);o.parent=a
 o=cube('burgundy tie',(0,-.247,1.31),(.12,.025,.48),M['burgundy'],.008);o.parent=a
# corridor
room(0,0)
for side in [-1,1]:
 for y in [-5,-3.65,-2.3,-.95,.4,1.75,3.1,4.45,5.8]:
  x=side*7.95;cube('school locker',(x,y,1.75),(.55,1.18,3.25),M['navy'],.03)
  for z in [2.8,2.9,3.0]:cube('locker vent',(x-side*.29,y,z),(.025,.58,.025),M['silver'],.003)
  cube('locker handle',(x-side*.30,y-.35,1.55),(.05,.07,.3),M['silver'],.01)
cube('corridor end door',(0,7.85,1.6),(2,.12,3.2),M['wood']);cube('door glass',(0,7.75,2.1),(.7,.04,1.05),M['glass'])
hc=actor('HERO hallway',(1.1,1,0),scale=1.22,target=(-1,2,0));sc=actor('Sneaky hallway',(-1,2,0),body='guard_suit',pants='navy',hair='blonde',expression='evil_scheming',target=(1,1,0))
for t,scal in [(0,1),(2.8,1),(3.2,.88)]:
 sc.scale=(scal,)*3;sc.keyframe_insert('scale',frame=max(1,round(t*FPS)))
# exam classroom, and principal office offset in y but both at x=90
room(90,0)
cube('chalkboard',(90,7.72,3.1),(7,.10,2.4),M['chalk']);text('FINAL EXAM',(90,7.63,3.4),.35,M['white'])
for x in [86,90,94]:
 for y in [-3,1,4]:desk(x,y)
for x in [85,95]:cube('classroom tall window',(x,7.72,3), (2,.08,2.3),M['glass'])
hclass=actor('HERO classroom',(88,-1,0),scale=1.22,target=(90,1,0));sclass=actor('Sneaky classroom',(91,1,0),body='guard_suit',pants='navy',hair='blonde',expression='evil_scheming',target=(90,4,0))
room(90,25)
cube('principal mahogany desk',(90,28,1),(3,1.25,.18),M['mahogany']);cube('desk pedestal',(90,28,.5),(2,.8,1),M['mahogany']);cube('office papers',(90,27.95,1.1),(.8,.6,.05),M['paper'])
for x in [87,90,93]:
 cube('framed diploma',(x,32.84,3.45),(1.65,.09,1.2),M['mahogany']);cube('diploma certificate',(x,32.78,3.45),(1.45,.03,1),M['paper']);text('DIPLOMA',(x,32.74,3.48),.16,M['dark'])
hof=actor('HERO office',(88,24,0),scale=1.22,target=(90,28,0));sof=actor('Sneaky office',(91,24,0),body='guard_suit',pants='navy',hair='blonde',expression='nervous_sweat',target=(90,28,0));principal=actor('Principal office',(90,29.7,0),body='boss_suit',pants='dark',hair='gray',expression='skeptical_frown',target=(91,24,0));glasses(principal)
# Scale body while keeping a separate outer blazer with oversized sleeves.
for t,scale in [(0,1),(16.88,1),(17.35,.88)]:
 sof.scale=(scale,)*3;sof.keyframe_insert('scale',frame=max(1,round(t*FPS)))
for side in [-1,1]:
 sleeve=cube('oversized blazer sleeve',(91+side*.63,24,1.04),(.37,.43,1.25),M['blazer']);
 for t,scal in [(0,1),(16.88,1),(17.35,.90)]:sleeve.scale=(scal,scal,scal);sleeve.keyframe_insert('scale',frame=max(1,round(t*FPS)))
# auditorium: raised platform, red curtain and mic
room(180,0,w=22,d=20,ht=8)
cube('wood stage',(180,5,.4),(18,6,.8),M['wood']);cube('stage back wall',(180,9.85,4),(21,.15,8),M['dark'])
for x in [171,172,173,187,188,189]:cube('red curtain folds',(x,9.55,4),(1.25,.45,8),M['curtain'],.12)
for i in range(4):cube('stage stair',(180,1.3+i*.32,(i+1)*.1),(3,1,.2*(i+1)),M['wood'])
line3('chrome microphone stand',(180,4,.8),(180,4,2.8),.035,M['chrome']);cyl('microphone base',(180,4,.84),.35,.08,M['dark']);mic=cyl('microphone head',(180,4,2.91),.11,.27,M['chrome'])
bpy.ops.object.light_add(type='SPOT',location=(180,3,7.5));spot=bpy.context.object;spot.data.energy=1100;spot.data.spot_size=math.radians(55);spot.rotation_euler=(0,0,0)
ha=actor('HERO auditorium',(176.8,4,.8),scale=1.22,target=(181,5,.8));sa=actor('Sneaky auditorium',(181,5,.8),body='guard_suit',pants='navy',hair='blonde',expression='nervous_sweat',target=(176.8,4,.8));pa=actor('Principal auditorium',(184,5,.8),body='boss_suit',pants='dark',hair='gray',expression='neutral_smile',target=(176.8,4,.8));glasses(pa)
for t,scale in [(0,.88),(28.57,.88),(28.78,.65),(31.21,.65),(31.42,.42),(33.59,.42),(34.67,.28)]:
 sa.scale=(scale,)*3;sa.keyframe_insert('scale',frame=max(1,round(t*FPS)))
# Oversized garment stays independently sized as body shrinks; cloth-like folds are staged around him.
for side in [-1,1]:
 cuff=cube('hanging blazer cuff',(181+side*.57,5,1.72),(.32,.45,1.05),M['blazer'])
 for t,body,cloth in [(0,.88,.88),(28.57,.88,.88),(28.78,.65,.75),(31.21,.65,.75),(31.42,.42,.52),(34.67,.28,.35)]:
  cuff.location=(181+side*.65*body,5,.8+1.05*body);cuff.scale=(cloth,cloth,cloth)
  cuff.keyframe_insert('location',frame=max(1,round(t*FPS)));cuff.keyframe_insert('scale',frame=max(1,round(t*FPS)))
for j in range(5):
 o=cube('collapsed cloth fold',(181+(j-2)*.32,5,.86),(.42,1.05,.12+j*.025),M['blazer'],.08)
 for t,hide in [(0,True),(34.67,False)]:o.hide_render=hide;o.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Twelve distinct seated crowd members spaced apart.
for i in range(12):
 x=174+(i%6)*2.4;y=-7+(i//6)*2.1
 cube('auditorium seat',(x,y,.48),(1,.8,.95),M['curtain']);person=actor('student %02d'%i,(x,y,.48),body='worker_suit',pants='navy',hair='brown' if i%2 else 'dark',expression='surprised_gasp',scale=.65,target=(180,5,.8))
# The principal approaches to clear the hero's name during the closing shot.
for t,pos in [(38.73,(184,5,.8)),(40.1,(178.65,5,.8))]:
 pa.location=pos;pa.keyframe_insert('location',frame=round(t*FPS))
# Linear transforms keep motion consistent inside a shot.
for ob in [sof,sa,pa]:
 if ob.animation_data and ob.animation_data.action:
  for fc in ob.animation_data.action.fcurves:
   for k in fc.keyframe_points:k.interpolation='LINEAR'
# Closing contact: independent posed arms connect the two actors at frame 962.
s.frame_set(round(40.1*FPS));bpy.context.view_layer.update()
hero_shoulder=ha.matrix_world @ Vector((-.60,0,1.48));principal_shoulder=pa.matrix_world @ Vector((.60,0,1.48))
meeting=(ha.location+pa.location)*.5;meeting.z=1.90
for who,side in [(ha,-1),(pa,1)]:
 for ob in who.children:
  if (' arm' in ob.name or ' hand' in ob.name) and (ob.location.x*side>0):
   for f,hide in [(1,False),(round(40.1*FPS)-1,False),(round(40.1*FPS),True)]:ob.hide_render=hide;ob.keyframe_insert('hide_render',frame=f)
for name,a,material in [('hero handshake arm',hero_shoulder,M['dark']),('principal handshake arm',principal_shoulder,M['dark'])]:
 ob=line3(name,a,meeting,.14,material)
 for f,hide in [(1,True),(round(40.1*FPS)-1,True),(round(40.1*FPS),False)]:ob.hide_render=hide;ob.keyframe_insert('hide_render',frame=f)
hand=cube('handshake joined hands',meeting,(.30,.30,.22),M['skin'],.04)
for f,hide in [(1,True),(round(40.1*FPS)-1,True),(round(40.1*FPS),False)]:hand.hide_render=hide;hand.keyframe_insert('hide_render',frame=f)
s.frame_set(1)
# Words define cuts. At adjacent boundaries a constant segment creates a hard cut.
starts=[0,6.92,11.5,14.86,16.88,18.66,21.82,24.29,27.11,29.33,31.97,36.37,38.73]
# (camera location, target, lens, roll, azimuth descriptive)
shots=[((-3,-4,.35),(-1,2,1.5),24,0,0),((4,-4,.7),(1.1,1,1.8),35,0,90),((87,-3,2.4),(90,1,1.4),35,0,180),((94,21,1),(90,28,1.9),35,0,270),((95,24,1.7),(91,24,1.2),50,0,0),((92,26,1.5),(91,24,1.05),65,0,90),((183,0,2),(180,4,2),28,0,180),((178.3,-8.5,7.2),(180,-5,1),24,0,270),((179.1,4.45,2.5),(181,5,2.5),65,0,0),((182,2,2.5),(181,5,1.9),28,18,90),((178.5,3.5,2.5),(181,5,1.7),50,0,180),((184,6,1.1),(181,5,1.1),35,0,270),((183,-3,1.3),(177.7,4.5,2.15),28,0,0)]
camdata=bpy.data.cameras.new('story camera');cam=bpy.data.objects.new('story camera',camdata);bpy.context.collection.objects.link(cam);s.camera=cam
plan=[]
for i,(pos,target,lens,roll,az) in enumerate(shots):
 start=max(1,round(starts[i]*FPS));end=round(starts[i+1]*FPS)-1 if i<12 else END
 for f,move in [(start,0),(end,.23)]:
  cam.location=(pos[0]+move,pos[1],pos[2]);cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.rotation_euler.rotate_axis('Z',math.radians(roll));cam.data.lens=lens
  cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f);cam.data.keyframe_insert('lens',frame=f)
 plan.append({'start':starts[i],'start_frame':start,'end_frame':end,'azimuth_deg':math.degrees(math.atan2(pos[0]-target[0],pos[1]-target[1])),'camera':list(pos),'target':list(target),'focal':lens,'roll_deg':roll})
for ac in (cam.animation_data.action,cam.data.animation_data.action):
 for fc in ac.fcurves:
  for k in fc.keyframe_points:k.interpolation='CONSTANT' if round(k.co.x) in {x['end_frame'] for x in plan} else 'LINEAR'
preview=[1.5,4.9,8.8,12.9,15.5,17.15,19.8,22.9,25.3,27.7,28.8,30,31.5,32.6,34.9,36.9,38.2,40.2]
os.makedirs(output_dir,exist_ok=True)
if args.validate_only:
 print('SCENE_VALIDATED_WITHOUT_RENDER',flush=True);sys.exit(0)
if mode=='preview':
 indices=[int(os.environ['PREVIEW_INDEX'])] if 'PREVIEW_INDEX' in os.environ else list(range(min(len(preview),int(os.environ.get('PREVIEW_LIMIT','18')))))
 if args.chunk is not None:indices=[i for i in indices if i%16==args.chunk-1]
 for i in indices:
  t=preview[i];s.frame_set(min(END,max(1,round(t*FPS))));s.render.filepath=os.path.join(output_dir,f'shot_{i:02d}.png');print('RENDER',i,t,flush=True);bpy.ops.render.render(write_still=True)
 json.dump(preview,open(os.path.join(output_dir,'preview_times.json'),'w'))
else:
 start=(args.chunk-1)*END//16+1 if args.chunk else 1;stop=args.chunk*END//16 if args.chunk else END
 for f in range(start,stop+1):s.frame_set(f);s.render.filepath=os.path.join(output_dir,f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
