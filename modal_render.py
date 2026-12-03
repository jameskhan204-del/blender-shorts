"""Modal T4 renderer. Run: modal run modal_render.py --mode smoke --scene pricetown.

Only explicitly tracked project files (plus the adapter) are mounted. Credentials,
.env files, Git internals, build output, and local tool caches are never mounted.
"""
import io
import json
import os
import subprocess
import tarfile
import tempfile
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parent
app = modal.App('blender-shorts-t4')
image = (
    modal.Image.debian_slim(python_version='3.11')
    .apt_install('curl', 'xz-utils', 'ffmpeg', 'libx11-6', 'libxi6', 'libxxf86vm1',
                 'libxfixes3', 'libxrender1', 'libgl1', 'libglu1-mesa',
                 'libxkbcommon0', 'libsm6', 'libice6', 'libgomp1')
    .run_commands('curl -fsSL --retry 3 https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz -o /tmp/blender.tar.xz && mkdir -p /opt/blender && tar -xf /tmp/blender.tar.xz -C /opt/blender --strip-components=1 && rm /tmp/blender.tar.xz')
)
# Whitelist only tracked project data, never the secrets or arbitrary local files.
tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
files = {p for p in tracked if p and (p.endswith(('.py', '.json', '.ass', '.mp3', '.png', '.jpg', '.glb')))}
files.add('modal_blender_driver.py')
for name in sorted(files):
    if name == 'modal_creds.json' or Path(name).name == '.env' or name.startswith(('.git/', '.private/', '.venv/')):
        raise RuntimeError('Sensitive path in project mount')
    if (ROOT / name).is_file():
        image = image.add_local_file(ROOT / name, '/root/project/' + name)


@app.function(image=image, gpu='T4', timeout=600, scaledown_window=2, max_containers=8)
def render_chunk(scene: str, mode: str, frames: list[dict]) -> dict:
    import io
    import json
    import os
    import subprocess
    import tarfile
    import tempfile
    from pathlib import Path

    os.chdir('/root/project')
    subprocess.run(['nvidia-smi', '-L'], check=True)
    with tempfile.TemporaryDirectory() as td:
        assignment = {'directory': td, 'frames': frames, 'result': td + '/result.json'}
        path = td + '/assignment.json'
        Path(path).write_text(json.dumps(assignment))
        subprocess.run(['/opt/blender/blender', '-b', '-t', '4', '--python-exit-code', '1',
                        '-P', 'modal_blender_driver.py', '--', '--scene', scene, '--mode', mode,
                        '--assignment', path], check=True)
        result = json.loads(Path(assignment['result']).read_text())
        assert len(result['frames']) == len(frames)
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w') as archive:
            for task in frames:
                p = Path(td) / task['name']
                if not p.is_file() or p.stat().st_size == 0:
                    raise RuntimeError('Missing rendered frame: ' + task['name'])
                archive.add(p, arcname=task['name'])
        result['archive'] = data.getvalue()
        return result


def plans(scene: str, mode: str) -> list[list[dict]]:
    if scene not in ('pricetown', 'sunnybrook'):
        raise ValueError('Modal adapter supports pricetown and sunnybrook; use CPU for other scenes')
    if mode == 'smoke':
        frames = [{'frame': 20 if scene == 'pricetown' else 24, 'name': 'smoke.png'}]
        count = 1
    elif mode == 'preview':
        if scene == 'pricetown':
            values = json.loads((ROOT / 'pricetown_timing.json').read_text())['preview_frames']
        else:
            values = [round(t * 24) for t in (1.0, 3.0, 4.8, 6.5, 8.0, 10.8, 12.8, 14.65, 16.0, 18.3, 21.7, 23.1, 26.5, 30.1, 33.5, 36.2, 38.4, 43.15)]
        frames = [{'frame': f, 'name': f'shot_{i:02d}.png'} for i, f in enumerate(values)]
        count = 4
    elif mode == 'full':
        timing = 'pricetown_timing.json' if scene == 'pricetown' else 'sunny_timing.json'
        end = json.loads((ROOT / timing).read_text())['frame_end']
        frames = [{'frame': f, 'name': f'frame_{f:04d}.png'} for f in range(1, end + 1)]
        count = 8
    else:
        raise ValueError('Unsupported mode')
    return [frames[i * len(frames) // count:(i + 1) * len(frames) // count] for i in range(count)]


@app.local_entrypoint()
def main(mode: str = 'smoke', scene: str = 'pricetown', skip_audio: bool = False):
    from PIL import Image, ImageStat

    if mode not in ('smoke', 'preview', 'full'):
        raise ValueError('Mode must be smoke, preview or full')
    tasks = plans(scene, mode)
    output = ROOT / 'build'
    output.mkdir(exist_ok=True)
    # Do not mix stale frames with a new execution.
    for pattern in ('frame_*.png', 'shot_*.png', 'smoke.png', 'preview_sheet.jpg', 'final_short.mp4'):
        for p in output.glob(pattern):
            p.unlink()
    expected = {task['name'] for group in tasks for task in group}
    seen = set()
    for result in render_chunk.map([scene] * len(tasks), [mode] * len(tasks), tasks):
        backend = result['backend']
        if backend not in ('OPTIX', 'CUDA'):
            raise RuntimeError('Unexpected device backend')
        with tarfile.open(fileobj=io.BytesIO(result['archive']), mode='r:') as archive:
            for member in archive:
                if not member.isfile() or member.name not in expected or member.name in seen:
                    raise RuntimeError('Unexpected or duplicate render output')
                blob = archive.extractfile(member).read()
                target = output / member.name
                target.write_bytes(blob)
                with Image.open(target) as im:
                    im.load()
                    want = (360, 640) if mode == 'preview' else (720, 1280)
                    if im.size != want:
                        raise RuntimeError('Invalid frame size: ' + member.name)
                    if mode == 'smoke' and max(ImageStat.Stat(im.convert('RGB')).mean) < 2:
                        raise RuntimeError('Smoke frame is black')
                seen.add(member.name)
        if mode == 'smoke':
            print('SMOKE_BACKEND=' + backend, flush=True)
            print('SMOKE_RENDER_SECONDS=%.6f' % result['frames'][0]['seconds'], flush=True)
    if seen != expected:
        raise RuntimeError('Incomplete frame sequence')
    if mode == 'preview':
        if scene == 'pricetown':
            subprocess.run(['python3', 'make_pricetown_storyboard.py'], cwd=ROOT, check=True)
        else:
            times = [1.0, 3.0, 4.8, 6.5, 8.0, 10.8, 12.8, 14.65, 16.0, 18.3, 21.7, 23.1, 26.5, 30.1, 33.5, 36.2, 38.4, 43.15]
            (output / 'preview_times.json').write_text(json.dumps(times))
            subprocess.run(['python3', 'make_storyboard.py'], cwd=ROOT, check=True)
        with Image.open(output / 'preview_sheet.jpg') as im:
            im.verify()
    elif mode == 'full':
        encoder = 'encode_pricetown_full.py' if scene == 'pricetown' else 'encode_short.py'
        command = ['python3', encoder, '--frames', 'build', '--output', 'build/final_short.mp4']
        if skip_audio:
            command.append('--skip-audio')
        subprocess.run(command, cwd=ROOT, check=True)
    print('MODAL_OUTPUT_VERIFIED', mode, len(seen), flush=True)
