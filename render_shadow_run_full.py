"""Run the approved Shadow Run scene in a CPU frame shard, without editing it."""
import os
import sys
from pathlib import Path

source = Path('shadow_run_scene.py').read_text(encoding='utf-8')
marker = '# First frame from each of the ten user-described beats for preview.'
if source.count(marker) != 1:
    raise RuntimeError('Cannot locate the approved scene render entry point')
# The requested --mode full configures the scene at 720x1280 and 24 fps; the
# scene's preview-only dispatch guard remains untouched in its source file.
namespace = {'__name__': '__main__', '__file__': 'shadow_run_scene.py'}
exec(compile(source.split(marker, 1)[0], 'shadow_run_scene.py', 'exec'), namespace)
s, a = namespace['s'], namespace['a']
if a.mode != 'full' or not 1 <= a.chunk <= 20:
    raise RuntimeError('Full mode and chunk 1..20 required')
assert (s.render.resolution_x, s.render.resolution_y, s.render.fps, s.frame_end) == (720, 1280, 24, 964)
assert s.cycles.use_denoising and s.cycles.denoiser == 'OPENIMAGEDENOISE'
n = s.frame_end - s.frame_start + 1
first = s.frame_start + (a.chunk - 1) * n // 20
last = s.frame_start + a.chunk * n // 20
for f in range(first, last):
    namespace['set_frame'](f)
    s.render.filepath = os.path.join(os.path.abspath(a.output_dir), f'frame_{f:04d}.png')
    namespace['bpy'].ops.render.render(write_still=True)
