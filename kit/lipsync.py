"""Audio envelope acting, not phoneme recognition: visemes are an approximation."""
import math,random,subprocess
from functools import lru_cache
import numpy as np
import bpy
from .faces import VISEMES
from .rig import _decal,set_face

@lru_cache(maxsize=8)
def _envelope(audio_path,fps):
    raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(audio_path),'-f','f32le','-ac','1','-ar','24000','-'])
    signal=np.frombuffer(raw,dtype='<f4');count=math.ceil(len(signal)*fps/24000)
    return np.array([np.sqrt(np.mean(signal[round(i*24000/fps):round((i+1)*24000/fps)]**2)) for i in range(count)],dtype=float)

def _add(rig,emotion,mouth,blink=False):
    key=emotion+'|'+mouth+('|blink' if blink else '')
    if key not in rig['faces']:
        obj=_decal(rig['head'],emotion,mouth,blink);rig['faces'][key]=obj
        obj.hide_render=True;obj.hide_viewport=True
        obj.keyframe_insert(data_path='hide_render',frame=1);obj.keyframe_insert(data_path='hide_viewport',frame=1)
    return key

def speak(rig,audio_path,start_s,end_s,fps=24):
    """Animate only an explicitly assigned character dialogue window."""
    if end_s <= start_s: raise ValueError("empty speech window")
    envelope=_envelope(str(audio_path),fps);lo=max(0,round(start_s*fps));hi=min(len(envelope),round(end_s*fps));values=envelope[lo:hi]
    peak=max(float(np.percentile(values,95)) if len(values) else 0,.01); emotion=rig.get('speech_emotion','grin')
    keys=[_add(rig,emotion,m) for m in VISEMES]; rig['_speech_keys']=keys
    previous=None;head=rig['head'];base_z=head.location.z
    for idx in range(lo,hi):
        level=float(envelope[idx]/peak);choice=0 if level<.10 else 1 if level<.30 else 2 if level<.65 else 3
        if choice!=previous:set_face(rig,keys[choice],idx+1);previous=choice
        if (idx-lo)%3==0:
            head.location.z=base_z+.018*min(1,max(0,(level-.55)/.45));head.keyframe_insert(data_path='location',frame=idx+1,index=2)
    return {'frames':hi-lo,'peak_rms':peak,'method':'RMS energy, not phoneme recognition'}

def auto_blink(rig,f0,f1,seed=1):
    rng=random.Random(seed);fps=bpy.context.scene.render.fps;f=f0+rng.randint(round(2.5*fps),round(4.5*fps));sc=bpy.context.scene;old=sc.frame_current
    while f+3<=f1:
        sc.frame_set(f-1)
        current=next((name for name,o in rig['faces'].items() if not o.hide_render),'grin')
        parts=current.split('|'); blink=_add(rig,parts[0],parts[1] if len(parts)>1 else 'm_closed',True)
        set_face(rig,blink,f);set_face(rig,current,f+3)
        f+=rng.randint(round(2.5*fps),round(4.5*fps))
    sc.frame_set(old)


def sync_speech(*args, **kwargs):
    raise RuntimeError("Narration does not drive mouths: use speak() for explicit character dialogue")

def hiccup(rig, start_s, end_s, fps=24, emotion="shock"):
    """Open only within a deliberately assigned character hiccup window."""
    if end_s <= start_s: raise ValueError("empty hiccup window")
    set_face(rig, _add(rig, emotion, "m_small_o"), 1+round(start_s*fps))
    set_face(rig, _add(rig, emotion, "m_closed"), 1+round(end_s*fps))
