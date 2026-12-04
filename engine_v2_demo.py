"""Engine V2 demo only: three shots, six seconds, reusable world-independent rig.

preview: eight stills in one runner. draft: 72 odd 24fps timeline frames,
partitioned over 20 workers and encoded at 12fps. --check never renders.
"""
import argparse, json, math, os, sys
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,os.getcwd())
from anim_engine import (build_r6_character,set_face,apply_alive_idle,anim_walk_bouncy,anim_sprint_lean,
    anim_point_dramatic,anim_shock_recoil,anim_shout_lean,spawn_comic_popup,apply_natural_lighting,_camera_segment_hits_box)
from asset_loader import load_glb,tint_glb_building
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','draft','full'],default='preview');p.add_argument('--chunk',type=int,default=1);p.add_argument('--output-dir',default='build');p.add_argument('--check',action='store_true');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=144;s.render.fps=24;s.frame_step=2 if a.mode=='draft' else 1
s.render.resolution_x,s.render.resolution_y=(240,426) if a.mode=='draft' else (360,640) if a.mode=='preview' else (720,1280);s.render.resolution_percentage=100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=1 if a.mode=='draft' else 2 if a.mode=='preview' else 4;s.cycles.max_bounces=1 if a.mode in ('draft','preview') else 2;s.cycles.use_denoising=(a.mode!='draft');s.render.image_settings.file_format='PNG'
lights=apply_natural_lighting('sunny_day');ground=lights['ground_material'];nt=ground.node_tree;v=nt.nodes.new('ShaderNodeTexVoronoi');v.feature='DISTANCE_TO_EDGE';v.inputs['Scale'].default_value=3.2;bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.28;bump.inputs['Distance'].default_value=.055;nt.links.new(v.outputs['Distance'],bump.inputs['Height']);nt.links.new(bump.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,-.15));floor=bpy.context.object;floor.name='matte cobblestone courtyard';floor.dimensions=(32,32,.3);floor.data.materials.append(ground)
for i,(x,y) in enumerate([(-4.8,4.0),(0,6.4),(4.8,4.0)]):
 root=load_glb('assets/'+('building_a.glb' if i%2==0 else 'building_b.glb'),(x,y,0),target_height=4.3,surface_z=.01,name='DEMO building');tint_glb_building(root,['#F4CE7F','#97C9D5','#E5ADAF'][i])
for x,y in [(-3.5,2.8),(3.5,3.0)]:load_glb('assets/tree.glb',(x,y,0),target_height=2.7,surface_z=.01,name='DEMO tree')
hero=build_r6_character('HERO',(0,0,0),torso_color=(.96,.36,.1,1),limb_color=(.07,.16,.25,1),hair_color=(.07,.035,.02,1),version=2)
partner=build_r6_character('PARTNER',(-3.0,1.6,0),torso_color=(.03,.55,.55,1),limb_color=(.08,.12,.27,1),hair_color=(.13,.07,.03,1),version=2)
apply_alive_idle(hero,1,144);apply_alive_idle(partner,1,144)
for f,expr in [(1,'neutral'),(16,'happy_open'),(34,'shock_o'),(98,'angry'),(110,'talk_open'),(116,'angry'),(123,'talk_open'),(130,'angry'),(136,'talk_open')]:set_face(hero,expr,f)
anim_shock_recoil(hero,34,48);anim_walk_bouncy(partner,(-3,1.6,0),(-2.2,1.6,0),49,65);anim_point_dramatic(partner,(1,-.4,0),66,77);anim_sprint_lean(partner,(-2.2,1.6,0),(2.5,1.6,0),78,96);anim_shout_lean(hero,98,144)
def make_camera(name,loc,target,lens=35):
 data=bpy.data.cameras.new(name);data.lens=lens;obj=bpy.data.objects.new(name,data);s.collection.objects.link(obj);obj.location=loc;obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler();return obj
cam1=make_camera('Close reaction',(0,-1.8,1.60),(0,0,1.60),34);cam2=make_camera('Courtyard 3 quarter',(3.1,-5.8,2.0),(-.4,.7,1.15),20);cam3=make_camera('Close shouting',(.75,-1.9,1.58),(0,.28,1.53),32);s.camera=cam1
for frame,cam in [(1,cam1),(49,cam2),(97,cam3)]:marker=s.timeline_markers.new('CUT '+cam.name,frame=frame);marker.camera=cam
pop1=spawn_comic_popup('Exclamation','assets/popups/exclaim.png',(.52,.03,2.08),31,48,.55)
pop2=spawn_comic_popup('Questions','assets/popups/q_marks.png',(.30,.25,2.08),54,95,.58)
pop3=spawn_comic_popup('Speech bubble','assets/popups/speech_bubble.png',(-.55,.3,2.08),103,143,.58)
popups=[pop1,pop2,pop3]
preview=[7,20,39,56,72,90,111,136]
def prepare(f):
 s.frame_set(f);s.camera=cam1 if f<49 else cam2 if f<97 else cam3
 for ob in popups:ob.constraints['Track To'].target=s.camera
 bpy.context.view_layer.update()
os.makedirs(a.output_dir,exist_ok=True)
if a.check:
 for root,files in [('assets/faces',['neutral','happy_open','smug','angry','shock_o','scared','sad_tired','eyes_closed','talk_open','laugh']),('assets/popups',['q_marks','exclaim','alert','speech_bubble'])]:
  for name in files:assert Path(root,name+'.png').is_file(),(root,name)
 assert s.frame_end==144 and s.render.fps==24
 for f in (7,20,39,56,72,90,111,136):
  prepare(f);assert sum(not obj.hide_render and not obj.hide_viewport for obj in hero['face_patches'].values())==1,('face visibility',f)
  # Segment/OBB checks only; do not ray-cast heavy GLB meshes.
  actor=partner if 49<=f<97 else hero;target=actor['head'].matrix_world @ Vector((0,-.24,.22));origin=s.camera.matrix_world.translation;dg=bpy.context.evaluated_depsgraph_get()
  for obj in bpy.data.objects:
   parent=obj
   while parent and not parent.get('asset_source'):parent=parent.parent
   if obj.type=='MESH' and parent:
    assert not _camera_segment_hits_box(origin,target,obj.evaluated_get(dg)),('camera blocked',f,obj.name)
  projected=world_to_camera_view(s,s.camera,target)
  assert projected.z>0 and 0<=projected.x<=1 and 0<=projected.y<=1,('subject outside camera',f,tuple(projected))
  print('CAMERA CLEAR',f,flush=True)
 print('ENGINE V2 NO-RENDER CHECK PASSED',flush=True);sys.exit(0)
if a.mode=='preview':
 for i,f in enumerate(preview):
  if i%20!=a.chunk-1:continue
  prepare(f);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),'shot_%02d.png'%i);bpy.ops.render.render(write_still=True)
 Path(a.output_dir,'demo_chunk_%02d.txt'%a.chunk).write_text('ok')
elif a.mode=='draft':
 # Deterministic contiguous output numbering despite partitioning.
 n=72;first=(a.chunk-1)*n//20;last=a.chunk*n//20
 for i in range(first,last):
  prepare(1+2*i);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),'draft_%04d.png'%i);bpy.ops.render.render(write_still=True)
 with open(os.path.join(a.output_dir,'draft_meta.json'),'w') as out:json.dump({'fps':12,'frames':n,'width':240,'height':426},out)
else:
 first=(a.chunk-1)*144//20+1;last=a.chunk*144//20
 for f in range(first,last+1):prepare(f);s.render.filepath=os.path.join(os.path.abspath(a.output_dir),'frame_%04d.png'%f);bpy.ops.render.render(write_still=True)
