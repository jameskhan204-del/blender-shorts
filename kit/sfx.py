"""Deterministic procedural SFX/ambience and ffmpeg narration mixing."""
import math,subprocess,wave
import numpy as np

class SFXTrack:
    def __init__(self,sample_rate=44100,seed=13):
        self.sample_rate=sample_rate;self.seed=seed;self.events=[];self.beds=[(0.0,'day_town')]
    def add(self,sec,kind):
        if kind not in ('whoosh','pop','boing','thud','step'):raise ValueError(kind)
        if sec<0:raise ValueError(sec)
        self.events.append((float(sec),kind));return self
    def bed(self,kind,sec=0):
        if kind not in ('day_town','sunset_wind'):raise ValueError(kind)
        if sec<0:raise ValueError(sec)
        self.beds=[x for x in self.beds if x[0]!=float(sec)];self.beds.append((float(sec),kind));self.beds.sort();return self
    def render(self,duration,path):
        sr=self.sample_rate;rng=np.random.default_rng(self.seed);n=math.ceil(duration*sr)
        noise=rng.standard_normal(n).astype(np.float32)
        # Smooth noise, normalized to -26 dBFS RMS; deterministic between runs.
        def ambience(kind):
            length=250 if kind=='sunset_wind' else 110
            smoothed=np.convolve(noise,np.ones(length,dtype=np.float32)/length,'same')
            return smoothed*(10**(-26/20))/max(float(np.sqrt(np.mean(smoothed*smoothed))),1e-8)
        beds={kind:ambience(kind) for _,kind in self.beds};out=np.zeros(n,dtype=np.float32)
        for idx,(start,kind) in enumerate(self.beds):
            a=round(start*sr);b=round(self.beds[idx+1][0]*sr) if idx+1<len(self.beds) else n;a=min(n,a);b=min(n,b)
            out[a:b]=beds[kind][a:b]
            if idx and a<n:
                stop=min(b,a+int(.75*sr));blend=np.linspace(0,1,stop-a,dtype=np.float32);prev=beds[self.beds[idx-1][1]]
                out[a:stop]=prev[a:stop]*(1-blend)+beds[kind][a:stop]*blend
        for sec,kind in self.events:
            dur={'whoosh':.35,'pop':.12,'boing':.45,'thud':.20,'step':.10}[kind];t=np.arange(int(sr*dur))/sr;decay=np.exp(-t*({'whoosh':7,'pop':24,'boing':9,'thud':16,'step':28}[kind]))
            if kind=='whoosh':sig=rng.standard_normal(len(t))*np.sin(np.pi*t/dur)**2*.16
            elif kind=='pop':sig=np.sin(2*np.pi*(640*t-1200*t*t))*decay*.25
            elif kind=='boing':sig=np.sin(2*np.pi*(260*t+240*t*t))*decay*.22
            elif kind=='thud':sig=np.sin(2*np.pi*(95*t-120*t*t))*decay*.28
            else:sig=(rng.standard_normal(len(t))*.08+np.sin(2*np.pi*100*t)*.12)*decay
            start=round(sec*sr);end=min(n,start+len(sig))
            if end>start:out[start:end]+=sig[:end-start]
        pcm=(np.clip(out,-.95,.95)*32767).astype('<i2')
        with wave.open(str(path),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes(pcm.tobytes())
        return path
    def mix_voice(self,voice,sfx_wav,out):
        subprocess.run(['ffmpeg','-v','error','-y','-i',str(voice),'-i',str(sfx_wav),'-filter_complex','[0:a][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:latency=1[a]','-map','[a]','-c:a','libmp3lame','-b:a','192k',str(out)],check=True)
        return out
