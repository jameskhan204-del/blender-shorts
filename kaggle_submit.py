#!/usr/bin/env python3
"""GitHub job helper. Never prints or persists credentials in kernel code."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
EXPECTED_FRAMES = 964

def command(args,timeout=60):
    return subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=timeout)

def parse_status(text):
    # CLI versions have emitted both KernelWorkerStatus.CANCEL_ACKNOWLEDGED
    # and camelCase cancelAcknowledged. Do not inspect the username/kernel slug.
    match=re.search(r'KernelWorkerStatus[.:]([A-Za-z_]+)',text,re.I)
    if not match:match=re.search(r'has status\s*["\']?([A-Za-z_]+)',text,re.I)
    if not match:
        try:
            data=json.loads(text);value=data.get('status') or data.get('state')
            return re.sub(r'[^A-Z]','',str(value).upper()) if value else None
        except (ValueError,AttributeError):return None
    return re.sub(r'[^A-Z]','',match.group(1).upper())

def show_failure_log(kernel,out):
    # A failed/queued version may have no output; any returned log may be from
    # an earlier version, so label it and do not treat it as verified output.
    try:result=command(['kaggle','kernels','output',kernel,'-p',str(out),'--force'],5)
    except subprocess.TimeoutExpired:
        print('Kaggle error log retrieval timed out; continuing CPU fallback.',flush=True);return
    logs=sorted(out.rglob('*.log')) if result.returncode==0 else []
    if not logs:
        print('Kaggle returned no output log for diagnosis.',flush=True);return
    secrets=[os.environ.get('KAGGLE_KEY','')]
    for log in logs:
        content=log.read_bytes()[-16000:].decode('utf8','replace')
        for secret in secrets:
            if secret:content=content.replace(secret,'[REDACTED]')
        print('Kaggle output log (may be an older version):\n'+content,flush=True)

def valid_output(folder,mode,sha,run_id):
    try:
        manifest=json.loads((folder/'render_manifest.json').read_text());name='preview_sheet.jpg' if mode=='preview' else 'final_short.mp4'
        if any(manifest.get(k)!=v for k,v in {'sha':sha,'run_id':run_id,'mode':mode,'file':name}.items()):return False
        p=folder/name
        if not p.is_file() or p.stat().st_size==0:return False
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
        if h.hexdigest()!=manifest['sha256']:return False
        if mode=='preview':
            from PIL import Image
            with Image.open(p) as im:
                if im.format!='JPEG' or im.size!=(900,3690):return False
                im.verify()
        else:
            r=command(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_type,width,height,nb_read_frames,avg_frame_rate','-of','json',str(p)],180)
            if r.returncode:return False
            streams=json.loads(r.stdout)['streams'];v=next(x for x in streams if x['codec_type']=='video')
            if (v['width'],v['height'],v.get('nb_read_frames'),v.get('avg_frame_rate'))!=(720,1280,str(EXPECTED_FRAMES),'24/1') or (os.environ.get('RENDER_SKIP_AUDIO') != 'true' and not any(x['codec_type']=='audio' for x in streams)):return False
        return True
    except (ValueError,KeyError,OSError,StopIteration,subprocess.SubprocessError):return False

def submit():
    sha=os.environ['GITHUB_SHA'];mode=os.environ['RENDER_MODE'];run_id=os.environ['GITHUB_RUN_ID']+os.environ['GITHUB_RUN_ATTEMPT'];username=os.environ['KAGGLE_USERNAME']
    if not re.fullmatch('[0-9a-f]{40}',sha) or mode not in ('preview','full') or not re.fullmatch('[a-zA-Z0-9_-]+',username):raise ValueError('Invalid workflow input')
    kernel=username+'/blender-shorts-gpu-render';out=Path('gpu-output');shutil.rmtree(out,ignore_errors=True);out.mkdir()
    with tempfile.TemporaryDirectory(prefix='kaggle-kernel-') as tmp:
        path=Path(tmp)
        metadata={'id':kernel,'title':'blender-shorts-gpu-render','code_file':'bootstrap.py','language':'python','kernel_type':'script','is_private':'true','enable_gpu':'true','enable_internet':'true','machine_shape':'NvidiaTeslaT4','dataset_sources':[],'competition_sources':[],'kernel_sources':[],'model_sources':[]}
        (path/'kernel-metadata.json').write_text(json.dumps(metadata))
        # Bootstrap points to exactly the immutable commit; neither auth token is embedded.
        bootstrap='import runpy,sys,urllib.request\nurl="https://raw.githubusercontent.com/jameskhan204-del/blender-shorts/'+sha+'/kaggle_runner.py"\npath="/tmp/kaggle_runner.py"\nurllib.request.urlretrieve(url,path)\nsys.argv=[path,"--sha",'+repr(sha)+',"--mode",'+repr(mode)+',"--run-id",'+repr(run_id)+']'+(' + ["--skip-audio"]' if os.environ.get('RENDER_SKIP_AUDIO')=='true' else '')+'\nrunpy.run_path(path,run_name="__main__")\n'
        (path/'bootstrap.py').write_text(bootstrap)
        start=time.monotonic();p=command(['kaggle','kernels','push','-p',str(path),'--accelerator','NvidiaTeslaT4','-t','900'],90)
        if p.returncode:print('Kaggle push failed (credentials, quota, accelerator or network); CPU fallback.',flush=True);return False
        queue_timeout=int(os.environ.get('KAGGLE_QUEUE_TIMEOUT', '60'))
        print(f'Kaggle kernel submitted; {queue_timeout}-second continuous QUEUED cutoff; overall timeout 15 minutes.',flush=True)
        deadline=start+900;last_status=None;queued_since=None
        while time.monotonic()<deadline:
            r=command(['kaggle','kernels','status',kernel],30)
            if r.returncode:print('Kaggle status request failed; CPU fallback.',flush=True);return False
            status=parse_status(r.stdout)
            if status!=last_status:
                print('Kaggle status:',status or 'unrecognized response',flush=True);last_status=status
            if status=='QUEUED':
                if queued_since is None:queued_since=time.monotonic()
                if time.monotonic()-queued_since>=queue_timeout:
                    print(f'Kaggle stayed QUEUED for {queue_timeout} seconds; starting CPU fallback. The remote queued kernel may still run later.',flush=True);return False
            else:queued_since=None
            if status in ('ERROR','FAILED','CANCELLED','CANCELED','CANCELACKNOWLEDGED'):
                print('Kaggle reached terminal failure:',status,flush=True)
                show_failure_log(kernel,out)
                return False
            if status=='COMPLETE':
                result=command(['kaggle','kernels','output',kernel,'-p',str(out),'--force'],120)
                if result.returncode==0 and valid_output(out,mode,sha,run_id):
                    print('GPU output verified against current run and commit.',flush=True);return True
                # An old completed version or incompletely published output must not be accepted.
                print('Output not yet verified for this run; retrying.',flush=True)
            time.sleep(min(15,max(0,deadline-time.monotonic())))
        print('Kaggle timeout; last status:',last_status or 'unknown','CPU fallback.',flush=True);return False

def main():
    success=False
    try:success=submit()
    except (Exception, KeyboardInterrupt) as e:print('Kaggle unavailable:',type(e).__name__,'CPU fallback.',flush=True)
    with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write('verified='+('true' if success else 'false')+'\n')
    # A handled GPU miss is not a workflow failure: verified=false triggers CPU fallback.
    return 0
if __name__=='__main__':sys.exit(main())
