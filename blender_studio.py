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
parser.add_argument('--chunk',type=int,choices=range(1,21),default=None)
parser.add_argument('--output-dir',default='build')
parser.add_argument('--require-gpu',action='store_true',help='Fail so the orchestration can fall back instead of rendering on Kaggle CPU')
parser.add_argument('--validate-only',action='store_true',help='Build the scene and report configuration without rendering')
parser.add_argument('--audit-overlap',action='store_true',help='Check mesh intersections at preview frames without rendering')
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
s.cycles.samples=(6 if mode=='preview' else 12) if backend else (3 if mode=='preview' else 4)
s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.04 if backend else (.08 if mode=='preview' else .05)
s.cycles.max_bounces=2;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.transmission_bounces=2
s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_input_passes='RGB_ALBEDO';s.render.use_persistent_data=False;s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH'
print('RENDER_CONFIGURATION',mode,s.cycles.device,'samples',s.cycles.samples,'resolution_percent',s.render.resolution_percentage,flush=True)
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';s.view_settings.exposure=-.05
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
M={k:mat(k,c) for k,c in {'skin':(.80,.38,.18),'hair':(.12,.065,.035),'dark':(.025,.035,.05),'white':(.74,.74,.70),'grass':(.25,.53,.21),'road':(.12,.14,.16),'roof':(.48,.18,.12),'wall':(.72,.70,.62),'glass':(.06,.5,.39),'silver':(.58,.64,.65),'red':(.8,.035,.045),'navy':(.025,.09,.24),'wood':(.35,.17,.07),'gold':(1,.65,.08),'tile':(.56,.75,.75)}.items()}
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
  mod=o.modifiers.new('soft chamfer','BEVEL');mod.width=bev;mod.segments=1;mod.use_clamp_overlap=True;bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=mod.name);o.modifiers.new('weighted normals','WEIGHTED_NORMAL')
 o.data.materials.append(material);return o
def cyl(name,loc,rad,depth,material,verts=24):
 bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=rad,depth=depth,location=loc);o=bpy.context.object;o.name=name;o.data.materials.append(material);bpy.ops.object.shade_smooth();mod=o.modifiers.new('beveled rims','BEVEL');mod.width=.055;mod.segments=1;mod.use_clamp_overlap=True;bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier=mod.name);o.modifiers.new('normals','WEIGHTED_NORMAL');return o
def text(body,loc,size,material,align='CENTER'):
 cu=bpy.data.curves.new('sign letters','FONT');cu.body=body;cu.align_x=align;cu.align_y='CENTER';cu.size=size;cu.extrude=.002;o=bpy.data.objects.new(body,cu);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(math.pi/2,0,0);cu.materials.append(material);return o
def plane(name,loc,dim,material):
 bpy.ops.mesh.primitive_plane_add(size=1,location=loc,rotation=(math.pi/2,0,0));o=bpy.context.object;o.name=name;o.scale=(dim[0],dim[2],1);o.data.materials.append(material);return o
# Warm color palette, studio lighting, and anatomically grounded R6 components.
M['skin1']=mat('warm honey skin',(.80,.38,.18));M['skin2']=mat('warm tan skin',(.70,.30,.12));M['skin3']=mat('warm brown skin',(.39,.15,.055))
M['paper']=mat('paper',(.73,.71,.63));M['chalk']=mat('deep chalkboard',(.035,.16,.10));M['burgundy']=mat('burgundy tie',(.35,.015,.035));M['curtain']=mat('velvet red',(.52,.025,.035));M['blazer']=mat('navy blazer',(.035,.09,.23));M['plaster']=mat('warm peach plaster',(.73,.52,.32));M['floor']=mat('warm ivory tiles',(.57,.44,.32));M['mahogany']=mat('mahogany',(.33,.105,.035));M['chrome']=mat('chrome',(.55,.58,.60),metal=.8,rough=.22);M['lockerred']=mat('locker red',(.63,.045,.035));M['window']=mat('warm sky windows',(.38,.57,.67),rough=.3,emit=.35);M['pop']=mat('glowing aqua',(.05,.72,.78),emit=3)
world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.48
bpy.ops.object.light_add(type='SUN',location=(0,0,10));sun=bpy.context.object;sun.name='golden hour sun';sun.data.energy=1.7;sun.data.color=(1,.76,.48);sun.data.angle=math.radians(7);sun.rotation_euler=(math.radians(24),math.radians(-28),math.radians(-25))
def line3(name,a,b,radius,material):
 a,b=Vector(a),Vector(b);d=b-a;o=cyl(name,(a+b)/2,radius,d.length,material,16);o.rotation_euler=d.to_track_quat('Z','Y').to_euler();return o
def text(body,loc,size,material,align='CENTER'):
 cu=bpy.data.curves.new('letters','FONT');cu.body=body;cu.align_x=align;cu.align_y='CENTER';cu.size=size;cu.extrude=.004;o=bpy.data.objects.new(body,cu);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(math.pi/2,0,0);cu.materials.append(material);return o
def empty(name,loc,parent=None):
 o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.location=loc;o.parent=parent;return o
def part(root,o):o.parent=root;return o
def face_obj(root,expression):
 # The decal stays 2 mm in front of the tangent of the cylinder.
 o=part(root,plane('face.'+expression,(0,-.322,2.31),(.56,.001,.52),M[expression]));o['expression']=expression;return o
def make_character(name,x,y,z,body='hero_jacket',pants='hero_denim',expression='neutral_smile',hair='jetblack',scale=1,skin='skin1',seated=False):
 root=empty(name,(x,y,z));root.scale=(scale,)*3;root['ground_z']=z;root['character']=True
 costume=M['dark'] if body in ('hero_jacket','boss_suit') else M['blazer'] if body=='guard_suit' else M['tile'];sk=M[skin]
 torso=empty(name+' torso pivot',(0,0,1),root)
 part(torso,cube(name+' torso',(0,0,.5),(1,.5,1),costume,.03))
 part(torso,plane(name+' shirt artwork',(0,-.253,.5),(.96,.001,.98),M[body]))
 if body in ('hero_jacket','boss_suit','guard_suit'):
  for side in (-1,1):
   lap=part(torso,cube(name+' 3D lapel',(side*.21,-.270,.76),(.18,.04,.43),M['white'] if body=='hero_jacket' else M['blazer'] if body=='guard_suit' else M['dark'],.012));lap.rotation_euler[1]=side*math.radians(25)
  part(torso,cube(name+' 3D tie',(0,-.275,.55),(.10,.035,.48),M['burgundy'] if body=='boss_suit' else M['dark'],.009))
 arms=[]
 for side in (-1,1):
  arm=empty(name+(' right arm pivot' if side<0 else ' left arm pivot'),(side*.74,0,1.99),root);arms.append(arm)
  part(arm,cube(name+' arm sleeve',(0,0,-.39),(.48,.5,.78),costume,.03))
  part(arm,cube(name+' hand',(0,0,-.89),(.48,.5,.22),sk,.03))
  part(arm,cube(name+' cuff seam',(0,0,-.76),(.49,.51,.035),M['white'] if body=='hero_jacket' else M['blazer'],.01))
  if body=='hero_jacket' and side<0:
   for zz in (-.57,-.63,-.69,-.75):part(arm,cube(name+' forearm bandage',(0,-.007,zz),(.50,.52,.045),M['white'],.008))
  leg=empty(name+' leg pivot',(side*.25,0,1),root)
  if seated:
   part(leg,cube(name+' seated thigh',(0,-.28,-.36),(.48,.65,.42),M['dark'],.03));part(leg,cube(name+' seated shin',(0,-.52,-.66),(.48,.45,.65),M['dark'],.03))
   part(leg,cube(name+' sneaker sole',(0,-.57,-.94),(.48,.65,.12),M['white'],.03))
  else:
   part(leg,cube(name+' R6 leg',(0,0,-.5),(.48,.5,1),M['dark'] if pants=='hero_denim' else M.get(pants,M['navy']),.03))
   part(leg,cube(name+' sneaker sole',(0,-.04,-.94),(.48,.58,.12),M['white'],.03))
   if pants=='hero_denim':part(leg,plane(name+' denim print',(0,-.253,-.50),(.46,.001,.88),M['hero_denim']))
 head=empty(name+' head pivot',(0,0,0),root)
 part(head,cyl(name+' head',(0,0,2.31),.32,.62,sk,32));face_obj(head,expression)
 # Connected hair cap and sculpted thick locks, attached to a single head pivot.
 part(head,cyl(name+' rounded hair base',(0,0,2.61),.325,.20,M[hair],32))
 for j in range(8):
  a=math.tau*j/8;xx=.25*math.cos(a);yy=.25*math.sin(a)
  bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,radius=1,location=(xx,yy,2.66));o=bpy.context.object;o.name=name+' sculpted hair lock';o.scale=(.16,.15,.22 if hair=='jetblack' else .14);o.rotation_euler[1]=.25*math.cos(a);o.data.materials.append(M[hair]);part(head,o)
 if hair=='jetblack':
  for j in range(5):
   a=math.tau*j/5;bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.14,radius2=.015,depth=.38,location=(.16*math.cos(a),.16*math.sin(a),2.82));o=bpy.context.object;o.name=name+' integrated hair spike';o.data.materials.append(M[hair]);o.rotation_euler=(.3*math.sin(a),-.3*math.cos(a),0);part(head,o)
 root['right_arm']=arms[0].name;root['left_arm']=arms[1].name;root['head_pivot']=head.name;root['torso_pivot']=torso.name
 return root
def aim_character_at(char,target_xyz):
 d=Vector(target_xyz)-char.location;char.rotation_euler[2]=math.atan2(d.x,-d.y);return char
def actor(name,pos,**kw):
 target=kw.pop('target',(pos[0],pos[1]-4,pos[2]));a=make_character(name,*pos,**kw);aim_character_at(a,target);return a
def arm_pose(char,side,t,rx=0,ry=0,rz=0):
 a=bpy.data.objects[char['right_arm' if side=='right' else 'left_arm']];a.rotation_euler=(math.radians(rx),math.radians(ry),math.radians(rz));a.keyframe_insert('rotation_euler',frame=max(1,round(t*FPS)))
def key_scale(char,keys):
 for t,scale in keys:char.scale=(scale,)*3;char.keyframe_insert('scale',frame=max(1,round(t*FPS)))
def pose_head(char,keys):
 head=bpy.data.objects[char['head_pivot']]
 for t,angle in keys:head.rotation_euler[2]=math.radians(angle);head.keyframe_insert('rotation_euler',index=2,frame=max(1,round(t*FPS)))
def light(loc,energy=650,size=4,color=(1,.66,.40)):
 bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=energy;o.data.color=color;o.data.shape='DISK';o.data.size=size;return o
def room(cx,cy,w=16,d=16,ht=6):
 cube('tile floor',(cx,cy,-.1),(w,d,.2),M['floor']);cube('rear wall',(cx,cy+d/2,ht/2),(w,.2,ht),M['plaster']);cube('left wall',(cx-w/2,cy,ht/2),(.2,d,ht),M['plaster']);cube('right wall',(cx+w/2,cy,ht/2),(.2,d,ht),M['plaster']);cube('ceiling',(cx,cy,ht),(w,d,.2),M['cream'])
 for j in [-4,0,4]:light((cx,cy+j,ht-.3),650,4)
 for x in [cx-w/2+.15,cx+w/2-.15]:cube('wood baseboard',(x,cy,.15),(.10,d,.3),M['wood'])
def window(x,y,z=3):
 cube('window frame',(x,y,z),(2,.15,2.5),M['wood']);cube('blue glass',(x,y-.09,z),(1.8,.03,2.3),M['window']);cube('window crossbar',(x,y-.12,z),(.06,.05,2.3),M['wood'])
def desk(x,y):
 cube('exam desk',(x,y,1.06),(1.2,.8,.12),M['wood']);
 for dx in (-.5,.5):
  for dy in (-.30,.30):cube('desk leg',(x+dx,y+dy,.53),(.07,.07,1.06),M['metal'])
 cube('exam paper',(x,y,1.13),(.55,.4,.012),M['paper'],.002)
 for i in range(3):cube('red exam marks',(x-.08,y-.1+i*.08,1.141),(.2,.013,.005),M['curtain'],.001)
 # simple chair placed behind desk without touching student positions
 cube('chair seat',(x,y+1.2,.51),(.75,.7,.12),M['wood']);cube('chair back',(x,y+1.52,.98),(.75,.12,.95),M['wood'])
 for dx in (-.28,.28):
  for dy in (-.23,.23):cube('chair leg',(x+dx,y+1.2+dy,.26),(.06,.06,.52),M['metal'])
def ring(name,pos,scale=1):
 bpy.ops.mesh.primitive_torus_add(major_radius=scale,minor_radius=.045,major_segments=36,minor_segments=8,location=pos);o=bpy.context.object;o.name=name;o.data.materials.append(M['pop']);return o
def flash(o,on,off):
 for t,h in [(0,True),(on-.04,True),(on,False),(off,True)]:o.hide_render=h;o.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
def glasses(a):
 h=bpy.data.objects[a['head_pivot']]
 for x in (-.14,.14):
  g=part(h,cube('glasses frame',(x,-.336,2.35),(.23,.025,.18),M['dark'],.025))
  part(h,cube('warm spectacle lens',(x,-.353,2.35),(.16,.008,.11),M['window'],.01))
 part(h,cube('glasses bridge',(0,-.353,2.35),(.08,.02,.025),M['dark'],.005))
# HALLWAY
room(0,0)
for side in (-1,1):
 for i in range(9):
  y=-6+i*1.45;x=side*7.65;locker=M['navy'] if (i+side)%3 else M['lockerred'];cube('colored locker',(x,y,1.7),(.52,1.26,3.3),locker,.03)
  for zz in (2.75,2.85,2.95):cube('locker vent',(x-side*.28,y,zz),(.02,.65,.025),M['silver'],.004)
  cube('locker handle',(x-side*.29,y-.4,1.6),(.04,.07,.25),M['silver'],.01)
for side in (-1,1):
 cube('classroom door',(side*5,7.86,1.6),(1.6,.10,3.2),M['wood']);cube('door window',(side*5,7.78,2.15),(.7,.03,1.05),M['window'])
for x in (-3.0,-1.8,1.8,3.0):cube('rear colorful locker',(x,7.72,1.7),(1.0,.32,3.2),M['navy'] if x<0 else M['lockerred'],.03)
cube('school banner',(0,7.48,4.6),(5,.08,.85),M['navy']);text('SCHOOL',(0,7.38,4.6),.52,M['white'])
for i in range(-7,8):cube('floor seam',(i,0,.006),(.015,16,.008),M['cream'],0)
hc=actor('HERO_RIG hallway',(1.3,-.5,0),scale=1.20,target=(1,-6,0),expression='cocky_grin');sc=actor('Sneaky hallway',(-1.1,1.6,0),body='guard_suit',pants='navy',hair='blonde',expression='evil_scheming',target=(0,-5,0))
hallkids=[]
for i,(x,y) in enumerate([(-3.8,3.8),(3.8,3.5),(-4.2,-2.4)]):
 p=actor('hall student %s'%i,(x,y,0),body='worker_suit',pants='navy',hair='brown' if i%2 else 'dark',skin='skin2' if i==1 else 'skin3',scale=.82,target=(1.3,-.5,0),expression='surprised_gasp');hallkids.append(p)
 for side in ('left','right'):
  for t,rz in [(0,0),(2.8,-65 if side=='right' else 65),(4.9,-60 if side=='right' else 60)]:arm_pose(p,side,t,rz=rz)
for t,rx in [(0,-70),(2.8,-70),(3.2,-10)]:arm_pose(sc,'right',t,rx=rx)
key_scale(sc,[(0,1),(2.8,1),(3.1,.85)])
r=ring('hallway shrink ring',(-1.1,1.6,.15),.8);flash(r,2.8,3.35)
for t,ang in [(6.9,-28),(8.0,28),(8.8,-28),(10,28),(11,0)]:arm_pose(hc,'right',t,rx=ang);arm_pose(hc,'left',t,rx=-ang)
for child in hc.children:
 if 'leg pivot' in child.name:
  direction=-1 if child.location.x<0 else 1
  for t,dy in [(6.9,0),(8.0,.20*direction),(8.8,-.20*direction),(10,.20*direction),(11,0)]:
   child.location.y=dy;child.keyframe_insert('location',index=1,frame=round(t*FPS))
# CLASSROOM
room(90,0)
cube('chalkboard',(90,7.8,3.2),(7,.12,2.5),M['chalk']);text('FINAL EXAM',(90,7.70,3.5),.38,M['white'])
for x in (85.5,89,92.5):
 for y in (-3,1,4):desk(x,y)
for x in (84,96):window(x,7.76)
hclass=actor('HERO_RIG classroom',(87.7,-1.5,0),scale=1.2,target=(87.7,5,0));sclass=actor('Sneaky classroom',(89.4,-.3,0),body='guard_suit',pants='navy',hair='blonde',expression='evil_scheming',target=(89,1,0));arm_pose(sclass,'right',11.5,rx=-20);arm_pose(sclass,'right',12.8,rx=-80);arm_pose(sclass,'right',14.5,rx=-70);pose_head(hclass,[(11.5,0),(13.1,12),(14.5,0)])
# OFFICE
room(90,25)
for x in (84,86,88,90,92,94,96):cube('wood wall panel',(x,32.75,1.6),(1.8,.08,2.9),M['mahogany'])
cube('principal desk',(91,28,1.1),(3,1.25,.18),M['mahogany']);cube('desk pedestal',(91,28,.54),(2.5,.9,1.08),M['mahogany']);cube('office paper',(91,28,1.2),(.7,.5,.02),M['paper'])
for x in (87,90,93):cube('diploma frame',(x,32.7,4),(1.7,.1,1.2),M['wood']);cube('diploma',(x,32.63,4),(1.45,.02,.95),M['paper']);text('DIPLOMA',(x,32.60,4),.15,M['dark'])
cube('office bookshelf',(96,30,2.5),(1.5,.6,4.8),M['mahogany'])
for zz in (1,1.8,2.6,3.4):
 for i in range(5):cube('books',(95.5+i*.22,29.66,zz),(.16,.35,.52),M['lockerred'] if i%2 else M['navy'])
hof=actor('HERO_RIG office',(87.7,24,0),scale=1.2,target=(91,28,0));sof=actor('Sneaky office',(89.25,24,0),body='guard_suit',pants='navy',hair='blonde',expression='nervous_sweat',target=(87.7,24,0));principal=actor('Principal office',(92,29,0),body='boss_suit',pants='dark',hair='gray',target=(89,24,0));glasses(principal)
for t,pos in [(0,(87.7,24,0)),(18.60,(87.7,24,0)),(18.66,(87.7,22,0))]:hof.location=pos;hof.keyframe_insert('location',frame=max(1,round(t*FPS)))
for fc in hof.animation_data.action.fcurves:
 for key in fc.keyframe_points:key.interpolation='LINEAR'
arm_pose(sof,'right',14.86,rx=0);arm_pose(sof,'right',15.4,rx=-80);arm_pose(sof,'right',16.8,rx=-65);key_scale(sof,[(0,1),(16.88,1),(17.22,.85)]);pose_head(sof,[(16.88,0),(17.3,12),(20.5,-10)])
# Two hollow cuffs built as four strips each and attached to the arms.
for side in ('right','left'):
 a=bpy.data.objects[sof['right_arm' if side=='right' else 'left_arm']]
 for x in (-.28,.28):part(a,cube('hollow long cuff side',(x,0,-.93),(.07,.60,.52),M['blazer'],.025))
 for y in (-.27,.27):part(a,cube('hollow long cuff edge',(0,y,-.93),(.56,.07,.52),M['blazer'],.025))
 arm_pose(sof,side,18.6,rz= -20 if side=='right' else 20)
# AUDITORIUM
room(180,0,w=22,d=20,ht=8)
cube('stage',(180,5,.4),(18,6,.8),M['wood']);cube('stage backdrop',(180,9.8,4),(21,.15,8),M['dark'])
for x in (171,172,173,187,188,189):cube('velvet curtain',(x,9.55,4),(1.3,.5,8),M['curtain'],.12)
for i in range(4):cube('stage steps',(180,1.3+i*.35,(i+1)*.1),(3,1,.2*(i+1)),M['wood'])
light((179,4,7.6),1100,3,(1,.72,.38));light((182,4,7.5),750,3,(1,.55,.3))
line3('chrome mic stand',(179.1,3.1,.8),(179.1,3.1,2.83),.035,M['chrome']);cyl('microphone base',(179.1,3.1,.84),.3,.08,M['dark']);cyl('mic head',(179.1,3.1,2.90),.1,.25,M['chrome'])
ha=actor('HERO_RIG stage',(178,4,.8),scale=1.2,target=(180,4,.8),expression='cocky_grin');sa=actor('Sneaky stage',(180,4,.8),body='guard_suit',pants='navy',hair='blonde',expression='nervous_sweat',target=(178,4,.8));pa=actor('Principal stage',(175.2,4,.8),body='boss_suit',pants='dark',hair='gray',target=(178,4,.8));glasses(pa)
key_scale(sa,[(0,1),(28.57,1),(28.78,.85),(31.21,.85),(31.42,.55),(34.0,.55),(34.67,.28)])
for side in ('right','left'):
 for t,ang in [(0,0),(27.1,10),(28.57,-65 if side=='right' else 65),(31.21,-75 if side=='right' else 75),(33.2,-40 if side=='right' else 40)]:arm_pose(sa,side,t,rz=ang)
for side in ('right','left'):
 for t,rx in [(21.82,0),(22.9,-75 if side=='right' else -15),(26,-65 if side=='right' else 5),(27.1,0),(33.3,0),(35,-40 if side=='right' else 5)]:arm_pose(ha,side,t,rx=rx)
for t in (28.57,31.21):r=ring('vertical shrink pop',(180,4,.85),.9);flash(r,t,t+.32)
# Layered draped conical blazer folds with an open center for the tiny pupil.
for layer in range(3):
 verts=[];faces=[];N=40;rows=5
 for j in range(rows):
  u=j/(rows-1);base=.84*(1-u)+.20*u+layer*.035;z=.82+.43*u+layer*.018
  for i in range(N):
   a=math.tau*i/N;r=base*(1+.095*math.sin(8*a+layer*.6))
   verts.append((180+r*math.cos(a),4+.82*r*math.sin(a),z+.025*math.sin(8*a+layer)))
 for j in range(rows-1):
  for i in range(N):faces.append((j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i))
 mesh=bpy.data.meshes.new('draped folds mesh');mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new('draped blazer layer',mesh);bpy.context.collection.objects.link(o);o.data.materials.append(M['blazer']);
 mod=o.modifiers.new('fabric thickness','SOLIDIFY');mod.thickness=.025
 for t,h in [(0,True),(34.5,True),(34.67,False)]:o.hide_render=h;o.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
pose_head(sa,[(0,0),(34.0,0),(34.67,90)])
# 24 grounded seated pupils, organized into four rows.
student_rows=[]
for i in range(24):
 x=176.325+(i%4)*2.45;y=-8+(i//4)*1.6
 cube('red seat cushion',(x,y+.13,.45),(1,.75,.15),M['curtain']);cube('red seat back',(x,y+.47,.85),(1,.14,.85),M['curtain']);
 p=actor('audience student %02d'%i,(x,y,0),body='worker_suit',pants='navy',hair='brown' if i%2 else 'dark',skin=('skin1','skin2','skin3')[i%3],scale=.65,seated=True,expression='surprised_gasp',target=(180,5,0));student_rows.append(p)
 for side in ('right','left'):
  arm_pose(p,side,38.73,rz=0);arm_pose(p,side,40.1,rz=-68 if side=='right' else 68)
# Principal approaches and raises proof. Restrict close approach to handshake frames.
for t,pos in [(0,(175.2,4,.8)),(38.73,(175.2,4,.8)),(40.3,(176.8,4,.8))]:pa.location=pos;pa.keyframe_insert('location',frame=max(1,round(t*FPS)))
for fc in pa.animation_data.action.fcurves:
 for key in fc.keyframe_points:key.interpolation='LINEAR'
for t,rx in [(38.73,0),(40.0,-130)]:arm_pose(pa,'left',t,rx=rx)
for t,rx in [(38.73,0),(40.2,-70)]:arm_pose(pa,'right',t,rx=rx);arm_pose(ha,'right',t,rx=rx)
arm=bpy.data.objects[pa['left_arm']];part(arm,cube('raised exam sheet',(0,-.1,-1.13),(.55,.04,.7),M['paper'],.01))
# Hero turns toward the principal for the closing handshake.
for t,ang in [(0,ha.rotation_euler[2]),(38.73,ha.rotation_euler[2]),(39.5,-math.pi/2)]:
 ha.rotation_euler[2]=ang;ha.keyframe_insert('rotation_euler',index=2,frame=max(1,round(t*FPS)))
# On the final beat, swap to contact-safe posed arms and a raised proof sheet.
s.frame_set(round(40.3*FPS));bpy.context.view_layer.update()
f=round(40.25*FPS)
for char,side in [(ha,'right'),(pa,'right'),(pa,'left')]:
 arm=bpy.data.objects[char['right_arm' if side=='right' else 'left_arm']]
 for ob in arm.children:
  for frame,hide in [(1,False),(f-1,False),(f,True)]:ob.hide_render=hide;ob.keyframe_insert('hide_render',frame=frame)
def final_prop(ob,parent):
 bpy.context.view_layer.update();world=ob.matrix_world.copy();ob.parent=parent;ob.matrix_world=world
 for frame,hide in [(1,True),(f-1,True),(f,False)]:ob.hide_render=hide;ob.keyframe_insert('hide_render',frame=frame)
 return ob
final_prop(line3('hero posed handshake sleeve',(178,4.83,2.60),(177.52,4.16,2.06),.15,M['dark']),ha)
final_prop(line3('principal posed handshake sleeve',(176.8,3.20,2.60),(177.27,3.87,2.06),.15,M['dark']),pa)
final_prop(cube('hero handshake hand',(177.49,4.11,2.02),(.17,.17,.17),M['skin1'],.03),ha)
final_prop(cube('principal handshake hand',(177.31,3.92,2.02),(.17,.17,.17),M['skin1'],.03),pa)
final_prop(line3('principal raised proof arm',(176.55,3.74,2.4),(176.55,3.74,3.35),.15,M['dark']),pa)
final_prop(cube('principal raised exam proof',(176.55,3.74,3.65),(.62,.07,.65),M['paper'],.02),pa)
s.frame_set(1)
# Maintain horizontal minimum center-to-center separation, with one explicit
# hero/principal handshake exception. This is not a mesh-intersection proof.
all_characters=[hc,sc,*hallkids,hclass,sclass,hof,sof,principal,ha,sa,pa,*student_rows]
def assert_no_character_overlap(chars,min_dist=1.35):
 for i,a in enumerate(chars):
  if abs(a.location.z-a['ground_z'])>1e-5:raise AssertionError('Character root not grounded: '+a.name)
  if abs(a.rotation_euler.x)>1e-6 or abs(a.rotation_euler.y)>1e-6:raise AssertionError('Character root tilted: '+a.name)
  if a['ground_z'] not in (0.0,0.8):raise AssertionError('Invalid ground plane: '+a.name)
  for b in chars[i+1:]:
   d=math.hypot(a.location.x-b.location.x,a.location.y-b.location.y)
   is_handshake={a.name,b.name}=={ha.name,pa.name} and s.frame_current>=round(40.1*FPS)
   allowed=1.15 if is_handshake else min_dist
   if d < allowed-1e-5:raise AssertionError('Character spacing frame %s: %s / %s = %.3f < %.2f'%(s.frame_current,a.name,b.name,d,allowed))
# Eighteen review compositions follow 18 spoken beats, with hard cuts.
starts=[0,2.8,6.92,11.5,14.86,16.88,18.66,21.82,24.29,27.11,28.57,29.33,31.21,31.97,34.4,36.37,37.59,38.73]
preview=[1.5,3.2,8.8,12.9,15.5,17.15,19.8,22.9,25.3,27.7,28.8,30.0,31.5,32.6,34.9,36.9,38.2,40.3]
# Position, focus, lens and camera roll.
shots=[
 ((-2,-6,1.1),(-1.1,1.6,1.7),28,0),
 ((2,-5,1.4),(-1.1,1.6,1.55),28,0),
 ((1,-6,1.0),(1.3,-.5,1.8),28,0),
 ((88.55,-7,3.0),(88.55,0,1.8),28,0),
 ((88.4,18,2.2),(89.7,26,1.8),24,0),
 ((88.5,18,2),(89.1,24.5,1.6),28,0),
 ((85,24,1.65),(89.25,24,1.4),50,0),
 ((179,-3,2.6),(179,4,2),28,0),
 ((180,-4.5,7.6),(180,-4,0),16,0),
 ((177.9,1,3),(180,4,3.1),65,0),
 ((177.9,1,2.7),(180,4,2.76),65,0),
 ((182.5,0,2.4),(180,4,2.6),28,18),
 ((182.5,0,2.2),(180,4,2.1),28,18),
 ((177,1,2.8),(180,4,1.95),35,0),
 ((183,.8,1.6),(180,4,1.5),35,0),
 ((180,-2.8,1.6),(179,4,1.4),28,0),
 ((180,-2.8,1.6),(179,4,1.4),28,0),
 ((177.3,-4,2),(177.4,4,2.15),28,0)]
camdata=bpy.data.cameras.new('story camera');cam=bpy.data.objects.new('story camera',camdata);bpy.context.collection.objects.link(cam);s.camera=cam;plan=[]
for i,(pos,target,lens,roll) in enumerate(shots):
 start=max(1,round(starts[i]*FPS));end=round(starts[i+1]*FPS)-1 if i+1<len(starts) else END
 for f,move in [(start,0),(end,.12)]:
  cam.location=(pos[0]+move,pos[1],pos[2]);cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.rotation_euler.rotate_axis('Z',math.radians(roll));cam.data.lens=lens
  cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f);cam.data.keyframe_insert('lens',frame=f)
 plan.append({'start':starts[i],'start_frame':start,'end_frame':end,'camera':pos,'target':target,'focal':lens,'roll_deg':roll})
for ac in (cam.animation_data.action,cam.data.animation_data.action):
 for fc in ac.fcurves:
  for k in fc.keyframe_points:k.interpolation='CONSTANT' if round(k.co.x) in {x['end_frame'] for x in plan} else 'LINEAR'
# Continuous checks at key scene boundaries and each preview composition.
# Validate-only additionally checks every timeline frame, to catch movement between cuts.
frames=range(1,END+1) if args.validate_only else sorted({f for p in plan for f in (p['start_frame'],p['end_frame'])}|{max(1,round(t*FPS)) for t in preview})
for f in frames:s.frame_set(f);assert_no_character_overlap(all_characters)
print('CHARACTER_CENTER_SPACING_GROUND_CHECK',len(frames),'frames',flush=True)
if args.audit_overlap:
 from mathutils.bvhtree import BVHTree
 def descendants(root):
  out=[];stack=list(root.children)
  while stack:
   o=stack.pop();stack.extend(o.children)
   if o.type=='MESH' and not o.hide_render:out.append(o)
  return out
 def bounds(o):
  pts=[o.matrix_world @ Vector(v) for v in o.bound_box]
  return tuple((min(p[i] for p in pts),max(p[i] for p in pts)) for i in range(3))
 def boxinter(a,b):return all(a[i][0]<b[i][1]-1e-5 and b[i][0]<a[i][1]-1e-5 for i in range(3))
 collisions=[]
 for p,t in enumerate(preview):
  s.frame_set(round(t*FPS));deps=bpy.context.evaluated_depsgraph_get();cache={}
  groups={c.name:[(o,bounds(o)) for o in descendants(c)] for c in all_characters}
  def tree(o):
   if o.name not in cache:
    ev=o.evaluated_get(deps);me=ev.to_mesh();verts=[o.matrix_world @ v.co for v in me.vertices];polys=[tuple(p.vertices) for p in me.polygons]
    cache[o.name]=BVHTree.FromPolygons(verts,polys) if verts and polys else None;ev.to_mesh_clear()
   return cache[o.name]
  for i,a in enumerate(all_characters):
   for b in all_characters[i+1:]:
    if math.hypot(a.location.x-b.location.x,a.location.y-b.location.y)>3.4:continue
    for oa,ba in groups[a.name]:
     for ob,bb in groups[b.name]:
      if boxinter(ba,bb):
       ta,tb=tree(oa),tree(ob)
       if ta and tb and ta.overlap(tb):collisions.append((p+1,a.name,b.name,oa.name,ob.name))
 print('MESH_INTERSECTION_AUDIT',len(collisions),'intersections at preview frames',flush=True)
 for c in collisions[:80]:print('INTERSECTION',c,flush=True)
 sys.exit(1 if collisions else 0)

os.makedirs(output_dir,exist_ok=True)
if args.validate_only:print('SCENE_VALIDATED_WITHOUT_RENDER',flush=True);sys.exit(0)
if mode=='preview':
 indices=[int(x) for x in os.environ['PREVIEW_INDEXES'].split(',')] if 'PREVIEW_INDEXES' in os.environ else [int(os.environ['PREVIEW_INDEX'])] if 'PREVIEW_INDEX' in os.environ else list(range(min(len(preview),int(os.environ.get('PREVIEW_LIMIT','18')))))
 if args.chunk is not None:indices=[i for i in indices if i%20==args.chunk-1]
 for i in indices:
  t=preview[i];s.frame_set(min(END,max(1,round(t*FPS))));assert_no_character_overlap(all_characters);s.render.filepath=os.path.join(output_dir,f'shot_{i:02d}.png');print('RENDER',i,t,flush=True);bpy.ops.render.render(write_still=True)
 json.dump(preview,open(os.path.join(output_dir,'preview_times.json'),'w'))
else:
 start=(args.chunk-1)*END//20+1 if args.chunk else 1;stop=args.chunk*END//20 if args.chunk else END
 for f in range(start,stop+1):s.frame_set(f);assert_no_character_overlap(all_characters);s.render.filepath=os.path.join(output_dir,f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
