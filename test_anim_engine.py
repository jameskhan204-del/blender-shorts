"""Original miniature motion test scene; render independent 1-based chunks."""
import bpy, math, os, sys, argparse
from mathutils import Vector
sys.path.insert(0,os.getcwd())
from anim_engine import (build_r6_character,assert_no_character_overlap,material,block,empty,key,apply_auto_blink,apply_lip_sync,set_expression,anim_idle_breathe,anim_walk_cycle,anim_talk_gestures,anim_shock_jump,anim_panic_headgrab,anim_celebrate_bounce,camera_engine)

p=argparse.ArgumentParser();p.add_argument('--chunk',type=int,choices=range(1,21));p.add_argument('--output-dir',default='build');p.add_argument('--smoke',action='store_true');p.add_argument('--check',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True);s=bpy.context.scene;s.frame_start=1;s.frame_end=192;s.render.fps=24;s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=100;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=4;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.05;s.cycles.max_bounces=2;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1;s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE';s.cycles.denoising_input_passes='RGB_ALBEDO';s.cycles.use_spatial_splits=False;s.cycles.debug_bvh_type='STATIC_BVH';s.render.use_persistent_data=False;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast';s.render.image_settings.file_format='PNG'
world=bpy.data.worlds.new('Sunset');s.world=world;world.use_nodes=True;world.node_tree.nodes['Background'].inputs['Color'].default_value=(.54,.72,.96,1);world.node_tree.nodes['Background'].inputs['Strength'].default_value=.45
sand=material('plaza paving',(.61,.39,.22,1)); gold=material('gold trim',(1,.5,.05,1)); wood=material('crate lacquer',(.13,.23,.29,1)); turquoise=material('facades turquoise',(.11,.5,.48,1));pink=material('facades salmon',(.72,.25,.18,1));cream=material('cream',(1,.72,.37,1));dark=material('window blue',(.05,.19,.25,1));glow=material('magic',(1,.62,.04,1));g=glow.node_tree.nodes['Principled BSDF'];g.inputs['Emission Color'].default_value=(1,.36,.01,1);g.inputs['Emission Strength'].default_value=5
block('paving',None,(0,0,-.12),(22,22,.22),sand)
for i,(x,w,h) in enumerate([(-4.7,2.8,5),(-1.9,2.4,4.3),(1.2,2.7,4.7),(4.4,3,5.3)]):
    block('facade',None,(x,4,h/2),(w,1.4,h),[turquoise,pink,cream,turquoise][i]);block('cornice',None,(x,3.2,h),(w+.15,.2,.2),cream)
    for z in (1.5,3):
        for dx in (-.55,.55):block('window',None,(x+dx,3.27,z),(.66,.06,.85),dark,.015)
crate=empty('mystery_crate',loc=(1.25,.2,0));block('crate base',crate,(0,0,.55),(1.3,1.05,1.1),wood)
for x in (-.52,.52):block('crate band',crate,(x,-.535,.55),(.09,.04,1.08),gold,.01)
block('crate emblem',crate,(0,-.56,.55),(.25,.04,.25),gold,.03)
lid=empty('lid hinge',crate,(0,.53,1.1));block('lid',lid,(0,-.53,.11),(1.35,1.1,.22),wood);block('lid trim',lid,(0,-.53,.23),(1.36,1.1,.045),gold,.01)
key(lid,108,rot=(0,0,0));key(lid,114,rot=(-1.65,0,0),easing='BACK')
burst=block('light burst',crate,(0,0,1.3),(.7,.7,.7),glow);key(burst,108,scale=(.001,.001,.001));key(burst,114,scale=(1,1,1),easing='BACK');key(burst,128,scale=(.12,.12,.12));key(burst,157,scale=(.001,.001,.001))
bpy.ops.object.light_add(type='SUN',location=(-4,-4,8));sun=bpy.context.object;sun.data.energy=2;sun.data.color=(1,.7,.42);sun.rotation_euler=(.45,-.5,-.5)
bpy.ops.object.light_add(type='AREA',location=(0,-5,7));bpy.context.object.data.energy=650;bpy.context.object.data.size=6
char=build_r6_character('TestActor',location=(-1.9,-.2,0));assert_no_character_overlap([char]);apply_auto_blink(char,seed=1);apply_lip_sync(char,[(65,102)])
key(char['root'],1,loc=(-1.9,-.2,0));key(char['root'],60,loc=(-.4,-.2,0));anim_walk_cycle(char,1,60);anim_talk_gestures(char,[(65,102)]);anim_idle_breathe(char,61,108);anim_shock_jump(char,110);anim_panic_headgrab(char,123,155);anim_celebrate_bounce(char,157,192)
bpy.ops.object.camera_add();cam=bpy.context.object;s.camera=cam
camera_engine(cam,[(1,(-.45,-11,4.0),(-.25,0,1.3),38),(60,(.05,-10,3.7),(.25,0,1.3),38),(61,(-3.0,-6.4,3.1),(-.35,0,1.45),52),(108,(-2.8,-6.4,3.05),(-.35,0,1.45),52),(109,(-2.4,-6.8,3.2),(.35,0,1.4),42),(118,(-1.6,-6.7,2.9),(-.3,0,1.65),48),(156,(-1.55,-6.7,2.9),(-.3,0,1.65),48),(157,(-1.5,-6.8,2.9),(-.3,0,1.65),48),(192,(-1.2,-8,3.4),(.25,0,1.3),42)])
if args.check:
    for frame,expected in [(1,'neutral'),(60,'blink_closed'),(65,'talk_open'),(68,'talk_mid'),(71,'neutral'),(103,'neutral'),(110,'shock'),(123,'panic'),(157,'happy')]:
        s.frame_set(frame);actual=char['expressions'];idx=char['face'].data.polygons[0].material_index;name=list(actual)[idx];print('FACE_CHECK',frame,name,flush=True);assert name==expected,(frame,name,expected)
    s.frame_set(138)
    for side in ('L','R'):
        hand=char['elbow_'+side].matrix_world @ Vector((0,0,-.5));head=char['head'].matrix_world @ Vector((0,0,.325))
        print('HAND_TO_HEAD',side,round((hand-head).length,3),flush=True)
        assert (hand-head).length<.7
    raise SystemExit(0)
os.makedirs(args.output_dir,exist_ok=True)
start=(args.chunk-1)*192//20+1 if args.chunk else 1;end=args.chunk*192//20 if args.chunk else 192
if args.smoke:start=end=1
print('MOTION_RANGE',start,end,flush=True)
for f in range(start,end+1):s.frame_set(f);s.render.filepath=os.path.join(os.path.abspath(args.output_dir),f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
