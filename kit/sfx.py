"""Voice-first audio. SFX must be real files in assets/sfx; never synthesize noise."""
from pathlib import Path
import shutil,subprocess,wave

class SFXTrack:
    def __init__(self,sample_rate=44100,seed=None,assets='assets/sfx'):
        self.sample_rate=sample_rate;self.assets=Path(assets).resolve();self.events=[]
    def add(self,sec,kind):
        if sec<0 or Path(kind).name!=kind:raise ValueError('invalid SFX event')
        self.events.append((float(sec),kind));return self
    def bed(self,kind,sec=0):
        # Intentionally no generated background beds. Explicit files may be added.
        if sec<0:raise ValueError(sec)
        return self
    def _event_file(self,kind):
        names=[kind] if Path(kind).suffix.lower() in ('.wav','.mp3') else [kind+'.wav',kind+'.mp3']
        return next((p for n in names if (p:=self.assets/n).is_file()),None)
    def render(self,duration,path):
        """Compatibility: produce silence or mix only explicitly supplied real clips."""
        if duration<=0:raise ValueError(duration)
        events=[(t,p) for t,k in self.events if (p:=self._event_file(k)) is not None]
        if not events:
            with wave.open(str(path),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(self.sample_rate);w.writeframes(b'\0\0'*round(duration*self.sample_rate))
            return path
        args=['ffmpeg','-v','error','-y','-f','lavfi','-t',str(duration),'-i',f'anullsrc=r={self.sample_rate}:cl=mono']
        filters=[]
        for j,(t,p) in enumerate(events,1):args+=['-i',str(p)];filters.append(f'[{j}:a]adelay={round(t*1000)}:all=1[s{j}]')
        filters.append('[0:a]'+''.join(f'[s{j}]' for j in range(1,len(events)+1))+f'amix=inputs={len(events)+1}:duration=first:normalize=0[a]')
        subprocess.run(args+['-filter_complex',';'.join(filters),'-map','[a]','-c:a','pcm_s16le',str(path)],check=True);return path
    def mix_voice(self,voice,sfx_wav,out):
        if not any(self._event_file(k) for _,k in self.events):shutil.copyfile(voice,out)
        else:subprocess.run(['ffmpeg','-v','error','-y','-i',str(voice),'-i',str(sfx_wav),'-filter_complex','[0:a][1:a]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95:latency=1[a]','-map','[a]','-c:a','libmp3lame','-b:a','192k',str(out)],check=True)
        return out
