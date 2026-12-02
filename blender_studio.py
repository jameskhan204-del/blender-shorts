"""The Pawnshop of Borrowed Time: original procedural narrative sets. Blender -- preview | full start end.
All animation is evaluated from time, so arbitrary matrix chunks render identically.
"""
import bpy, math, json, os, sys, time
from pathlib import Path
from mathutils import Vector, Matrix
R=Path(__file__).resolve().parent; C=json.loads((R/'story_config.json').read_text())
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['preview']; mode=A[0]
if mode not in ('preview','full'): raise SystemExit('Expected preview or full')
start=int(A[1]) if len(A)>1 else 1; end=int(A[2]) if len(A)>2 else 1346
if not 1<=start<=end<=1346: raise SystemExit('Invalid frame range')
OUT=Path(os.environ.get('RENDER_OUTPUT',R/'build')); OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=6;s.cycles.adaptive_threshold=.05;s.cycles.denoising_input_passes='RGB_ALBEDO';s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.filter_width=1.8;s.render.filter_size=1.8;s.cycles.use_adaptive_sampling=True
s.cycles.max_bounces=1;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=0;s.cycles.transmission_bounces=2;s.render.use_persistent_data=True
s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=int(os.environ.get('RENDER_SCALE','100'));s.render.fps=24;s.frame_start=1;s.frame_end=1346
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
s.world=bpy.data.worlds.new('Story world');s.world.use_nodes=True;world=s.world.node_tree.nodes['Background']

def rgb(h):
 a=[int(h[i:i+2],16)/255 for i in (1,3,5)];return tuple(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in a)
def mat(name,color,kind='plain',metal=0,emit=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*rgb(color),1);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=.48
 if emit:p.inputs['Emission Color'].default_value=m.diffuse_color;p.inputs['Emission Strength'].default_value=emit
 if kind!='plain':
  tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value={'wood':4,'wall':24,'cloth':85,'grass':30,'iron':36}[kind];tex.inputs['Detail'].default_value=3
  wave=n.new('ShaderNodeTexWave');wave.wave_type='BANDS';wave.bands_direction='X';wave.inputs['Scale'].default_value=3 if kind=='wood' else 32;wave.inputs['Distortion'].default_value=4 if kind=='wood' else .7
  mix=n.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.45;l.new(tex.outputs['Fac'],mix.inputs[1]);l.new(wave.outputs['Color'],mix.inputs[2])
  ramp=n.new('ShaderNodeValToRGB');c=rgb(color);ramp.color_ramp.elements[0].color=tuple(v*.63 for v in c)+(1,);ramp.color_ramp.elements[1].color=tuple(min(1,v*1.35+.015) for v in c)+(1,);l.new(mix.outputs['Color'],ramp.inputs[0]);l.new(ramp.outputs['Color'],p.inputs['Base Color'])
  bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.16 if kind!='wall' else .08;bump.inputs['Distance'].default_value=.025;l.new(tex.outputs['Fac'],bump.inputs['Height']);l.new(bump.outputs['Normal'],p.inputs['Normal'])
 return m
M={}
for n,c,k,met,em in [('oak','#B57B48','wood',0,0),('darkwood','#694631','wood',0,0),('wall','#E6D8C8','wall',0,0),('wallblue','#B7CDD5','wall',0,0),('wallrose','#E4C7C3','wall',0,0),('cream','#F5F0DD','wall',0,0),('grass','#5A9445','grass',0,0),('iron','#536070','iron',.75,0),('gold','#E1B445','iron',.55,0),('blue','#2582C2','cloth',0,0),('white','#F4EAD8','cloth',0,0),('navy','#26374B','cloth',0,0),('red','#AE5A51','cloth',0,0),('teal','#357A78','cloth',0,0),('yellow','#E1BA65','cloth',0,0),('black','#171A23','plain',0,0),('skin','#D99A76','plain',0,0),('skin2','#AD714F','plain',0,0),('hair','#362923','plain',0,0),('blond','#D9B154','plain',0,0),('pink','#ED798A','plain',0,0),('mouth','#421921','plain',0,0),('cyan','#42EFFF','plain',0,2),('glowgold','#FFE884','plain',0,2),('glass','#B3E9FA','plain',0,0),('sky','#0D1C40','plain',0,.18)]:M[n]=mat(n,c,k,met,em)
M['day_sky']=mat('Clear blue day sky','#78C5EF',emit=.25)
# The glass is a translucent pane; it is replaced with actual flying triangular shards.
gp=M['glass'].node_tree.nodes['Principled BSDF'];gp.inputs['Transmission Weight'].default_value=.8;gp.inputs['Roughness'].default_value=.12
SETS={}; current=None
def collection(name):
 global current
 current=bpy.data.collections.new(name);s.collection.children.link(current);SETS[name]=current
 return current
def place(o,parent=None):
 for c in list(o.users_collection):c.objects.unlink(o)
 current.objects.link(o)
 if parent:o.parent=parent
 return o
def empty(n,loc=(0,0,0),parent=None):
 o=bpy.data.objects.new(n,None);current.objects.link(o);o.parent=parent;o.location=loc;return o
def box(n,loc,dim,m,parent=None,bev=.025):
 bpy.ops.mesh.primitive_cube_add(size=1);o=place(bpy.context.object,parent);o.name=n;o.location=loc;o.scale=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(M[m]);
 if bev:
  mod=o.modifiers.new('Soft edge','BEVEL');mod.width=bev;mod.segments=2;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def cyl(n,loc,r,d,m,parent=None,bev=0):
 bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=d);o=place(bpy.context.object,parent);o.name=n;o.location=loc;o.data.materials.append(M[m]);
 if bev:
  mod=o.modifiers.new('Rounded rim','BEVEL');mod.width=bev;mod.segments=4;o.modifiers.new('Normals','WEIGHTED_NORMAL')
 return o
def line(n,a,b,r,m,parent=None):
 a,b=Vector(a),Vector(b);o=cyl(n,(a+b)*.5,r,(b-a).length,m,parent);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
def light(n,loc,power,color,size,target):
 bpy.ops.object.light_add(type='AREA',location=loc);o=place(bpy.context.object);o.name=n;o.data.energy=power;o.data.color=rgb(color);o.data.shape='DISK';o.data.size=size;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();return o
def look(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
def show(o,yes):
 o.hide_render=not yes
 for c in o.children:show(c,yes)
def ease(a,b,t):return max(0,min(1,(t-a)/(b-a)))
# Shapes generated as true round-section meshes for lock shackles and interlinked chain rings.
def addbox(v,f,center,dim):
 x,y,z=center;dx,dy,dz=[d/2 for d in dim];base=len(v);v.extend([(x+i*dx,y+j*dy,z+k*dz) for k in (-1,1) for j in (-1,1) for i in (-1,1)])
 f.extend([tuple(base+i for i in q) for q in [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]])
def tube(v,f,points,r=.025,sides=6):
 # parallel transported frame around a polyline, sufficient for small iron parts
 for i,p in enumerate(points):
  tangent=Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)]);tangent.normalize();axis=tangent.cross(Vector((0,1,0)))
  if axis.length<.1:axis=tangent.cross(Vector((0,0,1)))
  axis.normalize();other=tangent.cross(axis).normalized()
  for k in range(sides):v.append(tuple(Vector(p)+r*(math.cos(k*math.tau/sides)*axis+math.sin(k*math.tau/sides)*other)))
 base=len(v)-len(points)*sides
 for i in range(len(points)-1):
  for k in range(sides):f.append((base+i*sides+k,base+i*sides+(k+1)%sides,base+(i+1)*sides+(k+1)%sides,base+(i+1)*sides+k))
def mesh_obj(name,v,f,material,parent=None):
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(v,[],f);mesh.update();o=bpy.data.objects.new(name,mesh);current.objects.link(o);o.parent=parent;mesh.materials.append(M[material]);return o
def lockmesh(name,coords,parent=None,size=.14):
 v=[];f=[]
 for x,y,z in coords:
  addbox(v,f,(x,y,z),(size,size*.45,size*.72));
  pts=[(x-size*.32,y,z+size*.3),(x-size*.32,y,z+size*.65)]
  pts += [(x+size*.32*math.cos(math.pi-math.pi*j/8),y,z+size*.65+size*.32*math.sin(math.pi*j/8)) for j in range(9)]
  pts += [(x+size*.32,y,z+size*.3)]
  tube(v,f,pts,size*.09,6)
 return mesh_obj(name,v,f,'iron',parent)
def chainmesh(name,parent=None):
 v=[];f=[]
 for row in range(9):
  z=.36+row*.285
  for k in range(20):
   x=.05+k*.108;pts=[]
   for i in range(13):
    a=i*math.tau/12; pts.append((x+.088*math.cos(a),-.19+(.045*math.sin(a) if k%2 else 0),z+(.045*math.sin(a) if not k%2 else 0)))
   tube(v,f,pts,.014,4)
 return mesh_obj(name,v,f,'iron',parent)

def door(name,loc,angle=0,lock_count=0,golden=False):
 root=empty(name+' frame root',loc);root.rotation_euler[2]=angle
 box(name+' left jamb',(-.10,0,1.6),(.16,.22,3.2),'gold' if golden else 'cream',root)
 box(name+' right jamb',(2.20,0,1.6),(.16,.22,3.2),'gold' if golden else 'cream',root)
 box(name+' top jamb',(1.05,0,3.2),(2.45,.22,.16),'gold' if golden else 'cream',root)
 panel=empty(name+' panel',parent=root);box(name+' solid door',(1.05,-.03,1.58),(2.1,.16,3.08),'oak' if not golden else 'white',panel,.035)
 for z in (.65,1.45,2.25):box(name+' inset molding',(1.05,-.13,z),(1.75,.035,.045),'gold' if golden else 'darkwood',panel,.008)
 box(name+' handle',(1.85,-.17,1.38),(.12,.07,.12),'gold',panel,.025)
 locks=None;chains=None
 if lock_count:
  if lock_count==99:
   coords=[(.13+(i%11)*.185,-.235,.31+(i//11)*.285) for i in range(99)];locks=lockmesh('Exactly 99 heavy padlocks',coords,panel,.13);chains=chainmesh('Interlocking iron chain links',panel)
  else:
   coords=[(.90+i*.22,-.22,1.45) for i in range(lock_count)];locks=lockmesh(name+' padlocks',coords,panel,.23)
 return root,panel,locks,chains

def actor(name,pos,shirt='blue',hair='hair',skin='skin',face='neutral'):
 root=empty(name,pos);box(name+' torso',(0,0,1.5),(1,.5,1),shirt,root)
 head=empty(name+' head',(0,0,2.41),root);cyl(name+' cylindrical head',(0,0,0),.42,.82,skin,head,.14)
 # Full sculpted cap, back and side coverage, with separately tilted bangs.
 cyl(name+' full hair cap',(0,0,.36),.44,.20,hair,head,.035)
 box(name+' hair back',(0,.31,.22),(.70,.25,.38),hair,head,.10)
 for sign in (-1,1):
  side=box(name+' thick side hair',(sign*.35,.08,.22),(.18,.52,.36),hair,head,.06)
 for i,(x,z,angle) in enumerate([(-.29,.32,-.32),(-.16,.36,-.22),(0,.38,.05),(.16,.36,.22),(.29,.32,.32)]):
  fringe=box(name+' chunky front fringe %d'%i,(x,-.32,z),(.21,.21,.25),hair,head,.055);fringe.rotation_euler[1]=angle
 for i,(x,y,z,angle) in enumerate([(-.27,-.08,.49,-.25),(-.10,.06,.52,-.15),(.10,-.03,.53,.15),(.27,.08,.49,.25)]):
  clump=box(name+' layered hair spike %d'%i,(x,y,z),(.24,.28,.22),hair,head,.05);clump.rotation_euler[1]=angle
 features={}
 for exp in ('neutral','happy','fear','angry','smirk','cry','shock'):
  g=empty(name+' face '+exp,parent=head);features[exp]=g
  if exp=='shock':
   for x in (-.09,.09):
    box('wide white eye',(x,-.403,.08),(.065,.014,.105),'white',g,.015);box('shock pupil',(x,-.418,.08),(.024,.012,.055),'black',g,.006)
  elif exp in ('happy','fear'):
   for x in (-.09,.09):
    if exp=='happy':
     line('bold happy eye',(x-.045,-.405,.055),(x,-.405,.11),.0073,'black',g);line('bold happy eye',(x,-.405,.11),(x+.045,-.405,.055),.0073,'black',g)
    else:
     side=1 if x<0 else -1
     line('bold frightened eye',(x-side*.042,-.405,.11),(x+side*.042,-.405,.06),.0073,'black',g)
     line('bold frightened eye',(x+side*.042,-.405,.06),(x-side*.042,-.405,.01),.0073,'black',g)
  else:
   for x in (-.09,.09):
    box('large cartoon eye',(x,-.398,.075),(.052,.018,.12),'black',g,.012)
    if exp=='angry':
     o=box('angry brow',(x,-.402,.16),(.105,.02,.015),'black',g,.006);o.rotation_euler[1]=-.35 if x<0 else .35
  if exp in ('fear','cry','shock'):
   box('open dark red mouth',(0,-.428,-.055),(.22,.02,.14),'mouth',g,.045)
   box('large pink tongue',(0,-.442,-.09),(.14,.014,.040),'pink',g,.015)
  elif exp in ('happy','smirk'):
   box('bold grin outline',(0,-.427,-.065),(.21,.02,.085),'black',g,.025)
   box('white clenched teeth',(0,-.442,-.060),(.17,.014,.038),'white',g,.008)
  else:
   box('bold cartoon mouth',(0,-.427,-.075),(.18,.02,.018),'black',g,.007)
  if exp=='cry':
   for x in (-.12,.12):
    shape=[(-.014,.01),(0,.045),(.014,.01),(.022,-.04),(.014,-.075),(0,-.09),(-.014,-.075),(-.022,-.04)]
    mesh_obj('large glowing blue teardrop',[(x+dx,-.43,z) for dx,z in shape],[tuple(range(8))],'cyan',g)
  # Enlarge the decals by 2.4 about the face centre, and wrap them to the
  # cylindrical head rather than projecting a floating billboard in front.
  for ob in g.children:
   if ob.type!='MESH':continue
   matrix=Matrix.Translation(ob.location) @ ob.rotation_euler.to_matrix().to_4x4() @ Matrix.Diagonal((*ob.scale,1))
   for vert in ob.data.vertices:
    co=matrix @ vert.co; x=co.x*2.4; z=co.z*2.4-.055
    x=max(-.405,min(.405,x));surface=-math.sqrt(max(.004,.42*.42-x*x))
    vert.co=(x,surface-.013+(co.y+.405),z)
   ob.location=(0,0,0);ob.rotation_euler=(0,0,0);ob.scale=(1,1,1)
 limbs={}
 for side,sign in [('L',-1),('R',1)]:
  arm=empty(name+' arm '+side,(sign*.74,0,1.97),root);box('square sleeve',(0,0,-.48),(.48,.48,1),shirt,arm);box('contrasting cuff',(0,-.006,-.91),(.49,.49,.12),'white',arm,.015);box('hand',(0,0,-1.04),(.38,.40,.14),skin,arm,.025)
  leg=empty(name+' leg '+side,(sign*.25,0,1.0),root);box('square leg',(0,0,-.5),(.48,.48,1),'blue' if name=='Hero' else 'navy',leg);box('white shoe sole',(0,-.06,-.98),(.48,.60,.10),'white',leg,.02);limbs['arm'+side]=arm;limbs['leg'+side]=leg
 if shirt=='blue':
  box('hoodie pocket',(0,-.263,1.29),(.58,.025,.22),'blue',root,.01)
  for x in (-.14,.14):box('raised white drawstring',(x,-.277,1.76),(.035,.035,.32),'white',root,.006)
 if shirt=='white':
  for x in (-.31,.31):box('layered gold lapel',(x,-.268,1.57),(.06,.035,.68),'gold',root,.01)
  box('gold tie',(0,-.27,1.57),(.11,.035,.40),'gold',root,.01)
 box(name+' backpack',(0,.34,1.50),(.74,.25,.76),'navy',root,.06)
 for x in (-.36,.36):box(name+' backpack strap',(x,-.27,1.59),(.045,.03,.62),'navy',root,.01)
 if name.startswith('Thief'):box('black face mask',(0,-.43,-.09),(.70,.04,.23),'black',head,.025)
 return {'root':root,'head':head,'faces':features,'limbs':limbs,'pos':Vector(pos),'default':face}
def expression(a,exp):
 for k,o in a['faces'].items():show(o,k==exp)
def yaw(a,angle):a['root'].rotation_euler[2]=angle

def walk_cycle(char,start_f,end_f,speed):
 # Deterministic same-time pose across chunk boundaries. speed is cycles/second.
 if not start_f <= s.frame_current <= end_f:return
 phase=(s.frame_current-start_f)/24*math.tau*speed
 swing=math.radians(38)*math.sin(phase)
 char['limbs']['legL'].rotation_euler[0]=swing
 char['limbs']['legR'].rotation_euler[0]=-swing
 char['limbs']['armL'].rotation_euler[0]=-swing
 char['limbs']['armR'].rotation_euler[0]=swing
 char['root'].location.z+=.025*(1-math.cos(2*phase))

# Four new sets. All positions below are global, spaced by 90m.
M['brick']=mat('Indigo brick','#29314C','wall');M['road']=mat('Asphalt','#303744','wall');M['marble']=mat('Ivory marble','#D7CCB3','wall');M['crimson']=mat('Crimson velvet','#9C1835','cloth');M['silver']=mat('Brushed silver','#C5D2DB','iron',.8);M['sunsky']=mat('Golden morning sky','#FFC879',emit=.3);M['orange']=mat('Sunset orange','#DA884D');M['glass'].node_tree.nodes['Principled BSDF'].inputs['Transmission Weight'].default_value=.5

def sphere(n,loc,r,m,parent=None):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=r);o=place(bpy.context.object,parent);o.name=n;o.location=loc;o.data.materials.append(M[m]);bpy.ops.object.shade_smooth();return o

def txt(n,text,loc,size,material,parent=None):
 curve=bpy.data.curves.new(n,'FONT');curve.body=text;curve.align_x='CENTER';curve.align_y='CENTER';curve.size=size;curve.extrude=.003;o=bpy.data.objects.new(n,curve);current.objects.link(o);o.parent=parent;o.location=loc;o.rotation_euler=(math.pi/2,0,0);curve.materials.append(M[material]);return o

M['casesilver']=mat('Bright silver for cash cases','#DBF4FF','plain',.3,.15)

def briefcase(n,loc,material='silver',parent=None):
 material='casesilver' if material=='silver' else material
 root=empty(n,loc,parent);box('Case body',(0,0,0),(.45,.16,.32),material,root,.035);box('Case band',(0,-.085,0),(.035,.015,.30),'gold' if material=='gold' else 'iron',root,.004)
 for sign in (-1,1):line('Handle upright',(sign*.11,0,.16),(sign*.11,0,.24),.015,material,root)
 line('Handle top',(-.11,0,.24),(.11,0,.24),.015,material,root);return root

def orb(n,pos,label=False,parent=None,r=.23):
 root=empty(n,pos,parent);sphere('Cyan time orb',(0,0,0),r,'cyan',root);cyl('Orb metal pedestal',(0,0,-r-.04),r*.8,.07,'gold',root)
 if label:txt('Orb label','5 YRS',(0,-r-.017,0),.13,'white',root)
 return root

def clock(x,y,z):
 o=cyl('Antique clock rim',(x,y,z),.35,.09,'gold');o.rotation_euler[0]=math.pi/2
 o=cyl('Antique clock face',(x,y-.055,z),.29,.015,'white');o.rotation_euler[0]=math.pi/2
 line('Clock hand',(x,y-.071,z),(x+.14,y-.071,z+.08),.012,'black');line('Clock hand',(x,y-.074,z),(x,y-.074,z+.19),.009,'black')

def lighting(x,name,warm=False):
 light(name+' softbox',(x-3,-6,6),850,'#FFE2B4' if warm else '#B6DFFF',5,(x,0,1.5));light(name+' rim',(x+4,2,5),700,'#FFCF82' if warm else '#58D8FF',4,(x,0,1.6))

def stars(x,y):
 for i in range(35):box('Star',(x-6+(i*79%1200)/100,y,4+(i*47%400)/100),(.045,.02,.045),'white',bev=0)

collection('pawnshop')
box('Shop floor',(0,0,-.1),(13,13,.2),'darkwood');box('Pawnshop rear wall',(0,4,3.7),(11,.2,7.4),'brick');box('Pawnshop side wall',(-5.4,0,2.8),(.2,8,5.6),'brick')
# A storefront facade behind the shop, integrated in the same custom set.
box('Storefront dark inset',(0,3.87,3.8),(4.6,.08,1.15),'black');txt('Neon storefront sign','TIME PAWN',(0,3.80,3.82),.68,'cyan')
for x in (-3.7,3.7):
 box('Clock shelf',(x,3.50,1.7),(.12,.5,3.2),'gold')
 for z in (1.0,2.0,3.0):
  box('Shelf plank',(x,3.15,z),(1.6,.65,.08),'darkwood');clock(x-.37,3.03,z+.38);clock(x+.35,3.03,z+.38)
box('Display counter base',(0,.45,.58),(3.4,1.05,1.16),'darkwood');box('Glass display top',(0,.44,1.20),(3.55,1.18,.11),'glass');box('Counter trim',(0,-.10,1.00),(3.45,.10,.10),'gold')
for x in (-1.25,-.6,.05,.7,1.25):orb('Counter time orb',(x,.55,1.53),label=x==.05,r=.20)
bell=cyl('Silver desk bell',(.98,-.03,1.27),.20,.11,'silver');sphere('Bell dome',(.98,-.03,1.34),.16,'silver');cyl('Bell button',(.98,-.03,1.52),.045,.05,'black')
ripple=[]
for i in range(3):
 bpy.ops.mesh.primitive_torus_add(major_radius=.20+i*.13,minor_radius=.012,location=(.98,-.03,1.53));o=place(bpy.context.object);o.name='Ding cyan ripple';o.data.materials.append(M['cyan']);ripple.append(o)
clerk=actor('Clerk',(-.85,1.35,0),'navy','hair',face='smirk');box('Clerk vest',(0,-.264,1.50),(.70,.035,.83),'black',clerk['root']);box('Clerk tie',(0,-.29,1.67),(.12,.025,.45),'red',clerk['root'])
seller=actor('Seller',(.75,-1.8,0),'blue','hair',face='happy');billion_shop=actor('Billionaire confrontation',(1.15,-1.45,0),'crimson','blond',face='smirk')
for a in (billion_shop,):
 for x in (-.28,.28):box('Gold suit lapel',(x,-.28,1.58),(.08,.03,.70),'gold',a['root'])
tradeorb=orb('Seller places time orb',(.65,-.2,2.0),True,r=.22);case=briefcase('Seller cash briefcase',(1.42,-1.90,1.0));ding=txt('Bell sound','DING!',(.98,-.08,1.93),.34,'cyan')
# Front interior backdrop used only for the rear over-the-shoulder angle.
otswall=box('Interior entrance backdrop',(.5,-4.35,2.5),(9,.12,5),'brick')
otsdoor=box('Interior door',(.8,-4.27,1.55),(1.5,.08,3.0),'darkwood')
# Separate hand-and-cuff prop enables an unobstructed tabletop bell press.
bellhand=empty('Clerk bell pressing hand',(.98,-.03,1.75));box('Bell pressing hand',(0,0,0),(.24,.26,.13),'skin',bellhand,.05);box('Bell pressing cuff',(-.30,.12,.12),(.50,.32,.24),'navy',bellhand,.04)
lighting(0,'Shop')
# An exterior establishing facade within the same location; camera sees it separately.
_before_exterior=set(current.objects)
box('Outside night alley',(0,-9,-.11),(16,10,.2),'road');box('Shop facade',(0,-4.8,2.6),(7,.2,5.2),'brick');box('Shop exterior entrance',(0,-4.92,1.6),(2.2,.08,3.2),'black');box('Neon sign backing',(0,-4.94,4.1),(5,.06,1.0),'black');txt('Exterior neon','TIME PAWN',(0,-5.0,4.1),.68,'cyan');box('Alley sky',(0,2,7.0),(60,.1,14),'sky');stars(0,1.9)
# Customer silhouette on the pavement, deliberately unreadable as a back-facing face.
silhouette=empty('Customer silhouette',(-1,-8,0));box('Silhouette coat',(0,0,1.3),(.70,.4,1.25),'black',silhouette,.08);sphere('Silhouette head',(0,0,2.15),.31,'black',silhouette)
for q in (-1,1):box('Silhouette leg',(q*.18,0,.38),(.27,.33,.75),'black',silhouette,.04)
for x in (-1.16,1.16):box('Glowing doorway edge',(x,-5.02,1.65),(.04,.04,3.3),'cyan')
exterior_objects=set(current.objects)-_before_exterior
# Compact watch inserts are placed as separate forearm props and shown only in inserts.
def wrist_insert(name,loc):
 root=empty(name,loc);box('Sleeved forearm',(-.06,0,0),(.80,.25,.24),'crimson',root,.09);sphere('Hand',(.39,0,0),.13,'skin',root)
 band=box('Gold watch band',(.05,-.14,0),(.19,.06,.29),'gold',root,.04)
 face=cyl('Gold watch bezel radius 0.14m',(.05,-.19,0),.14,.045,'gold',root);face.rotation_euler[0]=math.pi/2
 face=cyl('Watch black dial',(.05,-.22,0),.115,.02,'black',root);face.rotation_euler[0]=math.pi/2
 digits=txt('Watch digits 200 years','200 YRS',(.05,-.235,0),.052,'cyan',root)
 zero=txt('Watch digits zero','00:00',(.05,-.238,0),.065,'redglow',root)
 return root,digits,zero
M['redglow']=mat('Watch red glow','#FF263A',emit=2)
shopwatch,shop200,shopzero=wrist_insert('Shop wrist insert',(4.3,-2.8,2.4))
# Exact transmission/roughness, closed solid faceted geometry and bevel; no wireframe.
cm=bpy.data.materials.new('Solid translucent cyan ice');cm.use_nodes=True;ice=cm.node_tree.nodes['Principled BSDF'];ice.inputs['Base Color'].default_value=(.16,.8,.92,1);ice.inputs['Transmission Weight'].default_value=.85;ice.inputs['Roughness'].default_value=.12
# Preserve the requested principled ice parameters while mixing a clear surface
# for visibility under the requested single total-bounce limit.
out=cm.node_tree.nodes['Material Output'];mix=cm.node_tree.nodes.new('ShaderNodeMixShader');tr=cm.node_tree.nodes.new('ShaderNodeBsdfTransparent');mix.inputs[0].default_value=.45;ice.inputs['Emission Color'].default_value=(.05,.8,1,1);ice.inputs['Emission Strength'].default_value=.2;cm.node_tree.links.new(ice.outputs['BSDF'],mix.inputs[1]);cm.node_tree.links.new(tr.outputs[0],mix.inputs[2]);cm.node_tree.links.new(mix.outputs[0],out.inputs['Surface'])
shopcrystal=empty('Frozen billionaire ice shell',(1.15,-1.45,1.5))
verts=[]
for z,r in [(-1.5,.68),(-1.1,1.20),(.95,1.20),(1.35,.80)]:
 for i in range(6):
  ang=math.tau*i/6;verts.append((r*math.cos(ang),.78*r*math.sin(ang),z))
verts.append((0,0,1.72));verts.append((0,0,-1.65));faces=[]
for j in range(3):
 for i in range(6):faces.append((j*6+i,j*6+(i+1)%6,(j+1)*6+(i+1)%6,(j+1)*6+i))
for i in range(6):faces.append((18+i,18+(i+1)%6,24));faces.append(((i+1)%6,i,25))
mesh=bpy.data.meshes.new('Closed crystal mesh');mesh.from_pydata(verts,[],faces);mesh.update();shell=bpy.data.objects.new('Solid beveled ice crystal',mesh);current.objects.link(shell);shell.parent=shopcrystal;shell.data.materials.append(cm);bevel=shell.modifiers.new('Beveled ice facets','BEVEL');bevel.width=.075;bevel.segments=2


collection('vault'); X=90
box('Polished marble',(X,0,-.1),(13,12,.2),'marble');box('Penthouse back wall',(X,4,3.5),(12,.2,7),'darkwood')
for k in range(-3,4):
 x=X+k*1.5;box('Tall skyline window',(x,3.84,3.7),(1.34,.05,5.4),'sky');box('Window gold mullion',(x+.70,3.70,3.7),(.08,.08,5.5),'gold')
 for j in range(3):
  dx=(j-1)*.38;h=1+((k*7+j*3)%6)*.23;box('City silhouette',(x+dx,3.72,1.5+h/2),(.29,.05,h),'navy')
  for z in (2,2.5,3):box('City lit window',(x+dx,3.68,z),(.09,.02,.1),'glowgold',bev=0)
for x in (X-3.4,X+3.4):
 for z in (.7,1.5,2.3,3.1):
  box('Golden vault shelf',(x,1.9,z),(1.9,.65,.10),'gold')
  for dx in (-.6,0,.6):orb('Vault glowing orb',(x+dx,1.80,z+.26),r=.15)
billion=actor('Billionaire vault',(X,0,0),'crimson','blond',face='smirk')
for x in (-.30,.30):box('Gold suit lapel',(x,-.28,1.56),(.08,.03,.72),'gold',billion['root'])
vaultcase=briefcase('Golden time vault case',(X+.9,-.3,1.05),'gold');vaultorb=orb('Orb swept into case',(X+.4,-.1,2.0),r=.18)
vaultwatch,vault200,vaultzero=wrist_insert('Vault wrist insert',(X+5.0,-2.8,2.4))
lighting(X,'Vault',True)

collection('crash');X=180
box('Crash asphalt',(X,0,-.1),(16,16,.2),'road');box('Night sky',(X,5,5),(16,.1,10),'sky');stars(X,4.88)
for y in (-4,-1,2):box('Lane marking',(X,y,.015),(.13,1.5,.02),'white',bev=0)
for side in (-1,1):
 for y in (-4,-1,2,5):
  x=X+side*4;box('Guardrail post',(x,y,.5),(.10,.1,1),'silver');box('Guardrail',(x,y+1.0,.8),(.12,2.1,.15),'silver')
 for y in (-3,4):
  x=X+side*5;box('Streetlight pole',(x,y,2.6),(.12,.12,5.2),'iron');box('Streetlight glowing head',(x,y,5.2),(.7,.4,.16),'glowgold')
car=empty('Skidding car',(X-2,0,.45));box('Car chassis',(0,0,.42),(1.4,2.6,.65),'red',car,.14);box('Car cabin',(0,.2,.94),(1.25,1.3,.6),'navy',car,.10)
for x in (-.76,.76):
 for y in (-.80,.80):
  w=cyl('Black car wheel',(x,y,.15),.28,.15,'black',car);w.rotation_euler[0]=math.pi/2
for x in (-.46,.46):sphere('Bright headlights',(x,-1.32,.5),.14,'glowgold',car)
crashseller=actor('Seller in danger',(X+1.7,-1.3,0),'blue','hair',face='fear')
lighting(X,'Crash')

collection('sunrise');X=270
box('Expansive open sunrise sky',(X,35,16),(120,.1,64),'sunsky');box('Outdoor asphalt sidewalk',(X,0,-.1),(36,16,.2),'road');sphere('Morning sun',(X+7,34.7,12),2.5,'glowgold')
for j in range(-6,7):
 x=X+j*3.0;h=2.4+(j%4)*.8;box('Sunrise building',(x,7.0,h/2),(2.4,.8,h),'orange')
 for k in range(2):
  for z in (1,1.8):box('Sunrise window',(x+(k-.5)*.65,6.58,z),(.36,.03,.46),'glowgold')
for x in (X-7,X-3.5,X+3.5,X+7):
 cyl('Tree trunk',(x,4.2,.8),.15,1.6,'darkwood');sphere('Tree crown',(x,4.2,2.0),.85,'grass')
# Road and street furniture add depth to the walking route.
box('Sunrise road',(X,-4,-.075),(18,4,.06),'road')
for x in range(-8,9,3):box('Sunrise road marking',(X+x,-4,.0),(1.5,.12,.02),'white',bev=0)
for x in (X-3.5,X+3.5):
 box('Sunrise streetlight pole',(x,2.0,1.8),(.09,.09,3.6),'iron');box('Sunrise streetlight head',(x,2,3.65),(.48,.24,.12),'glowgold')
sunpeople=[];suncases=[]
for i in range(3):
 a=actor('Sunrise seller %d'%i,(X+(i-1)*1.4,0,0),['blue','teal','white'][i],['hair','blond','hair'][i],face='happy');a['root'].scale=(.65,.65,.65);sunpeople.append(a);suncases.append(briefcase('Sunrise silver briefcase',(.05,-.34,-1.22),'silver',a['limbs']['armR']))
lighting(X,'Sunrise',True)
collection('camera');bpy.ops.object.camera_add();cam=place(bpy.context.object);s.camera=cam;cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=36

# Each cut has two keyed poses. At the last frame of a shot interpolation becomes
# CONSTANT; the shot's start key interpolates LINEARLY to a 0.65 m dolly endpoint.
# Positions and targets are world coordinates. Interior OTS uses the clerk's
# shoulder in the foreground; his head is hidden in that one setup.
shot_specs=[
 (0,(-6.5,-13,7.2),(0,-4.8,2.9),30,36,0),
 (1.75,(-4.7,-11.7,6.6),(0,-4.8,3.1),33,36,0),
 (3.5,(-4.1,-3.1,2.9),(-.1,.45,1.5),35,36,0),
 (5.25,(3.8,-2.7,2.8),(.1,.5,1.55),35,36,0),
 (7,(-.65,2.9,2.65),(.7,-1.7,1.8),31,36,0),
 (8.75,(-1.15,2.7,2.8),(.7,-1.65,1.75),31,36,0),
 (10.5,(4.9,-5.5,1.1),(1.0,-1.8,1.7),31,36,0),
 (12.35,(5.4,-5.7,1.0),(1.4,-2.1,1.65),31,36,0),
 (14.2,(85.0,-4.4,3.7),(90,0,1.65),31,36,0),
 (16.1,(85.7,-5.5,2.9),(90,0,1.65),33,36,0),
 (18,(94.6,-5.0,.9),(90,0,1.85),35,36,0),
 (19.5,(93.6,-5.2,1.1),(90,0,1.8),38,36,0),
 (21,(95.5,-6,2.8),(95.05,-2.8,2.4),50,14,0),
 (22.75,(94.5,-6,2.8),(95.05,-2.8,2.4),50,14,0),
 (24.5,(93.4,-5.0,2.6),(90,0,1.85),38,36,0),
 (25.75,(87.6,-5.3,3.0),(90,0,1.85),36,36,0),
 (27,(-5.4,-6.6,3.0),(.15,0,1.8),26,36,0),
 (28.5,(-2.8,-7.5,3.0),(.15,0,1.8),27,36,0),
 (30,(3.9,-1.0,3.5),(-.35,.75,1.95),24,36,0),
 (31.5,(-3.2,-7.2,2.9),(.15,0,1.8),27,36,0),
 (33,(3.0,-3.0,2.9),(.98,-.03,1.38),45,36,0),
 (34.33,(3.2,-2.9,2.8),(.98,-.03,1.38),48,36,0),
 (35.67,(2.7,-3.4,3.0),(.98,-.03,1.38),45,36,0),
 (37,(-3.8,-3.8,3.2),(-.85,1.35,2.1),42,36,8),
 (38.375,(-3.2,-4.1,2.8),(-.85,1.35,2.15),43,36,-8),
 (39.75,(-3.6,.4,3.0),(1.15,-1.45,2.0),39,36,8),
 (41.125,(-3.0,.9,2.8),(1.15,-1.45,1.95),39,36,-8),
 (42.5,(177.5,-7.5,1.0),(180.5,-.4,1.15),27,36,0),
 (43.93,(177,-7.8,1.2),(180.5,-.4,1.15),27,36,0),
 (45.37,(182.1,-7.5,1.1),(180.3,-.5,1.1),27,36,0),
 (46.8,(4.8,-6,2.8),(4.35,-2.8,2.4),50,14,0),
 (48.15,(3.8,-6,2.8),(4.35,-2.8,2.4),50,14,0),
 (49.5,(2.0,-7.4,3.2),(.10,0,1.7),27,36,0),
 (51.2,(272.2,-8.8,2.9),(270,0,1.1),29,36,0),
 (52.83,(272.5,-9.0,2.7),(270,0,1.1),29,36,0),
 (54.46,(271.8,-9.0,3.1),(270,0,1.1),29,36,0),
]
def set_pose(pos,target,lens,sensor,roll,frame):
 cam.location=pos;look(cam,target);cam.rotation_euler.rotate_axis('Z',math.radians(roll));cam.data.lens=lens;cam.data.sensor_height=sensor
 cam.keyframe_insert(data_path='location',frame=frame);cam.keyframe_insert(data_path='rotation_euler',frame=frame)
 cam.data.keyframe_insert(data_path='lens',frame=frame);cam.data.keyframe_insert(data_path='sensor_height',frame=frame)
def configure_camera():
 for i,(seconds,pos,aim,lens,sensor,roll) in enumerate(shot_specs):
  first=round(seconds*24)+1;last=(round(shot_specs[i+1][0]*24) if i+1<len(shot_specs) else 1346)
  p=Vector(pos);a=Vector(aim);assert (p-a).length>=2.6,(i,(p-a).length)
  direction=(a-p).normalized();side=direction.cross(Vector((0,0,1))).normalized();movement=.65*side
  # Tracking final sellers: camera also travels backward with the subjects.
  if sensor<20:movement=direction*.65
  elif seconds>=51.2:movement=Vector((.32,-.57,0))
  set_pose(p,a,lens,sensor,roll,first);set_pose(p+movement,a if sensor<20 else a+movement*.18,lens,sensor,roll,last)
 for fc in cam.animation_data.action.fcurves:
  for i,k in enumerate(fc.keyframe_points):k.interpolation='LINEAR' if i%2==0 else 'CONSTANT'
 for fc in cam.data.animation_data.action.fcurves:
  for k in fc.keyframe_points:k.interpolation='CONSTANT'
configure_camera()

def animate(frame):
 t=(frame-1)/24;s.frame_set(frame)
 active='pawnshop' if t<14.2 or 27<=t<42.5 or 46.8<=t<51.2 else 'vault' if 14.2<=t<27 else 'crash' if 42.5<=t<46.8 else 'sunrise'
 for n,c in SETS.items():c.hide_render=n not in (active,'camera')
 for obj in exterior_objects:obj.hide_render=not (t<3.5)
 show(otswall,7<=t<10.5);show(otsdoor,7<=t<10.5)
 silhouette.location=(-1+0.9*ease(0,3.5,t),-8+1.5*ease(0,3.5,t),0)
 s.view_settings.exposure=.1 if active=='sunrise' else -.2;world.inputs['Color'].default_value=(*rgb('#FFD7A2' if active=='sunrise' else '#879EBF'),1);world.inputs['Strength'].default_value=.6 if active=='sunrise' else .45
 for a in (clerk,seller,billion_shop,billion,crashseller,*sunpeople):
  a['root'].location=a['pos'].copy();a['root'].rotation_euler=(0,0,0);a['head'].rotation_euler=(.035*math.sin(t*2),0,0)
  for o in a['limbs'].values():o.rotation_euler=(0,0,0)
  expression(a,a['default'])
 show(seller['root'],7<=t<14.2)
 if 7<=t<14.2:expression(seller,'happy')
 shop_billion_visible=27<=t<42.5 or 46.8<=t<51.2
 show(billion_shop['root'],shop_billion_visible)
 if shop_billion_visible:expression(billion_shop,'shock' if t>=40 else 'smirk')
 if 39.75<=t<42.5:
  # Turn the entire torso toward the clerk/counter; the head remains forward.
  yaw(billion_shop,math.atan2(-2.0,-2.8));billion_shop['head'].rotation_euler=(0,0,0)
 if 27<=t<33:
  clerk['root'].location.x=-1.45;billion_shop['root'].location=(1.70,-1.1,0);yaw(clerk,-.22);yaw(billion_shop,.25)
 show(clerk['root'],not (33<=t<37))
 if not (33<=t<37):expression(clerk,'smirk')
 if 7<=t<10.5:show(clerk['head'],False)
 show(bellhand,33<=t<37);bellhand.location.z=1.75-.18*ease(33.4,34.2,t)
 if 33<=t<37:show(billion_shop['root'],False)
 if 7<=t<10.5:yaw(seller,math.pi-.32)
 if 10.5<=t<14.2:
  seller['root'].location.x=.75+.65*ease(10.5,14.2,t);seller['root'].location.y=-1.8-1.15*ease(10.5,14.2,t);walk_cycle(seller,253,341,1.0);yaw(seller,.3)
 show(tradeorb,7<=t<10.5);tradeorb.location.z=2.0-.47*ease(7.5,8.7,t)
 show(case,10.5<=t<14.2);case.location=(1.5+.65*ease(10.5,14.2,t),-2.0-1.15*ease(10.5,14.2,t),.95+.15*math.sin(t*math.tau))
 clerk['limbs']['armR'].rotation_euler[0]=-.9*ease(33,34,t) if 33<=t<37 else 0
 for r in ripple:show(r,34<=t<37)
 show(ding,34<=t<37)
 billion['limbs']['armR'].rotation_euler[0]=-.9*math.sin(math.pi*ease(14.2,21,t));vaultorb.location.x=90+.4+.5*ease(14.2,21,t);vaultorb.location.z=2.0-.8*ease(14.2,21,t)
 show(vaultwatch,21<=t<24.5);show(vault200,21<=t<24.5);show(vaultzero,False)
 show(shopwatch,46.8<=t<49.5);show(shop200,46.8<=t<47.5);show(shopzero,47.5<=t<49.5);show(shopcrystal,49.5<=t<51.2)
 car.location=(179.25,3.3-6.3*ease(42.5,46.8,t),.45);car.rotation_euler[2]=.10*math.sin(math.pi*ease(42.5,46.8,t));expression(crashseller,'fear');crashseller['root'].location=(181.4-.9*ease(43,46.4,t),-1.8-.7*ease(43,46.4,t),-.45*ease(44,46.4,t));crashseller['root'].rotation_euler[1]=-.6*ease(44,46.4,t)
 for i,a in enumerate(sunpeople):
  a['root'].location.x+=.2*ease(51.2,56.08,t);a['root'].location.y=-1.5*ease(51.2,56.08,t);walk_cycle(a,1230,1346,1.0);yaw(a,.2);expression(a,'happy')
 bpy.context.view_layer.update()
frames=C['preview_frames'] if mode=='preview' else range(start,end+1)
if os.environ.get('RENDER_TEST_FRAMES'):frames=[int(x) for x in os.environ['RENDER_TEST_FRAMES'].split(',')]
if mode=='full':(OUT/'animation').mkdir(exist_ok=True)
durations=[];began=time.monotonic()
for count,fr in enumerate(frames,1):
 then=time.monotonic();animate(fr);s.render.filepath=str(OUT/(f'shot_{fr:04d}.png' if mode=='preview' else f'animation/frame_{fr:04d}.png'))
 print(f'RENDER_START frame={fr}',flush=True);bpy.ops.render.render(write_still=True);durations.append(time.monotonic()-then);mean=sum(durations)/len(durations)
 progress={'mode':mode,'completed_frames':count,'total_frames':len(frames),'timeline_frame':fr,'mean_frame_seconds':round(mean,3),'estimated_serial_render_seconds':round(mean*1346),'estimated_sixteen_worker_render_seconds':round(mean*85),'elapsed_seconds':round(time.monotonic()-began,2)}
 (OUT/'progress.json').write_text(json.dumps(progress,indent=2));print(f'Frame {fr}/1346 chunk {count}/{len(frames)} mean {mean:.2f}s',flush=True)
(OUT/'timing.json').write_text(json.dumps(progress,indent=2));print('RENDER_COMPLETE',mode,flush=True)
