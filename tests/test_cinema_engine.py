"""Run under Blender in background; exercises construction only, never renders."""
import os,sys
sys.path.insert(0,os.getcwd())
import bpy
from mathutils import Vector
import kit
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=kit.setup_render();kit.cinema_compositor(scene)
r=kit.build_character('Test walker',(.5,.2,.2),(.1,.2,.4),(.8,.6,.4),(.1,.1,.1))
assert r['look_tgt'] and any(c.type=='DAMPED_TRACK' for c in r['head'].constraints)
kit.walk_to(r,1,49,(0,0,0),(0,1.44,0));kit.live_idle([r],1,49)
# Sample two successive planted left-foot frames. Its world-space sole must stay fixed.
def sole(f):
 scene.frame_set(f);bpy.context.view_layer.update();o=next(o for o in r['legs'][0].children if o.name.startswith('Sole'));return o.matrix_world.translation.copy()
a,b=sole(2),sole(3);assert (a-b).length < 1e-5,(a,b)
kit.sync_speech(r,'audio/liars_hiccups.mp3',0,2,24);kit.auto_blink(r,1,100,1)
assert any('|m_' in name for name in r['faces'])
cam=kit.cam_closeup_punch(r,1,49);assert cam.type=='CAMERA'
report=kit.validate_scene(scene,cam,[r],[1,24,49]);assert report['camera_moving']
print('ENGINE TEST PASS; QA',report['status'],flush=True)
