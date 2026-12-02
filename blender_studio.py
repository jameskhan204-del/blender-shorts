import bpy, math, os, sys, json, time, random
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(9)
DURATION=47.255510; FPS=24; END=int(round(float(DURATION)*24))
s=bpy.context.scene;s.frame_start=1;s.frame_end=END;s.render.fps=FPS;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=100
s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=6;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.05;s.cycles.max_bounces=1;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=0;s.cycles.transmission_bounces=2;s.cycles.use_denoising=True;s.cycles.denoising_input_passes='RGB_ALBEDO';s.render.use_persistent_data=True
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
 bpy.ops.object.light_add(type='SUN',location=(0,0,12));o=bpy.context.object;o.data.energy=3.8;o.data.color=(1,.65,.37);o.rotation_euler=(.35,-.5,-.3);o.data.angle=math.radians(3)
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
 if 'NPC' in name or 'Crowd' in name or 'Nurse' in name:body='worker_suit';pants='navy';hair='dark'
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
def battery(root,label,fill,col='glowgreen'):
 def p(o):o.parent=root;return o
 p(cube('battery casing',(0,0,3.08),(1.48,.12,.42),M['dark'],.05));p(cube('battery charge',(-.66+fill*.66,-.07,3.08),(max(.06,1.28*fill),.06,.25),M[col],.02));p(cube('battery cap',(.8,0,3.08),(.12,.1,.17),M['dark']));p(text(label,(0,-.115,3.1),.2,M['dark'] if fill>.4 else M['white']))
def sign(label,x,y,z,w=3):
 cube(label+' board',(x,y,z),(w,.18,.62),M['navy'],.06);text(label,(x,y-.105,z),.31,M['white'])
def area(x):cube('ground',(x,3,-.12),(32,32,.2),M['grass'])
def house(x,y,col):
 cube('house',(x,y,2.25),(3,2.7,4.5),M[col]);roof=cube('sloped roof',(x,y,4.75),(3.5,3.1,.4),M['roof']);
 for dx in [-.9,.9]:cube('window',(x+dx,y-1.36,1.75),(.55,.05,.7),M['tile']);cube('window crossbar',(x+dx,y-1.4,1.75),(.04,.04,.7),M['white'])
 cube('door',(x,y-1.38,.75),(.6,.05,1.5),M['wood'])
 for dx in [-.9,.9]:
  cube('upper window',(x+dx,y-1.36,3.6),(.55,.05,.7),M['tile']);cube('upper window crossbar',(x+dx,y-1.4,3.6),(.04,.04,.7),M['white']);cube('window sill',(x+dx,y-1.45,3.19),(.7,.16,.1),M['wall'])
# Plaza
area(0);cube('paved plaza',(0,1,-.01),(19,14,.08),M['road'])
for x in [-8,-4.5,4.5,8]:house(x,7,'brick' if x>0 else 'wall');tree(x+1.7,4.8)
for x in range(-9,10,2):cube('fence post',(x,5.3,.48),(.12,.13,.95),M['white'])
for z in [.25,.7]:cube('fence rail',(0,5.3,z),(19,.08,.1),M['white'])
cube('SLEEP ATM',(3,2,1.25),(1.25,.75,2.5),M['navy']);cube('ATM glowing screen',(3,1.6,1.6),(.8,.05,.8),M['glowgreen']);text('CASH',(3,1.56,1.58),.17,M['dark']);sign('SLEEP ATM',3,1.54,2.75,2.1)
leo=make_character('HERO_RIG',-.8,0,0);battery(leo,'85%',.85)
boss=make_character('Rich boss',1.6,.2,0,'suit','suit','smug_grin');battery(boss,'12H',1)
for j,x in enumerate([-6,-4,-2,4.9,6.5,8]):
 a=make_character('Plaza NPC '+str(j),x,3.1,0,'coveralls','jeans','zombie_tired',scale=.8);battery(a,'8%',.08,'gloworange')
# Clinic
area(90);cube('clinic tiled floor',(90,2,.01),(18,15,.1),M['tile']);cube('clinic back wall',(90,7,2.7),(18,.2,5.4),M['wall']);
for x in [81,99]:cube('clinic side wall',(x,2.5,2.7),(.2,9,5.4),M['wall'])
for x in [84,88,92,96]:cube('clinic window',(x,6.85,3),(2,.08,2),M['tile']);cube('window mullion',(x,6.75,3),(.08,.09,2),M['white'])
for x in [86,90,94]:cube('ceiling strip',(x,3,5),(2,.5,.08),M['white'])
sign('SLEEP CLINIC',90,6.6,4.7,5);cube('reception desk',(85,3,.7),(3,1,1.4),M['white']);cube('transfer chair seat',(92,2,.7),(2,1.4,.25),M['glowgreen']);cube('transfer chair back',(92,2.65,1.4),(2,.25,1.5),M['green'] if 'green' in M else M['glowgreen']);cube('cash stack',(87,2.3,1.55),(.6,.4,.12),M['grass'])
mom=make_character('Mom clinic',92,1.7,.48,'cardigan','navy','worried_glossy');battery(mom,'1%',.01,'glowred');nurse=make_character('Nurse',87,1,0,'coveralls','jeans','happy_wide')
# tracks
area(180);cube('crossing road',(180,2,.01),(18,9,.09),M['road'])
for y in [1.1,2.6]:cube('steel rail',(180,y,.12),(22,.13,.14),M['silver'])
for x in range(169,192):cube('wooden rail tie',(x,1.85,.08),(.18,2.4,.13),M['wood'])
for x in [172,188]:
 cyl('gate pole',(x,3.4,1.7),.1,3.4,M['red']);arm=cube('crossing gate',(x+(1.8 if x==172 else -1.8),3.4,1.65),(3.6,.1,.14),M['white'])
for x in [173,177,183,187]:house(x,7,'brick');tree(x+1.5,5)
train=cube('red silver train',(187,1.8,1.4),(5,1.5,2.5),M['silver']);stripe=cube('train red stripe',(187,.99,1.5),(5,.05,.5),M['red']);cube('grocery bag',(179,.2,.3),(.5,.4,.6),M['wood'])
for x in [178.5,179.5]:
 bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=6,radius=.19,location=(x,0,.18));bpy.context.object.data.materials.append(M['red'])
trackmom=make_character('Mom on tracks',180,1.2,.1,'cardigan','navy','sleeping_zzz');trackmom.rotation_euler[1]=math.radians(70);battery(trackmom,'1%',.01,'glowred');runner=make_character('HERO_RIG rescue',176,-.2,0,'hoodie','jeans','shock_open');battery(runner,'85%',.85)
# town hall
area(270);cube('town hall floor',(270,2,0),(20,14,.12),M['wall']);cube('town hall back',(270,7,3.2),(20,.3,6.4),M['wall']);cube('red carpet',(270,0,.09),(3,12,.08),M['red'])
for x in [263,266,274,277]:cyl('marble column',(x,6,2.6),.35,5.2,M['white']);cube('column cap',(x,6,5.2),(1,1,.25),M['white'])
cube('stage',(270,4,.45),(12,3,.9),M['wood']);cube('podium',(267.2,2.5,1.2),(1.2,.8,1.5),M['navy']);cyl('microphone',(267.2,2.4,2.1),.05,.7,M['dark']);sign('TOWN HALL',270,6.7,5.8,4.5)
cyl('emerald glass tank',(272,4,2.15),.92,3.4,M['glass']);cyl('tank energy core',(272,4,2.15),.65,2.9,M['glowgreen']);curtainL=cube('curtain left',(271.35,3.4,2.7),(1.35,.1,4),M['red']);curtainR=cube('curtain right',(272.65,3.4,2.7),(1.35,.1,4),M['red']);cube('refund console',(274,2.4,1),(1.1,.8,1.6),M['dark']);lever=cyl('red refund lever',(274,2.4,2),.08,.9,M['red']);lever.rotation_euler[1]=.6;sign('REFUND',274,1.95,1.4,1.8)
mayor=make_character('Mayor',267.3,2.2,.9,'suit','suit','smug_grin');before=set(mayor.children);battery(mayor,'100%',1);normalbar=set(mayor.children)-before;before=set(mayor.children);battery(mayor,'-99% DEBT',.01,'glowred');debtbar=set(mayor.children)-before
for obs,initial in [(normalbar,False),(debtbar,True)]:
 for ob in obs:
  for t,hidden in [(1,initial),(round(44.6*FPS),not initial)]:ob.hide_render=hidden;ob.keyframe_insert('hide_render',frame=t)
hallleo=make_character('HERO_RIG stage',269,1,0,'hoodie','jeans','shock_open');hallmom=make_character('Mom restored',271,-1,0,'cardigan','navy','happy_wide');battery(hallmom,'100%',1)
for j,x in enumerate([263.5,265,266.3,273,275,277]):make_character('Crowd '+str(j),x,-1.5,0,'coveralls','jeans','happy_wide',scale=.8)
zzz=text('Zzz',(0,-.2,3.8),.45,M['white']);zzz.parent=mayor
for t,hidden in [(1,True),(round(44.6*FPS),False)]:zzz.hide_render=hidden;zzz.keyframe_insert('hide_render',frame=t)
guard1=make_character('Guard left',266.15,2.3,.9,'coveralls','jeans','worried_glossy',scale=.84);guard2=make_character('Guard right',268.5,2.3,.9,'coveralls','jeans','worried_glossy',scale=.84)
for guard in (guard1,guard2):
 x0=guard.location.x
 for t,dx in [(44.6,0),(47.2,-2.8)]:guard.location.x=x0+dx;guard.keyframe_insert('location',frame=round(t*FPS))
# ATM customer touches the kiosk while a sleep beam and banknotes appear.
customer=make_character('ATM customer',3.6,.2,0,'coveralls','navy','happy_blush',scale=.85)
for ob in customer.children:
 if ' arm' in ob.name and ob.location.x<0:ob.rotation_euler[0]=-1.05
beam=cube('ATM transfer beam',(3.25,.85,2.15),(.11,1.3,.11),M['glowgreen'])
for t,on in [(1,False),(3.5,True),(5.8,False)]:beam.hide_render=not on;beam.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
for i in range(3):
 bill=cube('ATM crisp cash bill',(3.4+i*.15,.65,1.15+i*.05),(.42,.04,.24),M['grass'])
 for t,on in [(1,False),(4.3,True),(5.8,False)]:bill.hide_render=not on;bill.keyframe_insert('hide_render',frame=max(1,round(t*FPS)))
# Pose clinic Mom in her chair and reinforce the gesture with alternating steps.
for ob in mom.children:
 if ' leg' in ob.name:ob.rotation_euler[0]=-1.05
 if ' shoe' in ob.name:ob.location.y-=.32;ob.location.z+=.28
for actor,phase in [(leo,0),(runner,1),(hallleo,2)]:
 for ob in actor.children:
  if ' arm' in ob.name or ' leg' in ob.name:
   side=(1 if ob.location.x>0 else -1)*(-1 if ' arm' in ob.name else 1)
   for f in range(1,END+1,8):
    ob.rotation_euler[0]=side*.35*math.sin(2*math.pi*1.5*f/FPS+phase);ob.keyframe_insert('rotation_euler',frame=f)
# Guards reach across to the Mayor's arms; bodies and hands move together.
for guard,side in [(guard1,1),(guard2,-1)]:
 for ob in guard.children:
  if (' arm' in ob.name or ' hand' in ob.name) and ob.location.x*side>0:
   for t,ang in [(44.5,0),(45.0,side*-.9),(47.2,side*-.9)]:ob.rotation_euler[1]=ang;ob.keyframe_insert('rotation_euler',frame=round(t*FPS))
# Hero moves beside Mom for the embrace, with arms extended.
for ob in hallleo.children:
 if ' arm' in ob.name:
  for t,a in [(42.1,0),(43.0,-1.0),(44.5,-1.0)]:ob.rotation_euler[0]=a;ob.keyframe_insert('rotation_euler',frame=round(t*FPS))
# Expression changes are keyed on the actors, using the cropped reference image tiles.
swap_faces(leo,[(0,'neutral_smile')]);swap_faces(boss,[(0,'cool_shades'),(7.4,'cocky_grin')]);swap_faces(mom,[(0,'worried_frown'),(15.4,'nervous_sweat'),(17.0,'terrified_scream')]);swap_faces(runner,[(0,'frustrated_scrunch'),(25,'furious_vein')]);swap_faces(hallleo,[(0,'furious_vein'),(32.4,'gritting_angry'),(42.2,'happy_blush')]);swap_faces(hallmom,[(0,'happy_blush'),(43.2,'crying_waterfall')]);swap_faces(mayor,[(0,'cocky_grin'),(44.6,'peaceful_sleeping')])
# Yellow street centreline, sidewalks, lamps and brick façades.
for x in range(-10,11,3):cube('yellow dashed road line',(x,-2,.09),(1.6,.12,.04),M['yellow'])
for y in [-4.5,4.6]:cube('concrete sidewalk',(0,y,.03),(23,1,.14),M['wall'])
for x in [-9,0,9]:
 cyl('streetlight post',(x,4,2.2),.07,4.4,M['metal']);cube('street lamp',(x,4,4.4),(.6,.35,.12),M['white'])
# Clinic drain tube, receipt bills and some architectural color.
tube=cube('glowing sleep transfer tube',(89,2,1.8),(5,.08,.08),M['glowgreen']);
for x in [85,85.2,85.4]:cube('rent cash bill',(x,2.4,1.46),(.4,.22,.02),M['grass'])
# Crossing props: bread, warning marks and express train headlights (parented to locomotive).
cube('baguette',(179.3,.2,.23),(.65,.15,.15),M['gold'],.06)
for dx in [-1.5,-.5,.5,1.5]:
 pane=cube('train window',(187+dx,.98,1.9),(.65,.035,.65),M['navy']);pane.parent=train;pane.location-=train.location
for dx in [-1.6,1.6]:
 light=cube('express glowing headlights',(187+dx,.94,.9),(.38,.07,.27),M['gold']);light.parent=train;light.location-=train.location
for x in [264,276]:
 cyl('camera tripod leg',(x,-4,1),.04,2,M['dark']);cube('TV broadcast camera',(x,-4,2.1),(.9,.45,.42),M['dark'])
for x in [263,265,275,277]:cube('crowd barrier',(x,-3.2,.6),(1.7,.1,.65),M['metal'])
# Keep the recovered Mom off the tank reveal and introduce her only at the wake-up shot.
for t,x in [(0,280),(42.1,280),(42.2,271)]:hallmom.location.x=x;hallmom.keyframe_insert('location',frame=max(1,round(t*FPS)))
# Key pose the collapsing mother, sprint lean, curtain action, sleeping mayor, and timed hug.
for t,angle in [(18.4,0),(20.0,math.radians(80)),(23.8,math.radians(80)),(25.3,math.radians(80))]:trackmom.rotation_euler[1]=angle;trackmom.keyframe_insert('rotation_euler',frame=round(t*FPS))
for t,x,y in [(23.8,180,1.2),(24.8,180,1.2),(26.2,181.2,-.9)]:trackmom.location.x=x;trackmom.location.y=y;trackmom.keyframe_insert('location',frame=round(t*FPS))
runner.rotation_euler[0]=math.radians(18)
for t,angle in [(44.6,0),(45.2,math.radians(-30)),(47.2,math.radians(-30))]:mayor.rotation_euler[1]=angle;mayor.keyframe_insert('rotation_euler',frame=round(t*FPS))
for t,x,y in [(41.9,273,1),(42.5,270.2,-1.2),(44.5,270.2,-1.2)]:hallleo.location.x=x;hallleo.location.y=y;hallleo.keyframe_insert('location',frame=round(t*FPS))
# Back and front walls, ceiling, windows and structural detail for an enclosed clinic.
cube('clinic front wall',(90,-10.5,2.7),(18,.2,5.4),M['wall']);cube('clinic ceiling',(90,2,5.5),(18,25,.15),M['white'])
for x in [86,90,94]:
 bpy.ops.object.light_add(type='AREA', location=(x,1.5,5.15)); lamp=bpy.context.object;lamp.name='Clinic soft ceiling light';lamp.data.energy=250;lamp.data.shape='DISK';lamp.data.size=4
# Fountain and glass balcony accents.
cyl('civic fountain',(263.5,2,.25),1.15,.5,M['silver']);cyl('fountain water',(263.5,2,.53),.9,.06,M['tile']);cube('glass balcony',(270,6.3,3.3),(9,.07,.7),M['glass'])
# Animated train approach, curtain rip, lever and green energy bolts.
for ob in (train,stripe):
 base=ob.location.x
 for t,dx in [(21.5,6),(22.7,0),(25.7,-11)]:ob.location.x=base+dx;ob.keyframe_insert('location',frame=round(t*FPS))
for ob,direction in [(curtainL,-1),(curtainR,1)]:
 x=ob.location.x
 for t,dx in [(32.4,0),(33.8,1.3*direction)]:ob.location.x=x+dx;ob.keyframe_insert('location',frame=round(t*FPS))
for t,angle in [(36.6,.6),(37.3,-.8),(39,-.8)]:lever.rotation_euler[1]=angle;lever.keyframe_insert('rotation_euler',frame=round(t*FPS))
for j in range(7):
 bolt=cube('returning green bolt',(266+j*1.3,1,3.1),(0.12,.12,2.3),M['glowgreen']);bolt.rotation_euler[1]=(-.7+j*.22)
 for t,scale in [(38.9,0.001),(39.2,1),(42,1),(42.3,.001)]:bolt.scale=(scale,)*3;bolt.keyframe_insert('scale',frame=round(t*FPS))
# The sprint uses alternating limbs at 3.8 steps/second (one half-cycle per step).
for ob in runner.children:
 if ' arm' in ob.name or ' leg' in ob.name:
  side=1 if ob.location.x>0 else -1
  if ' arm' in ob.name:side=-side
  for f in range(round(23.8*FPS),round(26.6*FPS),3):
   ob.rotation_euler[0]=side*.55*math.sin((f/FPS-23.8)*math.pi*3.8);ob.keyframe_insert('rotation_euler',frame=f)
# Mayor is pulled out of frame as he falls asleep, and the restored Mom gently rises.
for t,x in [(44.6,267.3),(47.2,264.5)]:mayor.location.x=x;mayor.keyframe_insert('location',frame=round(t*FPS))
for t,z in [(42.2,-.25),(43.4,0)]:hallmom.location.z=z;hallmom.keyframe_insert('location',frame=round(t*FPS))
# Animated acting and purposeful movement, discontinuities occur only between shots.
for obj,keys in [(leo,[(0,-2.2,0),(3.5,-.8,0)]),(runner,[(23.8,176,-.2),(25.0,179,.0),(26.6,181,.0)]),(hallleo,[(26.6,264,0),(29,268,1),(32.4,269,1),(35,272.2,1.2),(37.3,273,1)])]:
 for t,x,y in keys:obj.location.x=x;obj.location.y=y;obj.keyframe_insert('location',frame=max(1,round(t*FPS)))
for obj,offset in [(leo,0),(boss,4),(mom,8),(runner,1),(hallleo,3),(mayor,5)]:
 for f in range(1,END+1,6):obj.rotation_euler[2]=.025*math.sin(f*.1+offset);obj.keyframe_insert('rotation_euler',index=2,frame=f)
# continuous blinking red glow
red=M['glowred'].node_tree.nodes.get('Principled BSDF').inputs['Emission Strength']
for f in range(1,END+1,12):red.default_value=2 if f//12%2 else .25;red.keyframe_insert('default_value',frame=f)
# shots cut on narrated events (shorter recording than original timing); each shot is <1.6 sec.
# camera points and compositions, cut to the story currently narrated.
segments=[(0,3.5,'plaza'),(3.5,5.8,'atm'),(5.8,8.6,'boss'),(8.6,11.4,'workers'),(11.4,15.4,'clinic'),(15.4,18.4,'mom'),(18.4,21.8,'tracks'),(21.8,23.8,'train'),(23.8,26.6,'rescue'),(26.6,29.4,'stage'),(29.4,32.4,'mayor'),(32.4,36.6,'tank'),(36.6,39.0,'lever'),(39,42.2,'stagewide'),(42.2,44.6,'wake'),(44.6,47.255,'debt')]
views={'plaza':((-1.3,-7,6.5),(-1.2,0,1.8),24),'atm':((4.6,-5,3.4),(3.1,1.2,1.8),42),'boss':((1.3,-5,1.2),(1.6,0,2.1),48),'workers':((-4,-5,3),(-4,3,2),38),'clinic':((90,-9,4),(90,1.8,2),36),'mom':((92,-4,3.2),(92,1.7,2.9),60),'tracks':((180,-8,5),(180,1,1.2),40),'train':((186,-6,3),(185,1,1.6),42),'rescue':((180,-10,4.2),(180,1,1.3),33),'stage':((267,-11,4.5),(268,3,2),35),'mayor':((267,-4,2.5),(267.3,2.2,3),48),'tank':((272,-6,4),(272,4,2.5),43),'lever':((274,-1.2,2.35),(274,2.4,1.8),65),'stagewide':((270,-13,6),(270,2,2),32),'wake':((270.5,-6,3),(270.5,-1,2.1),43),'debt':((267,-9,4.6),(267,2.2,2.8),35)}
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam;cam.data.lens=40
for start,end,name in segments:
 loc,target,lens=views[name];cut=start
 while cut<end-.01:
  stop=min(end,cut+1.35); f=max(1,round(cut*FPS)+1); last=max(f,round(stop*FPS)); variant=int((cut-start)/1.35)%2;loc2=(loc[0]+(.35 if variant else -.35),loc[1]+(.4 if variant else 0),loc[2]);
  for frame,shift in [(f,0),(last,.22)]:
   follow= (-2.8*max(0,min(1,(frame/FPS-44.6)/2.6))) if name=='debt' else 0; cam.location=(loc2[0]+shift+follow,loc2[1],loc2[2]-(1.2*frame/(3.5*FPS) if name=='plaza' else 0));look=(target[0]+follow,target[1],target[2]);cam.rotation_euler=(Vector(look)-cam.location).to_track_quat('-Z','Y').to_euler();
   if name=='mom':cam.rotation_euler.rotate_axis('Z',math.radians(8))
   cam.data.lens=lens+(3 if variant and name!='plaza' else 0);cam.keyframe_insert('location',frame=frame);cam.keyframe_insert('rotation_euler',frame=frame);cam.data.keyframe_insert('lens',frame=frame)
  cut=stop
# Linear moves; set each end key to constant so the following key cuts.
for action in [cam.animation_data.action,cam.data.animation_data.action]:
 for fc in action.fcurves:
  for i,k in enumerate(fc.keyframe_points):k.interpolation='CONSTANT' if i%2 else 'LINEAR'
# preview timestamps match story beats, at least one per major section
preview=[1.5,4.7,7.3,9.8,13.0,16.7,19.8,22.8,24.8,26.2,28.0,30.7,33.7,36.0,37.4,40.5,43.2,46.0]
os.makedirs('build',exist_ok=True)
mode=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else 'preview'
if mode=='preview':
 indices=[int(os.environ['PREVIEW_INDEX'])] if 'PREVIEW_INDEX' in os.environ else list(range(min(len(preview),int(os.environ.get('PREVIEW_LIMIT','18')))))
 for i in indices:
  t=preview[i]
  s.frame_set(min(END,max(1,round(t*FPS))));s.render.filepath=f'build/shot_{i:02d}.png';print('RENDER',i,t,flush=True);bpy.ops.render.render(write_still=True)
 json.dump(preview,open('build/preview_times.json','w'))
else:
 idx=int(sys.argv[sys.argv.index('--')+2]); start=(idx-1)*END//16+1;stop=idx*END//16
 for f in range(start,stop+1):s.frame_set(f);s.render.filepath=f'build/frame_{f:04d}.png';bpy.ops.render.render(write_still=True)
