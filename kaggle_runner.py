#!/usr/bin/env python3
"""Secret-free Kaggle kernel runner, bootstrapped at an immutable Git SHA."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tarfile, urllib.request
from pathlib import Path

REPO='https://github.com/jameskhan204-del/blender-shorts.git'
BLENDER='https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz'
STATIC='https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz'

def run(*cmd,**kwargs):
    print('+', ' '.join(str(x) for x in cmd),flush=True);subprocess.run([str(x) for x in cmd],check=True,**kwargs)

def unpack(url,dest):
    archive=Path('/tmp')/('blender.tar.xz' if 'blender' in url else 'ffmpeg.tar.xz')
    urllib.request.urlretrieve(url,archive)
    with tarfile.open(archive,'r:xz') as t:
        # Downloads are from fixed, trusted release hosts; reject path traversal.
        for m in t.getmembers():
            if m.name.startswith('/') or '..' in Path(m.name).parts:raise ValueError('Unsafe archive member')
        t.extractall('/tmp')
    archive.unlink();dirs=sorted(Path('/tmp').glob('blender-4.2.3-linux-x64' if 'blender' in url else 'ffmpeg-*-amd64-static'))
    if not dirs:raise RuntimeError('Missing extracted distribution')
    if dest.exists():shutil.rmtree(dest)
    shutil.move(str(dirs[-1]),str(dest))

def main():
    p=argparse.ArgumentParser();p.add_argument('--sha',required=True);p.add_argument('--mode',required=True,choices=('preview','full'));p.add_argument('--run-id',required=True);a=p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',a.sha):raise ValueError('A full commit SHA is required')
    if not re.fullmatch('[0-9]+',a.run_id):raise ValueError('Bad run id')
    repo=Path('/tmp/blender-shorts-source');shutil.rmtree(repo,ignore_errors=True)
    run('git','clone','--quiet','--no-checkout',REPO,repo)
    run('git','-C',repo,'checkout','--quiet','--detach',a.sha)
    actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if actual!=a.sha:raise RuntimeError('Checkout does not match requested SHA')
    os.chdir(repo)
    blender=Path('/tmp/blender/blender')
    if not blender.exists():unpack(BLENDER,blender.parent)
    ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
    if not ffmpeg or not ffprobe or ' ass ' not in subprocess.run([ffmpeg,'-filters'],capture_output=True,text=True).stdout:
        unpack(STATIC,Path('/tmp/ffmpeg'));ffmpeg='/tmp/ffmpeg/ffmpeg';ffprobe='/tmp/ffmpeg/ffprobe'
    try:import PIL
    except ImportError:run(sys.executable,'-m','pip','install','--no-cache-dir','Pillow')
    frames=Path('/tmp/frames');shutil.rmtree(frames,ignore_errors=True);frames.mkdir()
    working=Path('/kaggle/working');working.mkdir(parents=True,exist_ok=True)
    run(blender,'-b','--python-exit-code','1','--python','blender_studio.py','--','--mode',a.mode,'--device','gpu','--require-gpu','--output-dir',frames)
    if a.mode=='preview':
        # Existing storyboard script expects build/; use a local symlink, not copies.
        build=repo/'build'
        if build.is_symlink():build.unlink()
        elif build.exists():shutil.rmtree(build)
        build.symlink_to(frames,target_is_directory=True)
        run(sys.executable,'make_storyboard.py');out=working/'preview_sheet.jpg';shutil.copyfile(frames/'preview_sheet.jpg',out)
    else:
        out=working/'final_short.mp4';run(sys.executable,'encode_short.py','--frames',frames,'--output',out,'--ffmpeg',ffmpeg,'--ffprobe',ffprobe)
    if not out.is_file() or out.stat().st_size==0:raise RuntimeError('Expected output missing')
    manifest={'sha':a.sha,'mode':a.mode,'run_id':a.run_id,'file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
    (working/'render_manifest.json').write_text(json.dumps(manifest));print('Kaggle output ready:',out,flush=True)
if __name__=='__main__':main()
