"""Launch the approved scene unchanged with explicit full-quality Cycles settings."""
import bpy, runpy
from bpy.app.handlers import persistent

@persistent
def apply_full_settings(scene, depsgraph=None):
    # read_factory_settings in the approved scene clears non-persistent handlers.
    # The pre-frame hook applies settings before each actual render.
    if scene.render.engine != 'CYCLES':
        return
    c=scene.cycles
    c.device='CPU';c.samples=4;c.use_adaptive_sampling=True;c.adaptive_threshold=.05
    c.max_bounces=2;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE'
    c.use_spatial_splits=False;c.debug_bvh_type='STATIC_BVH';scene.render.use_persistent_data=False
    if not getattr(apply_full_settings,'logged',False):
        print('FULL SETTINGS CPU samples=%d adaptive=%s threshold=%.3f max_bounces=%d denoiser=%s persistent=%s'%(c.samples,c.use_adaptive_sampling,c.adaptive_threshold,c.max_bounces,c.denoiser,scene.render.use_persistent_data),flush=True)
        apply_full_settings.logged=True
bpy.app.handlers.frame_change_pre.append(apply_full_settings)
runpy.run_path('pricetown_scene.py',run_name='__main__')
