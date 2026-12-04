"""Four independent look-dev vignettes; each CPU chunk builds only its shot."""
import os,sys,math,argparse
import bpy
from mathutils import Vector
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import kit
from kit.geometry import box,line

PREVIEW_FRAMES_16=[20,86,126,174,250,354,456,510,620,686,720,795,858,886,924,956]

def camera(loc,target,lens=38):
 d=bpy.data.cameras.new('Camera');o=bpy.data.objects.new('Camera',d);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();d.lens=lens;bpy.context.scene.camera=o;return o

def hero(loc=(0,0,0),yaw=0):
 r=kit.build_character('Red Hoodie',(.66,.015,.025),(.06,.13,.34),(.8,.52,.35),(.035,.022,.022),zipper=True);r['root'].location=loc;r['root'].rotation_euler.z=yaw;return r

def npc(name,loc,outfit,hair='short',beard=False):
 r=kit.build_character(name,(.08,.42,.53),(.14,.15,.21),(.76,.53,.36),(.55,.56,.58) if hair=='elder' else (.12,.07,.04),outfit=outfit,hair=hair,beard=beard);r['root'].location=loc;return r

def build_scene(shot):
 bpy.ops.wm.read_factory_settings(use_empty=True);sc=kit.setup_render();sc.frame_end=964
 kit.set_mood(('golden','day','sunset','rain_night')[shot]);kit.add_street(36,7,wet=shot==3)
 if shot==0:
  kit.add_brick_building((0,-6,0),0,10,4,7,'SCHOOL');r=hero();kit.set_face(r,'grin',1);c=camera((0,3.2,1.75),(0,0,1.6),55);kit.set_dof(c,3.2,2.8)
 elif shot==1:
  kit.add_house((-7,-5,0),0,(.18,.57,.65),(.18,.25,.40));kit.add_house((7,-5,0),0,(.92,.55,.25),(.38,.18,.20));kit.add_picket_fence((-9,-1,0),(-4,-1,0));kit.add_tree((-6,2,0),1,12);kit.add_tree((6,3,0),1.1,22);kit.add_power_lines([(-5,-8),(-5,6),(-5,18)]);hero((0,0,0));npc('Striped',(-1.2,-.5,0),'striped');npc('Collared',(1.2,-.5,0),'collared');camera((0,8,3.2),(0,-2,1.65),30)
 elif shot==2:
  kit.add_brick_building((0,-5,0),0,13,3,8);kit.add_power_lines([(-5,-2),(-5,8)]);hero((-.6,0,0));r=npc('Elder',(1,0,0),'collared','elder',True);kit.set_face(r,'tired',1);camera((0,4.5,.8),(0,0,1.65),34)
 else:
  kit.add_streetlamp((-4,-2,0));kit.add_bench((4,-1,0),math.pi);kit.add_hazard_gate((0,-4,0),'GATE 1');kit.add_tree((5,-6,0),1,24);hero((1,0,0));camera((0,7,2.2),(0,-2,1.35),32)
  rain=kit.glow('Rain',(.28,.48,.8),.3)
  for i in range(80):
   x=(i*37%160)/10-8;y=(i*61%180)/10-9;z=1+(i*43%60)/10;line('Rain streak',(x,y,z),(x+.06,y,z-.35),.008,rain)
 return sc

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview'],default='preview');p.add_argument('--chunk',type=int,required=True);p.add_argument('--output-dir',default='build');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);assert 1<=a.chunk<=20
 os.makedirs(a.output_dir,exist_ok=True)
 if a.chunk<=16:
  i=a.chunk-1;sc=build_scene(i//4);sc.render.resolution_x=360;sc.render.resolution_y=640;sc.cycles.samples=int(os.getenv('PREVIEW_SAMPLES','6'));sc.cycles.max_bounces=int(os.getenv('PREVIEW_MAX_BOUNCES','2'));sc.render.image_settings.file_format='PNG';sc.frame_set(PREVIEW_FRAMES_16[i]);sc.render.filepath=os.path.abspath(os.path.join(a.output_dir,f'shot_{i:02d}.png'));bpy.ops.render.render(write_still=True)
 open(os.path.join(a.output_dir,f'demo_chunk_{a.chunk:02d}.txt'),'w').write('ok')
