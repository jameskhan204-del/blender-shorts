"""Encode all approved Pricetown frames and the unaltered narration/captions."""
import argparse, hashlib, json, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--frames',required=True);p.add_argument('--output',required=True);p.add_argument('--skip-audio',action='store_true');a=p.parse_args()
t=json.loads(Path('pricetown_timing.json').read_text());meta=json.loads(Path('pricetown_words.json').read_text());end=t['frame_end'];folder=Path(a.frames);files=sorted(folder.glob('frame_*.png'));assert [f.name for f in files]==[f'frame_{n:04d}.png' for n in range(1,end+1)],'Missing or extra frame';assert all(f.stat().st_size for f in files),'Empty frame';assert hashlib.md5(Path('Roblox.mp3').read_bytes()).hexdigest()==meta['source_md5'],'Narration differs from aligned source'
base=['ffmpeg','-v','error','-y','-framerate','24','-start_number','1','-i',str(folder/'frame_%04d.png')]
if a.skip_audio:base+=['-map','0:v:0','-an']
else:base+=['-i','Roblox.mp3','-vf','ass=captions.ass','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','192k']
subprocess.run(base+['-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',a.output],check=True)
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames,duration:format=duration','-of','json',a.output]));v=next(x for x in info['streams'] if x['codec_type']=='video');assert (v['codec_name'],v['width'],v['height'],v['avg_frame_rate'],int(v['nb_read_frames']))==('h264',720,1280,'24/1',end),v
audio=[x for x in info['streams'] if x['codec_type']=='audio'];assert bool(audio)!=a.skip_audio,info
if audio:assert float(audio[0]['duration'])>=t['duration']-.05,(audio,t['duration'])
subprocess.run(['ffmpeg','-v','error','-xerror','-i',a.output,'-f','null','-'],check=True)
print('VERIFIED PRICETOWN',end,'frames, 720x1280, 24fps, audio',not a.skip_audio,'duration',info['format']['duration'],flush=True)
