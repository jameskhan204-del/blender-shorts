"""Parametric street, architecture and props, local +Y is building front."""
import bpy,math,random
from mathutils import Vector
from .geometry import box,cylinder,sphere,empty,line
from . import materials as M

def add_street(length,width,wet=False):
 road=M.asphalt('Wet road' if wet else 'Road',wet); tile=M.sidewalk_tiles('Sidewalk'); grass=M.grass('Grass'); white=M.base('Paint',(.95,.95,.86))[0]; yellow=M.base('Yellow paint',(1,.75,.04))[0]
 box('Street',(width,length,.1),(0,0,-.05),road,bevel=0)
 for y in range(-int(length/2),int(length/2),4):box('Center line',(.12,2,.012),(0,y,.012),yellow,bevel=0)
 for side in (-1,1):
  x=side*(width/2+.7);box('Sidewalk',(1.4,length,.18),(x,0,.02),tile,bevel=.02);box('Grass strip',(1.5,length,.08),(side*(width/2+2.15),0,-.01),grass,bevel=0)
 for x in [i*.55 for i in range(-int(width),int(width)+1)]: box('Crosswalk',(.28,1.2,.015),(x,0,.02),white,bevel=0)

def _window(parent,x,y,z,scale=1):
 white=M.base('Window trim',(.88,.90,.88))[0]; glass=M.window_glass(True); dark=M.wood('Shutters',(.08,.16,.22))
 box('Frame',(1.35*scale,.13,1.3*scale),(x,y,z),white,parent);box('Glass',(1.1*scale,.15,1.08*scale),(x,y+.08,z),glass,parent,.01)
 for dx in (-.7,.7):box('Shutter',(.18*scale,.13,1.3*scale),(x+dx*scale,y+.06,z),dark,parent)
 box('Mullion',(.06,.19,1.1*scale),(x,y+.12,z),white,parent,.01);box('Mullion',(1.1*scale,.19,.06),(x,y+.12,z),white,parent,.01)
 box('Flowerbox',(1.25*scale,.30,.22),(x,y+.18,z-.72*scale),M.wood('Flower box'),parent)
 for dx in (-.42,0,.42):sphere('Flowers',.14*scale,(x+dx*scale,y+.18,z-.56*scale),M.fabric('Flower',(1,.12,.3)),parent)

def add_house(loc,rot_z,wall_col,roof_col,floors=2):
 r=empty('House',loc);r.rotation_euler.z=rot_z; h=3*floors; wall=M.siding('Siding',wall_col);roof=M.fabric('Roof',roof_col);trim=M.base('House trim',(.93,.91,.86))[0]
 box('House body',(5,4,h),(0,0,h/2),wall,r)
 # Two pitched roof panels meet at a ridge parallel to Y.
 for s in (-1,1):box('Roof slope',(3.15,4.8,.20),(s*1.30,0,h+.65),roof,r,.03,(0,s*.48,0))
 box('Chimney',(.55,.65,1.8),(1,-.6,h+1),M.brick('Chimney brick',(.57,.19,.12),(.75,.68,.57)),r)
 for z in [1.9+3*i for i in range(floors)]:
  for x in (-1.55,1.55):_window(r,x,2.03,z,.8)
 box('Front door',(1.1,.18,2),(0,2.1,1),M.wood('Door',(.22,.12,.08)),r);sphere('Brass knob',.06,(.35,2.22,1),M.metal('Brass',(.78,.52,.12)),r)
 box('Porch roof',(2.5,1.4,.16),(0,2.6,2.6),roof,r)
 for x in (-1,1):box('Porch post',(.13,.13,2.5),(x,3.15,1.25),trim,r)
 return r

def add_brick_building(loc,rot_z,w,d,h,sign_text=''):
 r=empty('Brick building',loc);r.rotation_euler.z=rot_z;brick=M.brick('Brick',(.55,.12,.10),(.72,.65,.56));trim=M.base('Stone trim',(.85,.83,.78))[0]
 box('Masonry',(w,d,h),(0,0,h/2),brick,r);box('Cornice',(w+.35,d+.35,.3),(0,0,h),trim,r)
 for x in (-w*.32,w*.32):
  for z in (2.4,5.2):
   if z<h-.6:_window(r,x,d/2+.03,z,.8)
 for s in (-1,1):box('Double door',(.8,.15,2.4),(s*.4,d/2+.05,1.2),M.wood('Door'),r)
 if sign_text:
  box('Sign board',(w*.55,.18,.85),(0,d/2+.12,h-.7),trim,r)
  bpy.ops.object.text_add(location=(0,d/2+.24,h-.72),rotation=(math.pi/2,0,math.pi));o=bpy.context.object;o.name='Sign '+sign_text;o.parent=r;o.data.body=sign_text;o.data.align_x='CENTER';o.data.align_y='CENTER';o.data.size=min(.65,w*.55/max(1,len(sign_text))/.65);o.data.extrude=.015;o.data.materials.append(M.base('Sign ink',(.09,.1,.14))[0])
 return r

def add_tree(loc,scale=1,seed=0):
 r=empty('Tree',loc);r.scale=(scale,)*3;rng=random.Random(seed);wood=M.wood('Bark');leaf=M.grass('Foliage');cylinder('Trunk',.22,2.6,(0,0,1.3),wood,r)
 for x,y,z,s in [(0,0,3,1),(-.65,0,2.8,.7),(.65,0,2.9,.75),(0,-.5,3.4,.75),(0,.45,3.5,.7)]:sphere('Leaf clump',s,(x,y,z),leaf,r,(1+rng.random()*.15,1,1))
 return r

def add_power_lines(points):
 wood=M.wood('Poles'); wire=M.base('Cable',(.015,.018,.023))[0];ins=M.metal('Insulators')
 for x,y in points:
  cylinder('Power pole',.13,7,(x,y,3.5),wood);box('Crossarm',(1.7,.16,.16),(x,y,6.7),wood)
  for d in (-.6,.6):cylinder('Insulator',.09,.2,(x+d,y,6.85),ins)
 for a,b in zip(points,points[1:]):
  for offset in (-.6,.6):
   last=None
   for i in range(17):
    t=i/16;p=(a[0]*(1-t)+b[0]*t+offset,a[1]*(1-t)+b[1]*t,6.85-.6*4*t*(1-t))
    if last:line('Cable',last,p,.025,wire)
    last=p

def add_bench(loc,rot_z=0):
 r=empty('Bench',loc);r.rotation_euler.z=rot_z; w=M.wood('Bench wood');metal=M.metal('Bench iron',(.08,.08,.09))
 for y in (-.15,.15):box('Seat slat',(1.6,.22,.10),(0,y,.58),w,r)
 for z in (.95,1.2):box('Back slat',(1.6,.10,.19),(0,-.25,z),w,r)
 for x in (-.65,.65):box('Leg',(.09,.50,.55),(x,0,.28),metal,r)
 return r

def add_streetlamp(loc,lit=True):
 r=empty('Lamp',loc);iron=M.metal('Lamp iron',(.05,.07,.10));cylinder('Lamp post',.09,4,(0,0,2),iron,r);box('Lamp housing',(.5,.5,.4),(0,0,4.05),M.glow('Lantern',(1,.55,.2),3) if lit else iron,r)
 if lit:
  data=bpy.data.lights.new('Lamp light','POINT');data.energy=130;data.color=(1,.65,.32);data.shadow_soft_size=1;o=bpy.data.objects.new('Lamp light',data);bpy.context.collection.objects.link(o);o.parent=r;o.location=(0,0,4)
 return r

def add_picket_fence(p0,p1):
 a=Vector(p0);b=Vector(p1);v=b-a;n=max(1,int(v.length/.3));m=M.base('Fence white',(.9,.91,.86))[0]
 for i in range(n+1):p=a.lerp(b,i/n);box('Picket',(.12,.09,1.0),(p.x,p.y,p.z+.5),m)
 for z in (.25,.7):line('Fence rail',a+Vector((0,0,z)),b+Vector((0,0,z)),.045,m)

def add_hazard_gate(loc,label):
 r=empty('Hazard gate',loc);stripe=M.hazard_stripes('Warning stripe');iron=M.metal('Gate supports')
 for x in (-1.1,1.1):box('Gate leg',(.15,.15,2),(x,0,1),iron,r)
 box('Warning bar',(2.5,.2,.55),(0,0,1.4),stripe,r)
 bpy.ops.object.text_add(location=(0,.13,1.4),rotation=(math.pi/2,0,math.pi));o=bpy.context.object;o.parent=r;o.data.body=label;o.data.align_x='CENTER';o.data.align_y='CENTER';o.data.size=.25;o.data.extrude=.01;o.data.materials.append(M.base('Gate label',(.05,.05,.05))[0]);return r

def add_ambient_life(trees,clouds,f0,f1):
 for j,tree in enumerate(trees):
  original=tree.rotation_euler.copy();period=85+(j%4)*13
  for f in range(f0,f1+1,period//4):
   phase=math.tau*(f-f0)/period+j;tree.rotation_euler=(original.x+.018*math.sin(phase),original.y+.025*math.cos(phase),original.z);tree.keyframe_insert(data_path='rotation_euler',frame=f)
 for j,cloud in enumerate(clouds):
  p=cloud.location.copy();cloud.keyframe_insert(data_path='location',frame=f0);cloud.location=p+Vector((.3+(j%3)*.1,0,0));cloud.keyframe_insert(data_path='location',frame=f1)
