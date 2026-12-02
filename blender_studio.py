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
DURATION=49.737143; FPS=24; END=int(round(float(DURATION)*24))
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
  part(cube(name+' hand',(sx*.69,0,.77),(.3,.4,.23),M['skin']));leg=part(cube(name+' leg',(sx*.25,0,.38),(.45,.43,.75),M['dark'] if pants=='hero_denim' else M[pants]));part(cube(name+' shoe',(sx*.25,-.07,.05),(.46,.6,.17),M['dark']))
  if pants=='hero_denim':part(plane(name+' distressed denim print',(sx*.25,-.219,.4),(.44,.01,.71),M['hero_denim']))
 if body=='hero_jacket':
  for zz in [.95,1.04,1.13,1.22]:part(cube(name+' right forearm bandage',(-.65,-.003,zz),(.325,.415,.075),M['white'],.009))
 part(cyl(name+' 24-sided smooth head',(0,0,2.11),.40,.62,M['skin'],24))
 expressions={'happy_wide':'happy_blush','worried_glossy':'worried_frown','zombie_tired':'dizzy_spiral','smug_grin':'cocky_grin','shock_open':'surprised_gasp','sleeping_zzz':'peaceful_sleeping'}
 expression=expressions.get(expression,expression)
 face=part(plane('face.'+expression,(0,-.404,2.11),(.68,.001,.68),M[expression]));face['expression']=expression
 if hair=='jetblack':
  # Swept tapered locks and asymmetrical bangs derived from hero reference.
  for j in range(13):
   ang=2*math.pi*j/13;rx=.31*math.cos(ang);ry=.25*math.sin(ang);bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.14,radius2=.015,depth=.48,location=(rx,ry,2.53+(.06 if j%3 else 0)));o=bpy.context.object;o.name=name+' swept spiky hair';o.data.materials.append(M[hair]);o.rotation_euler=(.65*math.sin(ang),-.65*math.cos(ang),ang);part(o)
  for j in range(5):
   xx=(j-2)*.13;bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.12,radius2=.02,depth=.34,location=(xx,-.31,2.38));o=bpy.context.object;o.name=name+' choppy fringe';o.rotation_euler[0]=math.pi; o.data.materials.append(M[hair]);part(o)
 else:
  part(cube(name+' hair cap',(0,0,2.49),(.71,.59,.18),M[hair],.08))
  if hair=='brown':part(cube(name+' hair bun',(0,.28,2.46),(.33,.3,.3),M[hair],.12))
  if body in ('worker_suit','guard_suit'):
   part(cube(name+' visor cap',(0,0,2.53),(.75,.6,.16),M['navy'],.04));part(cube(name+' visor',(0,-.36,2.49),(.65,.25,.06),M['dark']))
 return root
def swap_faces(root, schedule):
 first=next(o for o in root.children if o.name.startswith('face.')); orig=first['expression']; names={e for _,e in schedule};names.add(orig); planes={orig:first}
 for e in names-{orig}:
  o=plane('face.'+e,(0,-.404,2.11),(.68,.001,.68),M[e]);o.parent=root;planes[e]=o
 for e,o in planes.items():
  for t,active in [(0,orig)]+schedule:
   o.hide_render=e!=active;o.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Scene-specific materials: diffuse albedo below .78 for set surfaces.
M['street_gray']=mat('charcoal pavement',(.12,.12,.12));M['stone_gray']=mat('stone gray',(.4,.4,.4));M['rain']=mat('rain streaks',(.56,.65,.72),emit=.3);M['blue']=mat('blue wave',(.03,.43,.85),emit=2);M['sun']=mat('gold sun',(.95,.47,.015),emit=2);M['paper']=mat('sketchbook paper',(.72,.72,.68));M['darkred']=mat('stamp red',(.72,.02,.03));M['brickred']=mat('facade red brick',(.45,.13,.09));M['sandstone']=mat('golden sunlit sandstone',(.64,.43,.26));M['red_facade']=mat('saturated red brick facade',(.48,.045,.025));M['coats']=[mat('coat '+str(i),c,emit=.1) for i,c in enumerate([(.65,.025,.04),(.03,.55,.65),(.7,.48,.02),(.03,.55,.21)])]
# Brick shader is real procedural mortar with surface bump.
n=M['brickred'].node_tree.nodes;l=M['brickred'].node_tree.links;p=n.get('Principled BSDF');br=n.new('ShaderNodeTexBrick');br.inputs['Color1'].default_value=(.42,.09,.055,1);br.inputs['Color2'].default_value=(.25,.045,.025,1);br.inputs['Mortar'].default_value=(.48,.40,.34,1);br.inputs['Scale'].default_value=5;l.new(br.outputs['Color'],p.inputs['Base Color']);bu=n.new('ShaderNodeBump');bu.inputs['Strength'].default_value=.15;l.new(br.outputs['Fac'],bu.inputs['Height']);l.new(bu.outputs['Normal'],p.inputs['Normal'])
def line3(name,a,b,radius,material):
 mid=(Vector(a)+Vector(b))/2;d=Vector(b)-Vector(a);o=cyl(name,mid,radius,d.length,material,12);o.rotation_euler=d.to_track_quat('Z','Y').to_euler();return o
def aim_character_at(char,target_xyz):
 d=Vector(target_xyz)-char.location;char.rotation_euler[2]=math.atan2(d.x,-d.y);return char
def walk_actor(char,start,end,phase=0):
 for f in range(1,END+1,6):
  for ob in char.children:
   if ' arm' in ob.name or ' leg' in ob.name:
    side=(1 if ob.location.x>0 else -1)*(-1 if ' arm' in ob.name else 1);ob.rotation_euler[0]=side*.28*math.sin(2*math.pi*1.3*f/FPS+phase);ob.keyframe_insert('rotation_euler',index=0,frame=f)
 for t,pos in [(start[0],start[1]),(end[0],end[1])]:char.location=pos;char.keyframe_insert('location',frame=max(1,round(t*FPS)))
def npc(name,pos,face='cocky_grin',col=0,scale=.82,target=None):
 a=make_character(name,*pos,body='worker_suit',pants='navy',expression=face,hair=('brown' if col%2 else 'dark'),scale=scale)
 for o in a.children:
  if 'printed jacket' in o.name or ' torso' in o.name or ' arm' in o.name:o.data.materials.clear();o.data.materials.append(M['coats'][col%4])
 aim_character_at(a,target or (pos[0],pos[1]+4,pos[2]));return a
def actor(name,pos,expression='neutral_smile',target=None,scale=1):
 a=make_character(name,*pos,expression=expression,scale=scale);aim_character_at(a,target or (pos[0],pos[1]+2,pos[2]));return a
def street_floor(cx):
 cube('asphalt road',(cx,0,-.09),(12,46,.16),M['street_gray']);
 for x in [cx-7,cx+7]:cube('concrete curb',(x,0,-.02),(2,46,.22),M['stone_gray'])
 for y in range(-20,21,4):cube('yellow lane marking',(cx,y,.01),(.12,1.6,.04),M['yellow'])
def facade(x,y,material,side):
 cube('two story building',(x,y,2.8),(4,4,5.6),material);cube('roof trim',(x,y,5.7),(4.25,4.3,.25),M['dark']);
 # windows face inward toward street; the mullions are modeled, not painted-on sticks.
 for z in [1.8,4.2]:
  for yy in [-1.2,1.2]:
   cube('recessed window',(x-side*2.04,y+yy,z),(.09,1.1,1.3),M['glass']);cube('window sill',(x-side*2.10,y+yy,z-.72),(.22,1.3,.1),M['stone_gray']);cube('window mullion',(x-side*2.12,y+yy,z),(.12,.07,1.25),M['white'])
def city(cx,colors=False):
 street_floor(cx)
 for side in [-1,1]:
  for i,y in enumerate(range(-18,19,5)):
   material=M['brickred'] if colors else M['stone_gray'];facade(cx+side*7.2,y,material,side)
   if i%2==0:
    tree(cx+side*6,y+2)
    cyl('utility pole',(cx+side*5.8,y,3),.10,6,M['wood']);cube('utility cross arm',(cx+side*5.8,y,5.8),(1.2,.1,.1),M['dark'])
    if y<16:
     for j in range(8):
      a=y+j*1.25;b=y+(j+1)*1.25;za=5.8-.45*math.sin(math.pi*j/8);zb=5.8-.45*math.sin(math.pi*(j+1)/8);line3('sagging powerline',(cx+side*5.8,a,za),(cx+side*5.8,b,zb),.018,M['dark'])
# Before purpose is discovered, street color and skin stay grayscale.
for key,color in [('grass',(.25,.53,.21,1)),('wood',(.35,.17,.07,1)),('skin',(.96,.66,.43,1)),('yellow',(.70,.48,.06,1))]:
 socket=M[key].node_tree.nodes.get('Principled BSDF').inputs['Base Color'];shade=.36 if key!='skin' else .62
 for t,c in [(0,(shade,shade,shade,1)),(5.7,(shade,shade,shade,1)),(6.7,color)]:socket.default_value=c;socket.keyframe_insert('default_value',frame=max(1,round(t*FPS)))
for index,m in enumerate(M['coats']):
 socket=m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'];col=[(.65,.025,.04,1),(.03,.55,.65,1),(.7,.48,.02,1),(.03,.55,.21,1)][index]
 for t,c in [(0,(.35,.35,.35,1)),(5.7,(.35,.35,.35,1)),(6.7,col)]:socket.default_value=c;socket.keyframe_insert('default_value',frame=max(1,round(t*FPS)))
for idx,color in [(0,(1,.76,.48,1)),(1,(.16,.56,1,1))]:
 elem=world.node_tree.nodes.get('Color Ramp').color_ramp.elements[idx]
 for t,c in [(0,(.55,.55,.55,1)),(5.7,(.55,.55,.55,1)),(6.7,color)]:elem.color=c;elem.keyframe_insert('color',frame=max(1,round(t*FPS)))
sunlight=next(o for o in bpy.data.objects if o.type=='LIGHT' and o.data.type=='SUN')
for t,c in [(0,(1,1,1)),(5.7,(1,1,1)),(6.7,(1,.65,.37))]:sunlight.data.color=c;sunlight.data.keyframe_insert('color',frame=max(1,round(t*FPS)))
for key,color in [('glass',(.06,.5,.39,1)),('navy',(.025,.09,.24,1)),('tile',(.56,.75,.75,1))]:
 socket=M[key].node_tree.nodes.get('Principled BSDF').inputs['Base Color']
 for t,c in [(0,(.3,.3,.3,1)),(5.7,(.3,.3,.3,1)),(6.7,color)]:socket.default_value=c;socket.keyframe_insert('default_value',frame=max(1,round(t*FPS)))
# 0m street: keyed grayscale to color pulse on separate building materials.
city(0,False)
for i,o in enumerate([o for o in bpy.context.scene.objects if o.name.startswith('two story building')]):
 color=[(.45,.13,.09),(.36,.49,.62),(.62,.36,.18),(.20,.50,.36)][i%4];m=mat('city color transition %02d'%i,(.40,.40,.40));o.data.materials.clear();o.data.materials.append(m);bs=m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'];
 for t,c in [(0,(.40,.40,.40,1)),(5.7+i*.04,(.40,.40,.40,1)),(6.1+i*.04,(*color,1))]:bs.default_value=c;bs.keyframe_insert('default_value',frame=max(1,round(t*FPS)))
hero_city=actor('HERO_RIG',(-1,-3,0),'annoyed_deadpan',target=(1,2,0));kids=[]
for i in range(10):
 x=(-2.7+(i%5)*1.35);y=1.5+(i//5)*2.3;a=npc('NPC city %02d'%i,(x,y,0),col=i,target=(x+1,y+1,0));kids.append(a);walk_actor(a,(0,(x,y,0)),(12,(x+.8,y+1,0)),phase=i*.7)
# The corridor opens empty and gray; classmates enter on their narrated beat.
for kid in kids:
 for ob in kid.children:
  for t,hidden in [(0,True),(7.58,False)]:ob.hide_render=hidden;ob.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# He watches his classmates, then walks away rather than posing for the camera.
for t,target in [(0,(1,2,0)),(10.82,(1,-6,0))]:aim_character_at(hero_city,target);hero_city.keyframe_insert('rotation_euler',index=2,frame=max(1,round(t*FPS)))
swap_faces(hero_city,[(0,'annoyed_deadpan')])
# Academy at 90m and sunset variant at 270m.
def academy(cx,color=False):
 cube('academy courtyard',(cx,1,-.05),(27,22,.1),M['sandstone'] if color else M['stone_gray']);cube('academy brick facade',(cx,9,4.6),(22,.7,9.2),M['red_facade'] if color else M['stone_gray']);
 for x in [cx-8,cx-4,cx+4,cx+8]:cyl('fluted stone pillar',(x,8.4,4),.34,8,M['white']);cube('pillar cornice',(x,8.4,8),(1,.8,.25),M['white'])
 for i in range(6):cube('grand stone stair',(cx,4.4+i*.55,.15+i*.22),(9,1.05,.3+i*.44),M['sandstone'] if color else M['stone_gray'])
 cube('framed academy sign',(cx,8.52,7.7),(7,.22,.85),M['dark']);text('ART ACADEMY',(cx,8.38,7.7),.52,M['white'])
 for x in [cx-12,cx+12]:facade(x,5,M['brickred'] if color else M['stone_gray'],1 if x>cx else -1)
academy(90,False);academy(270,True);street_floor(270)
judge=make_character('Art academy head judge',90,5.3,1.5,body='boss_suit',pants='dark',expression='cocky_grin',hair='gray');aim_character_at(judge,(89,-1,0));swap_faces(judge,[(0,'cocky_grin')])
hero_rain=actor('HERO_RIG rain',(88.7,-1,0),'worried_frown',target=(90,5,1));
for i in range(11):
 x=83+i*1.35;y=-3+(i%3)*2;a=npc('NPC academy %02d'%i,(x,y,0),'cocky_grin',i,target=(x+2,y+2,0));walk_actor(a,(19,(x,y,0)),(25,(x+2,y+1.6,0)),i*.8)
 for ob in a.children:
  for t,hidden in [(0,False),(18.74,True),(20.36,False)]:ob.hide_render=hidden;ob.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Rain drops and puddles.
for i in range(100):
 x=82+random.random()*16;y=-5+random.random()*13;z=1+random.random()*7;line3('falling rain',(x,y,z),(x+.06,y,z+.48),.012,M['rain'])
for x,y in [(88,-1),(93,1),(85,-4)]:cube('wet puddle',(x,y,.015),(2,.8,.02),M['glass'],.05)
# Sketchbook on a small stand; the red stamp is timed to the narration.
book=cube('open sketchbook',(90,-3,1.06),(.82,.68,.09),M['paper']);label=text('REJECTED',(90,-3,1.12),.10,M['darkred']);label.rotation_euler=(0,0,math.pi/2)
puddle=mat('dark reflective rain puddle',(.025,.045,.06),metal=.15,rough=.10);cube('sketchbook rain puddle',(90,-3,.014),(2.3,1.8,.025),puddle,.08)
for i in range(15):
 x=89.15-(i%3)*.15;y=-3.8+(i//3)*.38;line3('rain falling near book',(x,y,.05),(x+.025,y,.7),.008,M['rain'])
for ob in (book,label):
 for t,hidden in [(0,True),(16.88,False),(19.8,True)]:ob.hide_render=hidden;ob.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
for t,z in [(16.88,1.12),(17.25,1.12),(18.74,1.12),(19.40,.106)]:label.location.z=z;label.keyframe_insert('location',frame=round(t*FPS))
for t,z in [(18.74,1.06),(19.40,.05)]:book.location.z=z;book.keyframe_insert('location',frame=round(t*FPS))
# 180m: enclosed, ribbed tunnel, brush and sun mural.
cube('underpass floor',(180,1,-.1),(17,18,.2),M['stone_gray']);cube('underpass mural wall',(180,6,3),(17,.3,6),M['stone_gray']);cube('underpass ceiling',(180,1,6.2),(17,18,.35),M['stone_gray'])
for x in [171.7,188.3]:cube('underpass side wall',(x,1,3),(.3,18,6),M['stone_gray'])
for y in range(-7,9,3):
 for x in [172,188]:cube('concrete rib',(x,y,3),(.4,.42,6),M['wall'])
 cube('overhead strip light',(180,y,5.97),(4,.3,.1),M['white'])
for i in range(8):
 x=175+i*1.2;line3('wall crack',(x,5.8,.9),(x+.3,5.79,3.6),.018,M['dark'])
# Overhead practicals illuminate the enclosed tunnel without lifting albedo.
for y in [-3,2,5]:
 bpy.ops.object.light_add(type='AREA',location=(180,y,5.75));light=bpy.context.object;light.name='underpass soft practical';light.data.energy=450;light.data.shape='DISK';light.data.size=4
# Real mural decal and individual rays.
sunwall=cyl('painted radiant sun',(180,5.78,3),.9,.05,M['sun'],32);sunwall.rotation_euler[0]=math.pi/2
rays=[]
for j in range(12):
 ang=j*math.tau/12;a=(180+1.1*math.cos(ang),5.74,3+1.1*math.sin(ang));b=(180+1.6*math.cos(ang),5.74,3+1.6*math.sin(ang));rays.append(line3('painted sun ray',a,b,.06,M['sun']))
for ob in [sunwall]+rays:
 for t,hidden in [(0,True),(31.50,False)]:ob.hide_render=hidden;ob.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
cube('torn drawing',(181,4.2,.04),(.9,.7,.04),M['paper'])
hero_tunnel=actor('HERO_RIG underpass',(178.9,4.6,0),'neutral_smile',target=(180,5.8,2));girl=make_character('Little girl',181,4.2,0,body='mom_cardigan',pants='navy',expression='crying_waterfall',hair='brown',scale=.7);aim_character_at(girl,(178.9,4.6,1))
for side in [-1,1]:
 o=cube('little girl brown pigtail',(side*.5,.1,2.23),(.25,.27,.55),M['brown'],.08);o.parent=girl
# Move behind the child's shoulder, then kneel by the wall.
for t,x,y in [(25.2,178.9,4.6),(27,182.5,3.2),(30.5,182.5,3.2),(31.1,179.5,5.0)]:
 hero_tunnel.location.x=x;hero_tunnel.location.y=y;hero_tunnel.keyframe_insert('location',index=0,frame=round(t*FPS));hero_tunnel.keyframe_insert('location',index=1,frame=round(t*FPS))
for t,target in [(25.2,(180,5.8,2)),(27,(181,4.2,1)),(31.1,(180,5.8,2))]:aim_character_at(hero_tunnel,target);hero_tunnel.keyframe_insert('rotation_euler',index=2,frame=round(t*FPS))
for t,x,y in [(35.48,179.5,5.0),(36.04,182.6,4.2)]:
 hero_tunnel.location.x=x;hero_tunnel.location.y=y;hero_tunnel.keyframe_insert('location',index=0,frame=round(t*FPS));hero_tunnel.keyframe_insert('location',index=1,frame=round(t*FPS))
for t,target in [(0,(178.9,4.6,1)),(36.04,(182.6,4.2,1))]:aim_character_at(girl,target);girl.keyframe_insert('rotation_euler',index=2,frame=max(1,round(t*FPS)))
# Her sweater changes from gray to bright pink-yellow at the color wave.
girlcolor=mat('girl sweater color shift',(.40,.40,.40))
for o in girl.children:
 if ' torso' in o.name or 'printed jacket' in o.name or ' arm' in o.name:o.data.materials.clear();o.data.materials.append(girlcolor)
g=girlcolor.node_tree.nodes.get('Principled BSDF').inputs['Base Color']
for t,c in [(0,(.4,.4,.4,1)),(37.76,(.4,.4,.4,1)),(39,(.75,.44,.06,1))]:g.default_value=c;g.keyframe_insert('default_value',frame=max(1,round(t*FPS)))
swap_faces(girl,[(0,'crying_waterfall'),(36.72,'happy_blush')]);swap_faces(hero_tunnel,[(0,'neutral_smile')])
for t,z,rx in [(25.2,0,0),(31.26,-.40,math.radians(18)),(35.48,-.40,math.radians(18)),(36.04,0,0)]:hero_tunnel.location.z=z;hero_tunnel.rotation_euler[0]=rx;hero_tunnel.keyframe_insert('location',index=2,frame=round(t*FPS));hero_tunnel.keyframe_insert('rotation_euler',index=0,frame=round(t*FPS))
for ob in hero_tunnel.children:
 if ' leg' in ob.name:
  for t,ang in [(31.0,0),(31.5,math.radians(-65)),(35.45,math.radians(-65)),(36.04,0)]:ob.rotation_euler[0]=ang;ob.keyframe_insert('rotation_euler',index=0,frame=round(t*FPS))
 if ' arm' in ob.name and ob.location.x<0:
  for t,ang in [(31.0,0),(31.6,math.radians(-75)),(35.45,math.radians(-75)),(36.04,0)]:ob.rotation_euler[0]=ang;ob.keyframe_insert('rotation_euler',index=0,frame=round(t*FPS))
brush=cyl('worn paintbrush',(-.65,-.3,1.1),.035,.7,M['wood']);brush.parent=hero_tunnel;brush.rotation_euler[1]=.7
for t,target in [(36.04,(181,4.2,1)),(37.76,(181,2,1))]:aim_character_at(hero_tunnel,target);hero_tunnel.keyframe_insert('rotation_euler',index=2,frame=round(t*FPS))
for j,material in enumerate([M['sun'],M['blue'],M['sun']]):
 ray=cube('burst from bandaged hand',(-.69,-.55,1.08+j*.13),(.10,.85,.10),material,.015);ray.parent=hero_tunnel;ray.rotation_euler[2]=(j-1)*.25
 for t,on in [(0,False),(37.76,True),(41.02,False)]:ray.hide_render=not on;ray.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Judge reveal and falling trophy, in saturated variant.
judge_final=make_character('Art academy judge final',270,5.3,1.5,body='boss_suit',pants='dark',expression='terrified_scream',hair='gray');aim_character_at(judge_final,(268,0,1));judge_final.keyframe_insert('rotation_euler',index=2,frame=round(42.74*FPS));aim_character_at(judge_final,(273,1,1));judge_final.keyframe_insert('rotation_euler',index=2,frame=round(45.64*FPS));swap_faces(judge_final,[(0,'terrified_scream'),(45.64,'surprised_gasp'),(47.5,'neutral_smile')])
trophy=cyl('gold trophy cup',(270.2,4.9,3.0),.22,.42,M['gold']);trophy.data.materials[0].metallic=.8
for t,z in [(42.74,3),(44.32,3),(45.3,1.35)]:trophy.location.z=z;trophy.keyframe_insert('location',frame=round(t*FPS))
# Blue and gold animated wave rings with muted scale before narration.
for j in range(0):
 bpy.ops.mesh.primitive_torus_add(major_radius=1.0+j*.25,minor_radius=.06,major_segments=32,minor_segments=8,location=(180,-2,1.5));o=bpy.context.object;o.name='color wave';o.data.materials.append(M['blue'] if j%2 else M['sun'])
 for t,sc in [(0,.001),(37.76+j*.13,.001),(40.6,6+j),(42.2,.001)]:o.scale=(sc,sc,sc);o.keyframe_insert('scale',frame=max(1,round(t*FPS)))
for i in range(16):
 m=bpy.data.materials.get('city color transition %02d'%i)
 if not m:continue
 socket=m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'];col=[(.45,.13,.09,1),(.36,.49,.62,1),(.62,.36,.18,1),(.20,.50,.36,1)][i%4]
 for t,c in [(40.8,col),(40.95,(.40,.40,.40,1)),(41.02+i*.045,(.40,.40,.40,1)),(41.25+i*.045,col)]:socket.default_value=c;socket.keyframe_insert('default_value',frame=round(t*FPS))
for j in range(2):
 bpy.ops.mesh.primitive_torus_add(major_radius=1,minor_radius=.12,major_segments=32,minor_segments=8,location=(0,0,.4+j*.06));ring=bpy.context.object;ring.name='citywide color shockwave';ring.data.materials.append(M['sun'] if j==0 else M['blue'])
 for t,sc in [(0,.001),(41.02,.001),(41.84,9+j),(42.73,14+j)]:ring.scale=(sc,sc,sc);ring.keyframe_insert('scale',frame=max(1,round(t*FPS)))
# Every cut is derived from the recognized word onset, not from a guessed interval.
words=json.load(open('words.json'))
def word_start(word,after=0):
 for w in words:
  if w['start']>=after and w['text'].strip(',.!?').lower()==word.lower():return w['start']
 raise RuntimeError('missing narrated cut word '+word)
starts=[0,word_start('until'),word_start('By',7),word_start('while',10),word_start('At',13),word_start('stamped'),word_start('tossed'),word_start('Everyone'),word_start('Walking',25),word_start('I',27),word_start('I',31),word_start('The',36),word_start('gold',37),word_start('flooding',41),word_start('Outside'),word_start('because')]
assert all(a<b for a,b in zip(starts,starts[1:])),starts
# Azimuth measured clockwise from the camera's -Y side. Each preset is intentionally distinct.
AZ={'WORM_EYE_CORRIDOR':0,'HIGH_DRONE_45':135,'OTS_LEFT':-20,'EXTREME_HERO':30,'LOW_POWER_UP':-20,'MACRO_FULLSCREEN_INSERT':45,'TRUE_SIDE_PROFILE_90':90,'HIGH_CROWD_DOWN':-50,'REAR_FOLLOW_CAM':0,'OTS_BANDAGE':65,'TRUE_SIDE_PAINT':-45,'EXTREME_GIRL':35,'DUTCH_VERTIGO':-40,'HIGH_DRONE_CITY':135,'LOW_ANGLE_3_4':-45,'SLOW_DOLLY_OUT_REVEAL':60}
shots=[
 ('WORM_EYE_CORRIDOR',(0,3,2.15),4.0,24,0),('HIGH_DRONE_45',(0,0,1.8),11.2,26,0),('OTS_LEFT',(0,1,1.6),6.3,35,0),('EXTREME_HERO',(-1,-3,2.1),1.9,65,0),
 ('LOW_POWER_UP',(90,5.3,1.832),3.6,12,0),('MACRO_FULLSCREEN_INSERT',(90,-3,1.08),1.7,70,0),('TRUE_SIDE_PROFILE_90',(90,-3,.1),1.1,50,0),('HIGH_CROWD_DOWN',(90,0,1),2.95,28,0),
 ('REAR_FOLLOW_CAM',(180.2,4,1.6),6,28,0),('OTS_BANDAGE',(181,4.2,1.25),3.6,35,0),('TRUE_SIDE_PAINT',(180.1,5.05,1.9),2.4,9,0),('EXTREME_GIRL',(181.2,4.2,1.48),2.6,65,0),
 ('DUTCH_VERTIGO',(182.6,4.2,1.6),2.8,24,20),('HIGH_DRONE_CITY',(0,0,1.8),11.2,26,0),('LOW_ANGLE_3_4',(270,5.3,3.65),7,14,0),('SLOW_DOLLY_OUT_REVEAL',(270,5.3,3.2),8,35,0)]
for i in range(len(shots)-1):
 a=AZ[shots[i][0]];b=AZ[shots[i+1][0]];delta=abs((a-b+180)%360-180);assert delta>=45,(i,a,b,delta)
# Dedicated coordinate matrix; target is a 3D world-space point, dist is horizontal separation.
def set_shot(cam,target,preset,dist,focal,roll_deg):
 az=math.radians(AZ[preset]);target=Vector(target);cam.location=target+Vector((math.sin(az)*dist,-math.cos(az)*dist,0))
 z={'WORM_EYE_CORRIDOR':.7,'HIGH_DRONE_45':13,'HIGH_DRONE_CITY':13,'LOW_POWER_UP':.8,'TRUE_SIDE_PROFILE_90':.35,'HIGH_CROWD_DOWN':4.5,'REAR_FOLLOW_CAM':1.5,'MACRO_FULLSCREEN_INSERT':4.0,'LOW_ANGLE_3_4':.9,'OTS_LEFT':2.7,'OTS_BANDAGE':4.1,'TRUE_SIDE_PAINT':2.5,'DUTCH_VERTIGO':2.5}.get(preset,target.z+(.3 if 'EXTREME' in preset else 2.2))
 cam.location.z=z;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.rotation_euler.rotate_axis('Z',math.radians(roll_deg));cam.data.lens=focal
 return cam.location.copy()
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam
endkeys=set();plan=[]
for i,(preset,target,dist,focal,roll) in enumerate(shots):
 begin=max(1,round(starts[i]*FPS));end=round(starts[i+1]*FPS)-1 if i+1<len(starts) else END;end=max(begin+1,end)
 set_shot(cam,target,preset,dist,focal,roll);loc=cam.location.copy();rot=cam.rotation_euler.copy()
 for frame,offset in [(begin,0),(end,.24)]:
  cam.location=loc+Vector((offset,.10*offset,.08*offset));cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler();cam.rotation_euler.rotate_axis('Z',math.radians(roll));cam.data.lens=focal;cam.keyframe_insert('location',frame=frame);cam.keyframe_insert('rotation_euler',frame=frame);cam.data.keyframe_insert('lens',frame=frame)
 endkeys.add(end);plan.append({'start':starts[i],'start_frame':begin,'end_frame':end,'preset':preset,'azimuth_deg':AZ[preset],'target':target,'distance':dist,'focal':focal,'roll_deg':roll})
for action in (cam.animation_data.action,cam.data.animation_data.action):
 for fc in action.fcurves:
  for key in fc.keyframe_points:key.interpolation='CONSTANT' if int(key.co.x) in endkeys else 'LINEAR'
# The tracked shot plan is not rewritten by remote render jobs.
# Eighteen review moments retained from the prior sheet, including HAND and CITY.
preview=[1.65,2.46,6.50,9.362,12.129,15.224,17.903,19.631,23.022,26.19,29.255,33.817,35.151,36.986,40.499,41.844,44.335,47.893]
os.makedirs(output_dir,exist_ok=True)
if args.validate_only:
 print('SCENE_VALIDATED_WITHOUT_RENDER',flush=True);sys.exit(0)
def render_still():
 global backend
 try:bpy.ops.render.render(write_still=True)
 except RuntimeError:
  if backend!='OPTIX':raise
  print('OPTIX render failed; trying CUDA',flush=True)
  backend=choose_device('gpu',('CUDA',))
  if not backend:raise RuntimeError('Neither OPTIX nor CUDA could render; orchestration should use CPU fallback')
  s.cycles.device='GPU';bpy.ops.render.render(write_still=True)
if mode=='preview':
 indices=[int(os.environ['PREVIEW_INDEX'])] if 'PREVIEW_INDEX' in os.environ else list(range(min(len(preview),int(os.environ.get('PREVIEW_LIMIT','18')))))
 if args.chunk is not None:indices=[i for i in indices if i%16==args.chunk-1]
 for i in indices:
  t=preview[i];s.frame_set(min(END,max(1,round(t*FPS))));s.render.filepath=os.path.join(output_dir,f'shot_{i:02d}.png');print('RENDER',i,t,flush=True);render_still()
 json.dump(preview,open(os.path.join(output_dir,'preview_times.json'),'w'))
else:
 start=(args.chunk-1)*END//16+1 if args.chunk else 1;stop=args.chunk*END//16 if args.chunk else END
 for f in range(start,stop+1):s.frame_set(f);s.render.filepath=os.path.join(output_dir,f'frame_{f:04d}.png');render_still()
