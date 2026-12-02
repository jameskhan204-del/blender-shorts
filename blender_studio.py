"""The 99-Lock Door: procedural narrative sets. Blender -- preview | full start end.
All animation is evaluated from time, so arbitrary matrix chunks render identically.
"""
import bpy, math, json, os, sys, time
from pathlib import Path
from mathutils import Vector, Matrix
R=Path(__file__).resolve().parent; C=json.loads((R/'story_config.json').read_text())
A=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['preview']; mode=A[0]
if mode not in ('preview','full'): raise SystemExit('Expected preview or full')
start=int(A[1]) if len(A)>1 else 1; end=int(A[2]) if len(A)>2 else 1121
if not 1<=start<=end<=1121: raise SystemExit('Invalid frame range')
OUT=Path(os.environ.get('RENDER_OUTPUT',R/'build')); OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=12;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.filter_width=1.8;s.render.filter_size=1.8;s.cycles.use_adaptive_sampling=True
s.cycles.max_bounces=1;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=0;s.render.use_persistent_data=True
s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=int(os.environ.get('RENDER_SCALE','100'));s.render.fps=24;s.frame_start=1;s.frame_end=1121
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
 for exp in ('neutral','happy','fear','angry','smirk','cry'):
  g=empty(name+' face '+exp,parent=head);features[exp]=g
  if exp in ('happy','fear'):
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
  if exp in ('fear','cry'):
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

def room(name,wallcol,rugcol,locks):
 collection(name);box('Bedroom plank floor',(0,0,-.10),(7,7,.2),'oak');
 for x in range(-3,4):box('Floorboard seam',(x+.5,0,.006),(.014,7,.01),'darkwood',bev=0)
 box('Bedroom back wall',(0,3.5,2),(7,.18,4),wallcol);box('Bedroom left wall',(-3.5,0,2),(.18,7,4),wallcol);box('Bedroom right wall',(3.5,0,2),(.18,7,4),wallcol)
 box('Molding',(0,3.39,.14),(7,.12,.23),'cream');box('Bed frame',(-2.15,1.1,.35),(1.65,2.8,.5),'darkwood');box('Bed mattress',(-2.15,1.1,.68),(1.6,2.7,.26),'white');box('Bed cover',(-2.15,.58,.83),(1.6,1.6,.12),rugcol);box('Pillow',(-2.15,1.98,.86),(1.18,.55,.18),'cream')
 box('Desk',(2.4,1.1,.85),(1.6,1,.15),'oak')
 for x in (1.78,3.02):
  for y in (.72,1.48):box('Desk leg',(x,y,.42),(.1,.1,.8),'darkwood')
 box('Poster frame',(2.15,3.35,2.5),(1.35,.06,1.12),'darkwood');box('Poster',(2.15,3.30,2.5),(1.2,.02,.96),rugcol)
 box('Bedroom rug',(.1,-.7,.025),(2.5,1.7,.04),rugcol)
 d=door('Bedroom door',(-1.0,3.33,0),0,locks);light('Window daylight',(1,-4,5),700,'#FFF2DF',5,(0,1,1));return d
r1=room('bedroom_one','wallblue','blue',1)
firstkid=actor('Bedroom kid',(1.45,1.1,0),'blue','hair')
r3=room('bedroom_three','cream','teal',3)
kid1=actor('Kid one',(-1.5,.0,0),'red','hair');kid2=actor('Kid two',(1.55,.05,0),'teal','blond','skin2')
# Rich twin: porch and town gathering in a bright outdoor environment.
collection('town')
box('Plaza paving',(0,0,-.11),(18,16,.2),'cream')
box('Day blue sky',(0,8,7),(25,.1,12),'day_sky',bev=0)
for x,z in [(-5,7.5),(0,8.5),(5,7.4)]:
 for j in range(3):box('Soft white cloud',(x+(j-1)*.6,7.85,z+(j%2)*.15),(.9,.1,.35),'white',bev=.12)
box('Central house facade',(0,4.4,2.3),(5.4,.22,4.6),'wall')
box('Porch step',(0,2.6,.12),(5,1.1,.24),'oak')
td=door('Spotless golden-trimmed door',(-1.05,4.25,.25),0,0,True)
for sign in (-1,1):
 x=sign*6.1;box('Town house',(x,6,1.8),(4,.3,3.6),'wallrose' if sign<0 else 'wallblue')
 box('Town house roof',(x,6,3.75),(4.3,.5,.35),'darkwood')
 for dx in (-.9,.9):box('Town house window',(x+dx,5.8,2.0),(.8,.04,.9),'blue')
 x=sign*2.65;box('Tree trunk',(x,3,1.3),(.30,.30,2.6),'darkwood')
 for dx,dz in [(-.55,0),(0,.45),(.55,0)]:box('Tree leafy crown',(x+dx,3,3.7+dz),(1.15,.95,1.05),'grass',bev=.22)
 box('Plaza bench seat',(sign*3.3,-.4,.5),(1.8,.55,.16),'oak')
 box('Plaza bench back',(sign*3.3,-.12,.85),(1.8,.12,.65),'oak')
 for dx in (-.65,.65):box('Bench leg',(sign*3.3+dx,-.4,.25),(.12,.12,.5),'darkwood')
cyl('Stone fountain base',(2.3,3.5,.25),.80,.45,'cream',bev=.08);cyl('Fountain water',(2.3,3.5,.49),.70,.05,'blue');cyl('Fountain center',(2.3,3.5,1.6),.16,2.2,'cream');cyl('Raised fountain bowl',(2.3,3.5,2.70),.48,.15,'cream',bev=.04);cyl('Raised fountain water',(2.3,3.5,2.79),.39,.03,'blue')
town_twin=actor('Rich twin',(0,-1.05,0),'white','blond',face='happy')
crowd=[actor('Townsperson %d'%i,(x,y,0),shirt,h,'skin2' if i%2 else 'skin') for i,(x,y,shirt,h) in enumerate([(-1.8,.7,'teal','hair'),(-.8,1.0,'red','hair'),(.8,1.0,'blue','blond'),(1.8,.7,'yellow','hair')])]
light('Bright town daylight',(-3,-4,7),950,'#FFF2DE',6,(0,1,1))
# Upstairs corridor: cut wall around a real opening, plus decorative frames and moldings.
collection('hall');box('Hall wood floor',(0,0,-.1),(6,12,.2),'oak')
for y in range(-6,7):box('Floor board seam',(0,y,.008),(6,.012,.012),'darkwood',bev=0)
box('Left hallway wall',(-3.1,0,2.25),(.2,12,4.5),'wall');box('Hall end wall',(0,6.0,2.25),(6,.2,4.5),'wall')
for x in (-2.96,2.96):box('Hall baseboard',(x,0,.18),(.11,12,.25),'cream')
box('Right front wall',(3.1,-3.8,2.25),(.2,4.4,4.5),'wall');box('Right back wall',(3.1,3.8,2.25),(.2,4.4,4.5),'wall');box('Wall below window',(3.1,0,.55),(.2,3.2,1.1),'wall');box('Wall above window',(3.1,0,4.1),(.2,3.2,.8),'wall')
for y in (-1.6,1.6):box('Window vertical frame',(2.96,y,2.4),(.15,.12,2.65),'cream')
for z in (1.1,3.7):box('Window sill',(2.96,0,z),(.15,3.3,.12),'cream')
hallpane=box('Hall glass pane',(3,0,2.4),(.035,3.05,2.45),'glass',bev=0)
box('Night sky',(7,0,2.8),(.1,10,6),'sky',bev=0)
for i in range(32):
 y=-3.5+(i*71%700)/100;z=.7+(i*53%380)/100;box('Distant star',(6.9,y,z),(.02,.035,.035),'glowgold',bev=0)
for y in (-3,3.8):
 box('Framed hallway art',(-2.96,y,2.5),(.08,1.2,1.0),'darkwood');box('Art canvas',(-2.90,y,2.5),(.025,1,.8),'teal')
box('Hall runner',(0,-.3,.03),(1.2,8,.04),'red')
hd=door('Hero oak door',(-2.94,-.6,0),math.pi/2,99)
twin_hall_door=door('Twin clean door',(-2.94,-4.8,0),math.pi/2,0,True)
hero=actor('Hero',(-1.55,1.35,0),'blue','hair');twin=actor('Twin',(-.35,-.8,0),'white','blond');mom=actor('Mother',(-.8,2.8,0),'teal','hair');dad=actor('Father',(.8,2.8,0),'red','hair');thief=actor('Thief',(1.25,-.4,0),'navy','hair')
hallkey=light('Warm hallway key',(0,-4,5.5),800,'#FFF0DA',5,(0,0,1));moon=light('Moon through window',(4,0,4),230,'#16325C',3,(0,0,1.5))
shields=[]
for i in range(99):
 # Shield is a small beveled plate; an embossed colored center gives energy depth.
 a=empty('Energy shield %02d'%i);v=[(-.12,-.025,.13),(.12,-.025,.13),(.11,-.025,-.04),(0,-.025,-.16),(-.11,-.025,-.04),(-.12,.025,.13),(.12,.025,.13),(.11,.025,-.04),(0,.025,-.16),(-.11,.025,-.04)];f=[(0,1,2,3,4),(9,8,7,6,5)]+[(j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5)];mesh_obj('Pentagonal shield',v,f,'cyan' if i%2==0 else 'glowgold',a);shields.append(a)
# Night front lawn: the exterior wall is segmented around the upstairs aperture.
collection('exterior');box('Starry night backdrop',(0,5.0,7.2),(18,.1,8),'sky',bev=0)
for i in range(32):
 x=-7+(i*71%1400)/100;z=7.2+(i*47%290)/100;box('Outside star',(x,4.9,z),(.045,.02,.045),'glowgold',bev=0)
box('Front lawn',(0,0,-.10),(14,12,.20),'grass');box('Facade left',(-3.8,3,3.5),(4.4,.25,7),'wall');box('Facade right',(3.8,3,3.5),(4.4,.25,7),'wall');box('Facade lower',(0,3,1.75),(3.2,.25,3.5),'wall');box('Facade upper',(0,3,6.5),(3.2,.25,1),'wall')
for x in (-1.6,1.6):box('Exterior window jamb',(x,2.83,4.75),(.13,.15,2.5),'cream')
for z in (3.5,6):box('Exterior sill',(0,2.83,z),(3.3,.15,.13),'cream')
box('Interior through aperture',(0,3.55,4.75),(3.0,.05,2.3),'sky',bev=0)
exthief=actor('Thief outside',(0,3.0,3.7),'navy','hair',face='fear');expression(exthief,'fear')
shards=[]
for i in range(24):
 x=-1.4+(i%6)*.48;z=3.7+(i//6)*.52;v=[(-.17,0,-.13),(.18,0,-.10),(-.05,0,.19)];o=mesh_obj('Glass shard %02d'%i,v,[(0,1,2)],'glass');o.location=(x,2.75,z);shards.append((o,Vector((x,2.75,z)),i))
light('Night lawn moonlight',(1,-3,8),600,'#507BBF',6,(0,2,3));light('Window blue bounce',(-3,-1,5),200,'#16325C',4,(0,2,4))
# Camera is the only object outside set collections.
collection('camera');bpy.ops.object.camera_add();cam=place(bpy.context.object);cam.name='Story camera';cam.data.sensor_fit='VERTICAL';cam.data.sensor_height=36;s.camera=cam

def animate(frame):
 t=(frame-1)/24;s.frame_set(frame)
 active='bedroom_one' if t<5 else 'bedroom_three' if t<8 else 'town' if t<12.5 else 'hall' if t<36.5 or t>=39.5 else 'exterior'
 for n,c in SETS.items():c.hide_render=n not in (active,'camera')
 night=t>=24;s.view_settings.exposure=-.2 if night else .1;world.inputs['Color'].default_value=(*rgb('#91A7C8' if night else '#FFF5E8'),1);world.inputs['Strength'].default_value=.55 if night else .45
 hallkey.data.energy=1100 if night else 800;hallkey.data.color=rgb('#6286C9' if night else '#FFF0DA');moon.data.energy=600 if night else 140
 for a in [firstkid,kid1,kid2,town_twin,*crowd,hero,twin,mom,dad,thief,exthief]:
  a['root'].location=a['pos'].copy();a['root'].rotation_euler=(0,0,0);a['head'].rotation_euler=(0,0,0)
  for o in a['limbs'].values():o.rotation_euler=(0,0,0);o.scale=(1,1,1)
  expression(a,a['default'])
 # First bedroom: one child watches one padlock snap shut.
 r1[2].location.z=max(0,1.0*(1-ease(.3,.8,t)))
 yaw(firstkid,.35);firstkid['head'].rotation_euler[2]=-.25+.04*math.sin(t*2)
 for i,k in enumerate((kid1,kid2)):
  yaw(k,-.32 if i==0 else .32);k['limbs']['armR' if i==0 else 'armL'].rotation_euler[0]=1.15;expression(k,'happy')
 # Townspeople take short walking steps while cheering, without rigid sliding.
 yaw(town_twin,.20);expression(town_twin,'happy')
 for i,a in enumerate(crowd):
  yaw(a,.22 if i%2 else -.22)
  if 8<=t<12.5:
   a['root'].location.x+=.20*math.sin((t-8)*1.1+i)
   a['root'].location.y+=.12*math.cos((t-8)*1.1+i)
   walk_cycle(a,193,300,.9)
  expression(a,'happy')
 yaw(hero,.35);yaw(twin,-.25);yaw(mom,-.20);yaw(dad,.20);yaw(thief,.25)
 if 18<=t<24:
  hero['root'].location=(-1.65,.4,0)
  twin['root'].location=(1.05-.35*ease(18,23,t),-.5-1.0*ease(18,23,t),0)
  walk_cycle(twin,433,553,1.0)
 if 24<=t<29.5:
  twin['root'].location=(-.65,-.25,0);thief['root'].location=(1.35-.5*ease(24,28,t),.55-.65*ease(24,28,t),0)
  if t<28:walk_cycle(thief,577,672,.85)
  twin['head'].rotation_euler[2]=.20;thief['head'].rotation_euler[2]=-.18
 show(hero['root'],18<=t<24 or t>=29.5);show(mom['root'],18<=t<24);show(dad['root'],18<=t<24)
 show(thief['root'],24<=t<29.5 or 34<=t<36.5);show(twin['root'],t>=18 and not (29.5<=t<34))
 if t>=18 and not (29.5<=t<34):expression(twin,'smirk' if t<24 else 'fear' if t<39.5 else 'cry')
 if 18<=t<24 or t>=29.5:expression(hero,'neutral')
 if 18<=t<24:expression(mom,'angry');expression(dad,'angry')
 if 24<=t<29.5 or 34<=t<36.5:expression(thief,'neutral')
 # Small head/hand gestures enliven the narration while keeping faces front-angled.
 for i,a in enumerate((hero,twin,mom,dad)):
  a['head'].rotation_euler[0]=.06*math.sin(t*2.2+i*.7)
 if 29.5<=t<34:
  yaw(hero,-math.pi/2);hero['head'].rotation_euler[2]=.85
  hero['root'].location=Vector((-1.5,1.1,0));hero['root'].rotation_euler[1]=.12*math.sin(math.pi*ease(30.5,32.5,t))
  hero['limbs']['legR'].rotation_euler[0]=-math.pi/2*math.sin(math.pi*ease(30.5,32.5,t));hero['limbs']['legR'].scale.z=1.1
 q=ease(31.3,32.4,t);hd[1].location=(.65*q,-.70*q,-.25*q);hd[1].rotation_euler[1]=-.55*q
 for o in (hd[2],hd[3]):o.hide_render=t>=34
 hallpane.hide_render=t>=36.5
 for i,o in enumerate(shields):
  q=ease(34,36.5,t);ang=math.tau*i/99;r=.12+1.5*q;show(o,34<=t<36.5);o.location=(-2.2+3.1*q,r*math.cos(ang),1.7+r*.65*math.sin(ang));o.rotation_euler=(0,ang,0)
 if t>=39.5:
  q=ease(39.5,40.3,t);twin['root'].location=(.05,.1,-.52*q);twin['limbs']['legL'].rotation_euler[0]=1.25*q;twin['limbs']['legR'].rotation_euler[0]=1.25*q;hero['root'].location=(-1.1,.35,0);yaw(hero,.22);yaw(twin,-.25)
 # Exterior action: opening exists in the wall mesh, glass splits into flying pieces.
 q=ease(36.5,38.8,t);exthief['root'].location=(.1,3.05-4.6*q,4.55-3.95*ease(.38,1,q));exthief['root'].rotation_euler=(math.pi/2*(1-.35*ease(.38,1,q)),0,.4*ease(.38,1,q))
 for o,pos,i in shards:
  o.hide_render=not (36.5<=t<39.5);z=(i%4-1.5)*.55;x=(i%6-2.5)*.45;o.location=pos+Vector((x*q,-3*q,z*q-1.2*q*q));o.rotation_euler=(q*i*.21,q*i*.17,q*i*.31)
 # Narration-matched camera cuts. All camera-target distances are greater than 2.6 m.
 beat=int(t/1.5)%2
 if active=='bedroom_one':pos=((2.8,-6.0,3.3) if beat else (2.1,-6.3,2.9));aim=(-.2,2,1.7)
 elif active=='bedroom_three':pos=((2.4,-7.0,3.1) if beat else (-2.4,-7,3.3));aim=(0,1.0,1.6)
 elif active=='town':
  wide=int(t/1.5)%4 in (0,3);pos=((2.0,-12.5,4.2) if wide else (1.0,-7.5,3.2));aim=(0,1.0,1.8)
 elif active=='exterior':pos=((3.5,-10,4.0) if beat else (-3.5,-10,4.4));aim=(0,1.0,2.7)
 elif t<18:
  k=ease(12.5,18,t);pos=(1.8-1.0*k+(.5 if beat else -.5),-5.5+1.5*k,2.9+(.25 if beat else -.15));aim=(-2, .5,1.7)
 elif t<24:pos=((1,-7.3,3.0) if beat else (-.8,-7.4,2.9));aim=(-.3,.8,1.8)
 elif t<29.5:pos=((.8,-6.8,2.0) if beat else (-.8,-6.8,2.1));aim=(.1,-.1,1.8)
 elif t<34:pos=((1.8,-5.8,2.5) if beat else (2.1,-6.0,3.1));aim=(-1.8,.6,1.7)
 elif t<36.5:pos=((1.8,-5.5,2.3) if beat else (2.1,-5.8,2.9));aim=(-.8,.4,1.8)
 else:pos=((.55,-4.8,2.8) if beat else (-.5,-4.8,2.9));aim=(-.5,.25,2.0)
 cam.location=pos;look(cam,aim);cam.data.lens=38
 assert (Vector(pos)-Vector(aim)).length>=2.6
 bpy.context.view_layer.update()
frames=C['preview_frames'] if mode=='preview' else range(start,end+1)
if os.environ.get('RENDER_TEST_FRAMES'): frames=[int(x) for x in os.environ['RENDER_TEST_FRAMES'].split(',')]
if mode=='full':(OUT/'animation').mkdir(exist_ok=True)
durations=[];began=time.monotonic()
for count,fr in enumerate(frames,1):
 then=time.monotonic();animate(fr);s.render.filepath=str(OUT/(f'shot_{fr:04d}.png' if mode=='preview' else f'animation/frame_{fr:04d}.png'))
 print(f'RENDER_START frame={fr}',flush=True);bpy.ops.render.render(write_still=True);durations.append(time.monotonic()-then);mean=sum(durations)/len(durations)
 progress={'mode':mode,'completed_frames':count,'total_frames':len(frames),'timeline_frame':fr,'mean_frame_seconds':round(mean,3),'estimated_serial_render_seconds':round(mean*1121),'estimated_sixteen_worker_render_seconds':round(mean*71),'elapsed_seconds':round(time.monotonic()-began,2)}
 (OUT/'progress.json').write_text(json.dumps(progress,indent=2));print(f'Frame {fr}/1121 chunk {count}/{len(frames)} mean {mean:.2f}s',flush=True)
(OUT/'timing.json').write_text(json.dumps(progress,indent=2));print('RENDER_COMPLETE',mode,flush=True)
