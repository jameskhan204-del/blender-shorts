#!/usr/bin/env python3
"""Secret-free Kaggle kernel runner, bootstrapped at an immutable Git SHA."""
import argparse, ctypes, hashlib, json, os, re, selectors, shutil, subprocess, sys, tarfile, time, urllib.request
from pathlib import Path

REPO='https://github.com/jameskhan204-del/blender-shorts.git'
BLENDER='https://download.blender.org/release/Blender4.2/blender-4.2.3-linux-x64.tar.xz'
STATIC='https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz'

def run(*cmd,**kwargs):
    print('+', ' '.join(str(x) for x in cmd),flush=True);subprocess.run([str(x) for x in cmd],check=True,**kwargs)

HEADLESS_LIBS={'libxi6':'libXi.so.6','libxxf86vm1':'libXxf86vm.so.1','libxfixes3':'libXfixes.so.3','libxrender1':'libXrender.so.1','libgl1':'libGL.so.1'}

def missing_libraries():
    missing=[]
    for package,soname in HEADLESS_LIBS.items():
        try:ctypes.CDLL(soname)
        except OSError:missing.append(package)
    return missing

def ensure_headless_libraries():
    missing=missing_libraries()
    if not missing:
        print('All required headless Linux libraries are available.',flush=True);return
    print('Installing missing headless libraries:',', '.join(missing),flush=True)
    if not shutil.which('apt-get'):raise RuntimeError('Missing headless libraries and apt-get is unavailable: '+', '.join(missing))
    if os.geteuid()==0:prefix=[]
    elif shutil.which('sudo'):prefix=['sudo','-n']
    else:raise RuntimeError('Missing libraries and no root or non-interactive sudo: '+', '.join(missing))
    env=dict(os.environ,DEBIAN_FRONTEND='noninteractive')
    run(*prefix,'apt-get','update','-qq',env=env,timeout=180)
    run(*prefix,'apt-get','install','-y','--no-install-recommends',*missing,env=env,timeout=180)
    missing=missing_libraries()
    if missing:raise RuntimeError('Libraries still missing after installation: '+', '.join(missing))

def run_blender(command,stall_seconds=180):
    # Stream logs while watching for a fatal Blender error or a stalled process.
    print('+', ' '.join(map(str,command)),flush=True)
    proc=subprocess.Popen([str(x) for x in command],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,bufsize=0)
    selector=selectors.DefaultSelector();selector.register(proc.stdout,selectors.EVENT_READ)
    last=time.monotonic();pending=b'';fatal=None;seen=set()
    def display(line):
        nonlocal fatal
        text=line.decode('utf8','replace').rstrip('\r');print(text,flush=True)
        m=re.search(r"Saved:.*frame_(\d+)\.png",text)
        if m:
            frame=int(m.group(1))
            if frame%100==0 and frame not in seen:
                seen.add(frame);print(f'BLENDER_PROGRESS: completed frame {frame}',flush=True)
        if not fatal and re.search(r'^\s*(?:Error:|FATAL:|Blender quit with error|Traceback \(most recent call last\):)',text,re.I):fatal=text[:1000]
    try:
        while True:
            events=selector.select(timeout=1)
            if events:
                data=os.read(proc.stdout.fileno(),65536)
                if data:
                    last=time.monotonic();pending+=data
                    while b'\n' in pending:
                        line,pending=pending.split(b'\n',1);display(line)
                    if len(pending)>65536:display(pending);pending=b''
                else:break
            if fatal:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                # Preserve any diagnostics buffered before termination.
                for line in (pending+proc.stdout.read()).splitlines():display(line)
                raise RuntimeError('Blender reported a fatal error: '+fatal)
            if proc.poll() is not None and not events:break
            if time.monotonic()-last>stall_seconds:
                proc.terminate()
                try:proc.wait(timeout=5)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                raise RuntimeError(f'Blender produced no output for {stall_seconds} seconds')
        if pending:display(pending)
        code=proc.wait()
        if fatal:raise RuntimeError('Blender reported a fatal error: '+fatal)
        if code!=0:raise subprocess.CalledProcessError(code,command)
    finally:
        selector.close()
        if proc.poll() is None:proc.kill();proc.wait()
        proc.stdout.close()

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
    p=argparse.ArgumentParser();p.add_argument('--sha',required=True);p.add_argument('--mode',required=True,choices=('preview','full'));p.add_argument('--run-id',required=True);p.add_argument('--skip-audio',action='store_true');a=p.parse_args()
    if not re.fullmatch('[0-9a-f]{40}',a.sha):raise ValueError('A full commit SHA is required')
    if not re.fullmatch('[0-9]+',a.run_id):raise ValueError('Bad run id')
    repo=Path('/tmp/blender-shorts-source');shutil.rmtree(repo,ignore_errors=True)
    run('git','clone','--quiet','--no-checkout',REPO,repo)
    run('git','-C',repo,'checkout','--quiet','--detach',a.sha)
    actual=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    if actual!=a.sha:raise RuntimeError('Checkout does not match requested SHA')
    os.chdir(repo)
    ensure_headless_libraries()
    blender=Path('/tmp/blender/blender')
    if not blender.exists():unpack(BLENDER,blender.parent)
    check=subprocess.run(['ldd',str(blender)],capture_output=True,text=True,timeout=30)
    if check.returncode or 'not found' in check.stdout:raise RuntimeError('Blender shared-library check failed: '+(check.stdout+check.stderr)[-3000:])
    ffmpeg=shutil.which('ffmpeg');ffprobe=shutil.which('ffprobe')
    if not ffmpeg or not ffprobe or ' ass ' not in subprocess.run([ffmpeg,'-filters'],capture_output=True,text=True).stdout:
        unpack(STATIC,Path('/tmp/ffmpeg'));ffmpeg='/tmp/ffmpeg/ffmpeg';ffprobe='/tmp/ffmpeg/ffprobe'
    try:import PIL
    except ImportError:run(sys.executable,'-m','pip','install','--no-cache-dir','Pillow')
    frames=Path('/tmp/frames');shutil.rmtree(frames,ignore_errors=True);frames.mkdir()
    working=Path('/kaggle/working');working.mkdir(parents=True,exist_ok=True)
    # Execute the exact requested Shadow Run scene on the Kaggle GPU.
    if a.mode != 'full': raise RuntimeError('Kaggle route supports Shadow Run full mode only')
    os.environ['SHADOW_DEVICE']='GPU';os.environ['SHADOW_ALL_FRAMES']='1'
    run_blender([blender,'-b','-t','2','--python-exit-code','1','--python','render_shadow_run_full.py','--','--mode','full','--chunk','1','--output-dir',frames])
    build=repo/'build'
    if build.is_symlink():build.unlink()
    elif build.exists():shutil.rmtree(build)
    build.symlink_to(frames,target_is_directory=True)
    os.environ['PATH']=str(Path(ffmpeg).parent)+os.pathsep+os.environ.get('PATH','')
    cmd=[sys.executable,'encode_shadow_run_full.py']
    if a.skip_audio:cmd.append('--skip-audio')
    run(*cmd);out=working/'final_short.mp4';shutil.copyfile(frames/'final_short.mp4',out)
    if not out.is_file() or out.stat().st_size==0:raise RuntimeError('Expected output missing')
    manifest={'sha':a.sha,'mode':a.mode,'run_id':a.run_id,'file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
    (working/'render_manifest.json').write_text(json.dumps(manifest));print('Kaggle output ready:',out,flush=True)
if __name__=='__main__':main()
