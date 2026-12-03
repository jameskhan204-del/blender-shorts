#!/usr/bin/env python3
"""Shared CPU/GPU encoder. Input narration is read-only and never retimed."""
import argparse, json, math, os, random, shutil, struct, subprocess, tempfile, wave
from pathlib import Path

FPS=24
EXPECTED=json.loads(Path('sunny_timing.json').read_text())['frame_end']

def run(command):
    print('+', ' '.join(str(x) for x in command), flush=True)
    subprocess.run([str(x) for x in command], check=True)

def create_foley(path):
    # Restrained synthetic impacts, brush and a soft wave on narration-aligned beats.
    rate=24000; samples=[0.0]*math.ceil(EXPECTED/FPS*rate); rng=random.Random(90210)
    events=[(16.88,.18,85), (28.57,.18,85), (31.21,.18,85), (34.67,.25,65)]
    for start,length,tone in events:
        count=round(length*rate); base=round(start*rate)
        for i in range(count):
            t=i/rate; env=math.sin(math.pi*i/count)**2
            value=(.55*math.sin(2*math.pi*tone*t)+.45*(rng.random()*2-1))*env
            if base+i<len(samples):samples[base+i]+=value*.10
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b''.join(struct.pack('<h',max(-32767,min(32767,round(v*32767)))) for v in samples))

def main():
    p=argparse.ArgumentParser();p.add_argument('--frames',required=True);p.add_argument('--output',required=True);p.add_argument('--ffmpeg',default='ffmpeg');p.add_argument('--ffprobe',default='ffprobe');p.add_argument('--skip-audio',action='store_true');a=p.parse_args()
    frames=Path(a.frames).resolve(); files=sorted(frames.glob('frame_*.png'))
    expected=[f'frame_{i:04d}.png' for i in range(1,EXPECTED+1)]
    if [f.name for f in files]!=expected:raise SystemExit('Incomplete or incorrectly numbered frame sequence')
    if any(f.stat().st_size==0 for f in files):raise SystemExit('Empty frame detected')
    if not a.skip_audio and (not Path('Roblox.mp3').is_file() or not Path('captions.ass').is_file()):raise SystemExit('Missing source audio or captions')
    out=Path(a.output).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if a.skip_audio:
        run([a.ffmpeg,'-v','error','-y','-framerate',str(FPS),'-start_number','1','-i',frames/'frame_%04d.png','-an','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',out])
    else:
      with tempfile.TemporaryDirectory(prefix='foley-') as temp:
        foley=Path(temp)/'foley.wav';create_foley(foley)
        # amix preserves narration timing and volume; foley is -30 dB before mixing.
        run([a.ffmpeg,'-v','error','-y','-framerate',str(FPS),'-start_number','1','-i',frames/'frame_%04d.png','-i','Roblox.mp3','-i',foley,
             '-filter_complex','[2:a]volume=0.0316[sfx];[1:a][sfx]amix=inputs=2:duration=first:normalize=0[a]',
             '-vf','ass=captions.ass','-map','0:v:0','-map','[a]','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',out])
    info=json.loads(subprocess.check_output([a.ffprobe,'-v','error','-count_frames','-show_entries','stream=codec_type,width,height,nb_read_frames,avg_frame_rate','-of','json',str(out)]))
    v=next((x for x in info['streams'] if x['codec_type']=='video'),None)
    if not v or (v['width'],v['height'])!=(720,1280) or int(v.get('nb_read_frames',0))!=EXPECTED or v['avg_frame_rate']!='24/1' or (any(x['codec_type']=='audio' for x in info['streams']) == a.skip_audio):raise SystemExit('Encoded video validation failed')
    if out.stat().st_size==0:raise SystemExit('Empty video')
    print('Verified',out,EXPECTED,'frames, 720x1280, 24 fps,', 'silent' if a.skip_audio else 'audio present')
if __name__=='__main__':main()
