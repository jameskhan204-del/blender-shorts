"""Blender-side adapter: construct an existing scene once, then render assigned frames.

The approved scene remains unchanged. Its pre-render setup is executed up to its
explicit top-level render branch; failures and missing GPU devices are fatal.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import bpy

parser = argparse.ArgumentParser()
parser.add_argument('--scene', choices=['pricetown', 'sunnybrook'], required=True)
parser.add_argument('--mode', choices=['smoke', 'preview', 'full'], required=True)
parser.add_argument('--assignment', required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
assignment = json.loads(Path(args.assignment).read_text())
scene_file = Path(args.scene + '_scene.py')
source = scene_file.read_text()
marker = "\nif args.mode=='preview':\n"
if source.count(marker) != 1:
    raise RuntimeError('Unsupported scene entrypoint: cannot safely isolate scene setup')
setup = source.split(marker, 1)[0]
sys.argv = [str(scene_file), '--', '--mode', 'full', '--output-dir', assignment['directory']]
ns = {'__name__': '__main__', '__file__': str(scene_file)}
exec(compile(setup, str(scene_file), 'exec'), ns)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
backend = None
for candidate in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = candidate
        prefs.get_devices()
        devices = [d for d in prefs.devices if d.type == candidate]
        if devices:
            for d in prefs.devices:
                d.use = d in devices
            backend = candidate
            print('GPU_BACKEND=' + backend + ' DEVICES=' + ','.join(d.name for d in devices), flush=True)
            break
    except (TypeError, RuntimeError, ValueError) as exc:
        print('GPU_BACKEND_UNAVAILABLE', candidate, str(exc), flush=True)
if backend is None:
    raise RuntimeError('Neither OptiX nor CUDA GPU devices are available')
scene.cycles.device = 'GPU'
scene.cycles.samples = 8 if args.mode == 'preview' else 24
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = .03
scene.cycles.max_bounces = 4
scene.render.fps = 24
scene.render.resolution_x, scene.render.resolution_y = 720, 1280
scene.render.resolution_percentage = 50 if args.mode == 'preview' else 100
scene.render.image_settings.file_format = 'PNG'
prepare = ns['preparation'] if args.scene == 'pricetown' else ns['prepare']
results = []
for task in assignment['frames']:
    prepare(task['frame'])
    scene.render.filepath = os.path.join(assignment['directory'], task['name'])
    started = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    elapsed = time.perf_counter() - started
    results.append({'frame': task['frame'], 'name': task['name'], 'seconds': elapsed})
    print('FRAME_RENDER_SECONDS', task['frame'], '%.6f' % elapsed, flush=True)
Path(assignment['result']).write_text(json.dumps({'backend': backend, 'frames': results}))
